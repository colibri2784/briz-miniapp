"""
Сервер Briz: бот @brizgames_bot + API для Mini App.

Что делает:
  * отвечает на /start кнопкой «Играть»;
  * POST /api/state  — хранит прогресс игрока (профиль, Briz, рекорды) на сервере;
  * POST /api/share  — рисует картинку-результат и готовит сообщение с кнопкой «Играть»
                       (Telegram savePreparedInlineMessage → в Mini App вызывается shareMessage).

Каждый запрос подписан Telegram (initData) — сервер проверяет подпись, поэтому
чужой прогресс прочитать или подменить нельзя.
Настройки — в файле .env рядом (BOT_TOKEN, PUBLIC_URL, WEBAPP_URL, BOT_USERNAME). Токен в репозиторий не класть.
"""
import asyncio
import hashlib
import hmac
import json
import logging
import math
import os
import random
import re
import secrets
import sqlite3
import datetime
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web
from PIL import Image, ImageDraw, ImageFont

import rooms
import admin
import cardstyle
import aboutme
import stars
import support

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("BRIZ_DATA", BASE / "data"))
CARDS = DATA / "cards"


def load_env(path):
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


load_env(BASE / ".env")
BOT_TOKEN = os.environ["BOT_TOKEN"]
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "https://colibri2784.github.io/briz-miniapp/")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "brizgames_bot")
has_inline = False    # включён ли у бота инлайн-режим (карточки с кнопкой на компьютере)
has_main_app = False  # включено ли у бота «главное приложение» (тогда ссылки открывают игру сразу)


def app_link(payload):
    """Ссылка, открывающая игру. С главным приложением — сразу игру, без него — чат с ботом,
    где бот отвечает кнопкой «Играть» (payload передаётся в /start)."""
    return f"https://t.me/{BOT_USERNAME}?{'startapp' if has_main_app else 'start'}={payload}"
ALLOWED_ORIGINS = {"https://colibri2784.github.io"}
PORT = int(os.environ.get("PORT", "8090"))
API = f"https://api.telegram.org/bot{BOT_TOKEN}/"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

log = logging.getLogger("briz")

# ---------- Проверка подписи Telegram ----------
SECRET = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()


def check_init_data(init_data, max_age=7 * 24 * 3600):
    """Возвращает данные пользователя, если initData действительно от Telegram и не старше недели
    (Telegram не обновляет подпись, пока мини-приложение не перезапустят: свёрнутое держат открытым сутками)."""
    if not isinstance(init_data, str) or len(init_data) > 4096:
        return None
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    got = pairs.pop("hash", None)
    if not isinstance(got, str) or not re.fullmatch(r"[0-9a-f]{64}", got):
        return None
    check = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
    want = hmac.new(SECRET, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, got):
        return None
    try:
        if time.time() - int(pairs.get("auth_date", 0)) > max_age:
            return None
        user = json.loads(pairs.get("user", "{}"))
        if not isinstance(user.get("id"), int):
            return None
        return user
    except (ValueError, TypeError):
        return None


# ---------- База ----------
DATA.mkdir(parents=True, exist_ok=True)
CARDS.mkdir(exist_ok=True)
db = sqlite3.connect(DATA / "briz.db")
db.execute("""CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, first_name TEXT, username TEXT,
  state TEXT, updated_at INTEGER, created_at INTEGER)""")
for col, decl in (("frame", "TEXT"), ("lang", "TEXT"), ("seen_at", "INTEGER"), ("nick", "TEXT"),
                  ("briz", "INTEGER DEFAULT 0"), ("best_streak", "INTEGER DEFAULT 0"), ("photo", "TEXT"), ("country", "TEXT"), ("hide_cc", "INTEGER DEFAULT 0"), ("cc_seen", "TEXT"), ("cc_manual", "INTEGER DEFAULT 0"), ("can_write", "INTEGER DEFAULT 0"), ("notify", "INTEGER DEFAULT 0"), ("tz", "INTEGER"), ("notif_day", "TEXT"), ("notif_ignored", "INTEGER DEFAULT 0"), ("overtake_day", "TEXT"),
                  ("streak_base", "INTEGER DEFAULT 0"), ("streak_base_day", "TEXT"), ("cur_streak", "INTEGER DEFAULT 0"), ("streak_day", "TEXT")):
    if col not in [c[1] for c in db.execute("PRAGMA table_info(users)")]:
        db.execute(f"ALTER TABLE users ADD COLUMN {col} {decl}")
# Друзья: строка (from_id, to_id). status: pending — заявка, ok — дружба (хранится в обе стороны)
db.execute("""CREATE TABLE IF NOT EXISTS friends (
  from_id INTEGER, to_id INTEGER, status TEXT, ts INTEGER, PRIMARY KEY (from_id, to_id))""")
db.execute("CREATE INDEX IF NOT EXISTS friends_to ON friends (to_id, status)")
# Конкурсы: бесплатное участие при выполнении условий, победитель — проверяемый случайный выбор
db.execute("""CREATE TABLE IF NOT EXISTS contests (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, prize TEXT, min_briz INTEGER DEFAULT 0, min_streak INTEGER DEFAULT 0,
  need_sub INTEGER DEFAULT 1, ends_at INTEGER, status TEXT DEFAULT 'open', winner INTEGER, seed TEXT, seed_hash TEXT,
  created_by INTEGER, created_at INTEGER)""")
db.execute("""CREATE TABLE IF NOT EXISTS contest_entries (contest_id INTEGER, user_id INTEGER, ts INTEGER, PRIMARY KEY (contest_id, user_id))""")
for col, decl in (("code", "TEXT"),):
    if col not in [c[1] for c in db.execute("PRAGMA table_info(contest_entries)")]:
        db.execute(f"ALTER TABLE contest_entries ADD COLUMN {col} {decl}")
if "snapshot" not in [c[1] for c in db.execute("PRAGMA table_info(contests)")]:
    db.execute("ALTER TABLE contests ADD COLUMN snapshot TEXT")  # коды допущенных участников на момент розыгрыша
# Рейтинг (Эло): у всех старт 500, отдельно для «Бомбы» и шахмат
db.execute("""CREATE TABLE IF NOT EXISTS ratings (
  user_id INTEGER, game TEXT, rating INTEGER DEFAULT 500, games INTEGER DEFAULT 0, wins INTEGER DEFAULT 0,
  PRIMARY KEY (user_id, game))""")
db.execute("CREATE INDEX IF NOT EXISTS ratings_top ON ratings (game, rating DESC)")
if "rev" not in [c[1] for c in db.execute("PRAGMA table_info(users)")]:
    db.execute("ALTER TABLE users ADD COLUMN rev INTEGER NOT NULL DEFAULT 0")  # номер версии прогресса
# Статистика мультиплеера — её считает только сервер, поэтому ей можно доверять (рейтинг)
db.execute("""CREATE TABLE IF NOT EXISTS stats (
  user_id INTEGER, game TEXT, wins INTEGER DEFAULT 0, games INTEGER DEFAULT 0, name TEXT, frame TEXT,
  PRIMARY KEY (user_id, game))""")
db.commit()


# ---------- Ответы API ----------
def cors(request, resp):
    origin = request.headers.get("Origin")
    if origin in ALLOWED_ORIGINS:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Vary"] = "Origin"
    return resp


def reply(request, data, status=200):
    return cors(request, web.json_response(data, status=status))


async def read_json(request):
    try:
        body = await request.json(loads=json.loads)
        return body if isinstance(body, dict) else None
    except (ValueError, UnicodeDecodeError, RecursionError):
        return None


async def options(request):
    return cors(request, web.Response(status=204))


