"""Админка Briz: журнал событий игроков + веб-панель (обзор, игры, пользователи, лента, комнаты, SQL).

Вход: организатор пишет боту /admin (или жмёт «Админка» в профиле) → одноразовая ссылка на 10 минут →
cookie на 30 дней (подписана HMAC от токена бота, HttpOnly, SameSite=Strict). Пускаем только ADMIN_IDS.
SQL-вкладка — отдельное соединение только для чтения, разрешены лишь SELECT (ATTACH, PRAGMA и запись запрещены).
"""
import asyncio
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from pathlib import Path

from aiohttp import web

HERE = Path(__file__).resolve().parent
COOKIE = "briz_adm"
SESSION_SEC = 30 * 86400
MSK = 3 * 3600
EV_SERVER = {"open", "room", "rcreate", "rjoin", "rstart", "rquit", "rleave", "rclose", "again", "replay", "invite", "trainer", "trainer_end", "trainer_off"}  # пишет только сервер
EV_RE = EV_SERVER | {"view", "end", "share", "buy", "link", "tap", "click", "leave", "hide", "show", "prompt", "input", "err"}
EV_DAY_CAP = 3000  # событий от одного игрока в день — больше не пишем (защита базы)

S = {}  # db, hub, admins, secret, db_path
_tokens = {}  # одноразовые ссылки: token -> (uid, срок)
_ev_count = {}  # (uid, день) -> сколько событий записали


def setup(db, db_path, hub, admin_ids, bot_token):
    S.update(db=db, db_path=str(db_path), hub=hub, admins=admin_ids,
             secret=hmac.new(bot_token.encode(), b"briz-admin-session-v1", hashlib.sha256).digest())
    db.execute("""CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, uid INTEGER,
                  ev TEXT, game TEXT, val TEXT)""")
    db.execute("CREATE INDEX IF NOT EXISTS events_ts ON events (ts)")
    db.execute("CREATE INDEX IF NOT EXISTS events_uid ON events (uid, ts)")
    db.execute("CREATE TABLE IF NOT EXISTS ad_links (code TEXT PRIMARY KEY, label TEXT, created INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS gifts (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, uid INTEGER, by INTEGER, stars INTEGER, ok INTEGER, text TEXT)")
    for col, decl in (("platform", "TEXT"), ("app_ver", "INTEGER"), ("src", "TEXT"), ("play_sec", "INTEGER DEFAULT 0")):
        if col not in [c[1] for c in db.execute("PRAGMA table_info(users)")]:
            db.execute(f"ALTER TABLE users ADD COLUMN {col} {decl}")
    for col in ("gift_id", "emoji"):  # какой подарок выбрали (раньше всегда был мишка)
        if col not in [c[1] for c in db.execute("PRAGMA table_info(gifts)")]:
            db.execute(f"ALTER TABLE gifts ADD COLUMN {col} TEXT")
    db.commit()


# ---------- время в игре ----------
PLAY_TICK = 60


async def play_time_loop():
    """Раз в минуту +60 сек всем, у кого приложение открыто и не свёрнуто."""
    while True:
        await asyncio.sleep(PLAY_TICK)
        try:
            hub = S["hub"]
            ids = [(PLAY_TICK, u) for u in list(hub.conns) if u not in hub.hidden]
            if ids:
                S["db"].executemany("UPDATE users SET play_sec = COALESCE(play_sec, 0) + ? WHERE id = ?", ids)
                S["db"].commit()
        except Exception:  # noqa: BLE001 — счётчик не должен ронять сервер
            pass


