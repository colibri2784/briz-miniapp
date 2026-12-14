"""
Сервер Briz: бот @brizgames_bot + API для Mini App.

Что делает:
  * отвечает на /start кнопкой «Играть»;
  * POST /api/state  — хранит прогресс игрока (профиль, Briz, рекорды) на сервере;
  * POST /api/share  — рисует картинку-результат и готовит сообщение с кнопкой «Играть»
                       (Telegram savePreparedInlineMessage → в Mini App вызывается shareMessage).

Каждый запрос подписан Telegram (initData) — сервер проверяет подпись, поэтому
чужой прогресс прочитать или подменить нельзя.
Настройки — в файле .env рядом (BOT_TOKEN, PUBLIC_URL, WEBAPP_URL, APP_LINK). Токен в репозиторий не класть.
"""
import asyncio
import hashlib
import hmac
import json
import logging
import math
import os
import re
import sqlite3
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import ClientSession, ClientTimeout, web
from PIL import Image, ImageDraw, ImageFont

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
APP_LINK = os.environ.get("APP_LINK", "https://t.me/brizgames_bot/Briz")
ALLOWED_ORIGINS = {"https://colibri2784.github.io"}
PORT = int(os.environ.get("PORT", "8090"))
API = f"https://api.telegram.org/bot{BOT_TOKEN}/"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

log = logging.getLogger("briz")

# ---------- Проверка подписи Telegram ----------
SECRET = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()


def check_init_data(init_data, max_age=24 * 3600):
    """Возвращает данные пользователя, если initData действительно от Telegram и не старше суток."""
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
if "rev" not in [c[1] for c in db.execute("PRAGMA table_info(users)")]:
    db.execute("ALTER TABLE users ADD COLUMN rev INTEGER NOT NULL DEFAULT 0")  # номер версии прогресса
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
    now = int(time.time())
    name, uname = str(user.get("first_name", ""))[:64], str(user.get("username", ""))[:64]
    if row:
        n = db.execute("UPDATE users SET state = ?, rev = rev + 1, updated_at = ?, first_name = ?, username = ? WHERE id = ? AND rev = ?",
                       (raw, now, name, uname, uid, cur_rev)).rowcount
    else:
        n = db.execute("INSERT OR IGNORE INTO users (id, first_name, username, state, rev, updated_at, created_at) VALUES (?, ?, ?, ?, 1, ?, ?)",
                       (uid, name, uname, raw, now, now)).rowcount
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


def draw_card(game, score, rank, rows, accent):
    W, H = 1000, 560
    img = Image.new("RGB", (W, H), (14, 22, 33))
    d = ImageDraw.Draw(img)
    # фон: мягкий градиент в цвет игры
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(c * (0.30 - 0.22 * k) + b * (0.70 + 0.22 * k))
                                             for c, b in zip(accent, (14, 22, 33))))
    # волна внизу
    for x in range(W):
        yy = int(H - 46 + 14 * math.sin(x / 70))
        d.line([(x, yy), (x, H)], fill=tuple(int(c * 0.35 + 14 * 0.65) for c in accent))
    # логотип
    d.rounded_rectangle([48, 40, 108, 100], 16, fill=(57, 139, 255))
    for yc, amp, w in ((64, 5, 5), (80, 6, 7)):  # две волны, как в логотипе
        pts = [(56 + i, yc + amp * math.sin((i / 44) * 2 * math.pi)) for i in range(0, 45, 3)]
        d.line(pts, fill="white", width=w, joint="curve")
    d.text((124, 44), "Briz", font=font(FONT_BOLD, 48), fill="white")
    d.text((W - 48, 58), clip(game, 34), font=font(FONT, 30), fill=(200, 210, 220), anchor="ra")
    # счёт и звание
    d.text((48, 150), clip(score, 18), font=font(FONT_BOLD, 96), fill="white")
    d.text((52, 268), clip(rank, 34), font=font(FONT_BOLD, 38), fill=accent)
    # сетка квадратиков справа
    if rows:
        n = max(len(r) for r in rows)
        size = min(52, int(380 / max(n, 1)) - 8, int(300 / len(rows)) - 8)
        x0, y0 = W - 48 - n * (size + 8) + 8, 140
        for ri, row in enumerate(rows):
            for ci, ch in enumerate(row):
                x, y = x0 + ci * (size + 8), y0 + ri * (size + 8)
                d.rounded_rectangle([x, y, x + size, y + size], 9, fill=COLORS[ch])
    # призыв
    d.rounded_rectangle([48, 380, 420, 448], 18, fill=accent)
    d.text((234, 414), "Сыграй и побей!", font=font(FONT_BOLD, 32), fill=(20, 33, 43), anchor="mm")
    name = f"{uuid.uuid4().hex}.jpg"  # Telegram принимает фото в таком сообщении только в JPEG
    img.save(CARDS / name, "JPEG", quality=88)
    return name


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
    accent = body.get("accent")
    accent = accent if isinstance(accent, str) else ""
    try:
        accent = tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5)) if len(accent) == 7 and accent[0] == "#" else (57, 139, 255)
    except ValueError:
        accent = (57, 139, 255)
    game, score, rank = clip(body.get("game"), 40), clip(body.get("score"), 20), clip(body.get("rank"), 40)
    caption = clip(body.get("caption"), 300)

    async with render_slots:
        name = await asyncio.to_thread(draw_card, game, score, rank, rows, accent)
    photo = f"{PUBLIC_URL}/cards/{name}"
    result = await tg("savePreparedInlineMessage", {
        "user_id": user["id"],
        "result": {
            "type": "photo", "id": name[:32], "photo_url": photo, "thumbnail_url": photo,
            "caption": caption,
            "reply_markup": {"inline_keyboard": [[{"text": "🎮 Играть в Briz", "url": APP_LINK}]]},
        },
        "allow_user_chats": True, "allow_bot_chats": True, "allow_group_chats": True, "allow_channel_chats": True,
    })
    if not result:
        (CARDS / name).unlink(missing_ok=True)
        return reply(request, {"error": "telegram"}, 502)
    return reply(request, {"id": result["id"]})