async def api_state(request):
    """Без state — вернуть прогресс и его версию (rev).
    С state и rev — сохранить, только если rev совпадает с текущей версией (иначе 409 и свежие данные:
    клиент объединит их со своими и пришлёт снова). Так два устройства не затирают друг друга."""
    body = await read_json(request)
    user = check_init_data(body.get("initData")) if body else None
    if not user:
        return reply(request, {"error": "auth"}, 401)
    uid = user["id"]
    row = db.execute("SELECT state, rev FROM users WHERE id = ?", (uid,)).fetchone()
    cur_state, cur_rev = (json.loads(row[0]) if row and row[0] else None), (row[1] if row else 0)
    if isinstance(cur_state, dict):  # рамки за звёзды — только оплаченные (и при чтении тоже)
        cur_state["owned"] = stars.fix_owned(uid, cur_state.get("owned") if isinstance(cur_state.get("owned"), list) else [])
    if "state" not in body:
        return reply(request, {"state": cur_state, "rev": cur_rev})

    state, rev = body.get("state"), body.get("rev")
    try:
        raw = json.dumps(state, ensure_ascii=False, allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        return reply(request, {"error": "bad state"}, 400)
    if not isinstance(state, dict) or len(raw) > 200_000 or not isinstance(rev, int) or isinstance(rev, bool):
        return reply(request, {"error": "bad state"}, 400)
    if rev != cur_rev:
        return reply(request, {"state": cur_state, "rev": cur_rev}, 409)
    if isinstance(cur_state, dict) and isinstance(cur_state.get("owned"), list):
        # покупки не теряются, даже если пишет старая версия приложения без магазина
        new_owned = state.get("owned") if isinstance(state.get("owned"), list) else []
        state["owned"] = list(dict.fromkeys([x for x in cur_state["owned"] + new_owned if isinstance(x, str)]))[:300]
        if not isinstance(state.get("eq"), dict) and isinstance(cur_state.get("eq"), dict):
            state["eq"] = cur_state["eq"]
        raw = json.dumps(state, ensure_ascii=False, allow_nan=False)
    # рамки за звёзды: только те, что реально оплачены (клиент сам дописать не может)
    fixed = stars.fix_owned(uid, state.get("owned") if isinstance(state.get("owned"), list) else [])
    if fixed != state.get("owned"):
        state["owned"] = fixed
        raw = json.dumps(state, ensure_ascii=False, allow_nan=False)
    # 4: общий потолок размера базы — чтобы не занять диск соседей по серверу
    if (DATA / "briz.db").stat().st_size > 300 * 1024 * 1024:
        log.warning("db size limit reached")
        return reply(request, {"error": "busy"}, 503)
    now = int(time.time())
    name, uname = str(user.get("first_name", ""))[:64], str(user.get("username", ""))[:64]
    if row:
        n = db.execute("UPDATE users SET state = ?, rev = rev + 1, updated_at = ?, first_name = ?, username = ? WHERE id = ? AND rev = ?",
                       (raw, now, name, uname, uid, cur_rev)).rowcount
    else:
        n = db.execute("INSERT OR IGNORE INTO users (id, first_name, username, state, rev, updated_at, created_at, notify) VALUES (?, ?, ?, ?, 1, ?, ?, 1)",
                       (uid, name, uname, raw, now, now)).rowcount
    if n:  # для рейтингов: заработанные Briz и лучшая серия (из сохранения игрока)
        def num(v):
            return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 10**9 else 0
        if not db.execute("SELECT 1 FROM briz_log WHERE uid = ? LIMIT 1", (uid,)).fetchone():
            # до перехода на серверный учёт Briz запоминаем баланс из сохранения — он станет стартовым
            db.execute("UPDATE users SET briz = ?, best_streak = ? WHERE id = ?",
                       (num(state.get("balance")), max(num(state.get("bestStreak")), num(state.get("streak"))), uid))
    db.commit()
    if not n:  # кто-то успел записать раньше
        row = db.execute("SELECT state, rev FROM users WHERE id = ?", (uid,)).fetchone()
        return reply(request, {"state": json.loads(row[0]) if row[0] else None, "rev": row[1]}, 409)
    return reply(request, {"rev": cur_rev + 1})


# ---------- Картинка-результат ----------
COLORS = {"g": (66, 211, 146), "y": (255, 207, 84), "x": (90, 103, 118), "r": (255, 115, 125)}


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def clip(s, n):
    s = str(s or "").replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


ASSETS = BASE / "assets"
CARD_ICONS = {"abc", "brain", "clapper", "bolt", "magnifier", "puzzle", "trophy", "bomb", "pawn"}
# новые 3D-иконки игр (как на главной приложения) — assets/gi2/*.webp; старые имена от закэшированных клиентов ведут на них
CARD_GI = {"daily-quiz", "daily-word", "word-unlimited", "daily-cinema", "emoji-cinema", "quiz-topics", "blitz", "true-false", "detective"}
CARD_OLD2GI = {"abc": "word-unlimited", "brain": "daily-quiz", "clapper": "daily-cinema", "bolt": "blitz", "magnifier": "detective"}


def _asset(name, size):
    from PIL import Image as _I
    return _I.open(ASSETS / name).convert("RGBA").resize((size, size), _I.LANCZOS)


def _grad_text(img, xy, text, fnt, c1, c2, anchor="la"):
    """Текст с горизонтальным градиентом (как надпись Briz в приложении)."""
    from PIL import Image as _I
    mask = _I.new("L", img.size, 0)
    ImageDraw.Draw(mask).text(xy, text, font=fnt, fill=255, anchor=anchor)
    box = mask.getbbox()
    if not box:
        return
    grad = _I.new("RGBA", img.size)
    gd = ImageDraw.Draw(grad)
    for x in range(box[0], box[2] + 1):
        k = (x - box[0]) / max(1, box[2] - box[0])
        gd.line([(x, box[1]), (x, box[3])], fill=tuple(int(a + (b - a) * k) for a, b in zip(c1, c2)) + (255,))
    img.paste(grad, (0, 0), mask)


def draw_card(game, score, rank, rows, accent, icon=None, cta="Сыграй и побей!", words=None):
    """Карточка результата в стиле приложения: тёмно-фиолетовый фон с неоновым свечением, стеклянная панель,
    глянцевый логотип, 3D-иконка игры, светящаяся кнопка."""
    from PIL import Image as _I, ImageFilter
    W, H = 1000, 560
    img = _I.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):  # фон: фиолетовый → тёмно-синий
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(40 - 26 * k), int(20 - 2 * k), int(78 - 40 * k), 255))
    glow = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([560, -220, 1180, 330], fill=accent + (120,))
    gd.ellipse([-260, 280, 380, 820], fill=(31, 95, 255, 110))
    gd.ellipse([380, 420, 760, 760], fill=(22, 242, 226, 60))
    img = _I.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(90)))
    panel = _I.new("RGBA", (W, H), (0, 0, 0, 0))  # стеклянная панель
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle([26, 26, W - 26, H - 26], 40, fill=(255, 255, 255, 16), outline=(255, 255, 255, 46), width=2)
    img = _I.alpha_composite(img, panel)
    d = ImageDraw.Draw(img)
    # логотип и надпись Briz
    img.alpha_composite(_asset("logo.png", 76), (54, 46))
    _grad_text(img, (142, 52), "Briz", font(FONT_BOLD, 54), (61, 139, 255), (22, 230, 242))
    # плашка с игрой и 3D-иконкой
    gname = clip(game, 30)
    gw = int(d.textlength(gname, font=font(FONT_BOLD, 26))) + 92
    ov = _I.new("RGBA", (W, H), (0, 0, 0, 0))  # полупрозрачные элементы рисуем на отдельном слое и накладываем
    ImageDraw.Draw(ov).rounded_rectangle([W - 54 - gw, 50, W - 54, 112], 31, fill=(255, 255, 255, 34), outline=(255, 255, 255, 70), width=2)
    img = _I.alpha_composite(img, ov)
    d = ImageDraw.Draw(img)
    icon = CARD_OLD2GI.get(icon, icon)
    if icon in CARD_GI:
        img.alpha_composite(_asset(f"gi2/{icon}.webp", 50), (W - 54 - gw + 10, 56))
    elif icon in CARD_ICONS:
        img.alpha_composite(_asset(f"fx_{icon}.png", 46), (W - 54 - gw + 12, 58))
    d.text((W - 54 - 22, 81), gname, font=font(FONT_BOLD, 26), fill=(235, 240, 255), anchor="rm")
    # счёт со свечением
    sc = clip(score, 18)
    gl = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(gl).text((56, 158), sc, font=font(FONT_BOLD, 100), fill=accent + (200,))
    img = _I.alpha_composite(img, gl.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(img)
    d.text((56, 158), sc, font=font(FONT_BOLD, 100), fill="white")
    d.text((60, 282), clip(rank, 34), font=font(FONT_BOLD, 38), fill=accent)
    # квадратики результата: глянцевые
    if rows:
        n = max(len(r) for r in rows)
        size = min(54, int(380 / max(n, 1)) - 9, int(290 / len(rows)) - 9)
        x0, y0 = W - 60 - n * (size + 9) + 9, 150
        for ri, row in enumerate(rows):
            for ci, ch in enumerate(row):
                x, y = x0 + ci * (size + 9), y0 + ri * (size + 9)
                c = COLORS[ch]
                d.rounded_rectangle([x, y + 3, x + size, y + size + 3], 12, fill=tuple(int(v * .6) for v in c))
                d.rounded_rectangle([x, y, x + size, y + size], 12, fill=c)
                d.rounded_rectangle([x + 5, y + 4, x + size - 5, y + size // 2 - 2], 8, fill=tuple(min(255, v + 45) for v in c))
                if words and ri < len(words) and ci < len(words[ri]):  # буквы на плитках — видно, как решал
                    dark = ch in "gy"
                    d.text((x + size // 2, y + size // 2 + 2), words[ri][ci], font=font(FONT_BOLD, int(size * .58)),
                           fill=(20, 32, 60) if dark else "white", anchor="mm")
    # светящаяся кнопка с градиентом
    bx0, by0, bx1, by1 = 56, 384, 470, 458
    gl = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([bx0, by0 + 8, bx1, by1 + 8], 37, fill=(22, 200, 255, 150))
    img = _I.alpha_composite(img, gl.filter(ImageFilter.GaussianBlur(16)))
    btn = _I.new("RGBA", (bx1 - bx0, by1 - by0))
    bd = ImageDraw.Draw(btn)
    for x in range(bx1 - bx0):
        k = x / (bx1 - bx0)
        bd.line([(x, 0), (x, by1 - by0)], fill=(int(31 - 9 * k), int(95 + 147 * k), int(255 - 29 * k), 255))
    m = _I.new("L", btn.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, btn.size[0] - 1, btn.size[1] - 1], 37, fill=255)
    img.paste(btn, (bx0, by0), m)
    ov = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle([bx0 + 14, by0 + 5, bx1 - 14, by0 + 26], 12, fill=(255, 255, 255, 46))  # блик
    img = _I.alpha_composite(img, ov)
    d = ImageDraw.Draw(img)
    d.text(((bx0 + bx1) // 2, (by0 + by1) // 2 + 1), clip(cta, 22), font=font(FONT_BOLD, 32), fill="white", anchor="mm")
    d.text((W - 60, H - 64), "@brizgames_bot", font=font(FONT, 24), fill=(200, 210, 240), anchor="rm")
    name = f"{uuid.uuid4().hex}.jpg"  # Telegram принимает фото в таком сообщении только в JPEG
    img.convert("RGB").save(CARDS / name, "JPEG", quality=90)
    return name


INVITE_ICON = {"bomb": "bomb", "chain": "abc", "anagram": "puzzle", "quiz": "brain", "math": "bolt",
               "chess": "pawn", "checkers": "pawn", "c4": "puzzle", "dots": "puzzle"}


def _fit(d, text, path, size, width, min_size=24):
    """Самый крупный шрифт (не больше size), при котором текст влезает в width."""
    while size > min_size and d.textlength(text, font=font(path, size)) > width:
        size -= 2
    return font(path, size)


def draw_invite(file, head, sub, line2, cta, icons, pill=None, accent=(255, 179, 107)):
    """Картинка-приглашение (в друзья или в комнату) в стиле карточки результата.
    icons — 1 иконка (большая) или 4 (сетка 2×2) справа; pill — плашка сверху справа (код комнаты)."""
    from PIL import Image as _I, ImageFilter
    W, H = 1000, 560
    img = _I.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(40 - 26 * k), int(20 - 2 * k), int(78 - 40 * k), 255))
    glow = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([560, -220, 1180, 330], fill=accent + (120,))
    gd.ellipse([-260, 280, 380, 820], fill=(31, 95, 255, 110))
    gd.ellipse([380, 420, 760, 760], fill=(22, 242, 226, 60))
    img = _I.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(90)))
    ov = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle([26, 26, W - 26, H - 26], 40, fill=(255, 255, 255, 16), outline=(255, 255, 255, 46), width=2)
    # стеклянные плитки под иконки
    if len(icons) >= 4:
        cells = [(600 + (i % 2) * 170, 140 + (i // 2) * 170, 150) for i in range(4)]
    else:
        cells = [(640, 150, 280)]
    for x, y, sz in cells:
        od.rounded_rectangle([x, y, x + sz, y + sz], 34, fill=(255, 255, 255, 26), outline=(255, 255, 255, 60), width=2)
    if pill:
        pw = int(d.textlength(pill, font=font(FONT_BOLD, 26))) + 48
        od.rounded_rectangle([W - 54 - pw, 50, W - 54, 112], 31, fill=(255, 255, 255, 34), outline=(255, 255, 255, 70), width=2)
    img = _I.alpha_composite(img, ov)
    for (x, y, sz), ic in zip(cells, icons):
        if ic in CARD_ICONS:
            isz = int(sz * .74)
            img.alpha_composite(_asset(f"fx_{ic}.png", isz), (x + (sz - isz) // 2, y + (sz - isz) // 2))
    d = ImageDraw.Draw(img)
    img.alpha_composite(_asset("logo.png", 76), (54, 46))
    _grad_text(img, (142, 52), "Briz", font(FONT_BOLD, 54), (61, 139, 255), (22, 230, 242))
    if pill:
        d.text((W - 54 - 24, 81), pill, font=font(FONT_BOLD, 26), fill=(235, 240, 255), anchor="rm")
    # заголовок со свечением
    hf = _fit(d, head, FONT_BOLD, 76, 520, 40)
    gl = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(gl).text((56, 170), head, font=hf, fill=accent + (200,))
    img = _I.alpha_composite(img, gl.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(img)
    d.text((56, 170), head, font=hf, fill="white")
    d.text((60, 268), sub, font=_fit(d, sub, FONT_BOLD, 34, 520), fill=accent)
    if line2:
        d.text((60, 318), line2, font=_fit(d, line2, FONT, 26, 520, 18), fill=(205, 214, 240))
    # кнопка (как на карточке результата)
    bx0, by0, bx1, by1 = 56, 384, 500, 458
    gl = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([bx0, by0 + 8, bx1, by1 + 8], 37, fill=(22, 200, 255, 150))
    img = _I.alpha_composite(img, gl.filter(ImageFilter.GaussianBlur(16)))
    btn = _I.new("RGBA", (bx1 - bx0, by1 - by0))
    bd = ImageDraw.Draw(btn)
    for x in range(bx1 - bx0):
        k = x / (bx1 - bx0)
        bd.line([(x, 0), (x, by1 - by0)], fill=(int(31 - 9 * k), int(95 + 147 * k), int(255 - 29 * k), 255))
    m = _I.new("L", btn.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, btn.size[0] - 1, btn.size[1] - 1], 37, fill=255)
    img.paste(btn, (bx0, by0), m)
    ov = _I.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle([bx0 + 14, by0 + 5, bx1 - 14, by0 + 26], 12, fill=(255, 255, 255, 46))
    img = _I.alpha_composite(img, ov)
    d = ImageDraw.Draw(img)
    d.text(((bx0 + bx1) // 2, (by0 + by1) // 2 + 1), cta, font=_fit(d, cta, FONT_BOLD, 32, bx1 - bx0 - 40, 20), fill="white", anchor="mm")
    d.text((W - 60, H - 64), "@brizgames_bot", font=font(FONT, 24), fill=(200, 210, 240), anchor="rm")
    tmp = CARDS / f".{file}.{secrets.token_hex(4)}.part"  # пишем во временный файл и переименовываем — никто не увидит недописанный JPEG
    img.convert("RGB").save(tmp, "JPEG", quality=90)
    os.replace(tmp, CARDS / file)
    return file


INV_SALT = secrets.token_hex(8)  # имена картинок-приглашений нельзя угадать по имени игрока/коду комнаты


def inv_key(*parts):
    return hashlib.sha256("|".join([INV_SALT, *map(str, parts)]).encode()).hexdigest()[:16]


def invite_photo(file, *args, **kw):
    """Готовая картинка-приглашение (рисуем один раз, потом берём из папки). None — если не вышло (тогда шлём текстом)."""
    if not PUBLIC_URL:
        return None
    f = CARDS / file
    try:
        if not f.exists() and sum(1 for _ in CARDS.iterdir()) >= MAX_CARDS:
            return None
        if f.exists():
            os.utime(f)  # чтобы чистка старых картинок её не удалила
        else:
            cardstyle.draw(file, CARDS, *args, **kw)  # новый стиль (26.12): по центру, иконки по углам
        return f"{PUBLIC_URL}/cards/{file}"
    except Exception as e:
        log.warning("invite card failed: %s", e)
        return None


share_hits = {}  # user_id -> [время запросов] — не больше 30 картинок в час
render_slots = asyncio.Semaphore(2)  # одновременно рисуем не больше 2 картинок
MAX_CARDS = 3000  # общий потолок файлов (~60 КБ каждый ≈ 180 МБ) — чтобы не забить общий диск


async def api_share(request):
    body = await read_json(request)
    user = check_init_data(body.get("initData")) if body else None
    if not user:
        return reply(request, {"error": "auth"}, 401)
    now = time.time()
    hits = [t for t in share_hits.get(user["id"], []) if now - t < 3600]
    if len(hits) >= 30 or render_slots.locked():
        return reply(request, {"error": "limit"}, 429)
    if sum(1 for _ in CARDS.iterdir()) >= MAX_CARDS:
        log.warning("cards limit reached")
        return reply(request, {"error": "busy"}, 429)
    share_hits[user["id"]] = hits + [now]

    rows = body.get("rows") or []
    if not (isinstance(rows, list) and len(rows) <= 10 and all(
            isinstance(r, str) and 0 < len(r) <= 10 and set(r) <= set(COLORS) for r in rows)):
        return reply(request, {"error": "bad rows"}, 400)
    words = body.get("words")
    if not (isinstance(words, list) and len(words) == len(rows) and all(
            isinstance(w, str) and len(w) == len(r) and re.fullmatch(r"[A-ZА-ЯЁ]+", w) for w, r in zip(words, rows))):
        words = None
    accent = body.get("accent")
    accent = accent if isinstance(accent, str) else ""
    try:
        accent = tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5)) if len(accent) == 7 and accent[0] == "#" else (57, 139, 255)
    except ValueError:
        accent = (57, 139, 255)
    game, score, rank = clip(body.get("game"), 40), clip(body.get("score"), 20), clip(body.get("rank"), 40)
    caption = clip(body.get("caption"), 300)

    icon = body.get("icon") if body.get("icon") in CARD_ICONS | CARD_GI else None
    async with render_slots:
        name = await asyncio.to_thread(draw_card, game, score, rank, rows, accent, icon, tx(user.get("language_code"), "cta"), words)
    photo = f"{PUBLIC_URL}/cards/{name}"
    result = await tg("savePreparedInlineMessage", {
        "user_id": user["id"],
        "result": {
            "type": "photo", "id": name[:32], "photo_url": photo, "thumbnail_url": photo,
            "caption": caption,
            "reply_markup": {"inline_keyboard": [[{"text": tx(user.get("language_code"), "card"), "url": app_link("play")}]]},
        },
        "allow_user_chats": True, "allow_bot_chats": True, "allow_group_chats": True, "allow_channel_chats": True,
    })
    if not result:
        (CARDS / name).unlink(missing_ok=True)
        return reply(request, {"error": "telegram"}, 502)
    return reply(request, {"id": result["id"]})


async def health(request):
    return web.Response(text="ok")


# ---------- Мультиплеер ----------
FRAME_RE = re.compile(r"\A[a-z]{1,16}\Z")  # \Z, а не $: «$» пропускает перевод строки в конце
FREE_COS = {"heart": "red", "bomb": "classic", "boom": "boom", "tile": "base"}
CLIENT_MIN_VER = 11  # старые копии (Briz считали сами) обязаны обновиться
SHOP_FRAMES = {"ice", "sakura", "toxic", "space", "rainbow", "pixel", "glitch", "chess", "comic", "hero", "wreath", "angry", "butterfly", "cards", "moon"}
ADMIN_FRAMES = {"fog"}  # «Туман» — только у организатора


# Личный счёт пары игроков: a < b, по каждой игре
db.execute("""CREATE TABLE IF NOT EXISTS h2h (a INTEGER, b INTEGER, game TEXT, a_wins INTEGER DEFAULT 0,
  b_wins INTEGER DEFAULT 0, draws INTEGER DEFAULT 0, PRIMARY KEY (a, b, game))""")


def record_h2h(winner, mode, ids):
    """Победитель — +1 против каждого соперника; двое и нет победителя — ничья. Бот не считается."""
    ids = sorted({i for i in ids if isinstance(i, int) and i > 0})
    if len(ids) < 2 or (winner is None and (len(ids) != 2 or mode in ("bomb", "chain"))):
        return  # в «Бомбе»/«Цепочке» ничьих не бывает: нет победителя — партия не засчитана
    pairs = [(winner, o) for o in ids if o != winner] if winner in ids else [(None, (ids[0], ids[1]))]
    for w, o in pairs:
        a, b = sorted((w, o)) if w is not None else o
        db.execute("INSERT OR IGNORE INTO h2h (a, b, game) VALUES (?, ?, ?)", (a, b, mode))
        col = "draws" if w is None else ("a_wins" if w == a else "b_wins")
        db.execute(f"UPDATE h2h SET {col} = {col} + 1 WHERE a = ? AND b = ? AND game = ?", (a, b, mode))


def h2h_of(me, other):
    """Счёт с моей стороны: {"all": [мои победы, его победы, ничьи], "games": {игра: [...]}}."""
    if not me or not other or me == other:
        return None
    a, b = sorted((me, other))
    games = {}
    for g, aw, bw, d in db.execute("SELECT game, a_wins, b_wins, draws FROM h2h WHERE a = ? AND b = ?", (a, b)):
        games[g] = [aw, bw, d] if me == a else [bw, aw, d]
    if not games:
        return {"all": [0, 0, 0], "games": {}}
    return {"all": [sum(v[i] for v in games.values()) for i in range(3)], "games": games}


MP_PLAY, MP_WIN, MP_CAP, MP_MIN_SECS, MP_GROUP_DAY = 3, 3, 30, 60, 5  # Briz за игру с друзьями: за партию +3, победителю ещё +3, не больше 30 в день
mp_groups = {}  # день -> {(игра, игроки…): партий} — тот же состав не больше MP_GROUP_DAY раз в день


def record_win(winner, mode, participants, secs=None, present=None):
    """Конец партии: статистика; Briz за игру с друзьями (идут в недельный топ). Возвращает {uid: (получил, всего)}.
    Защита от накрутки: только живые игроки (не бот), партия не короче минуты, награда — тем, кто дождался конца,
    и не больше MP_CAP в день на человека."""
    record_h2h(winner, mode, [p[0] for p in participants])
    for uid, name, frame in participants:
        db.execute("""INSERT INTO stats (user_id, game, wins, games, name, frame) VALUES (?, ?, ?, 1, ?, ?)
                      ON CONFLICT(user_id, game) DO UPDATE SET wins = wins + excluded.wins, games = games + 1,
                      name = excluded.name, frame = excluded.frame""",
                   (uid, mode, 1 if uid == winner else 0, name, frame))
    gains, week_got = {}, set()
    real = [p[0] for p in participants if p[0] > 0]
    group = (mode, *sorted(real))
    if secs is not None and secs >= MP_MIN_SECS and len(real) >= 2:
        # день по Москве — как и недельный топ (неделя с понедельника 00:00 МСК)
        day = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=3)).date().isoformat()
        cnt = mp_groups.setdefault(day, {})
        if len(mp_groups) > 2:  # старые дни не храним
            for d in [d for d in mp_groups if d != day]:
                mp_groups.pop(d, None)
        cnt[group] = cnt.get(group, 0) + 1
        now = int(time.time())
        for uid in real:  # очки недели — без потолка
            if present is None or uid in present:
                db.execute("INSERT INTO week_pts (uid, day, amount, ts) VALUES (?, ?, ?, ?)",
                           (uid, day, MP_PLAY + (MP_WIN if uid == winner else 0), now))
                week_got.add(uid)
        if cnt[group] > MP_GROUP_DAY:  # тот же состав в той же игре — не больше 5 оплачиваемых партий в день (накрутка вдвоём)
            real = []
        now = int(time.time())
        for uid in real:
            if present is not None and uid not in present:
                continue
            ensure_baseline(uid)
            used = db.execute("SELECT COALESCE(SUM(amount), 0) FROM briz_log WHERE uid = ? AND day = ? AND src = 'mp'", (uid, day)).fetchone()[0]
            n = max(0, min(MP_PLAY + (MP_WIN if uid == winner else 0), MP_CAP - used))
            if n:
                db.execute("INSERT OR IGNORE INTO briz_log (uid, eid, day, src, amount, ts) VALUES (?, ?, ?, 'mp', ?, ?)",
                           (uid, "mp" + secrets.token_hex(8), day, n, now))
                total = earned_total(uid)
                db.execute("UPDATE users SET briz = ? WHERE id = ?", (total, uid))
                gains[uid] = (n, total)
    db.commit()
    for uid in set(gains) | week_got:
        check_overtake(uid)
    return gains


START_RATING = 500


def get_rating(uid, game):
    r = db.execute("SELECT rating FROM ratings WHERE user_id = ? AND game = ?", (uid, game)).fetchone()
    return r[0] if r else START_RATING


pair_games = {}  # (игра, меньший id, больший id) -> [время партий] — защита от накрутки парой аккаунтов


def on_ranked(game, players, winner, early=False):
    """Эло для двоих: победитель +, проигравший −; ничья — по 0.5. Первые 10 партий меняют рейтинг сильнее.
    Защита: та же пара не больше 3 рейтинговых партий в сутки; при мгновенной сдаче/выходе победителю 0;
    победитель не получает больше, чем реально потерял проигравший (нижняя граница 100)."""
    a, b = players
    ra, rb = get_rating(a, game), get_rating(b, game)
    key, now = (game, min(a, b), max(a, b)), time.time()
    recent = [x for x in pair_games.get(key, []) if now - x < 86400]
    pair_games[key] = recent + [now]
    if len(recent) >= 3:
        return {a: {"old": ra, "new": ra}, b: {"old": rb, "new": rb}}  # слишком часто с одним соперником — без изменений
    ea = 1 / (1 + 10 ** ((rb - ra) / 400))
    sa = 0.5 if winner is None else (1.0 if winner == a else 0.0)
    deltas = {}
    for uid, r, e, sc in ((a, ra, ea, sa), (b, rb, 1 - ea, 1 - sa)):
        n = db.execute("SELECT games FROM ratings WHERE user_id = ? AND game = ?", (uid, game)).fetchone()
        k = 40 if not n or n[0] < 10 else 24
        deltas[uid] = max(100, round(r + k * (sc - e))) - r
    if winner is not None:
        loser = b if winner == a else a
        gain = min(deltas[winner], -deltas[loser])  # не больше, чем потерял соперник
        deltas[winner] = 0 if early else max(0, gain)
    out = {}
    for uid, r in ((a, ra), (b, rb)):
        new = r + deltas[uid]
        db.execute("""INSERT INTO ratings (user_id, game, rating, games, wins) VALUES (?, ?, ?, 1, ?)
                      ON CONFLICT(user_id, game) DO UPDATE SET rating = excluded.rating, games = games + 1, wins = wins + excluded.wins""",
                   (uid, game, new, 1 if winner == uid else 0))
        out[uid] = {"old": r, "new": new}
    db.commit()
    return out


# ---------- Защита от подсказок: журнал рейтинговых партий, жалобы, модерация ----------
db.execute("""CREATE TABLE IF NOT EXISTS game_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, game TEXT,
              a INTEGER, b INTEGER, winner INTEGER, away TEXT, moves TEXT)""")
db.execute("""CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, reporter INTEGER,
              target INTEGER, game TEXT, reason TEXT, log_id INTEGER, UNIQUE (reporter, target, log_id))""")
db.execute("CREATE TABLE IF NOT EXISTS ranked_ban (user_id INTEGER PRIMARY KEY, ts INTEGER)")
db.commit()
AWAY_FLAG = 3  # свернул приложение на своём ходу 3+ раза за рейтинговую партию — партия помечается
REPORT_REASONS = ("engine", "chat", "other")


def on_log(game, players, winner, away, moves):
    a, b = players
    cur = db.execute("INSERT INTO game_log (ts, game, a, b, winner, away, moves) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (int(time.time()), game, a, b, winner, json.dumps(away), json.dumps(moves[:400])))
    db.execute("DELETE FROM game_log WHERE ts < ?", (int(time.time()) - 90 * 86400,))  # храним 90 дней
    db.commit()
    return cur.lastrowid


def ranked_banned(uid):
    return bool(db.execute("SELECT 1 FROM ranked_ban WHERE user_id = ?", (uid,)).fetchone())


def name_of(uid):
    r = db.execute("SELECT COALESCE(nick, first_name) FROM users WHERE id = ?", (uid,)).fetchone()
    return (r and r[0]) or str(uid)


def moderation(uid, msg):
    t = msg.get("t")
    now = int(time.time())
    if t == "report":  # жалоба на соперника из последней игры
        target, reason = msg.get("id"), msg.get("reason")
        room = hub.rooms.get(hub.user_room.get(uid))
        if not room or reason not in REPORT_REASONS or not isinstance(target, int) or isinstance(target, bool) or target == uid \
                or not any(p[0] == target for p in (room.participants or [])) or not any(p[0] == uid for p in (room.participants or [])):
            return {"t": "error", "code": "badreport"}
        if db.execute("SELECT COUNT(*) FROM reports WHERE reporter = ? AND ts > ?", (uid, now - 86400)).fetchone()[0] >= 10:
            return {"t": "error", "code": "slow"}
        db.execute("INSERT OR IGNORE INTO reports (ts, reporter, target, game, reason, log_id) VALUES (?, ?, ?, ?, ?, ?)",
                   (now, uid, target, room.mode, reason, room.log_id or -room.turn_no - 1))
        db.commit()
        return {"t": "report_ok"}
    if uid not in ADMIN_IDS:
        return None
    if t == "mod":  # подозрительные игроки за 30 дней: жалобы и партии, где часто сворачивал приложение
        since = now - 30 * 86400
        sus = {}
        for target, n, eng in db.execute("""SELECT target, COUNT(DISTINCT reporter), SUM(reason = 'engine') FROM reports
                                             WHERE ts > ? GROUP BY target""", (since,)):
            sus.setdefault(target, {"rep": 0, "eng": 0, "away": 0})
            sus[target]["rep"], sus[target]["eng"] = n, eng or 0
        for a, b, away in db.execute("SELECT a, b, away FROM game_log WHERE ts > ?", (since,)):
            for u, (n, sec) in json.loads(away or "{}").items():
                if n >= AWAY_FLAG:
                    sus.setdefault(int(u), {"rep": 0, "eng": 0, "away": 0})["away"] += 1
        out = []
        for u, v in sus.items():
            out.append(dict(v, id=u, name=name_of(u), ban=ranked_banned(u),
                            bomb=get_rating(u, "bomb"), chess=get_rating(u, "chess")))
        out.sort(key=lambda x: -(x["eng"] * 3 + x["rep"] + x["away"] * 2))
        return {"t": "mod", "list": out[:50]}
    target = msg.get("id")
    if not isinstance(target, int) or isinstance(target, bool):
        return None
    if t == "mod_games":
        rows = db.execute("""SELECT id, ts, game, a, b, winner, away, moves FROM game_log WHERE a = ? OR b = ?
                              ORDER BY id DESC LIMIT 15""", (target, target)).fetchall()
        games = [{"id": r[0], "ts": r[1], "game": r[2], "opp": name_of(r[4] if r[3] == target else r[3]),
                  "won": r[5] == target, "away": json.loads(r[6] or "{}").get(str(target), [0, 0]),
                  "moves": json.loads(r[7] or "[]")} for r in rows]
        reps = [{"ts": r[0], "from": name_of(r[1]), "reason": r[2], "game": r[3]} for r in db.execute(
            "SELECT ts, reporter, reason, game FROM reports WHERE target = ? ORDER BY id DESC LIMIT 20", (target,))]
        return {"t": "mod_games", "id": target, "name": name_of(target), "games": games, "reports": reps}
    if t == "mod_reset":  # сбросить рейтинг к стартовому
        game = msg.get("game") if msg.get("game") in ("bomb", "chess") else None
        if game:
            db.execute("UPDATE ratings SET rating = ? WHERE user_id = ? AND game = ?", (START_RATING, target, game))
            db.commit()
        return moderation(uid, {"t": "mod"})
    if t == "mod_ban":  # запретить/разрешить рейтинговые игры
        if msg.get("on"):
            db.execute("INSERT OR REPLACE INTO ranked_ban (user_id, ts) VALUES (?, ?)", (target, now))
        else:
            db.execute("DELETE FROM ranked_ban WHERE user_id = ?", (target,))
        db.commit()
        return moderation(uid, {"t": "mod"})
    return None


hub = rooms.Hub(record_win, on_ranked, get_rating, on_log)


def clean_name(user):
    name = rooms.NAME_RE.sub("", str(user.get("first_name") or "Игрок")).strip()[:20]
    return name or "Игрок"


pending_ws = 0  # соединения, которые ещё не прислали подпись


async def ws_handler(request):
    global pending_ws
    if len(hub.conns) + pending_ws >= rooms.MAX_CONNECTIONS or pending_ws >= 100:
        return web.Response(status=503)
    pending_ws += 1
    authed = False
    ws = web.WebSocketResponse(heartbeat=25, max_msg_size=2048)
    uid = None
    try:
        await ws.prepare(request)
        # первое сообщение — «hello» с подписью Telegram
        first = await ws.receive(timeout=10)
        hello = json.loads(first.data) if first.type == WSMsgType.TEXT else {}
        user = check_init_data(hello.get("initData")) if isinstance(hello, dict) else None
        if not user:
            await ws.send_str(json.dumps({"t": "error", "text": "auth"}))
            return ws
        uid = user["id"]
        row_n = db.execute("SELECT nick FROM users WHERE id = ?", (uid,)).fetchone()
        name = (row_n[0] if row_n and row_n[0] else None) or clean_name(user)  # ник в игре, если задан
        frame = hello.get("frame") if isinstance(hello.get("frame"), str) and FRAME_RE.match(hello["frame"]) else "breeze"
        raw_cos = hello.get("cos") if isinstance(hello.get("cos"), dict) else {}
        row = db.execute("SELECT state FROM users WHERE id = ?", (uid,)).fetchone()
        try:
            owned = set(json.loads(row[0]).get("owned") or []) if row and row[0] else set()
        except (ValueError, AttributeError):
            owned = set()
        # показываем другим только то, что куплено (бесплатные варианты есть у всех)
        is_admin = uid in ADMIN_IDS  # организатору открыты все украшения
        cos = {k: v for k, v in raw_cos.items() if k in ("heart", "bomb", "boom", "tile")
               and isinstance(v, str) and FRAME_RE.match(v) and (is_admin or v in FREE_COS.values() or f"{k}:{v}" in owned)}
        if not is_admin and (frame in ADMIN_FRAMES or (frame in SHOP_FRAMES and f"frame:{frame}" not in owned)
                             or (frame in stars.STAR_FRAMES and f"frame:{frame}" not in stars.paid(uid))):
            frame = "breeze"
        pending_ws -= 1
        authed = True
        lc = str(user.get("language_code") or "")[:2]
        db.execute("""INSERT INTO users (id, first_name, username, frame, lang, seen_at, created_at, updated_at, rev, notify)
                      VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, 1)
                      ON CONFLICT(id) DO UPDATE SET first_name = excluded.first_name, username = excluded.username,
                      frame = excluded.frame, lang = excluded.lang, seen_at = excluded.seen_at""",
                   (uid, name, str(user.get("username") or "")[:64], frame, lc, int(time.time()), int(time.time())))
        photo = str(user.get("photo_url") or "")
        if PHOTO_RE.match(photo):  # ссылку на фото присылает сам Telegram (нужна, если человек не писал боту)
            if (db.execute("SELECT photo FROM users WHERE id = ?", (uid,)).fetchone() or [None])[0] != photo[:300]:
                db.execute("UPDATE users SET photo = ? WHERE id = ?", (photo[:300], uid))
                (AVATARS / f"{uid}.none").unlink(missing_ok=True)  # фото появилось — сбросить «нет фото»
        cc = geo_country(request)  # страна по IP (храним только код страны, сам адрес — нет)
        if cc:
            note_country(uid, cc)
        cc_cache.pop(uid, None)
        admin.note_open(uid, hello.get("pf"), hello.get("v"), hello.get("src"))
        db.commit()
        old = hub.conns.get(uid)
        hub.conns[uid] = ws
        hub.cos[uid] = cos
        if old is not None and old is not ws:
            await old.close(code=4000, message=b"replaced")  # открыли на другом устройстве
        code = hub.user_room.get(uid)
        in_room = code in hub.rooms
        ensure_baseline(uid)
        await ws.send_str(json.dumps({"t": "hello", "earned": earned_total(uid), "me": uid, "av": ava_sig(uid), "nick": name, "admin": uid in ADMIN_IDS, "cc": (db.execute("SELECT country FROM users WHERE id = ?", (uid,)).fetchone() or [""])[0] or "",
                                      "ccHide": bool((db.execute("SELECT hide_cc FROM users WHERE id = ?", (uid,)).fetchone() or [0])[0]), "ccManual": bool((db.execute("SELECT cc_manual FROM users WHERE id = ?", (uid,)).fetchone() or [0])[0]), "minv": CLIENT_MIN_VER,
                                      "ratings": {g: get_rating(uid, g) for g in ("bomb", "chess")}, "room": code if in_room else None, "main": has_main_app, "inline": has_inline}))
        if in_room:  # вернулся после обрыва — снова в свою комнату
            await hub.join(uid, name, frame, code)
        bucket, window, last_word = 0, time.time(), 0.0
        async for m in ws:
            if m.type != WSMsgType.TEXT:
                continue
            now = time.time()
            if now - window > 1:
                bucket, window = 0, now
            bucket += 1
            if bucket > 15:  # не больше 15 сообщений в секунду
                continue
            try:
                msg = json.loads(m.data)
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            if msg.get("t") == "word":
                if now - last_word < 0.12:  # защита от спама; обычные быстрые попытки не теряются
                    continue
                last_word = now
            if msg.get("t") == "cc_set":  # выбрать страну вручную ("" — снова определять автоматически)
                v = msg.get("cc")
                if v == "" or (isinstance(v, str) and re.fullmatch(r"[A-Z]{2}", v)):
                    if v:
                        db.execute("UPDATE users SET country = ?, cc_manual = 1 WHERE id = ?", (v, uid))
                    else:
                        seen = json.loads((db.execute("SELECT cc_seen FROM users WHERE id = ?", (uid,)).fetchone() or ["{}"])[0] or "{}")
                        auto = max(seen, key=seen.get) if seen else None
                        db.execute("UPDATE users SET cc_manual = 0, country = COALESCE(?, country) WHERE id = ?", (auto, uid))
                    db.commit()
                    cc_cache.pop(uid, None)
                    r = db.execute("SELECT country, hide_cc, cc_manual FROM users WHERE id = ?", (uid,)).fetchone()
                    await ws.send_str(json.dumps({"t": "cc", "hide": bool(r[1]), "cc": r[0] or "", "manual": bool(r[2])}))
                    for fid in [uid] + list(friend_ids(uid)):
                        push_friends(fid)
                    room = hub.rooms.get(hub.user_room.get(uid))
                    if room:
                        hub.push_room(room)
                continue
            if msg.get("t") == "cc_hide":  # скрыть/показать свой флаг
                db.execute("UPDATE users SET hide_cc = ? WHERE id = ?", (1 if msg.get("on") else 0, uid))
                db.commit()
                cc_cache.pop(uid, None)
                await ws.send_str(json.dumps({"t": "cc", "hide": bool(msg.get("on"))}))
                for fid in [uid] + list(friend_ids(uid)):  # сразу обновить флаг у друзей и в комнате
                    push_friends(fid)
                room = hub.rooms.get(hub.user_room.get(uid))
                if room:
                    hub.push_room(room)
                continue
            if msg.get("t") == "nick":  # сменить ник в игре
                new = check_nick(msg.get("name"))
                if not new:
                    await ws.send_str(json.dumps({"t": "error", "code": "badnick"}))
                    continue
                name = new
                db.execute("UPDATE users SET nick = ? WHERE id = ?", (name, uid))
                db.execute("UPDATE stats SET name = ? WHERE user_id = ?", (name, uid))
                db.commit()
                room = hub.rooms.get(hub.user_room.get(uid))
                if room and room.get(uid):
                    room.get(uid).name = name
                    hub.push_room(room)
                await ws.send_str(json.dumps({"t": "nick_ok", "name": name}, ensure_ascii=False))
                continue
            if msg.get("t") == "profile":  # публичный профиль игрока (без @username)
                pid = msg.get("id")
                if isinstance(pid, int) and not isinstance(pid, bool):
                    out = public_profile(pid, uid)
                    if out:
                        await ws.send_str(json.dumps(out, ensure_ascii=False))
                continue
            if msg.get("t") in ("contests", "c_join", "c_create", "c_draw", "c_cancel"):
                out = await contests_msg(uid, msg)
            elif str(msg.get("t", "")).startswith(("friend", "invite")):
                out = await social(uid, name, frame, msg)
            elif msg.get("t") == "replay":  # старая ссылка: «сыграть снова с теми же»
                out = None if hub.frozen else await replay_room(uid, name, frame, msg)
            elif msg.get("t") == "ev":  # что делает игрок: экраны, итоги игр (для админки)
                admin.on_client_event(uid, msg)
                continue
            elif msg.get("t") == "evs" and isinstance(msg.get("list"), list):  # пачка событий аналитики (раз в несколько секунд)
                for e in msg["list"][:40]:
                    if isinstance(e, dict):
                        admin.on_client_event(uid, e, commit=False)
                db.commit()
                continue
            elif msg.get("t") == "admin_link" and uid in ADMIN_IDS:  # кнопка «Админка» в профиле
                out = {"t": "admin_link", "url": f"{PUBLIC_URL}/admin/login?t={admin.make_link_token(uid)}"}
            elif msg.get("t") == "star_buy":  # рамка за Telegram Stars — ссылка на оплату
                out = await stars.invoice(uid, msg, lc)
            elif str(msg.get("t", "")).startswith("aq_"):  # «Викторина про меня»
                out = await aboutme.handle(uid, name, msg)
            elif msg.get("t") == "earn":
                out = on_earn(uid, msg.get("list"))
                if out and out.get("done"):
                    check_overtake(uid)
            elif msg.get("t") == "notify":  # разрешение писать (из приложения), часовой пояс, вкл/выкл напоминаний
                tz = msg.get("tz")
                if isinstance(tz, int) and not isinstance(tz, bool) and -720 <= tz <= 840:
                    db.execute("UPDATE users SET tz = ? WHERE id = ?", (tz, uid))
                if msg.get("granted") is True:
                    db.execute("UPDATE users SET can_write = 1 WHERE id = ?", (uid,))
                    asyncio.ensure_future(deliver_pending_gifts(uid))
                if isinstance(msg.get("on"), bool):
                    db.execute("UPDATE users SET notify = ?, notif_ignored = 0 WHERE id = ?", (1 if msg["on"] else 0, uid))
                db.commit()
                r = db.execute("SELECT can_write, notify FROM users WHERE id = ?", (uid,)).fetchone() or (0, 1)
                out = {"t": "notify", "canWrite": bool(r[0]), "on": bool(r[1]), "gift": has_pending_gift(uid)}
            elif msg.get("t") in ("report", "mod", "mod_games", "mod_reset", "mod_ban"):
                out = moderation(uid, msg)
            elif msg.get("t") == "rq_join" and ranked_banned(uid):
                out = {"t": "error", "code": "rkban"}
            elif hub.frozen:
                continue  # сервер перезапускается: комнаты уже сохранены, игровые команды не принимаем
            else:
                out = await hub.handle(uid, name, frame, msg)
                if out and out.get("t") == "error" and out.get("code") == "notfound" and msg.get("t") == "join":
                    out["dead"] = closed_info(msg.get("code"), uid)
            if out:
                await ws.send_str(json.dumps(out, ensure_ascii=False))
    except (asyncio.TimeoutError, ValueError, TypeError):
        pass
    finally:
        if not authed:
            pending_ws -= 1
        if uid is not None:
            await hub.disconnected(uid, ws)
    return ws


invite_hits = {}
invite_slots = asyncio.Semaphore(4)


# ---------- Друзья и приглашения внутри приложения ----------
MAX_FRIENDS = 200
invite_times = {}  # uid -> [время] — не больше 20 приглашений друзьям в минуту
pair_times, recv_times = {}, {}


def friend_ids(uid):
    return [r[0] for r in db.execute("SELECT to_id FROM friends WHERE from_id = ? AND status = 'ok'", (uid,))]


NICK_RE = re.compile(r"^[\w .\-]{2,16}$", re.U)


def check_nick(raw):
    nick = " ".join(str(raw or "").split())[:16]
    return nick if NICK_RE.match(nick) and not nick.isdigit() else None


# ---------- Briz считает сервер ----------
# Приложение присылает события «заработал N Briz в игре X в день D». Сервер проверяет дневные лимиты
# каждого источника и ведёт журнал. Подделать баланс на телефоне бесполезно: в рейтинг и призы идёт только журнал.
db.execute("""CREATE TABLE IF NOT EXISTS briz_log (uid INTEGER, eid TEXT, day TEXT, src TEXT, amount INTEGER, ts INTEGER,
              PRIMARY KEY (uid, eid))""")
db.execute("CREATE INDEX IF NOT EXISTS briz_log_ts ON briz_log (ts)")
db.execute("CREATE INDEX IF NOT EXISTS briz_log_day ON briz_log (uid, day, src)")
db.execute("CREATE INDEX IF NOT EXISTS briz_log_week ON briz_log (day)")
db.commit()
EARN_CAP = {"quiz": 12, "word": 8, "worden": 8, "emoji": 5, "solo": 20, "wordfree": 30, "day": 0}  # бонус за серию начисляет сам сервер
DAILY_SRC = ("quiz", "word", "worden", "emoji", "day", "solo", "wordfree", "mp")  # с 2.01.2027 серию продлевает любая законченная игра (day — отметка от приложения)
STREAK_BONUS = {2: 3, 3: 5}  # Briz за 2-й и 3-й день подряд; каждые 7 дней — +15


def week_start():
    """Понедельник 00:00 по Москве (UTC+3), в секундах."""
    now = time.time() + 3 * 3600
    days = int(now // 86400)
    monday = days - (days + 3) % 7  # 1 января 1970 — четверг
    return monday * 86400 - 3 * 3600


GW_FROM, GW_TO, GW_END = "2026-12-28", "2026-12-31", 1798750800  # розыгрыш 2 подарков: конец — 1.01.2027 00:00 МСК
# Очки недели 📅 (и розыгрыша) с 30.12 — отдельно от Briz и без дневного потолка: за игру с друзьями +3, победителю ещё +3.
# Briz по-прежнему не больше 30 в день. Очки за игры с друзьями пишутся в week_pts; mp-записи briz_log после GW_UNCAP
# в неделе/розыгрыше не считаются (иначе двойной счёт). Игры дня идут в неделю как раньше — из briz_log.
db.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'gw_pts'").fetchone() and not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'week_pts'").fetchone():
    db.execute("ALTER TABLE gw_pts RENAME TO week_pts")
db.execute("CREATE TABLE IF NOT EXISTS week_pts (uid INTEGER, day TEXT, amount INTEGER, ts INTEGER)")
db.execute("DROP INDEX IF EXISTS gw_pts_uid")
db.execute("CREATE INDEX IF NOT EXISTS week_pts_day ON week_pts (day)")
db.execute("INSERT OR IGNORE INTO kv (k, v) VALUES ('gw_uncap', ?)", (str(int(time.time())),))
db.commit()
GW_UNCAP = int(db.execute("SELECT v FROM kv WHERE k = 'gw_uncap'").fetchone()[0])


def week_pts_src(where):
    """Подзапрос очков недели (uid, src, amount, day, ts): игры дня и бонусы из briz_log + игры с друзьями без потолка.
    where — условие на day/ts (одинаковое для обеих частей)."""
    return f"""(SELECT uid, src, amount, day, ts FROM briz_log WHERE src != 'migrate' AND NOT (src = 'mp' AND ts >= {GW_UNCAP}) AND {where}
               UNION ALL SELECT uid, 'mp', amount, day, ts FROM week_pts WHERE {where})"""


def week_days():
    """Неделя по дням игры (а не по времени отправки): с понедельника по воскресенье, даты в формате YYYY-MM-DD."""
    mon = datetime.datetime.fromtimestamp(week_start() + 3 * 3600, datetime.timezone.utc).date()
    return mon.isoformat(), (mon + datetime.timedelta(days=7)).isoformat()


def ensure_baseline(uid):
    """Первый вход после перехода: прежний баланс игрока становится стартовой записью журнала."""
    if not db.execute("SELECT 1 FROM briz_log WHERE uid = ? LIMIT 1", (uid,)).fetchone():
        row = db.execute("SELECT briz, state FROM users WHERE id = ?", (uid,)).fetchone() or (0, None)
        base, pending = int(row[0] or 0), 0
        try:  # начисления, которые ещё ждут отправки, уже сидят в сохранённом балансе — не считаем их дважды
            pending = sum(int(x.get("n") or 0) for x in (json.loads(row[1] or "{}").get("earnQ") or []) if isinstance(x, dict))
        except (ValueError, TypeError, AttributeError):
            pass
        db.execute("INSERT OR IGNORE INTO briz_log (uid, eid, day, src, amount, ts) VALUES (?, 'migrate', '', 'migrate', ?, ?)",
                   (uid, max(0, min(base - pending, 5000)), int(time.time())))
        db.commit()


def earned_total(uid):
    return db.execute("SELECT COALESCE(SUM(amount), 0) FROM briz_log WHERE uid = ?", (uid,)).fetchone()[0]


LEDGER_START = "2026-12-16"  # день перехода на серверный учёт: старая серия могла кончаться не позже него


def streak_base(uid, from_state=False):
    """Серия, накопленная до серверного учёта: (длина, день, которым она заканчивалась).
    Из сохранения игрока берём только при разовой миграции (from_state) — иначе её можно было бы подделать."""
    row = db.execute("SELECT streak_base, streak_base_day, state FROM users WHERE id = ?", (uid,)).fetchone()
    if not row:
        return 0, ""
    if row[1] is None and not from_state:
        db.execute("UPDATE users SET streak_base = 0, streak_base_day = '' WHERE id = ?", (uid,))
        return 0, ""
    if row[1] is None:
        n, day = 0, ""
        try:
            st = json.loads(row[2] or "{}")
            if isinstance(st.get("streak"), int) and isinstance(st.get("lastPlayed"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", st["lastPlayed"]):
                datetime.date.fromisoformat(st["lastPlayed"])  # настоящая дата
                if st["lastPlayed"] <= LEDGER_START:
                    n, day = max(0, min(st["streak"], 365)), st["lastPlayed"]
        except (ValueError, TypeError, AttributeError):
            pass
        db.execute("UPDATE users SET streak_base = ?, streak_base_day = ? WHERE id = ?", (n, day, uid))
        return n, day
    return int(row[0] or 0), row[1]


def streak_at(uid, day):
    """Серия дней подряд с играми дня, заканчивающаяся днём day: журнал сервера + серия, накопленная до него."""
    days = {r[0] for r in db.execute(f"SELECT DISTINCT day FROM briz_log WHERE uid = ? AND src IN ({','.join('?' * len(DAILY_SRC))})",
                                     (uid, *DAILY_SRC))}
    base_n, base_day = streak_base(uid)
    n, d = 0, datetime.date.fromisoformat(day)
    for _ in range(4000):
        if base_n and d.isoformat() == base_day:  # дошли до дня, где кончалась старая серия, — она продолжается
            return n + base_n
        if d.isoformat() not in days:
            break
        n += 1
        d -= datetime.timedelta(days=1)
    return n


def note_streak(uid, day):
    """Запомнить текущую серию (для топа) после игры дня. Считаем от самого позднего сыгранного дня —
    так запоздавшее событие за вчера тоже продлит серию. Возвращает серию на день day."""
    st = streak_at(uid, day)
    sd = (db.execute("SELECT streak_day FROM users WHERE id = ?", (uid,)).fetchone() or [""])[0] or ""
    last = max(day, sd)
    cur = st if last == day else streak_at(uid, last)
    if cur:  # день без записи в журнале (0 Briz) серию не трогает
        db.execute("UPDATE users SET cur_streak = ?, streak_day = ?, best_streak = MAX(COALESCE(best_streak, 0), ?) WHERE id = ?",
                   (cur, last, max(cur, st), uid))
    return st


def migrate_streaks():
    """Один раз: посчитать текущую серию всем, у кого её ещё нет (после перехода на серверный учёт)."""
    for (uid,) in db.execute("SELECT id FROM users WHERE streak_day IS NULL").fetchall():
        last = db.execute(f"SELECT MAX(day) FROM briz_log WHERE uid = ? AND src IN ({','.join('?' * len(DAILY_SRC))})", (uid, *DAILY_SRC)).fetchone()[0]
        base_n, base_day = streak_base(uid, from_state=True)
        day = max(filter(None, [last, base_day if base_n else None]), default=None)
        if day:
            note_streak(uid, day)
        else:
            db.execute("UPDATE users SET streak_day = '' WHERE id = ?", (uid,))
    db.commit()


def real_game_on(uid, day):
    """Была ли в этот день игра, которую видел сервер: игра дня/одиночная с Briz или партия с друзьями."""
    return bool(db.execute("SELECT 1 FROM briz_log WHERE uid = ? AND day = ? AND src NOT IN ('day', 'streak', 'migrate') LIMIT 1", (uid, day)).fetchone()
                or db.execute("SELECT 1 FROM week_pts WHERE uid = ? AND day = ? LIMIT 1", (uid, day)).fetchone())


def on_earn(uid, items):
    if not isinstance(items, list):
        return None
    ensure_baseline(uid)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    ok_days = {(today + datetime.timedelta(days=k)).isoformat() for k in (-1, 0, 1)}  # часовые пояса игроков
    done, best, bonus, bonus_amt = [], None, None, 0
    for it in items[:50]:
        if not isinstance(it, dict):
            continue
        eid, src, n, day = it.get("e"), it.get("s"), it.get("n"), it.get("d")
        if not (isinstance(eid, str) and re.fullmatch(r"[a-z0-9]{4,24}", eid)):
            continue
        done.append(eid)  # что бы ни решили — приложению не нужно присылать это событие снова
        if src not in EARN_CAP or not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= 48 or day not in ok_days:
            continue
        if src == "day":
            eid = "day" + day.replace("-", "")  # отметка «день сыгран» — одна в сутки (не раздуваем журнал)
        used = db.execute("SELECT COALESCE(SUM(amount), 0) FROM briz_log WHERE uid = ? AND day = ? AND src = ?", (uid, day, src)).fetchone()[0]
        n = max(0, min(n, EARN_CAP[src] - used))
        if n or src == "day":
            db.execute("INSERT OR IGNORE INTO briz_log (uid, eid, day, src, amount, ts) VALUES (?, ?, ?, ?, ?, ?)",
                       (uid, eid, day, src, n, int(time.time())))
        if src in DAILY_SRC:
            db.execute("UPDATE users SET notif_ignored = 0 WHERE id = ?", (uid,))  # снова играет — напоминания снова работают
            st = note_streak(uid, day)
            best = max(best or 0, st)
            amt = 15 if st and st % 7 == 0 else STREAK_BONUS.get(st, 0)  # 2-й и 3-й день, потом каждые 7 дней
            if amt and not real_game_on(uid, day):
                amt = 0  # бонус — только если в этот день была настоящая игра (не одна отметка от приложения)
            if amt:
                cur = db.execute("INSERT OR IGNORE INTO briz_log (uid, eid, day, src, amount, ts) VALUES (?, ?, ?, 'streak', ?, ?)",
                                 (uid, "streak" + day.replace("-", ""), day, amt, int(time.time())))
                if cur.rowcount:
                    bonus, bonus_amt = st, amt
    total = earned_total(uid)
    db.execute("UPDATE users SET briz = ?, best_streak = MAX(COALESCE(best_streak, 0), ?) WHERE id = ?", (total, best or 0, uid))
    db.commit()
    return {"t": "bal", "earned": total, "done": done, **({"bonus": bonus, "bonusAmt": bonus_amt} if bonus else {})}


def public_profile(uid, viewer=None):
    r = db.execute("SELECT COALESCE(nick, first_name), frame, briz, best_streak FROM users WHERE id = ?", (uid,)).fetchone()
    if not r:
        return None
    balance, best = r[2] or 0, r[3] or 0  # считает сервер (briz_log)
    games = {g: {"wins": w, "games": n} for g, w, n in db.execute("SELECT game, wins, games FROM stats WHERE user_id = ?", (uid,))}
    p = person(uid)
    p.pop("online", None)
    p.pop("inRoom", None)  # в публичном профиле — без статуса «в сети/играет»
    p.update({"level": int((max(balance, 0) / 5) ** 0.5) + 1, "best": best, "stats": games,
              "ratings": {g: get_rating(uid, g) for g in ("bomb", "chess")},
              "friends": len(friend_ids(uid)), "h2h": h2h_of(viewer, uid)})
    return {"t": "profile", "p": p}


# ---------- Флаг страны ----------
geo_db = None
try:
    import maxminddb
    if (BASE / "geo" / "country.mmdb").exists():
        geo_db = maxminddb.open_database(str(BASE / "geo" / "country.mmdb"))  # DB-IP Country Lite, CC BY 4.0
except Exception as e:  # нет библиотеки или базы — просто без флагов
    log.warning("geo disabled: %s", type(e).__name__)
cc_cache = {}


def geo_country(request):
    if geo_db is None:
        return None
    ip = request.remote or ""
    if ip in ("127.0.0.1", "::1"):  # за Caddy: последний адрес в X-Forwarded-For добавил сам Caddy
        ip = (request.headers.get("X-Forwarded-For", "").split(",")[-1]).strip()
    try:
        rec = geo_db.get(ip) if ip else None
        cc = ((rec or {}).get("country") or {}).get("iso_code")
    except ValueError:
        return None
    return cc if isinstance(cc, str) and re.fullmatch(r"[A-Z]{2}", cc) else None


def note_country(uid, cc):
    """Страна по IP меняется у тех, кто включает VPN. Поэтому считаем, откуда человек заходит чаще всего,
    и показываем самую частую страну. Если страна выбрана вручную — её не трогаем."""
    row = db.execute("SELECT country, cc_seen, cc_manual FROM users WHERE id = ?", (uid,)).fetchone()
    if not row:
        return
    cur, seen, manual = row
    try:
        seen = {k: v for k, v in json.loads(seen or "{}").items() if isinstance(v, (int, float))}
    except ValueError:
        seen = {}
    if not seen and cur:
        seen[cur] = 3  # прежняя страна — с небольшим перевесом
    seen[cc] = seen.get(cc, 0) + 1
    if sum(seen.values()) > 40:  # старые входы постепенно забываются
        seen = {k: v / 2 for k, v in seen.items() if v >= 1}
    best = max(seen, key=lambda k: (seen[k], k == cur))
    db.execute("UPDATE users SET cc_seen = ?, country = ? WHERE id = ?",
               (json.dumps(seen), cur if manual else best, uid))


def country_of(uid):
    if not isinstance(uid, int) or uid <= 0:
        return ""
    if uid not in cc_cache:
        if len(cc_cache) > 5000:
            cc_cache.clear()
        r = db.execute("SELECT country, hide_cc FROM users WHERE id = ?", (uid,)).fetchone()
        cc_cache[uid] = (r[0] or "") if r and not r[1] else ""
    return cc_cache[uid]


rooms.CC_OF = country_of


def person(uid):
    r = db.execute("SELECT COALESCE(nick, first_name), frame, seen_at FROM users WHERE id = ?", (uid,)).fetchone()
    code = hub.user_room.get(uid)
    return {"id": uid, "name": (r[0] if r else "") or "Игрок", "frame": (r[1] if r else None) or "breeze",
            "online": uid in hub.conns, "inRoom": code in hub.rooms, "av": ava_sig(uid), "cc": country_of(uid), "seen": (r[2] if r else None)}


def friends_view(uid):
    inc = [r[0] for r in db.execute("SELECT from_id FROM friends WHERE to_id = ? AND status = 'pending' ORDER BY ts DESC LIMIT 50", (uid,))]
    out = [r[0] for r in db.execute("SELECT to_id FROM friends WHERE from_id = ? AND status = 'pending' ORDER BY ts DESC LIMIT 50", (uid,))]
    fr = sorted((dict(person(i), h2h=(h2h_of(uid, i) or {}).get("all")) for i in friend_ids(uid)), key=lambda p: (not p["online"], p["name"]))
    return {"t": "friends", "friends": fr, "incoming": [person(i) for i in inc], "outgoing": [person(i) for i in out]}


def push_friends(uid):
    ws = hub.conns.get(uid)
    if ws is not None:
        hub.send(ws, friends_view(uid))


async def social(uid, name, frame, msg):
    t = msg.get("t")
    other = msg.get("id")
    if t not in ("friends", "friend_vis") and (not isinstance(other, int) or isinstance(other, bool) or other == uid or other <= 0):
        return None
    now = int(time.time())
    if t == "friends":
        return friends_view(uid)
    if t == "friend_vis":  # приложение свернули/развернули
        (hub.hidden.add if msg.get("hidden") else hub.hidden.discard)(uid)
        hub.on_vis(uid, bool(msg.get("hidden")))  # рейтинговая игра: свернул на своём ходу?
        return None
    if t == "friend_add":
        if not db.execute("SELECT 1 FROM users WHERE id = ?", (other,)).fetchone():
            return {"t": "error", "code": "nouser"}
        note_invited(uid, other, "friend")  # новичок пришёл по ссылке «добавь в друзья»
        if len(friend_ids(uid)) >= MAX_FRIENDS or len(friend_ids(other)) >= MAX_FRIENDS:
            return {"t": "error", "code": "toomany"}
        mine = db.execute("SELECT status FROM friends WHERE from_id = ? AND to_id = ?", (uid, other)).fetchone()
        if mine and mine[0] == "ok":
            return friends_view(uid)  # уже друзья — ничего не шлём
        rev = db.execute("SELECT status FROM friends WHERE from_id = ? AND to_id = ?", (other, uid)).fetchone()
        if rev:  # встречная заявка — сразу дружим
            db.execute("INSERT OR REPLACE INTO friends VALUES (?, ?, 'ok', ?)", (uid, other, now))
            db.execute("UPDATE friends SET status = 'ok' WHERE from_id = ? AND to_id = ?", (other, uid))
            db.commit()
            hub.send(hub.conns.get(other), {"t": "friend_ok", "from": person(uid)})
            push_friends(other)
        elif not mine:
            pend = db.execute("SELECT COUNT(*) FROM friends WHERE from_id = ? AND status = 'pending'", (uid,)).fetchone()[0]
            if pend >= 50:
                return {"t": "error", "code": "toomany"}
            db.execute("INSERT OR IGNORE INTO friends VALUES (?, ?, 'pending', ?)", (uid, other, now))
            db.commit()
            hub.send(hub.conns.get(other), {"t": "friend_req", "from": person(uid)})
            push_friends(other)
        return friends_view(uid)
    if t == "friend_peek":  # кто прислал ссылку «добавь меня» — показать перед подтверждением
        if not db.execute("SELECT 1 FROM users WHERE id = ?", (other,)).fetchone():
            return {"t": "error", "code": "nouser"}
        return {"t": "peek", "p": person(other)}
    if t == "friend_remove":  # удалить друга, отменить или отклонить заявку
        db.execute("DELETE FROM friends WHERE (from_id = ? AND to_id = ?) OR (from_id = ? AND to_id = ?)", (uid, other, other, uid))
        db.commit()
        push_friends(other)
        return friends_view(uid)
    if t == "invite":
        if other not in friend_ids(uid):
            return {"t": "error", "code": "notfriend"}
        code = hub.user_room.get(uid)
        room = hub.rooms.get(code)
        if not room:
            return {"t": "error", "code": "notfound"}
        return await send_room_invite(uid, name, other, room)
    return None


async def send_room_invite(uid, name, other, room):
    """Позвать человека в комнату: в приложении — всплывающее окно, иначе — сообщение от бота (если он может писать)."""
    now, code = time.time(), room.code
    hits = [x for x in invite_times.get(uid, []) if now - x < 60]
    pair = [x for x in pair_times.get((uid, other), []) if now - x < 15]
    recv = [x for x in recv_times.get(other, []) if now - x < 60]
    if len(hits) >= 20 or pair or len(recv) >= 6:  # не чаще раза в 15 сек одному и не больше 6 в минуту на человека
        return {"t": "error", "code": "slow"}
    invite_times[uid] = hits + [now]
    pair_times[(uid, other)] = [now]
    recv_times[other] = recv + [now]
    ws = hub.conns.get(other)
    if ws is not None and other not in hub.hidden:  # друг в приложении — всплывающее приглашение
        hub.send(ws, {"t": "invited", "from": person(uid), "code": code, "mode": room.mode})
        admin.track(uid, "invite", room.mode, {"to": other, "how": "app"})
        return {"t": "invite_sent", "id": other, "how": "app"}
    r = db.execute("SELECT lang FROM users WHERE id = ?", (other,)).fetchone()
    lc = r[0] if r else "en"
    async with invite_slots:
        if hub.rooms.get(code) is not room:  # пока ждали очереди на отправку — комната закрылась
            return {"t": "invite_sent", "id": other, "how": "none"}
        ok = await tg("sendMessage", {  # не в приложении — пишет бот (если друг запускал бота)
            "chat_id": other, "parse_mode": "HTML",
            "text": tx(lc, "invite", name=html_escape(name), game=tx(lc, room.mode), code=code),
            "reply_markup": {"inline_keyboard": [[{"text": tx(lc, "enter"), "web_app": {"url": f"{WEBAPP_URL}?room={code}"}}]]},
        }, timeout=10)
    admin.track(uid, "invite", room.mode, {"to": other, "how": "bot" if ok else "none"})
    return {"t": "invite_sent", "id": other, "how": "bot" if ok else "none"}


# ---------- «Сыграть снова» по старой ссылке ----------
# Закрытые комнаты помним 3 дня: кто в них был и во что играли. По старой ссылке человек одной кнопкой
# создаёт такую же комнату, а остальным участникам уходит приглашение.
db.execute("CREATE TABLE IF NOT EXISTS closed_rooms (code TEXT PRIMARY KEY, mode TEXT, lang TEXT, level TEXT, players TEXT, games INTEGER, ts INTEGER)")
for col in ("tc", "topic", "rounds"):  # настройки партии — чтобы «сыграть снова» повторило их
    if col not in [c[1] for c in db.execute("PRAGMA table_info(closed_rooms)")]:
        db.execute(f"ALTER TABLE closed_rooms ADD COLUMN {col} TEXT")
db.execute("CREATE INDEX IF NOT EXISTS closed_rooms_ts ON closed_rooms (ts)")
db.execute("""CREATE TABLE IF NOT EXISTS play_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, code TEXT, mode TEXT, uid INTEGER,
              kind TEXT, data TEXT)""")  # что происходило в партиях: слова, ответы, чат (для аналитики; храним 60 дней)
db.execute("CREATE INDEX IF NOT EXISTS play_log_uid ON play_log (uid, ts)")
db.execute("CREATE INDEX IF NOT EXISTS play_log_code ON play_log (code, ts)")
db.execute("""CREATE TABLE IF NOT EXISTS drawings (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, code TEXT, uid INTEGER, word TEXT,
              strokes TEXT, guessed TEXT)""")  # рисунки «Крокодила» (храним 60 дней)
db.execute("CREATE INDEX IF NOT EXISTS drawings_uid ON drawings (uid, ts)")
db.execute("CREATE INDEX IF NOT EXISTS play_log_ts ON play_log (ts)")
db.execute("CREATE INDEX IF NOT EXISTS drawings_ts ON drawings (ts)")
for col, decl in (("invited_by", "INTEGER"),):  # кто привёл игрока (хозяин комнаты / автор ссылки в друзья / автор викторины)
    if col not in [c[1] for c in db.execute("PRAGMA table_info(users)")]:
        db.execute(f"ALTER TABLE users ADD COLUMN {col} {decl}")
db.commit()


def on_room_close(room):
    now = int(time.time())
    humans = {u: n for u, n in room.seen.items() if u > 0}
    host = room.host if room.host in humans else next(iter(humans), None)
    if host:
        admin.track(host, "rclose", room.mode, {"code": room.code, "life": now - int(room.created), "games": room.games, "people": len(humans)})
    # «сыграть снова» — только для закрытых комнат (друзья по ссылке) и только среди тех, кто реально играл
    players = {u: n for u, n in humans.items() if u in room.played}
    if room.ranked or room.bot or room.public or getattr(room, "was_public", False) or room.auto or len(players) < 2:
        db.execute("INSERT OR REPLACE INTO closed_rooms (code, mode, lang, level, players, games, ts) VALUES (?, ?, ?, ?, '[]', ?, ?)",
                   (room.code, room.mode, room.lang, room.level, room.games, now))  # код всё равно держим 3 дня
    else:
        db.execute("INSERT OR REPLACE INTO closed_rooms (code, mode, lang, level, players, games, ts, tc, topic, rounds) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (room.code, room.mode, room.lang, room.level, json.dumps([[u, n] for u, n in players.items()], ensure_ascii=False), room.games, now,
                    room.tc, json.dumps(room.topic) if not isinstance(room.topic, str) else room.topic, str(room.rounds or "")))
    db.commit()


def cleanup_analytics():
    """Раз в час: старые закрытые комнаты (3 дня), записи партий и рисунки (60 дней)."""
    now = int(time.time())
    db.execute("DELETE FROM closed_rooms WHERE ts < ?", (now - 3 * 86400,))
    db.execute("DELETE FROM play_log WHERE ts < ?", (now - 60 * 86400,))
    db.execute("DELETE FROM drawings WHERE ts < ?", (now - 60 * 86400,))
    db.execute("DELETE FROM seen_items WHERE ts < ?", (now - 365 * 86400,))
    db.commit()


def code_reserved(code):
    return bool(db.execute("SELECT 1 FROM closed_rooms WHERE code = ? AND ts > ?", (code, int(time.time()) - 3 * 86400)).fetchone())


def closed_info(code, uid):
    """Что было в закрытой комнате — для экрана старой ссылки. Остальных участников показываем только тем, кто сам там был."""
    r = db.execute("SELECT mode, players, ts FROM closed_rooms WHERE code = ? AND ts > ?", (str(code or "").upper()[:8], int(time.time()) - 3 * 86400)).fetchone()
    if not r:
        return None
    players = json.loads(r[1])
    member = any(u == uid for u, _ in players)
    return {"mode": r[0], "member": member, "with": [{"id": u, "name": n} for u, n in players if u != uid][:4] if member else []}


play_cap = {}  # (uid, день) -> сколько записей партий сегодня (не больше 1500 — защита базы)


def on_play(room, uid, kind, data):
    now = int(time.time())
    k = (uid, now // 86400)
    if play_cap.get(k, 0) >= 1500:
        return
    play_cap[k] = play_cap.get(k, 0) + 1
    if kind == "drawing":
        strokes = data.get("strokes") or []
        raw = json.dumps(strokes, separators=(",", ":"))
        def thin(pts):  # точки идут парами x, y: оставляем каждую вторую пару и последнюю
            pairs = [pts[i:i + 2] for i in range(0, len(pts) - 1, 2)]
            keep = pairs[::2] + ([pairs[-1]] if len(pairs) % 2 == 0 else [])
            return [v for xy in keep for v in xy] if len(keep) >= 2 else pts
        for _ in range(4):  # очень подробный рисунок — прореживаем точки (не больше ~150 КБ)
            if len(raw) <= 150000:
                break
            strokes = [dict(st, p=thin(st["p"])) for st in strokes]
            raw = json.dumps(strokes, separators=(",", ":"))
        if len(raw) > 150000:
            raw = json.dumps(strokes[:400], separators=(",", ":"))
        db.execute("INSERT INTO drawings (ts, code, uid, word, strokes, guessed) VALUES (?, ?, ?, ?, ?, ?)",
                   (now, room.code, uid, str(data.get("word") or "")[:40], raw, json.dumps(data.get("guessed") or [])))
    else:
        data = {kk: (vv[:200] if isinstance(vv, str) else vv) for kk, vv in data.items()}  # режем поля, а не JSON — он останется целым
        db.execute("INSERT INTO play_log (ts, code, mode, uid, kind, data) VALUES (?, ?, ?, ?, ?, ?)",
                   (now, room.code, room.mode, uid, kind, json.dumps(data, ensure_ascii=False)))


# Что игрок уже видел в комнатах (вопросы викторины, слова Крокодила и Анаграмм) — чтобы реже повторялось (2.01.2027)
db.execute("CREATE TABLE IF NOT EXISTS seen_items (uid INTEGER, kind TEXT, k TEXT, ts INTEGER, PRIMARY KEY (uid, kind, k)) WITHOUT ROWID")
db.commit()


def seen_get(uids, kind):
    uids = [int(u) for u in uids][:8]
    if not uids:
        return {}
    rows = db.execute(f"SELECT k, MAX(ts) FROM seen_items WHERE kind = ? AND uid IN ({','.join('?' * len(uids))}) GROUP BY k", (kind, *uids)).fetchall()
    return {k: ts for k, ts in rows}


def seen_add(uids, kind, k):
    now = int(time.time())
    db.executemany("INSERT OR REPLACE INTO seen_items (uid, kind, k, ts) VALUES (?, ?, ?, ?)", [(int(u), kind, str(k)[:60], now) for u in uids[:8]])


hub.on_close, hub.on_play, hub.is_reserved = on_room_close, on_play, code_reserved
hub.seen_get, hub.seen_add = seen_get, seen_add
def on_hub_ev(uid, ev, game, val):
    admin.track(uid, ev, game, val)
    if ev == "rjoin" and isinstance(val, dict) and val.get("host") and val["host"] != uid:  # новичок зашёл по ссылке в комнату — его привёл хозяин
        note_invited(uid, val["host"])
    db.commit()


def note_invited(uid, by, how="room"):
    """Кто привёл новичка: только если он действительно пришёл по такой ссылке (src) и зарегистрировался только что."""
    db.execute("UPDATE users SET invited_by = ? WHERE id = ? AND invited_by IS NULL AND src = ? AND created_at >= ?", (by, uid, how, int(time.time()) - 600))


hub.on_ev = on_hub_ev


replay_pairs = {}  # (кто, кого) -> когда звал через «сыграть снова» (не чаще раза в 10 минут)


async def replay_room(uid, name, frame, msg):
    """Старая ссылка: создать такую же комнату и позвать тех, с кем реально играл (не чаще раза в 10 минут каждого)."""
    code = str(msg.get("code") or "").upper()[:8]
    info = closed_info(code, uid)
    if not info or not info["member"] or not info["with"]:
        return {"t": "error", "code": "notfound"}
    now = time.time()
    targets = [p for p in info["with"] if now - replay_pairs.get((uid, p["id"]), 0) > 600
               and len([x for x in recv_times.get(p["id"], []) if now - x < 60]) < 6]
    if not targets or len([x for x in invite_times.get(uid, []) if now - x < 60]) >= 20:
        return {"t": "error", "code": "slow"}  # уже звал их только что — антиспам до создания комнаты
    r = db.execute("SELECT lang, level, tc, topic, rounds FROM closed_rooms WHERE code = ?", (code,)).fetchone()
    err = await hub.create(uid, name, frame, info["mode"], False, r[0] or "ru", r[1] or "normal", rooms.board.Chess.parse_tc(r[2]) or "5+0")
    if err:
        return {"t": "error", "code": err}
    room = hub.rooms.get(hub.user_room.get(uid))
    if room and rooms.parse_topic(r[3]):
        room.topic = rooms.parse_topic(r[3])
    if room and r[4]:
        room.rounds = rooms.parse_rounds(int(r[4]) if str(r[4]).isdigit() else None)
    if room:
        hub.push_room(room)
    admin.track(uid, "replay", info["mode"], {"old": code, "to": [p["id"] for p in targets]})
    sent = []
    for p in targets:
        if not room or hub.rooms.get(room.code) is not room or hub.user_room.get(uid) != room.code:
            break  # пока звали — комната закрылась или игрок ушёл
        replay_pairs[(uid, p["id"])] = time.time()
        res = await send_room_invite(uid, name, p["id"], room)
        sent.append({"id": p["id"], "name": p["name"], "how": res.get("how", "none")})
    return {"t": "replay_ok", "code": room.code if room else None, "sent": sent}


def html_escape(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------- Конкурсы ----------
ADMIN_IDS = {int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip().isdigit()}  # организаторы — только из .env
admin.setup(db, DATA / "briz.db", hub, ADMIN_IDS, BOT_TOKEN)
support.setup(db, ADMIN_IDS, lambda: session, admin._need)  # бот поддержки @brizsupport_bot
admin.S.update(bot_username=BOT_USERNAME, app_name=os.environ.get("APP_SHORT_NAME", "Briz"))
hub.on_win = admin.wrap_win(hub.on_win)  # партии в комнатах — в журнал событий


async def about_notify(owner, name, score, total, code):
    """«Викторина про меня»: автору — кто прошёл и сколько набрал (только если бот может ему писать)."""
    r = db.execute("SELECT can_write, lang FROM users WHERE id = ?", (owner,)).fetchone()
    if not r or not r[0]:
        return
    ru = (r[1] or "ru") in ("ru", "uk", "be", "kk")
    text = (f"🪞 {name} прошёл(ла) твою «Викторину про меня»: {score}/{total}" if ru else f"🪞 {name} took your “About me” quiz: {score}/{total}")
    await tg("sendMessage", {"chat_id": owner, "text": text, "reply_markup": {"inline_keyboard": [[{"text": "Результаты" if ru else "Results",
                                                                                                     "web_app": {"url": f"{WEBAPP_URL}?aq={code}"}}]]}})


aboutme.setup(db, about_notify)
CHANNEL = os.environ.get("CHANNEL", "@brizgames")
sub_slots = asyncio.Semaphore(8)


async def is_subscribed(uid, fresh=False):
    """True — подписан, False — нет, None — Telegram не ответил (бот не админ канала или сбой)."""
    try:
        async with sub_slots, session.post(API + "getChatMember", json={"chat_id": CHANNEL, "user_id": uid}, timeout=ClientTimeout(total=8)) as resp:
            data = await resp.json(content_type=None)
    except Exception as e:  # noqa: BLE001 — сеть Telegram недоступна
        log.warning("getChatMember failed: %s", type(e).__name__)
        return None
    if not data.get("ok"):
        if "PARTICIPANT_ID_INVALID" in str(data.get("description")):  # ни разу не был в канале — значит, не подписан
            return False
        log.warning("getChatMember: %s", data.get("description"))
        return None
    r = data["result"]
    st = r.get("status")
    return st in ("member", "administrator", "creator") or (st == "restricted" and bool(r.get("is_member")))


gw_sub_cache = {}  # uid -> (время проверки, подписан ли) — чтобы не дёргать Telegram на каждое открытие


gw_sub_wait = {}  # uid -> идущая проверка: одновременные запросы ждут её, а не спрашивают Telegram ещё раз


async def gw_sub(uid):
    hit = gw_sub_cache.get(uid)
    if hit and time.time() - hit[0] < (600 if hit[1] is True else 15):
        return hit[1]
    if uid in gw_sub_wait:
        return await asyncio.shield(gw_sub_wait[uid])
    fut = gw_sub_wait[uid] = asyncio.ensure_future(is_subscribed(uid))
    try:
        v = await asyncio.shield(fut)
    finally:
        gw_sub_wait.pop(uid, None)
    gw_sub_cache[uid] = (time.time(), v)
    return v


async def gw_subs(uid, ids):
    """Розыгрыш: подписан ли я и игроки из топ-5 на канал (подарки — только подписанным)."""
    ids = list(dict.fromkeys([uid, *ids]))
    res = await asyncio.gather(*(gw_sub(i) for i in ids))
    m = dict(zip(ids, res))
    return {"sub": m[uid], "subs": {str(i): m[i] for i in ids if i != uid}, "channel": CHANNEL}


GW_REMIND = {
    "ru": ("🎁 Ты на <b>{p}-м месте</b> в розыгрыше 2 NFT-подарков в Briz!\n\n"
           "Подарки получат двое лучших, но только если они подписаны на @brizgames. Сейчас подписки нет — "
           "подпишись, чтобы не потерять подарок.\n\n⏰ Итоги — в ночь с 31 декабря на 1 января.", "📣 Подписаться", "🎁 Открыть розыгрыш"),
    "en": ("🎁 You're <b>#{p}</b> in the Briz giveaway of 2 NFT gifts!\n\n"
           "The top 2 get the gifts, but only if they follow @brizgames. You're not following yet — "
           "follow so you don't lose your gift.\n\n⏰ Results on the night of Dec 31 → Jan 1.", "📣 Follow", "🎁 Open giveaway"),
}


async def gw_remind_loop():
    """Розыгрыш: каждому, кто попал в топ-10 без подписки на канал, бот один раз пишет «подпишись».
    Раз в 10 минут, только днём по Москве (10:00–23:00), до конца розыгрыша."""
    await asyncio.sleep(30)
    while time.time() < GW_END:
        try:
            hour = time.gmtime(time.time() + 3 * 3600).tm_hour
            if 10 <= hour < 23:
                done = set(json.loads((db.execute("SELECT v FROM kv WHERE k = 'gw_reminded'").fetchone() or ["[]"])[0]))
                rows = db.execute(top_query("gw") + " ORDER BY v DESC, lt ASC LIMIT 10").fetchall()
                for place, r in enumerate(rows, 1):
                    uid = r[0]
                    if uid in done:
                        continue
                    u = db.execute("SELECT can_write, lang FROM users WHERE id = ?", (uid,)).fetchone()
                    if not u or not u[0] or await is_subscribed(uid) is not False:
                        continue
                    text, b1, b2 = GW_REMIND["ru" if (u[1] or "ru").startswith(("ru", "uk", "be", "kk")) else "en"]
                    data = await tg("sendMessage", {"chat_id": uid, "text": text.format(p=place), "parse_mode": "HTML", "reply_markup": {"inline_keyboard": [
                        [{"text": b1, "url": "https://t.me/" + CHANNEL.lstrip("@")}],
                        [{"text": b2, "url": "https://t.me/brizgames_bot/Briz?startapp=giveaway"}]]}}, timeout=10)
                    done.add(uid)  # одна попытка на человека — даже если Telegram отказал, не долбим
                    db.execute("INSERT OR REPLACE INTO kv (k, v) VALUES ('gw_reminded', ?)", (json.dumps(sorted(done)),))
                    db.commit()
                    log.info("gw remind %s place %s: %s", uid, place, bool(data))
                    await asyncio.sleep(0.2)
        except Exception as e:  # noqa: BLE001 — рассылка не должна ронять сервер
            log.warning("gw_remind_loop: %s", e)
        await asyncio.sleep(600)


def contest_view(row, uid):
    cid, title, prize, min_briz, min_streak, need_sub, ends_at, status, winner, seed, seed_hash, snapshot = row
    n = db.execute("SELECT COUNT(*) FROM contest_entries WHERE contest_id = ?", (cid,)).fetchone()[0]
    mine = db.execute("SELECT code FROM contest_entries WHERE contest_id = ? AND user_id = ?", (cid, uid)).fetchone()
    w = person(winner) if winner else None
    if w:
        w = {"name": w["name"], "id": w["id"], "frame": w["frame"], "av": w["av"]}
    done = status == "done"
    return {"id": cid, "title": title, "prize": prize, "minBriz": min_briz, "minStreak": min_streak, "needSub": bool(need_sub),
            "endsIn": max(0, ends_at - int(time.time())), "status": "open" if status == "drawing" else status, "entries": n,
            "joined": bool(mine), "myCode": mine[0] if mine else None, "winner": w, "seedHash": seed_hash,
            "seed": seed if done else None, "codes": json.loads(snapshot) if done and snapshot else None}


def contests_list(uid):
    hide = "" if uid in ADMIN_IDS else " AND status != 'cancelled'"  # отменённые видит только организатор
    rows = db.execute(f"""SELECT id, title, prize, min_briz, min_streak, need_sub, ends_at, status, winner, seed, seed_hash, snapshot FROM contests
                         WHERE (status IN ('open', 'drawing') OR created_at > ?){hide} ORDER BY status = 'open' DESC, id DESC LIMIT 10""",
                      (int(time.time()) - 14 * 86400,)).fetchall()
    me = db.execute("SELECT briz, best_streak FROM users WHERE id = ?", (uid,)).fetchone() or (0, 0)
    return {"t": "contests", "list": [contest_view(r, uid) for r in rows], "admin": uid in ADMIN_IDS,
            "me": {"briz": me[0] or 0, "streak": me[1] or 0}, "channel": CHANNEL}


async def draw_contest(cid):
    """Проверяемый розыгрыш. Шаги: open → drawing (атомарно, список заявок фиксируется) → проверка подписки
    → winner = sha256(seed + ":" + отсортированные публичные коды допущенных) mod N → done. Хэш seed опубликован заранее."""
    if not db.execute("UPDATE contests SET status = 'drawing' WHERE id = ? AND status = 'open'", (cid,)).rowcount:
        return None  # уже разыгрывается/разыгран/отменён
    db.commit()
    row = db.execute("SELECT seed, title, prize, need_sub FROM contests WHERE id = ?", (cid,)).fetchone()
    entries = db.execute("SELECT user_id, code FROM contest_entries WHERE contest_id = ?", (cid,)).fetchall()
    if row[3]:
        checks = await asyncio.gather(*(is_subscribed(u) for u, _ in entries))
        if any(c is None for c in checks):  # Telegram не ответил — повторим позже, ничего не засчитываем
            db.execute("UPDATE contests SET status = 'open' WHERE id = ? AND status = 'drawing'", (cid,))
            db.commit()
            return None
        entries = [e for e, ok in zip(entries, checks) if ok]
    codes = sorted(code for _, code in entries)
    winner = None
    if codes:
        h = hashlib.sha256((row[0] + ":" + ",".join(codes)).encode()).hexdigest()
        win_code = codes[int(h, 16) % len(codes)]
        winner = next(u for u, c in entries if c == win_code)
    db.execute("UPDATE contests SET status = 'done', winner = ?, snapshot = ? WHERE id = ? AND status = 'drawing'",
               (winner, json.dumps(codes), cid))
    db.commit()
    if winner:
        r = db.execute("SELECT lang, username FROM users WHERE id = ?", (winner,)).fetchone()
        lc, uname = (r[0], r[1]) if r else ("ru", "")
        await tg("sendMessage", {"chat_id": winner, "text": tx(lc, "cwin", title=row[1], prize=row[2])}, timeout=8)
        for a in ADMIN_IDS:  # организатору — кто победил, чтобы отправить приз
            await tg("sendMessage", {"chat_id": a, "text": f"🎁 Конкурс «{row[1]}»: победитель {person(winner)['name']} "
                                                            f"(id {winner}{', @' + uname if uname else ''}). Приз: {row[2]}"}, timeout=8)
        ws = hub.conns.get(winner)
        if ws:
            hub.send(ws, {"t": "c_won", "title": row[1], "prize": row[2]})
    return winner


async def contests_msg(uid, msg):
    t = msg.get("t")
    if t == "contests":
        return contests_list(uid)
    cid = msg.get("id")
    if t == "c_join":
        row = db.execute("SELECT status, ends_at, min_briz, min_streak, need_sub FROM contests WHERE id = ?", (cid,)).fetchone()
        if not row or row[0] != "open" or row[1] <= time.time():
            return {"t": "error", "code": "c_ended"}
        me = db.execute("SELECT briz, best_streak FROM users WHERE id = ?", (uid,)).fetchone() or (0, 0)
        if (me[0] or 0) < row[2]:
            return {"t": "error", "code": "c_briz"}
        if (me[1] or 0) < row[3]:
            return {"t": "error", "code": "c_streak"}
        if row[4]:
            sub = await is_subscribed(uid, fresh=True)
            if sub is None:
                return {"t": "error", "code": "c_nocheck"}
            if not sub:
                return {"t": "error", "code": "c_nosub"}
        # запись — только если конкурс всё ещё открыт и срок не вышел (на случай одновременного розыгрыша)
        db.execute("""INSERT OR IGNORE INTO contest_entries (contest_id, user_id, ts, code)
                      SELECT ?, ?, ?, ? WHERE EXISTS (SELECT 1 FROM contests WHERE id = ? AND status = 'open' AND ends_at > ?)""",
                   (cid, uid, int(time.time()), secrets.token_hex(4), cid, int(time.time())))
        db.commit()
        return contests_list(uid)
    if uid not in ADMIN_IDS:
        return None
    if t == "c_create":  # только организатор
        title, prize = str(msg.get("title") or "")[:60].strip(), str(msg.get("prize") or "")[:80].strip()
        try:
            hours = max(1, min(24 * 30, int(msg.get("hours") or 24)))
            min_briz, min_streak = max(0, int(msg.get("minBriz") or 0)), max(0, int(msg.get("minStreak") or 0))
        except (TypeError, ValueError):
            return {"t": "error", "code": "c_bad"}
        if not title or not prize:
            return {"t": "error", "code": "c_bad"}
        seed = secrets.token_hex(16)
        db.execute("""INSERT INTO contests (title, prize, min_briz, min_streak, need_sub, ends_at, seed, seed_hash, created_by, created_at)
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                   (title, prize, min_briz, min_streak, 1 if msg.get("needSub", True) else 0, int(time.time()) + hours * 3600,
                    seed, hashlib.sha256(seed.encode()).hexdigest(), uid, int(time.time())))
        db.commit()
        return contests_list(uid)
    if t == "c_draw":
        await draw_contest(cid)
        return contests_list(uid)
    if t == "c_cancel":
        db.execute("UPDATE contests SET status = 'cancelled' WHERE id = ? AND status = 'open'", (cid,))
        db.commit()
        return contests_list(uid)
    return None


async def contests_loop():
    while True:  # по окончании срока розыгрыш проходит сам
        await asyncio.sleep(30)
        try:
            for (cid,) in db.execute("SELECT id FROM contests WHERE status = 'open' AND ends_at <= ?", (int(time.time()),)).fetchall():
                await draw_contest(cid)
        except Exception:
            log.exception("contests loop failed")


# ---------- Аватарки из Telegram (кэш на диске) ----------
# Ссылка на аватарку подписана сервером: её получают только те, кто видит игрока (комната, друзья, рейтинг),
# перебрать чужие ID нельзя.
AVA_KEY = hmac.new(SECRET, b"briz-avatar", hashlib.sha256).digest()


PHOTO_RE = re.compile(r"^https://t\.me/i/userpic/\d+/[A-Za-z0-9_\-]+\.(jpg|jpeg|svg)$")


CDN_RE = re.compile(r"^https://cdn\d?\.(telesco\.pe|cdn-telegram\.org)/file/[A-Za-z0-9_\-]+\.jpg$")


async def fetch_small(url):
    """Скачать картинку не больше AVA_MAX_BYTES (только с t.me/i/userpic — см. PHOTO_RE)."""
    try:
        async with session.get(url, timeout=ClientTimeout(total=10), allow_redirects=False) as r:
            if r.status in (301, 302, 303, 307, 308):  # t.me отдаёт фото через свой CDN — разрешаем только его
                loc = r.headers.get("Location", "")
                if not CDN_RE.match(loc):
                    return None
                url = loc
            elif r.status == 200 and (r.content_type or "").startswith("image/svg"):
                return b""  # Telegram отдал букву вместо фото — фото нет
            elif r.status != 200:
                return None
        async with session.get(url, timeout=ClientTimeout(total=10), allow_redirects=False) as r:
            if r.status == 200 and (r.content_type or "").startswith("image/jpeg") and (r.content_length or 0) <= AVA_MAX_BYTES:
                body = b""
                async for chunk in r.content.iter_chunked(16384):  # читаем до конца, но не больше лимита
                    body += chunk
                    if len(body) > AVA_MAX_BYTES:
                        return None
                if body and (r.content_length is None or len(body) == r.content_length):
                    return body
    except Exception as e:
        log.warning("photo_url download failed: %s", type(e).__name__)
    return None


def ava_sig(uid):
    return hmac.new(AVA_KEY, str(uid).encode(), hashlib.sha256).hexdigest()[:20]


rooms.AVA_SIG = ava_sig
AVA_MAX_FILES = 5000
AVA_MAX_BYTES = 200_000
AVATARS = DATA / "avatars"
AVATARS.mkdir(exist_ok=True)
ava_locks = {}
ava_slots = asyncio.Semaphore(3)
ava_count = [sum(1 for x in AVATARS.iterdir() if x.suffix == ".jpg")]


async def avatar(request):
    try:
        uid = int(request.match_info["uid"])
    except ValueError:
        return web.Response(status=404)
    if not hmac.compare_digest(request.query.get("s", ""), ava_sig(uid)):
        return web.Response(status=403)
    f, none = AVATARS / f"{uid}.jpg", AVATARS / f"{uid}.none"
    fresh = lambda p: p.exists() and time.time() - p.stat().st_mtime < 86400
    if fresh(f):
        return web.FileResponse(f, headers={"Cache-Control": "private, max-age=3600"})
    if fresh(none) or not db.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone():
        return web.Response(status=404, headers={"Cache-Control": "private, max-age=300"})
    if ava_slots.locked() and len(ava_locks) > 50:  # очередь переполнена — не копим ожидающих
        return web.Response(status=503)
    if ava_count[0] >= AVA_MAX_FILES:
        return web.Response(status=404)
    lock = ava_locks.setdefault(uid, asyncio.Lock())
    async with lock, ava_slots:
        if not fresh(f) and not fresh(none):
            data, empty = None, False
            photos = await tg("getUserProfilePhotos", {"user_id": uid, "limit": 1}, timeout=10)
            if photos is not None and not photos.get("photos"):
                empty = True  # у человека нет фото (или оно скрыто) — запомним на сутки
            elif photos:
                sizes = photos["photos"][0]
                pick = min(sizes, key=lambda x: abs(x.get("width", 0) - 160))  # маленькое фото ~160 px
                info = await tg("getFile", {"file_id": pick["file_id"]}, timeout=10)
                if info and info.get("file_path") and 0 < info.get("file_size", 0) <= AVA_MAX_BYTES:
                    try:
                        async with session.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{info['file_path']}",
                                               timeout=ClientTimeout(total=10)) as r:
                            if r.status == 200 and (r.content_length or 0) <= AVA_MAX_BYTES:
                                body = await r.read()
                                if len(body) == info["file_size"]:  # только целый файл
                                    data = body
                    except Exception as e:
                        log.warning("avatar download failed: %s", type(e).__name__)
            if not data:  # бот не видит профиль (человек не писал боту) — берём фото из данных Telegram
                row = db.execute("SELECT photo FROM users WHERE id = ?", (uid,)).fetchone()
                # ссылка из Telegram оканчивается на .svg, но если фото есть — ведёт на обычное .jpg в CDN
                if row and row[0] and PHOTO_RE.match(row[0]):
                    data = await fetch_small(row[0])  # при сбое не запоминаем «нет фото» — попробуем позже
                    if data == b"":
                        data, empty = None, True  # вместо фото — буква (SVG): фото нет или скрыто
            if data:
                tmp = f.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(f)  # атомарно
                none.unlink(missing_ok=True)
                ava_count[0] += 1
            elif empty:
                none.touch()
    if not lock.locked():
        ava_locks.pop(uid, None)
    if f.exists():
        return web.FileResponse(f, headers={"Cache-Control": "private, max-age=3600"})
    return web.Response(status=404)


async def api_friendlink(request):
    """Карточка «Добавь меня в друзья» с кнопкой (для shareMessage на телефоне)."""
    body = await read_json(request)
    user = check_init_data(body.get("initData")) if body else None
    if not user:
        return reply(request, {"error": "auth"}, 401)
    now = time.time()
    hits = [t for t in invite_hits.get(user["id"], []) if now - t < 60]
    if len(hits) >= 10 or invite_slots.locked():
        return reply(request, {"error": "limit"}, 429)
    invite_hits[user["id"]] = hits + [now]
    lc = user.get("language_code")
    name = clean_name(user)
    text = tx(lc, "frcard", name=name)
    markup = {"inline_keyboard": [[{"text": tx(lc, "frbtn"), "url": app_link(f"f_{user['id']}")}]]}
    async with invite_slots:
        photo = await asyncio.to_thread(invite_photo, f"inv_fr_{inv_key(user['id'], name, tx(lc, 'fr_head'))}_v2.jpg", tx(lc, "fr_head"), tx(lc, "fr_sub", name=name),
                                        cardstyle.FRIEND_ICONS)
        article = {"type": "article", "id": f"fr{user['id']}{int(now)}", "title": "Briz",
                   "input_message_content": {"message_text": text}, "reply_markup": markup}
        result = None
        for res in ([{"type": "photo", "id": f"fr{user['id']}{int(now)}", "photo_url": photo, "thumbnail_url": photo, "caption": text,
                      "reply_markup": markup}] if photo else []) + [article]:  # картинка не прошла — отправим текстом
            result = await tg("savePreparedInlineMessage", {
                "user_id": user["id"], "result": res,
                "allow_user_chats": True, "allow_bot_chats": False, "allow_group_chats": True, "allow_channel_chats": False,
            }, timeout=10)
            if result:
                break
    if not result:
        return reply(request, {"error": "telegram"}, 502)
    return reply(request, {"id": result["id"]})


async def api_invite(request):
    """Готовит сообщение-приглашение в комнату с кнопкой «Присоединиться» (для shareMessage)."""
    body = await read_json(request)
    user = check_init_data(body.get("initData")) if body else None
    if not user:
        return reply(request, {"error": "auth"}, 401)
    now = time.time()
    hits = [t for t in invite_hits.get(user["id"], []) if now - t < 60]
    if len(hits) >= 10 or invite_slots.locked():  # не больше 10 приглашений в минуту
        return reply(request, {"error": "limit"}, 429)
    invite_hits[user["id"]] = hits + [now]
    code = str(body.get("code") or "").upper()
    room = hub.rooms.get(code)
    if not room or not room.get(user["id"]):
        return reply(request, {"error": "room"}, 404)
    title = tx(room.lang, room.mode)
    text = tx(room.lang, "invite", name=clean_name(user), game=title, code=code)
    async with invite_slots:
        name = clean_name(user)
        photo = await asyncio.to_thread(invite_photo, f"inv_r_{inv_key(code, user['id'], name, room.mode, room.lang)}_v2.jpg", title, tx(room.lang, "inv_sub", name=name),
                                        cardstyle.room_icons(room.mode), pill=tx(room.lang, "inv_pill", code=code))
        result = await tg_invite(user, code, tx(room.lang, "join"), text, photo)
        if not result and photo:  # картинка не прошла — отправим текстом
            result = await tg_invite(user, code, tx(room.lang, "join"), text)
    if not result:
        return reply(request, {"error": "telegram"}, 502)
    return reply(request, {"id": result["id"]})


async def tg_invite(user, code, join_text, text, photo=None):
    markup = {"inline_keyboard": [[{"text": join_text, "url": app_link(f"r_{code}")}]]}
    rid = f"inv{code}{int(time.time())}"
    return await tg("savePreparedInlineMessage", {
        "user_id": user["id"],
        "result": {"type": "photo", "id": rid, "photo_url": photo, "thumbnail_url": photo, "caption": text, "reply_markup": markup} if photo else {
            "type": "article", "id": rid, "title": f"Briz · {code}",
            "input_message_content": {"message_text": text}, "reply_markup": markup,
        },
        "allow_user_chats": True, "allow_bot_chats": False, "allow_group_chats": True, "allow_channel_chats": False,
    }, timeout=10)


TOP_BOARDS = ("streak", "briz", "week", "gw", "rating_bomb", "rating_chess")


def top_query(board):
    """SQL рейтинга: столбцы id, имя, рамка, v (у розыгрыша ещё lt — когда набрал последнее очко). board — из TOP_BOARDS."""
    if board.startswith("rating_"):
        game = board.split("_")[1]
        return f"""SELECT u.id, COALESCE(u.nick, u.first_name), u.frame, r.rating AS v
                FROM ratings r JOIN users u ON u.id = r.user_id WHERE r.game = '{game}' AND r.games > 0"""
    elif board == "week":  # заработано Briz с понедельника (по Москве)
        mon, nxt = week_days()
        return f"""SELECT u.id, COALESCE(u.nick, u.first_name), u.frame, SUM(b.amount) AS v FROM {week_pts_src(f"day >= '{mon}' AND day < '{nxt}'")} b
                JOIN users u ON u.id = b.uid GROUP BY u.id HAVING v > 0"""
    elif board == "gw":  # новогодний розыгрыш: очки недели (📅) с 28.12 до полуночи 31.12→1.01 по Москве, после — заморожено
        return f"""SELECT u.id, COALESCE(u.nick, u.first_name), u.frame, SUM(b.amount) AS v, MAX(b.ts) AS lt
                FROM {week_pts_src(f"day >= '{GW_FROM}' AND day <= '{GW_TO}' AND ts < {GW_END}")} b JOIN users u ON u.id = b.uid GROUP BY u.id HAVING v > 0"""
    elif board == "streak":  # текущая серия: живая, если играл сегодня или вчера по своему местному времени
        return """SELECT id, COALESCE(nick, first_name), frame, cur_streak AS v FROM users
               WHERE cur_streak > 0 AND streak_day >= date('now', printf('%+d minutes', COALESCE(tz, 180) - 1440))"""
    return "SELECT id, COALESCE(nick, first_name), frame, briz AS v FROM users WHERE briz > 0"


async def api_top(request):
    """Три рейтинга: streak — лучшая серия дней, points — очки за игры с людьми (3 за победу + 1 за участие),
    briz — заработанные Briz. Возвращает топ-30 и место игрока."""
    body = await read_json(request)
    user = check_init_data(body.get("initData")) if body else None
    if not user:
        return reply(request, {"error": "auth"}, 401)
    board = body.get("board") if body.get("board") in TOP_BOARDS else "briz"
    uid = user["id"]
    q = top_query(board)
    top = db.execute(q + (" ORDER BY v DESC, lt ASC LIMIT 30" if board == "gw" else " ORDER BY v DESC LIMIT 30")).fetchall()  # ничья в розыгрыше: выше тот, кто набрал раньше
    mine = db.execute(f"SELECT v FROM ({q}) WHERE id = ?" if board != "points" else f"SELECT v FROM ({q}) WHERE id = ?", (uid,)).fetchone()
    my_v = mine[0] if mine else 0
    place = db.execute(f"SELECT COUNT(*) FROM ({q}) WHERE v > ?", (my_v,)).fetchone()[0] + 1 if my_v else None
    return reply(request, {
        "board": board,
        "top": [{"me": r[0] == uid, "id": r[0], "av": ava_sig(r[0]), "name": r[1] or "Игрок", "frame": r[2] or "breeze", "v": r[3]} for r in top],
        "me": {"v": my_v, "place": place},
        "online": len(hub.conns),
        **(await gw_subs(uid, [r[0] for r in top[:5]]) if board == "gw" else {}),
    })


# ---------- Бот ----------
session = None


async def tg(method, payload, timeout=None):
    try:
        async with session.post(API + method, json=payload, timeout=ClientTimeout(total=timeout) if timeout else None) as r:
            data = await r.json(content_type=None)
            if not data.get("ok"):
                log.warning("%s: %s", method, data.get("description"))
                return None
            return data["result"]
    except Exception as e:  # сеть Telegram недоступна — не роняем сервер
        log.warning("%s failed: %s", method, type(e).__name__)  # без текста ошибки: в нём бывает URL с токеном
        return None


# Тексты бота на 10 языках (по языку Telegram игрока / языку комнаты)
TXT = {
  "ru": {"draw": "Крокодил", "n_muted": "🔕 Напоминания выключены. Включить снова можно в профиле.", "math": "Математика", "cta": "Сыграй и побей!", "cwin": "🎉 Ты победил в конкурсе «{title}»! Приз: {prize}. Организатор скоро свяжется с тобой.", "chess": "Шахматы", "checkers": "Шашки", "c4": "4 в ряд", "dots": "Точки и квадраты", "frcard": "👋 {name} зовёт тебя в друзья в Briz — играть вместе в «Бомбу», викторину и другие игры!", "frbtn": "➕ Добавить в друзья", "fr_head": "Го в друзья!", "fr_sub": "{name} зовёт тебя", "fr_line": "Бомба, викторина, слова и шахматы — вместе", "inv_sub": "{name} зовёт играть", "inv_line": "Жми кнопку — и ты сразу в комнате", "inv_pill": "Комната {code}", "quiz": "Викторина", "addfr": "👋 Тебя зовут в друзья в Briz! Открой игру — заявка добавится сама.", "type": "Гонка", "anagram": "Анаграммы", "welcome": "👋 Добро пожаловать в <b>Briz</b>!\n\nДесятки мини-игр прямо в Telegram. Бесплатно и без скачивания.\n\n👥 <b>С друзьями</b> — Крокодил, Бомба, викторины и многое другое.\n\n🌍 <b>С другими игроками</b> — находи соперников и знакомься.\n\n🎯 <b>Одному</b> — расследуй преступления, отгадывай слова и проверяй свои знания.\n\n🔥 Играй каждый день, зарабатывай Briz и открывай новые стили!", "start_btn": "🎮 Начать играть", "play": "🎮 Играть", "called": "💣 Тебя позвали в комнату <b>{code}</b>!\nЖми кнопку — и ты сразу в игре.", "enter": "🎮 Войти в комнату", "invite": "💣 {name} зовёт тебя играть: «{game}» — словесная игра на скорость!\nЖми кнопку — и ты сразу в комнате {code}.", "join": "🎮 Присоединиться", "bomb": "Бомба", "chain": "Цепочка", "card": "🎮 Играть в Briz"},
  "en": {"draw": "Draw & guess", "n_muted": "🔕 Reminders are off. You can turn them back on in your profile.", "math": "Math", "cta": "Beat my score!", "cwin": "🎉 You won the contest “{title}”! Prize: {prize}. The organizer will contact you soon.", "chess": "Chess", "checkers": "Checkers", "c4": "Four in a row", "dots": "Dots and boxes", "frcard": "👋 {name} wants to be your friend in Briz — play Bomb, Quiz and more together!", "frbtn": "➕ Add friend", "fr_head": "Let's be friends!", "fr_sub": "{name} invites you", "fr_line": "Bomb, quiz, words and chess — together", "inv_sub": "{name} invites you to play", "inv_line": "Tap the button to jump right in", "inv_pill": "Room {code}", "quiz": "Quiz", "addfr": "👋 You've got a friend request in Briz! Open the game and it will be added.", "type": "Type race", "anagram": "Anagrams", "welcome": "👋 Welcome to <b>Briz</b>!\n\nDozens of mini-games right in Telegram. Free, nothing to download.\n\n👥 <b>With friends</b> — Draw & guess, Bomb, quizzes and much more.\n\n🌍 <b>With other players</b> — find opponents and make new friends.\n\n🎯 <b>Solo</b> — solve crimes, guess words and test your knowledge.\n\n🔥 Play every day, earn Briz and unlock new styles!", "start_btn": "🎮 Start playing", "play": "🎮 Play", "called": "💣 You're invited to room <b>{code}</b>!\nTap the button to jump right in.", "enter": "🎮 Enter room", "invite": "💣 {name} invites you to “{game}” — a fast word game!\nTap the button to join room {code}.", "join": "🎮 Join", "bomb": "Bomb", "chain": "Chain", "card": "🎮 Play Briz"},
  "es": {"draw": "Dibuja y adivina", "quiz": "Quiz", "addfr": "👋 Briz: friend request! Open the game.", "type": "Carrera", "anagram": "Anagramas", "welcome": "👋 ¡Bienvenido a <b>Briz</b>!\n\nDecenas de minijuegos directamente en Telegram. Gratis y sin descargas.\n\n👥 <b>Con amigos</b>: Dibuja y adivina, Bomba, trivias y mucho más.\n\n🌍 <b>Con otros jugadores</b>: encuentra rivales y haz amigos.\n\n🎯 <b>En solitario</b>: resuelve crímenes, adivina palabras y pon a prueba tus conocimientos.\n\n🔥 ¡Juega cada día, gana Briz y desbloquea nuevos estilos!", "start_btn": "🎮 Empezar a jugar", "play": "🎮 Jugar", "called": "💣 ¡Te invitaron a la sala <b>{code}</b>!\nPulsa el botón para entrar.", "enter": "🎮 Entrar a la sala", "invite": "💣 {name} te invita a «{game}», ¡un juego de palabras rápido!\nPulsa el botón para entrar a la sala {code}.", "join": "🎮 Unirse", "bomb": "Bomba", "chain": "Cadena", "card": "🎮 Jugar a Briz"},
  "pt": {"draw": "Desenhe e adivinhe", "quiz": "Quiz", "addfr": "👋 Briz: friend request! Open the game.", "type": "Corrida", "anagram": "Anagramas", "welcome": "👋 Bem-vindo ao <b>Briz</b>!\n\nDezenas de minijogos direto no Telegram. Grátis e sem download.\n\n👥 <b>Com amigos</b> — Desenhe e adivinhe, Bomba, quizzes e muito mais.\n\n🌍 <b>Com outros jogadores</b> — encontre adversários e faça amigos.\n\n🎯 <b>Sozinho</b> — resolva crimes, adivinhe palavras e teste seus conhecimentos.\n\n🔥 Jogue todo dia, ganhe Briz e desbloqueie novos estilos!", "start_btn": "🎮 Começar a jogar", "play": "🎮 Jogar", "called": "💣 Você foi convidado para a sala <b>{code}</b>!\nToque no botão para entrar.", "enter": "🎮 Entrar na sala", "invite": "💣 {name} te chamou para «{game}» — um jogo de palavras rápido!\nToque no botão para entrar na sala {code}.", "join": "🎮 Entrar", "bomb": "Bomba", "chain": "Corrente", "card": "🎮 Jogar Briz"},
  "fr": {"draw": "Dessine et devine", "quiz": "Quiz", "addfr": "👋 Briz: friend request! Open the game.", "type": "Course", "anagram": "Anagrammes", "welcome": "👋 Bienvenue sur <b>Briz</b> !\n\nDes dizaines de mini-jeux directement dans Telegram. Gratuit et sans téléchargement.\n\n👥 <b>Entre amis</b> — Dessine et devine, Bombe, quiz et bien plus.\n\n🌍 <b>Avec d’autres joueurs</b> — trouve des adversaires et fais des rencontres.\n\n🎯 <b>En solo</b> — résous des enquêtes, devine des mots et teste tes connaissances.\n\n🔥 Joue chaque jour, gagne des Briz et débloque de nouveaux styles !", "start_btn": "🎮 Commencer à jouer", "play": "🎮 Jouer", "called": "💣 Tu es invité dans le salon <b>{code}</b> !\nAppuie sur le bouton pour entrer.", "enter": "🎮 Entrer dans le salon", "invite": "💣 {name} t'invite à « {game} » — un jeu de mots rapide !\nAppuie sur le bouton pour rejoindre le salon {code}.", "join": "🎮 Rejoindre", "bomb": "Bombe", "chain": "Chaîne", "card": "🎮 Jouer à Briz"},
  "de": {"draw": "Malen & Raten", "quiz": "Quiz", "addfr": "👋 Briz: friend request! Open the game.", "type": "Tipprennen", "anagram": "Anagramme", "welcome": "👋 Willkommen bei <b>Briz</b>!\n\nDutzende Minispiele direkt in Telegram. Kostenlos und ohne Download.\n\n👥 <b>Mit Freunden</b> — Malen & Raten, Bombe, Quiz und vieles mehr.\n\n🌍 <b>Mit anderen Spielern</b> — finde Gegner und lerne neue Leute kennen.\n\n🎯 <b>Allein</b> — löse Kriminalfälle, errate Wörter und teste dein Wissen.\n\n🔥 Spiel jeden Tag, sammle Briz und schalte neue Styles frei!", "start_btn": "🎮 Jetzt spielen", "play": "🎮 Spielen", "called": "💣 Du bist in Raum <b>{code}</b> eingeladen!\nTipp auf den Button, um beizutreten.", "enter": "🎮 Raum betreten", "invite": "💣 {name} lädt dich zu „{game}“ ein — ein schnelles Wortspiel!\nTipp auf den Button, um Raum {code} beizutreten.", "join": "🎮 Beitreten", "bomb": "Bombe", "chain": "Kette", "card": "🎮 Briz spielen"},
  "it": {"draw": "Disegna e indovina", "quiz": "Quiz", "addfr": "👋 Briz: friend request! Open the game.", "type": "Corsa", "anagram": "Anagrammi", "welcome": "👋 Benvenuto su <b>Briz</b>!\n\nDecine di minigiochi direttamente su Telegram. Gratis e senza download.\n\n👥 <b>Con gli amici</b> — Disegna e indovina, Bomba, quiz e molto altro.\n\n🌍 <b>Con altri giocatori</b> — trova avversari e fai nuove conoscenze.\n\n🎯 <b>Da solo</b> — risolvi casi, indovina parole e metti alla prova le tue conoscenze.\n\n🔥 Gioca ogni giorno, guadagna Briz e sblocca nuovi stili!", "start_btn": "🎮 Inizia a giocare", "play": "🎮 Gioca", "called": "💣 Sei stato invitato nella stanza <b>{code}</b>!\nTocca il pulsante per entrare.", "enter": "🎮 Entra nella stanza", "invite": "💣 {name} ti invita a «{game}» — un gioco di parole veloce!\nTocca il pulsante per entrare nella stanza {code}.", "join": "🎮 Unisciti", "bomb": "Bomba", "chain": "Catena", "card": "🎮 Gioca a Briz"},
  "tr": {"draw": "Çiz ve bil", "quiz": "Bilgi yarışması", "addfr": "👋 Briz: friend request! Open the game.", "type": "Yarış", "anagram": "Anagram", "welcome": "👋 <b>Briz</b>’e hoş geldin!\n\nTelegram’da onlarca mini oyun. Ücretsiz ve indirme gerektirmez.\n\n👥 <b>Arkadaşlarla</b> — Çiz ve bil, Bomba, bilgi yarışmaları ve çok daha fazlası.\n\n🌍 <b>Diğer oyuncularla</b> — rakip bul ve yeni insanlarla tanış.\n\n🎯 <b>Tek başına</b> — suçları çöz, kelimeleri bil ve bilgini sına.\n\n🔥 Her gün oyna, Briz kazan ve yeni stillerin kilidini aç!", "start_btn": "🎮 Oynamaya başla", "play": "🎮 Oyna", "called": "💣 <b>{code}</b> odasına davet edildin!\nKatılmak için butona bas.", "enter": "🎮 Odaya gir", "invite": "💣 {name} seni «{game}» oyununa çağırıyor — hızlı bir kelime oyunu!\n{code} odasına katılmak için butona bas.", "join": "🎮 Katıl", "bomb": "Bomba", "chain": "Zincir", "card": "🎮 Briz oyna"},
  "id": {"draw": "Gambar & tebak", "quiz": "Kuis", "addfr": "👋 Briz: friend request! Open the game.", "type": "Balapan", "anagram": "Anagram", "welcome": "👋 Selamat datang di <b>Briz</b>!\n\nPuluhan mini-game langsung di Telegram. Gratis dan tanpa unduhan.\n\n👥 <b>Bersama teman</b> — Gambar & tebak, Bom, kuis, dan banyak lagi.\n\n🌍 <b>Dengan pemain lain</b> — cari lawan dan kenalan baru.\n\n🎯 <b>Sendiri</b> — pecahkan kasus, tebak kata, dan uji pengetahuanmu.\n\n🔥 Main setiap hari, kumpulkan Briz, dan buka gaya baru!", "start_btn": "🎮 Mulai bermain", "play": "🎮 Main", "called": "💣 Kamu diundang ke ruang <b>{code}</b>!\nTekan tombol untuk masuk.", "enter": "🎮 Masuk ruang", "invite": "💣 {name} mengajakmu main «{game}» — permainan kata cepat!\nTekan tombol untuk masuk ke ruang {code}.", "join": "🎮 Gabung", "bomb": "Bom", "chain": "Rantai", "card": "🎮 Main Briz"},
  "uk": {"draw": "Крокодил", "quiz": "Вікторина", "addfr": "👋 Briz: friend request! Open the game.", "type": "Перегони", "anagram": "Анаграми", "welcome": "👋 Ласкаво просимо до <b>Briz</b>!\n\nДесятки міні-ігор просто в Telegram. Безкоштовно й без завантаження.\n\n👥 <b>З друзями</b> — Крокодил, Бомба, вікторини та багато іншого.\n\n🌍 <b>З іншими гравцями</b> — знаходь суперників і знайомся.\n\n🎯 <b>Самому</b> — розслідуй злочини, вгадуй слова й перевіряй свої знання.\n\n🔥 Грай щодня, заробляй Briz і відкривай нові стилі!", "start_btn": "🎮 Почати грати", "play": "🎮 Грати", "called": "💣 Тебе запросили до кімнати <b>{code}</b>!\nТисни кнопку — і ти одразу в грі.", "enter": "🎮 Увійти до кімнати", "invite": "💣 {name} кличе тебе в «{game}» — швидку гру зі словами!\nТисни кнопку — і ти одразу в кімнаті {code}.", "join": "🎮 Приєднатися", "bomb": "Бомба", "chain": "Ланцюжок", "card": "🎮 Грати в Briz"},
}


def tx(lang, key, **kw):
    lang = (lang or "")[:2].lower()
    lang = lang if lang in TXT else ("ru" if lang in ("be", "kk", "uz", "ky", "tg") else "en")
    return TXT[lang].get(key, TXT["en"].get(key, key)).format(**kw)


async def bot_loop():
    offset = 0
    while True:
        updates = await tg("getUpdates", {"offset": offset, "timeout": 50, "allowed_updates": ["message", "inline_query", "pre_checkout_query", "callback_query"]})
        if updates is None:
            await asyncio.sleep(5)
            continue
        for u in updates:
            offset = u["update_id"] + 1
            if u.get("inline_query"):
                await on_inline(u["inline_query"])
                continue
            if u.get("callback_query"):  # кнопка «Не напоминать» под напоминанием
                cq = u["callback_query"]
                if cq.get("data") == "mute":
                    db.execute("UPDATE users SET notify = 0 WHERE id = ?", (cq["from"]["id"],))
                    db.commit()
                    lc = cq["from"].get("language_code")
                    await tg("answerCallbackQuery", {"callback_query_id": cq["id"], "text": tx(lc, "n_muted")})
                    m = cq.get("message") or {}
                    if m.get("chat"):
                        await tg("editMessageReplyMarkup", {"chat_id": m["chat"]["id"], "message_id": m["message_id"],
                                                             "reply_markup": {"inline_keyboard": [[{"text": tx(lc, "play"), "web_app": {"url": WEBAPP_URL}}]]}})
                continue
            if u.get("pre_checkout_query"):  # оплата звёздами: пополнение баланса бота организатором
                q = u["pre_checkout_query"]
                if await stars.on_pre_checkout(q):
                    continue
                ok = q.get("invoice_payload") == "topup" and q.get("currency") == "XTR" and (q.get("from") or {}).get("id") in ADMIN_IDS
                await tg("answerPreCheckoutQuery", {"pre_checkout_query_id": q["id"], "ok": ok,
                                                     **({} if ok else {"error_message": "Unknown payment"})})
                continue
            msg = u.get("message") or {}
            if msg.get("successful_payment") and await stars.on_payment(msg):
                continue
            if msg.get("refunded_payment"):
                await stars.on_refund(msg)
                continue
            if msg.get("successful_payment"):
                p = msg["successful_payment"]
                log.info("stars topup: %s XTR from %s", p.get("total_amount"), (msg.get("from") or {}).get("id"))
                if (msg.get("from") or {}).get("id") in ADMIN_IDS:  # баланс бота — только организатору
                    bal = await tg("getMyStarBalance", {}) or {}
                    await tg("sendMessage", {"chat_id": msg["chat"]["id"], "text": f"✅ Получено {p.get('total_amount')} ⭐. Баланс бота: {bal.get('amount', '?')} ⭐"})
                continue
            if (msg.get("from") or {}).get("id") in ADMIN_IDS and msg.get("chat", {}).get("type") == "private" \
                    and (msg.get("text") or "").split(" ")[0] in ("/topup", "/balance", "/testgift", "/admin"):
                await admin_cmd(msg)
                continue
            text = msg.get("text", "")
            if msg.get("chat", {}).get("type") != "private":
                continue
            cmd, _, arg = text.partition(" ")
            if (msg.get("from") or {}).get("id"):  # человек написал боту — теперь бот может ему писать и дарить подарки
                db.execute("UPDATE users SET can_write = 1 WHERE id = ?", (msg["from"]["id"],))
                db.commit()
                asyncio.ensure_future(deliver_pending_gifts(msg["from"]["id"]))
            m = re.fullmatch(r"r_([A-Z0-9]{5})", arg.strip())
            mf = re.fullmatch(r"f_([0-9]{1,15})", arg.strip())
            mq = re.fullmatch(r"q_([A-Z0-9]{6})", arg.strip())
            ms = re.fullmatch(r"s_[A-Za-z0-9_-]{1,40}", arg.strip())
            lc = (msg.get("from") or {}).get("language_code")
            if cmd == "/start" and m:  # пришёл по приглашению в комнату
                code = m.group(1)
                await tg("sendMessage", {
                    "chat_id": msg["chat"]["id"], "parse_mode": "HTML",
                    "text": tx(lc, "called", code=code),
                    "reply_markup": {"inline_keyboard": [[{"text": tx(lc, "enter"),
                                                           "web_app": {"url": f"{WEBAPP_URL}?room={code}"}}]]},
                })
            elif cmd == "/start" and ms:  # пришёл по рекламной ссылке на бота — метку передаём в приложение
                await tg("sendMessage", {
                    "chat_id": msg["chat"]["id"], "text": tx(lc, "welcome"), "parse_mode": "HTML",
                    "reply_markup": {"inline_keyboard": [[{"text": tx(lc, "start_btn"), "web_app": {"url": f"{WEBAPP_URL}?src={ms.group(0)}"}}]]},
                })
            elif cmd == "/start" and mq:  # пришёл по ссылке на «Викторину про меня»
                await tg("sendMessage", {
                    "chat_id": msg["chat"]["id"], "text": "🪞 " + ("Проверь, как хорошо ты знаешь друга!" if (lc or "ru")[:2] in ("ru", "uk") else "How well do you know your friend?"),
                    "reply_markup": {"inline_keyboard": [[{"text": tx(lc, "play"), "web_app": {"url": f"{WEBAPP_URL}?aq={mq.group(1)}"}}]]},
                })
            elif cmd == "/start" and mf:  # пришёл по ссылке «добавь меня в друзья»
                await tg("sendMessage", {
                    "chat_id": msg["chat"]["id"], "text": tx(lc, "addfr"),
                    "reply_markup": {"inline_keyboard": [[{"text": tx(lc, "play"), "web_app": {"url": f"{WEBAPP_URL}?friend={mf.group(1)}"}}]]},
                })
            elif cmd in ("/paysupport", "/terms"):  # Telegram требует поддержку по оплатам у ботов, принимающих Stars
                ru = (lc or "ru")[:2] in ("ru", "uk", "be", "kk")
                if cmd == "/terms":
                    txt = ("Покупки за ⭐ — это украшения внутри Briz (рамки). Они не имеют денежной ценности и не обмениваются на деньги. "
                           "Если что-то пошло не так — напиши /paysupport и опиши проблему." if ru else
                           "⭐ purchases are cosmetic items in Briz (frames). They have no cash value. If something went wrong, write /paysupport and describe the problem.")
                elif arg.strip():
                    who = msg.get("from") or {}
                    for a in ADMIN_IDS:
                        await tg("sendMessage", {"chat_id": a, "text": f"🆘 /paysupport от {who.get('first_name', '')} @{who.get('username', '')} (id {who.get('id')}):\n{arg.strip()[:1500]}"}, timeout=8)
                    txt = "✅ Передали организатору, он ответит тебе здесь." if ru else "✅ Sent to the organizer, they will reply here."
                else:
                    txt = ("Проблема с оплатой? Напиши одним сообщением: /paysupport и что случилось (например: «/paysupport оплатил рамку, но она не появилась»)." if ru else
                           "Payment problem? Send one message: /paysupport and what happened (e.g. “/paysupport paid for a frame but it didn't appear”).")
                await tg("sendMessage", {"chat_id": msg["chat"]["id"], "text": txt})
            elif cmd in ("/start", "/play", "/help"):
                await tg("sendMessage", {
                    "chat_id": msg["chat"]["id"], "text": tx(lc, "welcome"), "parse_mode": "HTML",
                    "reply_markup": {"inline_keyboard": [[{"text": tx(lc, "start_btn"), "web_app": {"url": WEBAPP_URL}}]]},
                })


stars.setup(db, tg, hub, ADMIN_IDS, log)
db.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")
db.commit()


# ---------- Напоминания (как в Duolingo): не больше одного сообщения в день ----------
REMIND = {
    "ru": {"streak": ["🔥 Твоя серия {n} {d} сгорит в полночь! Слово дня ждёт — пара минут.",
                      "🧸 Мишка грустит: ты сегодня ещё не играл. Серия {n} {d} — не теряй!",
                      "⏳ До конца дня осталось несколько часов, а серия {n} {d} ещё не продлена.",
                      "🧠 Викторина дня скучает. Сохрани серию {n} {d} — это быстро!"],
           "back": ["👋 Новые игры дня уже ждут: викторина, слово и эмодзи-кино!"],
           "morning": ["☀️ Новые игры дня готовы! Серия {n} {d} — так держать 🔥"],
           "overtake": ["⚡ Тебя обогнали в топе недели! Ты сейчас на {place} месте. Отыграешься?"],
           "days": ("день", "дня", "дней"), "play": "▶ Играть", "mute": "🔕 Не напоминать"},
    "en": {"streak": ["🔥 Your {n}-day streak ends at midnight! The word of the day is waiting.",
                      "🧸 The bear is sad: you haven't played today. Keep your {n}-day streak!",
                      "⏳ A few hours left today and your {n}-day streak isn't extended yet.",
                      "🧠 The daily quiz misses you. Save your {n}-day streak — it's quick!"],
           "back": ["👋 New daily games are waiting: quiz, word and emoji movies!"],
           "morning": ["☀️ New daily games are ready! {n}-day streak — keep it up 🔥"],
           "overtake": ["⚡ Someone passed you in this week's top! You're now #{place}. Win it back?"],
           "days": ("day", "days", "days"), "play": "▶ Play", "mute": "🔕 Stop reminders"},
}


def _plural_ru(n, forms):
    n = abs(n) % 100
    if 10 < n < 20:
        return forms[2]
    return forms[0] if n % 10 == 1 else forms[1] if 2 <= n % 10 <= 4 else forms[2]


def local_now(tz):
    return datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=tz if tz is not None else 180)  # по умолчанию — Москва


def played_on(uid, day):
    return bool(db.execute(f"SELECT 1 FROM briz_log WHERE uid = ? AND day = ? AND src IN ({','.join('?' * len(DAILY_SRC))}) LIMIT 1",
                           (uid, day, *DAILY_SRC)).fetchone())


async def send_reminder(uid, lang, kind, **kw):
    L = REMIND["ru" if lang in ("ru", "uk", "be", "kk", "uz", "ky", "tg") else "en"]
    if "n" in kw:
        kw["d"] = _plural_ru(kw["n"], L["days"]) if L is REMIND["ru"] else ""
    text = random.choice(L[kind]).format(**kw).replace(" ,", ",")
    payload = {"chat_id": uid, "text": text, "reply_markup": {"inline_keyboard": [
        [{"text": L["play"], "web_app": {"url": WEBAPP_URL}}], [{"text": L["mute"], "callback_data": "mute"}]]}}
    try:
        async with session.post(API + "sendMessage", json=payload, timeout=ClientTimeout(total=15)) as r:
            data = await r.json(content_type=None)
    except Exception as e:  # сеть — просто попробуем в другой раз
        log.warning("reminder failed: %s", type(e).__name__)
        return False
    if data.get("ok"):
        return True
    if data.get("error_code") in (400, 403):  # заблокировал бота / нет чата — не пишем, пока снова не разрешит
        db.execute("UPDATE users SET can_write = 0 WHERE id = ?", (uid,))
    return False


REMIND_GAP = {"streak": 2, "back": 3}  # не чаще: про серию — раз в 2 дня, «новые игры ждут» — раз в 3 дня


async def reminders_loop():
    """Раз в 10 минут, в 19:00 по времени игрока: «серия сгорит» (серия от 2 дней) или «новые игры ждут» (играл за последние 3 дня).
    Пишем всем, кто разрешил боту писать и не нажал «Не напоминать» (решение владельца 2.01.2027). Редко: см. REMIND_GAP;
    кто 2 раза подряд не отреагировал — молчим, пока не сыграет."""
    await asyncio.sleep(60)
    while True:
        try:
            rows = db.execute("""SELECT id, lang, tz, notif_day, notif_ignored FROM users
                                 WHERE can_write = 1 AND notify = 1 AND notif_ignored < 2""").fetchall()
            for uid, lang, tz, nday, ignored in rows:
                now = local_now(tz)
                day, yday = now.date().isoformat(), (now.date() - datetime.timedelta(days=1)).isoformat()
                if nday == day or now.hour != 19:
                    continue
                if played_on(uid, day):
                    db.execute("UPDATE users SET notif_ignored = 0 WHERE id = ?", (uid,))
                    continue  # уже играл сегодня — не беспокоим
                streak = streak_at(uid, yday)
                if streak >= 2:
                    kind = "streak"
                elif db.execute("SELECT 1 FROM briz_log WHERE uid = ? AND day >= ? LIMIT 1",
                                (uid, (now.date() - datetime.timedelta(days=3)).isoformat())).fetchone():
                    kind = "back"  # серии нет, но играл недавно
                else:
                    continue
                if nday:
                    gap = (now.date() - datetime.date.fromisoformat(nday)).days
                    if gap < REMIND_GAP[kind]:
                        continue
                    if not any(played_on(uid, (datetime.date.fromisoformat(nday) + datetime.timedelta(days=k)).isoformat()) for k in range(gap)):
                        ignored += 1  # прошлое напоминание не сработало
                if ignored >= 2:
                    db.execute("UPDATE users SET notif_ignored = ? WHERE id = ?", (ignored, uid))
                    continue
                fresh = db.execute("SELECT notify, can_write, notif_day FROM users WHERE id = ?", (uid,)).fetchone()
                if not fresh or not fresh[0] or not fresh[1] or fresh[2] == day or played_on(uid, day):
                    continue  # пока шла рассылка, выключил напоминания или уже сыграл
                db.execute("UPDATE users SET notif_day = ? WHERE id = ?", (day, uid))  # сначала отмечаем — не больше одного в день
                db.commit()
                if await send_reminder(uid, lang, kind, n=streak):
                    db.execute("UPDATE users SET notif_ignored = ? WHERE id = ?", (ignored, uid))
                db.commit()
                await asyncio.sleep(0.1)  # не больше ~10 сообщений в секунду
            db.commit()
        except Exception as e:
            log.warning("reminders: %s", type(e).__name__)
        await asyncio.sleep(600)


def week_top(limit=3):
    mon, nxt = week_days()
    return db.execute(f"""SELECT uid, SUM(amount) AS v FROM {week_pts_src(f"day >= '{mon}' AND day < '{nxt}'")}
                          GROUP BY uid HAVING v > 0 ORDER BY v DESC LIMIT {int(limit)}""").fetchall()


week_top_cache = {"top": [], "week": None}


def check_overtake(uid):
    """Кто-то поднялся в топ-3 недели и вытеснил другого — тому напоминание «тебя обогнали» (раз в день)."""
    top = [r[0] for r in week_top(3)]
    wk = week_days()[0]
    before = week_top_cache["top"] if week_top_cache["week"] == wk else []  # новая неделя — без ложных «обогнали»
    week_top_cache["top"], week_top_cache["week"] = top, wk
    if uid not in top or not before:
        return
    for i, other in enumerate(before):
        if other != uid and other in top and top.index(other) > i or (other != uid and other not in top):
            row = db.execute("SELECT lang, tz, can_write, notify, notif_day, notif_ignored FROM users WHERE id = ?", (other,)).fetchone()
            if not row or not row[2] or not row[3] or (row[5] or 0) >= 2:
                continue
            now = local_now(row[1])
            day = now.date().isoformat()
            if (row[4] and (now.date() - datetime.date.fromisoformat(row[4])).days < 2) or not 10 <= now.hour < 22:  # не чаще раза в 2 дня и не ночью
                continue
            db.execute("UPDATE users SET notif_day = ? WHERE id = ?", (day, other))
            db.commit()
            place = top.index(other) + 1 if other in top else 4
            asyncio.ensure_future(send_reminder(other, row[0], "overtake", place=place))


async def bear_gift_id():
    """Мишка 🧸 из подарков, которые бот может отправить (самый дешёвый, если их несколько)."""
    gifts = ((await tg("getAvailableGifts", {})) or {}).get("gifts", [])
    bears = sorted([g for g in gifts if (g.get("sticker") or {}).get("emoji") == "🧸"], key=lambda g: g.get("star_count", 0))
    return (bears[0]["id"], bears[0].get("star_count")) if bears else (None, None)


_gift_cat = [0.0, []]  # (когда загрузили, список) — каталог подарков Telegram за звёзды, обновляем раз в 5 минут
_gift_thumbs = {}  # id подарка -> (байты, тип) — картинки для админки


async def gift_catalog():
    if _gift_cat[1] and time.time() - _gift_cat[0] < 300:
        return _gift_cat[1]
    r = await tg("getAvailableGifts", {})
    if r is not None:
        out = []
        for g in r.get("gifts", []):
            if g.get("remaining_count") == 0:  # лимитированный и уже раскупили
                continue
            st = g.get("sticker") or {}
            out.append({"id": str(g["id"]), "stars": g.get("star_count", 0), "emoji": st.get("emoji") or "🎁",
                        "thumb": (st.get("thumbnail") or {}).get("file_id"), "left": g.get("remaining_count"),
                        "premium": bool(g.get("is_premium"))})
        out.sort(key=lambda g: (g["stars"], g["id"]))
        _gift_cat[:] = [time.time(), out]
    return _gift_cat[1]


async def gift_by_id(gift_id):
    return next((g for g in await gift_catalog() if g["id"] == str(gift_id)), None)


async def _gift_info():
    bal = await tg("getMyStarBalance", {}) or {}
    cat = await gift_catalog()
    return bal.get("amount"), [{k: v for k, v in g.items() if k != "thumb"} for g in cat]


async def _gift_thumb(gift_id):
    if gift_id in _gift_thumbs:
        return _gift_thumbs[gift_id]
    g = await gift_by_id(gift_id)
    f = g and g["thumb"] and await tg("getFile", {"file_id": g["thumb"]})
    if not f or not f.get("file_path"):
        return None
    try:
        async with session.get(API.replace("/bot", "/file/bot", 1) + f["file_path"]) as r:
            if r.status != 200:
                return None
            data = await r.read()
    except Exception as e:
        log.warning("gift thumb failed: %s", type(e).__name__)
        return None
    ext = f["file_path"].rsplit(".", 1)[-1].lower()
    _gift_thumbs[gift_id] = (data, {"webp": "image/webp", "png": "image/png"}.get(ext, "image/jpeg"))
    return _gift_thumbs[gift_id]


async def _send_gift(uid, text, gift_id):
    """True — отправлен; "pending" — бот ещё не может писать игроку (Telegram: user not found): подарок ждёт разрешения."""
    if not (db.execute("SELECT can_write FROM users WHERE id = ?", (uid,)).fetchone() or [0])[0]:
        return "pending"
    return bool(await tg("sendGift", {"user_id": uid, "gift_id": str(gift_id), "text": text}))


gift_sending = set()


async def deliver_pending_gifts(uid):
    """Игрок разрешил боту писать — отправляем подарки, которые его ждали (ok = 2)."""
    if uid in gift_sending:
        return
    gift_sending.add(uid)
    try:
        for gid_row, text, gift_id in db.execute("SELECT id, text, gift_id FROM gifts WHERE uid = ? AND ok = 2 ORDER BY id", (uid,)).fetchall():
            db.execute("UPDATE gifts SET ok = 3 WHERE id = ?", (gid_row,))  # 3 — отправляется (повторно не возьмём)
            db.commit()
            gid = gift_id or (await bear_gift_id())[0]  # старые записи без gift_id — это мишка
            ok = bool(gid) and bool(await tg("sendGift", {"user_id": uid, "gift_id": str(gid), "text": text or "Подарок от Briz 🎁"}))
            db.execute("UPDATE gifts SET ok = ?, ts = ? WHERE id = ?", (1 if ok else 2, int(time.time()), gid_row))
            db.commit()
            log.info("pending gift to %s: %s", uid, ok)
            if not ok:
                break
    finally:
        gift_sending.discard(uid)


def has_pending_gift(uid):
    """Эмодзи подарка, который ждёт игрока (или False)."""
    r = db.execute("SELECT emoji FROM gifts WHERE uid = ? AND ok = 2 ORDER BY id LIMIT 1", (uid,)).fetchone()
    return (r[0] or "🧸") if r else False


admin.S["gift_info"], admin.S["send_gift"], admin.S["gift_thumb"], admin.S["gift_by_id"] = _gift_info, _send_gift, _gift_thumb, gift_by_id
admin.S["top_query"], admin.S["top_boards"], admin.S["gw_sub"] = top_query, TOP_BOARDS, gw_sub
admin.S["week_src"] = week_pts_src
admin.S["gw"] = {"from": GW_FROM, "to": GW_TO, "end": GW_END, "channel": CHANNEL, "uncap": GW_UNCAP}


async def admin_cmd(msg):
    """Команды организатора в личке с ботом: /topup N — пополнить звёзды бота, /balance, /testgift — мишка себе."""
    chat, (cmd, _, arg) = msg["chat"]["id"], (msg.get("text") or "").partition(" ")
    if cmd == "/admin":  # одноразовая ссылка во веб-админку (10 минут)
        url = f"{PUBLIC_URL}/admin/login?t={admin.make_link_token(msg['from']['id'])}"
        await tg("sendMessage", {"chat_id": chat, "text": "📊 Вход в админку Briz — ссылка одноразовая, действует 10 минут.",
                                 "reply_markup": {"inline_keyboard": [[{"text": "Открыть админку", "url": url}]]}})
        return
    if cmd == "/topup":
        n = int(arg) if arg.strip().isdigit() else 50
        n = max(1, min(10000, n))
        await tg("sendInvoice", {"chat_id": chat, "title": "Пополнение бота Briz", "description": f"{n} ⭐ на призы игрокам",
                                 "payload": "topup", "currency": "XTR", "prices": [{"label": "Stars", "amount": n}]})
    elif cmd == "/balance":
        bal = await tg("getMyStarBalance", {}) or {}
        gid, price = await bear_gift_id()
        await tg("sendMessage", {"chat_id": chat, "text": f"Баланс бота: {bal.get('amount', '?')} ⭐\nМишка 🧸 стоит: {price or '?'} ⭐"})
    elif cmd == "/testgift":
        last = (db.execute("SELECT v FROM kv WHERE k = 'testgift'").fetchone() or [0])[0]
        if time.time() - float(last or 0) < 300:  # не чаще раза в 5 минут — повтор команды не потратит звёзды дважды
            return await tg("sendMessage", {"chat_id": chat, "text": "Тест уже был недавно, подожди 5 минут."})
        db.execute("INSERT OR REPLACE INTO kv (k, v) VALUES ('testgift', ?)", (str(time.time()),))
        db.commit()
        gid, price = await bear_gift_id()
        if not gid:
            return await tg("sendMessage", {"chat_id": chat, "text": "Мишки сейчас нет среди подарков Telegram."})
        ok = await tg("sendGift", {"user_id": msg["from"]["id"], "gift_id": gid, "text": "Тест призов Briz 🧸"})
        bal = await tg("getMyStarBalance", {}) or {}
        await tg("sendMessage", {"chat_id": chat, "text": ("✅ Мишка отправлен!" if ok else "❌ Не получилось. Скорее всего, на балансе бота не хватает звёзд (нужно " + str(price) + " ⭐). Пополни: /topup 50")
                                                         + f"\nБаланс бота: {bal.get('amount', '?')} ⭐"})


async def on_inline(q):
    """Инлайн-режим: «@brizgames_bot f» — карточка «Добавь меня в друзья», «r_КОД» — приглашение в комнату.
    Так на компьютере тоже уходит сообщение с кнопкой (shareMessage там неудобен)."""
    user = q.get("from") or {}
    uid, lc, arg = user.get("id"), user.get("language_code"), str(q.get("query") or "").strip()
    results = []
    m = re.fullmatch(r"r_([A-Z0-9]{5})", arg)
    room = hub.rooms.get(m.group(1)) if m else None
    if room and room.get(uid):
        code = room.code
        results.append({"type": "article", "id": f"inv{code}", "title": f"🎮 {tx(room.lang, room.mode)} · {code}",
                        "description": tx(room.lang, "join"),
                        "input_message_content": {"message_text": tx(room.lang, "invite", name=clean_name(user), game=tx(room.lang, room.mode), code=code)},
                        "reply_markup": {"inline_keyboard": [[{"text": tx(room.lang, "join"), "url": app_link(f"r_{code}")}]]}})
    elif uid:
        results.append({"type": "article", "id": f"fr{uid}", "title": tx(lc, "frbtn"), "description": "Briz",
                        "input_message_content": {"message_text": tx(lc, "frcard", name=clean_name(user))},
                        "reply_markup": {"inline_keyboard": [[{"text": tx(lc, "frbtn"), "url": app_link(f"f_{uid}")}]]}})
    await tg("answerInlineQuery", {"inline_query_id": q["id"], "results": results, "cache_time": 0, "is_personal": True})


async def watch_main_app():
    """Раз в 10 минут спрашиваем Telegram, включено ли главное приложение бота."""
    global has_main_app, has_inline
    while True:
        me = await tg("getMe", {})
        if me is not None:
            has_inline = bool(me.get("supports_inline_queries"))
            if bool(me.get("has_main_web_app")) != has_main_app:
                log.info("main web app: %s", me.get("has_main_web_app"))
            has_main_app = bool(me.get("has_main_web_app"))
        await asyncio.sleep(600)


async def cleanup_cards():
    while True:  # картинки старше 3 дней удаляем
        admin.cleanup_old()  # события старше 180 дней
        cleanup_analytics()
        cutoff = time.time() - 3 * 86400
        for f in CARDS.iterdir():
            if f.stat().st_mtime < cutoff:
                f.unlink(missing_ok=True)
        now = time.time()
        for uid in [u for u, hits in share_hits.items() if all(now - t > 3600 for t in hits)]:
            del share_hits[uid]
        for uid in [u for u, hits in invite_hits.items() if all(now - t > 60 for t in hits)]:
            del invite_hits[uid]
        for k in [k for k, t0 in replay_pairs.items() if now - t0 > 600]:
            del replay_pairs[k]
        today = int(now // 86400)
        for k in [k for k in play_cap if k[1] < today]:
            del play_cap[k]
        for d in (invite_times, pair_times, recv_times):
            for k in [k for k, hits in d.items() if all(now - t > 120 for t in hits)]:
                del d[k]
        for x in AVATARS.iterdir():  # аватарки старше 2 дней — удаляем (скачаются заново при надобности)
            if x.stat().st_mtime < now - 2 * 86400:
                x.unlink(missing_ok=True)
        ava_count[0] = sum(1 for x in AVATARS.iterdir() if x.suffix == ".jpg")
        await asyncio.sleep(3600)


async def on_start(app):
    global session
    session = ClientSession(timeout=ClientTimeout(total=70))
    rooms.load_words(BASE / "words")
    log.info("dictionaries: %s", {k: len(v) for k, v in rooms.WORDS.items()})
    migrate_streaks()
    if not db.execute("SELECT 1 FROM kv WHERE k = 'notify_v2'").fetchone():  # 2.01.2027: напоминания всем, кто разрешил писать (отписка — кнопкой)
        db.execute("UPDATE users SET notify = 1, notif_ignored = 0")
        db.execute("INSERT INTO kv (k, v) VALUES ('notify_v2', '1')")
        db.commit()
    try:  # комнаты, сохранённые перед перезапуском
        n = hub.load_state(DATA / "rooms.pickle")
        if n:
            log.info("restored %s rooms after restart", n)
    except Exception as e:  # noqa: BLE001 — не смогли поднять — начинаем с пустыми комнатами
        log.warning("rooms restore failed: %s", type(e).__name__)
    app["tick"] = asyncio.create_task(hub.tick())
    app["tasks"] = [asyncio.create_task(bot_loop()), asyncio.create_task(cleanup_cards()), app["tick"],
                   asyncio.create_task(watch_main_app()), asyncio.create_task(contests_loop()),
                    asyncio.create_task(reminders_loop()), asyncio.create_task(admin.play_time_loop()),
                    asyncio.create_task(gw_remind_loop()), asyncio.create_task(support.loop())]


async def on_stop(app):
    for t in app["tasks"]:
        t.cancel()
    await session.close()


async def on_shutdown(app):
    """systemctl restart: сначала останавливаем игры (таймеры и команды), потом сохраняем комнаты — снимок согласованный."""
    hub.frozen = True
    t = app.get("tick")
    if t:
        t.cancel()
        try:
            await t
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            pass
    try:
        n = hub.save_state(DATA / "rooms.pickle")
        log.info("saved %s rooms before shutdown", n)
    except Exception as e:  # noqa: BLE001
        log.warning("rooms save failed: %s", type(e).__name__)
    for ws in list(hub.conns.values()):  # сами закрываем соединения — приложения сразу переподключатся к новому серверу
        try:
            await ws.close(code=1012, message=b"restart")
        except Exception:  # noqa: BLE001
            pass


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    app = web.Application(client_max_size=256 * 1024)
    app.router.add_post("/api/state", api_state)
    app.router.add_post("/api/share", api_share)
    app.router.add_post("/api/invite", api_invite)
    app.router.add_post("/api/friendlink", api_friendlink)
    app.router.add_post("/api/top", api_top)
    app.router.add_get("/ws", ws_handler)
    app.router.add_get("/avatar/{uid:[0-9]{1,15}}", avatar)
    app.router.add_route("OPTIONS", "/api/{tail:.*}", options)
    app.router.add_static("/cards", CARDS)
    app.router.add_get("/health", health)
    admin.routes(app)
    support.routes(app)
    app.on_startup.append(on_start)
    app.on_shutdown.append(on_shutdown)
    app.on_cleanup.append(on_stop)
    web.run_app(app, host="127.0.0.1", port=PORT, access_log=None, shutdown_timeout=3)  # не ждём минуту при перезапуске


if __name__ == "__main__":
    main()