# ---------- журнал событий ----------
def track(uid, ev, game=None, val=None):
    if ev not in EV_RE or not uid:
        return
    day = int((time.time() + MSK) // 86400)
    k = (uid, day)
    n = _ev_count.get(k, 0)
    if n >= EV_DAY_CAP:
        return
    if len(_ev_count) > 50000:
        _ev_count.clear()
    _ev_count[k] = n + 1
    g = str(game)[:24] if game is not None else None
    v = json.dumps(val, ensure_ascii=False)[:200] if val is not None and not isinstance(val, str) else (val[:200] if val else None)
    S["db"].execute("INSERT INTO events (ts, uid, ev, game, val) VALUES (?, ?, ?, ?, ?)", (int(time.time()), uid, ev, g, v))


def on_client_event(uid, msg, commit=True):
    """Событие из приложения: {t:'ev', e:'view'|'end'|'share'|..., g:'word', v:{...}}."""
    e = msg.get("e")
    g = msg.get("g")
    if not isinstance(e, str) or e not in EV_RE or e in EV_SERVER:
        return
    if g is not None and not (isinstance(g, str) and g.replace("_", "").isalnum()):
        return
    v = msg.get("v")
    if v is not None and not isinstance(v, (dict, str, int, float)):
        v = None
    track(uid, e, g, v)
    if commit:
        S["db"].commit()


SRC_RE = __import__("re").compile(r"^(s_[A-Za-z0-9_-]{1,40}|friend|room|aq)$")


def note_open(uid, platform, ver, src=None):
    """Вход в приложение. src — откуда пришёл: рекламная ссылка s_КОД или приглашение (friend/room/aq).
    Источник игрока запоминаем один раз — для новых (первые 10 минут после регистрации)."""
    pf = str(platform or "")[:16] if isinstance(platform, str) else ""
    av = ver if isinstance(ver, int) and not isinstance(ver, bool) and 0 <= ver < 10000 else None
    S["db"].execute("UPDATE users SET platform = ?, app_ver = ? WHERE id = ?", (pf, av, uid))
    track(uid, "open", None, pf or None)
    if isinstance(src, str) and SRC_RE.match(src):
        track(uid, "link", src)
        S["db"].execute("UPDATE users SET src = ? WHERE id = ? AND src IS NULL AND created_at >= ?", (src, uid, int(time.time()) - 600))


def wrap_win(on_win):
    """Партия в комнате закончилась — событие «room» каждому участнику."""
    def f(winner, mode, participants, **kw):
        for uid, _, _ in participants:
            track(uid, "room", mode, {"win": uid == winner, "n": len(participants)})
        return on_win(winner, mode, participants, **kw)
    return f


def cleanup_old():
    S["db"].execute("DELETE FROM events WHERE ts < ?", (int(time.time()) - 180 * 86400,))
    S["db"].commit()


# ---------- вход ----------
def make_link_token(uid):
    now = time.time()
    for t, (_, exp) in list(_tokens.items()):
        if exp < now:
            _tokens.pop(t, None)
    t = secrets.token_urlsafe(24)
    _tokens[t] = (uid, now + 600)
    return t


def _sign(uid, exp):
    return hmac.new(S["secret"], f"{uid}.{exp}".encode(), hashlib.sha256).hexdigest()


def _session(request):
    raw = request.cookies.get(COOKIE, "")
    try:
        uid, exp, sig = raw.split(".")
        uid, exp = int(uid), int(exp)
    except ValueError:
        return None
    if exp < time.time() or uid not in S["admins"] or not hmac.compare_digest(sig, _sign(uid, exp)):
        return None
    return uid


def _need(request):
    uid = _session(request)
    if uid is None:
        raise web.HTTPUnauthorized(text='{"error":"auth"}', content_type="application/json")
    if request.method == "POST":  # защита от подделки запроса с чужого сайта
        origin = request.headers.get("Origin")
        if origin and origin.split("://", 1)[-1] != request.host:
            raise web.HTTPForbidden()
    return uid


async def page(request):
    resp = web.FileResponse(HERE / "admin.html")
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


async def login(request):
    t = request.query.get("t", "")
    item = _tokens.pop(t, None)
    if not item or item[1] < time.time() or item[0] not in S["admins"]:
        return web.Response(text="Ссылка устарела. Напиши боту /admin ещё раз.", content_type="text/plain", charset="utf-8", status=403)
    exp = int(time.time()) + SESSION_SEC
    resp = web.HTTPFound("/admin")
    resp.set_cookie(COOKIE, f"{item[0]}.{exp}.{_sign(item[0], exp)}", max_age=SESSION_SEC, httponly=True, secure=True,
                    samesite="Strict", path="/admin")
    raise resp


async def logout(request):
    _need(request)
    resp = web.json_response({"ok": True})
    resp.del_cookie(COOKIE, path="/admin")
    return resp


# ---------- данные ----------
def q(sql, args=()):
    return S["db"].execute(sql, args).fetchall()


def msk_day(ts):
    return int((ts + MSK) // 86400)


def day_label(d):
    return time.strftime("%d.%m", time.gmtime(d * 86400))


def active_by_day(since):
    """Активные игроки по дням: события + журнал Briz (до появления событий это единственный источник)."""
    days = {}
    for d, uid in q("SELECT (ts + ?) / 86400, uid FROM events WHERE ts >= ? GROUP BY 1, 2", (MSK, since)) + \
            q("SELECT (ts + ?) / 86400, uid FROM briz_log WHERE ts >= ? AND src != 'migrate' GROUP BY 1, 2", (MSK, since)):
        days.setdefault(int(d), set()).add(uid)
    return days


GAME_NAMES = {"word": "Слово дня", "worden": "Word of the day", "wordfree": "Слово без лимита", "quiz": "Викторина дня",
              "emoji": "Эмодзи дня", "emojifree": "Эмодзи-кино", "tquiz": "Викторина по темам", "lies": "Правда или ложь",
              "groups": "Четыре группы", "blitz": "Блиц", "solo": "Одиночные (Briz)", "bomb": "Бомба", "chain": "Цепочка",
              "chess": "Шахматы", "math": "Математика", "anagram": "Анаграммы", "type": "Гонка", "day": "Бонус дня"}


async def overview(request):
    _need(request)
    now = int(time.time())
    today = msk_day(now)
    since30 = (today - 29) * 86400 - MSK
    users = q("SELECT id, created_at, seen_at, can_write, notify, lang, country, platform FROM users")
    total = len(users)
    new1 = sum(1 for u in users if (u[1] or 0) >= now - 86400)
    new7 = sum(1 for u in users if (u[1] or 0) >= now - 7 * 86400)
    act = active_by_day(since30)
    seen = {u[0]: u[2] or 0 for u in users}
    a1 = {u for u, s in seen.items() if s >= now - 86400} | act.get(today, set())
    a7 = {u for u, s in seen.items() if s >= now - 7 * 86400} | set().union(*[act.get(d, set()) for d in range(today - 6, today + 1)])
    a30 = {u for u, s in seen.items() if s >= since30} | set().union(*act.values()) if act else {u for u, s in seen.items() if s >= since30}
    hub = S["hub"]
    online = len(hub.conns)
    in_rooms = sum(1 for r in hub.rooms.values() for p in r.players if p.id in hub.conns)
    # игры: события «end»/«room» + журнал Briz по источникам
    plays_ev = q("SELECT game, COUNT(*), COUNT(DISTINCT uid), SUM(ts >= ?), SUM(ts >= ?) FROM events WHERE ev IN ('end','room') AND game IS NOT NULL GROUP BY game",
                 (now - 86400, now - 7 * 86400))
    plays_briz = q("SELECT src, COUNT(DISTINCT uid || day), COUNT(DISTINCT uid), SUM(amount) FROM briz_log WHERE src NOT IN ('migrate') GROUP BY src")
    games = [{"id": g, "name": GAME_NAMES.get(g, g), "plays": n, "players": u, "d1": d1 or 0, "d7": d7 or 0} for g, n, u, d1, d7 in plays_ev]
    briz = [{"id": s, "name": GAME_NAMES.get(s, s), "days": n, "players": u, "briz": b or 0} for s, n, u, b in plays_briz]
    rooms_stats = [{"id": g, "name": GAME_NAMES.get(g, g), "games": n, "players": u} for g, n, u in
                   q("SELECT game, SUM(games), COUNT(DISTINCT user_id) FROM stats GROUP BY game ORDER BY 2 DESC")]
    # воронка
    played = {r[0] for r in q("SELECT DISTINCT uid FROM briz_log WHERE src != 'migrate'")} | \
             {r[0] for r in q("SELECT DISTINCT uid FROM events WHERE ev IN ('end','room')")} | \
             {r[0] for r in q("SELECT DISTINCT user_id FROM stats WHERE games > 0")}
    days_per = {}
    for uid, n in q("SELECT uid, COUNT(DISTINCT day) FROM briz_log WHERE src != 'migrate' GROUP BY uid"):
        days_per[uid] = n
    friends = {r[0] for r in q("SELECT from_id FROM friends WHERE status = 'ok'")}
    funnel = [("Открыли приложение", total), ("Сыграли хотя бы раз", len(played)),
              ("Играли 2+ дня", sum(1 for n in days_per.values() if n >= 2)),
              ("Играли 7+ дней", sum(1 for n in days_per.values() if n >= 7)),
              ("Добавили друга", len(friends)), ("Разрешили боту писать", sum(1 for u in users if u[3])),
              ("Включили напоминания", sum(1 for u in users if u[4]))]
    # удержание: из пришедших в день X — кто был активен в X+1 и X+7
    first = {}
    for uid, c in ((u[0], u[1]) for u in users if u[1]):
        first[uid] = msk_day(c)
    allact = active_by_day(0)
    r1 = [u for u, d in first.items() if d + 1 <= today]
    r7 = [u for u, d in first.items() if d + 7 <= today]
    ret1 = sum(1 for u in r1 if u in allact.get(first[u] + 1, set()))
    ret7 = sum(1 for u in r7 if any(u in allact.get(first[u] + k, set()) for k in range(7, 14)))
    # графики за 30 дней
    days = list(range(today - 29, today + 1))
    new_by = {}
    for u in users:
        if u[1]:
            new_by[msk_day(u[1])] = new_by.get(msk_day(u[1]), 0) + 1
    plays_by = {}
    for d, n in q("SELECT (ts + ?) / 86400, COUNT(*) FROM events WHERE ev IN ('end','room') AND ts >= ? GROUP BY 1", (MSK, since30)):
        plays_by[int(d)] = n
    for d, n in q("SELECT (ts + ?) / 86400, COUNT(DISTINCT uid || src) FROM briz_log WHERE ts >= ? AND src NOT IN ('migrate','day') GROUP BY 1", (MSK, since30)):
        plays_by[int(d)] = max(plays_by.get(int(d), 0), n)
    opens_by = {int(d): n for d, n in q("SELECT (ts + ?) / 86400, COUNT(*) FROM events WHERE ev = 'open' AND ts >= ? GROUP BY 1", (MSK, since30))}
    charts = {"labels": [day_label(d) for d in days],
              "new": [new_by.get(d, 0) for d in days], "dau": [len(act.get(d, set())) for d in days],
              "plays": [plays_by.get(d, 0) for d in days], "opens": [opens_by.get(d, 0) for d in days]}

    def top(idx):
        c = {}
        for u in users:
            c[u[idx] or "—"] = c.get(u[idx] or "—", 0) + 1
        return sorted(c.items(), key=lambda x: -x[1])[:12]

    return web.json_response({
        "now": now, "total": total, "new1": new1, "new7": new7, "a1": len(a1), "a7": len(a7), "a30": len(a30),
        "online": online, "in_rooms": in_rooms, "rooms": len(hub.rooms),
        "can_write": sum(1 for u in users if u[3]), "notify": sum(1 for u in users if u[4]),
        "ret1": [ret1, len(r1)], "ret7": [ret7, len(r7)],
        "briz_total": q("SELECT COALESCE(SUM(amount),0) FROM briz_log")[0][0],
        "events_since": (q("SELECT MIN(ts) FROM events")[0][0] or 0),
        "funnel": funnel, "charts": charts, "games": games, "briz": briz, "room_stats": rooms_stats,
        "langs": top(5), "countries": top(6), "platforms": top(7),
    })


async def users_list(request):
    _need(request)
    now = int(time.time())
    rows = q("""SELECT u.id, u.first_name, u.username, u.nick, u.lang, u.country, u.platform, u.created_at, u.seen_at,
                       u.cur_streak, u.best_streak, u.can_write, u.notify, u.app_ver,
                       (SELECT COALESCE(SUM(amount),0) FROM briz_log b WHERE b.uid = u.id),
                       (SELECT COUNT(DISTINCT day) FROM briz_log b WHERE b.uid = u.id AND src != 'migrate'),
                       (SELECT COUNT(*) FROM friends f WHERE f.from_id = u.id AND f.status = 'ok'),
                       (SELECT COUNT(*) FROM events e WHERE e.uid = u.id AND e.ev IN ('end','room') AND e.ts >= ?),
                       (SELECT COALESCE(SUM(games),0) FROM stats s WHERE s.user_id = u.id),
                       COALESCE(u.play_sec, 0)
                FROM users u ORDER BY COALESCE(u.seen_at, 0) DESC LIMIT 2000""", (now - 7 * 86400,))
    keys = ["id", "name", "username", "nick", "lang", "country", "platform", "created", "seen", "streak", "best", "can_write",
            "notify", "ver", "briz", "days", "friends", "plays7", "room_games", "play"]
    online = S["hub"].conns
    return web.json_response({"users": [dict(zip(keys, r), online=r[0] in online) for r in rows]})


async def user_detail(request):
    _need(request)
    try:
        uid = int(request.query.get("id", ""))
    except ValueError:
        raise web.HTTPBadRequest()
    cols = [c[1] for c in S["db"].execute("PRAGMA table_info(users)")]
    row = S["db"].execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if not row:
        raise web.HTTPNotFound()
    u = dict(zip(cols, row))
    st = u.pop("state", None)
    try:
        state = json.loads(st) if st else {}
    except ValueError:
        state = {}
    u["owned"] = state.get("owned", [])
    u["arcade"] = state.get("arcade", {})
    u["online"] = uid in S["hub"].conns
    return web.json_response({
        "user": u,
        "events": [dict(zip(["ts", "ev", "game", "val"], r)) for r in
                   q("SELECT ts, ev, game, val FROM events WHERE uid = ? ORDER BY id DESC LIMIT 300", (uid,))],
        "briz": [dict(zip(["day", "src", "n", "sum"], r)) for r in
                 q("SELECT day, src, COUNT(*), SUM(amount) FROM briz_log WHERE uid = ? GROUP BY day, src ORDER BY day DESC LIMIT 200", (uid,))],
        "stats": [dict(zip(["game", "games", "wins"], r)) for r in q("SELECT game, games, wins FROM stats WHERE user_id = ?", (uid,))],
        "ratings": [dict(zip(["game", "rating"], r)) for r in q("SELECT game, rating FROM ratings WHERE user_id = ?", (uid,))],
        "gifts": [dict(zip(["ts", "ok", "text", "stars", "emoji"], r)) for r in q("SELECT ts, ok, text, stars, emoji FROM gifts WHERE uid = ? ORDER BY id DESC LIMIT 20", (uid,))],
        "friends": [dict(zip(["id", "name"], r)) for r in
                    q("SELECT f.to_id, COALESCE(u.nick, u.first_name) FROM friends f LEFT JOIN users u ON u.id = f.to_id WHERE f.from_id = ? AND f.status = 'ok'", (uid,))],
        "play": _safe(lambda: [dict(zip(["ts", "mode", "kind", "data", "code"], r)) for r in
                               q("SELECT ts, mode, kind, data, code FROM play_log WHERE uid = ? ORDER BY id DESC LIMIT 200", (uid,))]),
        "drawn": _safe(lambda: q("SELECT COUNT(*) FROM drawings WHERE uid = ?", (uid,))[0][0]),
        "invitedBy": _safe(lambda: dict(zip(["id", "name"], q("SELECT i.id, COALESCE(i.nick, i.first_name) FROM users u JOIN users i ON i.id = u.invited_by WHERE u.id = ?", (uid,))[0]))),
        "invited": _safe(lambda: [dict(zip(["id", "name"], r)) for r in q("SELECT id, COALESCE(nick, first_name) FROM users WHERE invited_by = ? ORDER BY created_at DESC LIMIT 50", (uid,))]),
    })


def _safe(f):
    """Таблицы аналитики создаёт briz_server; если их ещё нет — просто пусто."""
    try:
        return f()
    except (sqlite3.Error, IndexError):
        return None


async def drawings(request):
    _need(request)
    try:
        uid = int(request.query.get("uid", ""))
    except ValueError:
        raise web.HTTPBadRequest()
    rows = _safe(lambda: q("SELECT ts, word, strokes, guessed FROM drawings WHERE uid = ? ORDER BY id DESC LIMIT 8", (uid,))) or []
    return web.json_response({"items": [{"ts": r[0], "word": r[1], "strokes": json.loads(r[2] or "[]"), "guessed": len(json.loads(r[3] or "[]"))} for r in rows]})


async def feed(request):
    _need(request)
    try:
        before = int(request.query.get("before", "0")) or 1 << 62
    except ValueError:
        before = 1 << 62
    ev = request.query.get("ev", "")
    args = [before]
    where = "e.id < ?"
    if ev in EV_RE:
        where += " AND e.ev = ?"
        args.append(ev)
    rows = q(f"""SELECT e.id, e.ts, e.uid, COALESCE(u.nick, u.first_name), u.username, e.ev, e.game, e.val
                 FROM events e LEFT JOIN users u ON u.id = e.uid WHERE {where} ORDER BY e.id DESC LIMIT 200""", args)
    return web.json_response({"items": [dict(zip(["id", "ts", "uid", "name", "username", "ev", "game", "val"], r)) for r in rows]})


async def rooms_now(request):
    _need(request)
    hub = S["hub"]
    out = []
    for code, r in hub.rooms.items():
        out.append({"code": code, "mode": r.mode, "name": GAME_NAMES.get(r.mode, r.mode), "state": r.state, "lang": getattr(r, "lang", ""),
                    "public": bool(getattr(r, "public", False)), "ranked": bool(getattr(r, "ranked", False)),
                    "players": [{"id": p.id, "name": p.name, "online": p.id in hub.conns} for p in r.players]})
    return web.json_response({"rooms": out, "online": len(hub.conns)})


# ---------- рекламные ссылки ----------
def _slug(label):
    tr = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя", ["a","b","v","g","d","e","e","zh","z","i","y","k","l","m","n","o","p","r","s","t","u","f","h","c","ch","sh","sch","","y","","e","yu","ya"]))
    out = "".join(tr.get(ch, ch) for ch in label.lower())
    out = __import__("re").sub(r"[^a-z0-9]+", "_", out).strip("_")[:24]
    return out or "link"


async def links(request):
    _need(request)
    now = int(time.time())
    rows = q("SELECT code, label, created FROM ad_links ORDER BY created DESC")
    auto = [("friend", "Приглашения в друзья", 0), ("room", "Приглашения в комнату", 0), ("aq", "Викторина про меня", 0)]
    out = []
    for code, label, created in [(f"s_{c}", l, t) for c, l, t in rows] + auto:
        opens, people = q("SELECT COUNT(*), COUNT(DISTINCT uid) FROM events WHERE ev = 'link' AND game = ?", (code,))[0]
        new = [r[0] for r in q("SELECT id FROM users WHERE src = ?", (code,))]
        played = ret = 0
        if new:
            ph = ",".join("?" * len(new))
            played = q(f"SELECT COUNT(DISTINCT uid) FROM (SELECT uid FROM briz_log WHERE uid IN ({ph}) AND src != 'migrate' UNION SELECT uid FROM events WHERE uid IN ({ph}) AND ev IN ('end','room'))", new + new)[0][0]
            for uid, created_u in q(f"SELECT id, created_at FROM users WHERE id IN ({ph})", new):
                d0 = (created_u + MSK) // 86400
                if q("SELECT 1 FROM events WHERE uid = ? AND (ts + ?) / 86400 > ? LIMIT 1", (uid, MSK, d0)):
                    ret += 1
        out.append({"code": code, "label": label, "created": created, "auto": code[:2] != "s_", "opens": opens, "people": people,
                    "new": len(new), "played": played, "returned": ret})
    return web.json_response({"links": out, "bot": S.get("bot_username", "brizgames_bot"), "app": S.get("app_name", "Briz")})


async def link_new(request):
    _need(request)
    try:
        body = await request.json()
    except ValueError:
        body = None
    label = " ".join(str((body or {}).get("label", "")).split())[:60] if isinstance(body, dict) else ""
    if not label:
        return web.json_response({"error": "Напиши название ссылки"}, status=400)
    base = _slug(label)
    code = base
    while q("SELECT 1 FROM ad_links WHERE code = ?", (code,)):
        code = f"{base}_{secrets.token_hex(2)}"
    S["db"].execute("INSERT INTO ad_links (code, label, created) VALUES (?, ?, ?)", (code, label, int(time.time())))
    S["db"].commit()
    return web.json_response({"ok": True, "code": "s_" + code})


async def link_del(request):
    _need(request)
    try:
        body = await request.json()
    except ValueError:
        body = None
    code = str((body or {}).get("code", "")) if isinstance(body, dict) else ""
    S["db"].execute("DELETE FROM ad_links WHERE code = ?", (code.removeprefix("s_"),))
    S["db"].commit()
    return web.json_response({"ok": True})


# ---------- SQL только для чтения ----------
_OK_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, getattr(sqlite3, "SQLITE_RECURSIVE", 33)}


def _auth(action, *_):
    return sqlite3.SQLITE_OK if action in _OK_ACTIONS else sqlite3.SQLITE_DENY


def _run_sql(sql):
    con = sqlite3.connect(f"file:{S['db_path']}?mode=ro", uri=True, timeout=2)
    try:
        con.set_authorizer(_auth)
        con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 5_000_000)  # randomblob(1e9) и т.п. не съедят память
        con.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 10_000)
        deadline = time.time() + 3
        con.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 10000)
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description or []]
        rows = cur.fetchmany(1000)
        return {"cols": cols, "rows": [[v if isinstance(v, (int, float)) or v is None else str(v)[:500] for v in r] for r in rows],
                "more": bool(cur.fetchone())}
    finally:
        con.close()