async def health(request):
    return web.Response(text="ok")


# ---------- Бот ----------
session = None


async def tg(method, payload):
    try:
        async with session.post(API + method, json=payload) as r:
            data = await r.json(content_type=None)
            if not data.get("ok"):
                log.warning("%s: %s", method, data.get("description"))
                return None
            return data["result"]
    except Exception as e:  # сеть Telegram недоступна — не роняем сервер
        log.warning("%s failed: %s", method, type(e).__name__)  # без текста ошибки: в нём бывает URL с токеном
        return None


WELCOME = ("👋 Привет! Это <b>Briz</b> — ежедневные мини-игры.\n\n"
           "🧠 Викторина, 🔤 Слово дня и 🎬 Эмодзи-кино — каждый день новые.\n"
           "🕹️ В аркаде — играй сколько хочешь.\n\n"
           "Жми кнопку и погнали!")


async def bot_loop():
    offset = 0
    while True:
        updates = await tg("getUpdates", {"offset": offset, "timeout": 50, "allowed_updates": ["message"]})
        if updates is None:
            await asyncio.sleep(5)
            continue
        for u in updates:
            offset = u["update_id"] + 1
            msg = u.get("message") or {}
            text = msg.get("text", "")
            if msg.get("chat", {}).get("type") == "private" and text.split(" ")[0] in ("/start", "/play", "/help"):
                await tg("sendMessage", {
                    "chat_id": msg["chat"]["id"], "text": WELCOME, "parse_mode": "HTML",
                    "reply_markup": {"inline_keyboard": [[{"text": "🎮 Играть", "web_app": {"url": WEBAPP_URL}}]]},
                })


async def cleanup_cards():
    while True:  # картинки старше 3 дней удаляем
        cutoff = time.time() - 3 * 86400
        for f in CARDS.iterdir():
            if f.stat().st_mtime < cutoff:
                f.unlink(missing_ok=True)
        now = time.time()
        for uid in [u for u, hits in share_hits.items() if all(now - t > 3600 for t in hits)]:
            del share_hits[uid]
        await asyncio.sleep(3600)


async def on_start(app):
    global session
    session = ClientSession(timeout=ClientTimeout(total=70))
    app["tasks"] = [asyncio.create_task(bot_loop()), asyncio.create_task(cleanup_cards())]


async def on_stop(app):
    for t in app["tasks"]:
        t.cancel()
    await session.close()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    app = web.Application(client_max_size=256 * 1024)
    app.router.add_post("/api/state", api_state)
    app.router.add_post("/api/share", api_share)
    app.router.add_route("OPTIONS", "/api/{tail:.*}", options)
    app.router.add_static("/cards", CARDS)
    app.router.add_get("/health", health)
    app.on_startup.append(on_start)
    app.on_cleanup.append(on_stop)
    web.run_app(app, host="127.0.0.1", port=PORT, access_log=None)


if __name__ == "__main__":
    main()