_sql_lock = asyncio.Lock()


async def sql(request):
    _need(request)
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        return web.json_response({"error": "Нужен JSON {q}"}, status=400)
    text = str(body.get("q", ""))[:5000].strip()
    if _sql_lock.locked():  # по одному запросу за раз
        return web.json_response({"error": "Подожди, предыдущий запрос ещё выполняется"}, status=429)
    if not text:
        return web.json_response({"error": "Пустой запрос"}, status=400)
    try:
        async with _sql_lock:
            return web.json_response(await asyncio.to_thread(_run_sql, text))
    except sqlite3.Error as e:
        return web.json_response({"error": str(e)[:300]}, status=400)


# ---------- подарки Telegram за звёзды бота ----------
# S["gift_info"]() -> (баланс, каталог), S["send_gift"](uid, text, gift_id), S["gift_thumb"](id), S["gift_by_id"](id) — задаёт briz_server
_gift_busy = set()


async def gift_info(request):
    _need(request)
    bal, cat = await S["gift_info"]()
    return web.json_response({"balance": bal, "gifts": cat})


async def gift_img(request):
    _need(request)
    gid = request.query.get("id", "")
    if not gid.isdigit() or len(gid) > 25:
        raise web.HTTPBadRequest()
    r = await S["gift_thumb"](gid)
    if not r:
        raise web.HTTPNotFound()
    return web.Response(body=r[0], content_type=r[1], headers={"Cache-Control": "private, max-age=86400"})


async def gift_send(request):
    admin_id = _need(request)
    if request.headers.get("Origin", "").split("://", 1)[-1] != request.host:  # тратит звёзды — только со страницы админки
        raise web.HTTPForbidden()
    try:
        body = await request.json()
        uid = int(body.get("id"))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest()
    gift = await S["gift_by_id"](str(body.get("gift") or ""))
    if not gift:
        return web.json_response({"error": "Этого подарка сейчас нет в Telegram — обнови страницу и выбери другой"}, status=400)
    text = " ".join(str(body.get("text") or "").split())[:120] or "Подарок от Briz 🎁"
    if not q("SELECT 1 FROM users WHERE id = ?", (uid,)):
        return web.json_response({"error": "Нет такого пользователя"}, status=404)
    if q("SELECT 1 FROM gifts WHERE uid = ? AND ok IN (2, 3)", (uid,)):
        return web.json_response({"error": "Подарок этому игроку уже ждёт — он получит его, как только разрешит боту писать"}, status=409)
    last = q("SELECT ts FROM gifts WHERE uid = ? AND ok = 1 ORDER BY id DESC LIMIT 1", (uid,))
    if last and time.time() - last[0][0] < 60:  # двойное нажатие не потратит звёзды дважды
        return web.json_response({"error": "Этому игроку только что отправили подарок — подожди минуту"}, status=429)
    if uid in _gift_busy:
        return web.json_response({"error": "Уже отправляется"}, status=429)
    _gift_busy.add(uid)
    try:
        res = await S["send_gift"](uid, text, gift["id"])
        ok = 2 if res == "pending" else int(bool(res))
        S["db"].execute("INSERT INTO gifts (ts, uid, by, stars, ok, text, gift_id, emoji) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (int(time.time()), uid, admin_id, gift["stars"], ok, text, gift["id"], gift["emoji"]))
        S["db"].commit()
        bal2, _ = await S["gift_info"]()
    finally:
        _gift_busy.discard(uid)
    if ok == 2:
        return web.json_response({"ok": True, "pending": True, "balance": bal2})
    if not ok:
        return web.json_response({"error": f"Telegram не отправил подарок. Скорее всего, у бота мало звёзд (баланс {bal2}, подарок стоит {gift['stars']}). Пополни: /topup в боте"}, status=400)
    return web.json_response({"ok": True, "balance": bal2})


# ---------- рейтинги и конкурсы ----------
BOARD_NAMES = {"briz": "Briz", "week": "Неделя", "streak": "Серия", "gw": "Розыгрыш", "rating_bomb": "Бомба", "rating_chess": "Шахматы"}


def _board_rows(board, limit=500):
    sql_ = S["top_query"](board)
    order = " ORDER BY v DESC, lt ASC" if board == "gw" else " ORDER BY v DESC"
    rows = q(f"SELECT t.*, u.username, u.created_at FROM ({sql_}) t JOIN users u ON u.id = t.id{order} LIMIT {int(limit)}")
    out = []
    for i, r in enumerate(rows):
        d = {"place": i + 1, "id": r[0], "name": r[1] or "Игрок", "v": r[3], "username": r[-2], "created": r[-1]}
        if board == "gw":
            d["lt"] = r[4]
        out.append(d)
    return out


async def boards(request):
    _need(request)
    board = request.query.get("board", "briz")
    if board not in S["top_boards"]:
        board = "briz"
    rows = _board_rows(board)
    return web.json_response({"board": board, "boards": [[b, BOARD_NAMES.get(b, b)] for b in S["top_boards"]], "rows": rows})


async def contests(request):
    _need(request)
    gw = S["gw"]
    top = _board_rows("gw", 10)
    subs = await asyncio.gather(*(S["gw_sub"](r["id"]) for r in top))
    for r, sub in zip(top, subs):
        r["sub"] = sub
        # откуда очки — для ручной проверки на накрутку
        sub = S["week_src"](f"day >= '{gw['from']}' AND day <= '{gw['to']}' AND ts < {int(gw['end'])}")
        r["src"] = [list(x) for x in q(f"SELECT src, SUM(amount), COUNT(DISTINCT day) FROM {sub} WHERE uid = ? GROUP BY src ORDER BY 2 DESC", (r["id"],))]
    total = q(f"SELECT COUNT(*) FROM ({S['top_query']('gw')})")[0][0]
    old = q("""SELECT c.id, c.title, c.prize, c.status, c.ends_at, c.winner, COALESCE(u.nick, u.first_name), u.username,
                      (SELECT COUNT(*) FROM contest_entries e WHERE e.contest_id = c.id)
               FROM contests c LEFT JOIN users u ON u.id = c.winner ORDER BY c.id DESC LIMIT 50""")
    return web.json_response({
        "gw": {"title": "Розыгрыш 2 NFT-подарков", "prizes": ["Xmas Stocking #206302", "Snake Box #159686"], "from": gw["from"], "to": gw["to"],
               "end": gw["end"], "channel": gw["channel"], "players": total, "top": top},
        "contests": [dict(zip(["id", "title", "prize", "status", "ends", "winner", "wname", "wuser", "entries"], r)) for r in old]})


def routes(app):
    app.router.add_get("/admin", page)
    app.router.add_get("/admin/login", login)
    app.router.add_post("/admin/api/logout", logout)
    app.router.add_get("/admin/api/overview", overview)
    app.router.add_get("/admin/api/users", users_list)
    app.router.add_get("/admin/api/user", user_detail)
    app.router.add_get("/admin/api/feed", feed)
    app.router.add_get("/admin/api/rooms", rooms_now)
    app.router.add_post("/admin/api/sql", sql)
    app.router.add_get("/admin/api/links", links)
    app.router.add_post("/admin/api/links/new", link_new)
    app.router.add_post("/admin/api/links/del", link_del)
    app.router.add_get("/admin/api/boards", boards)
    app.router.add_get("/admin/api/contests", contests)
    app.router.add_get("/admin/api/gift", gift_info)
    app.router.add_post("/admin/api/gift", gift_send)
    app.router.add_get("/admin/api/gift/img", gift_img)
    app.router.add_get("/admin/api/drawings", drawings)
