"""Поддержка Briz (@brizsupport_bot): игроки пишут боту, организатор отвечает из админки или через «Ответить» в боте.

- Сообщение игрока копируется всем админам (кто нажал Start в боте поддержки) с шапкой: кто это и что у него в Briz.
- Админ отвечает «Ответить» на это сообщение — ответ (текст, фото, что угодно) уходит игроку от имени бота.
- Всё складывается в обращения (тикеты): new → answered → progress → closed; доска — во вкладке «Поддержка» админки.
Работает, только если в .env задан SUPPORT_BOT_TOKEN.
"""
import asyncio
import logging
import os
import time

from aiohttp import ClientTimeout, web

log = logging.getLogger("support")
TOKEN = API = FILE_API = ""  # задаются в setup(): .env читается сервером уже после импорта модулей
STATUSES = ("new", "answered", "progress", "closed")
S = {}  # db, admins, session (функция), need (проверка входа в админку)
_flood = {}
FLOOD_MAX, FLOOD_SEC = 8, 60  # сообщений от игрока в минуту, которые пересылаем админам


def setup(db, admin_ids, get_session, need):
    global TOKEN, API, FILE_API
    TOKEN = os.environ.get("SUPPORT_BOT_TOKEN", "").strip()
    API, FILE_API = f"https://api.telegram.org/bot{TOKEN}/", f"https://api.telegram.org/file/bot{TOKEN}/"
    S.update(db=db, admins=admin_ids, session=get_session, need=need)
    db.execute("""CREATE TABLE IF NOT EXISTS support_tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, status TEXT,
                  name TEXT, username TEXT, created_at INTEGER, updated_at INTEGER, closed_at INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS support_msgs (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, ticket_id INTEGER,
                  dir TEXT, text TEXT, media TEXT, file_id TEXT, by_admin TEXT, at INTEGER, seen INTEGER DEFAULT 0)""")
    if "kind" not in [c[1] for c in db.execute("PRAGMA table_info(support_tickets)")]:
        db.execute("ALTER TABLE support_tickets ADD COLUMN kind TEXT DEFAULT 'help'")  # help — обращение, idea — идея
    db.execute("CREATE TABLE IF NOT EXISTS support_map (chat_id INTEGER, msg_id INTEGER, user_id INTEGER, PRIMARY KEY (chat_id, msg_id))")
    db.execute("CREATE INDEX IF NOT EXISTS support_msgs_t ON support_msgs (ticket_id)")
    db.commit()


def q(sql, args=()):
    return S["db"].execute(sql, args).fetchall()


async def call(method, payload):
    """Запрос к Bot API бота поддержки. Возвращает result или бросает RuntimeError с описанием от Telegram."""
    try:
        async with S["session"]().post(API + method, json=payload, timeout=ClientTimeout(total=60)) as r:
            data = await r.json(content_type=None)
    except Exception as e:  # noqa: BLE001 — без текста: в нём бывает URL с токеном
        raise RuntimeError(f"сеть: {type(e).__name__}") from None
    if not data.get("ok"):
        raise RuntimeError(str(data.get("description") or "ошибка Telegram"))
    return data["result"]


def esc(s):
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def remember(chat_id, msg_id, user_id):
    S["db"].execute("INSERT OR REPLACE INTO support_map (chat_id, msg_id, user_id) VALUES (?, ?, ?)", (chat_id, msg_id, user_id))
    S["db"].commit()


def media_of(m):
    if m.get("photo"):
        return "photo", m["photo"][-1]["file_id"]
    for kind in ("document", "video", "voice", "audio", "sticker", "animation", "video_note"):
        if m.get(kind):
            return kind, m[kind]["file_id"]
    return None, None


def open_ticket(user_id, create=True, who=None, kind=None):
    """Текущее (не закрытое) обращение игрока. kind задан (нажал кнопку) — ищем такого же вида, идея — всегда новая."""
    if kind != "idea":
        r = q("SELECT id FROM support_tickets WHERE user_id = ? AND status != 'closed'" + (" AND kind = 'help'" if kind else "")
              + " ORDER BY id DESC LIMIT 1", (user_id,))
        if r:
            return r[0][0]
    if not create:
        return None
    now = int(time.time())
    name, username = who or ("", "")
    cur = S["db"].execute("INSERT INTO support_tickets (user_id, status, name, username, created_at, updated_at, kind) VALUES (?, 'new', ?, ?, ?, ?, ?)",
                          (user_id, name, username, now, now, kind or "help"))
    return cur.lastrowid


def log_msg(user_id, direction, text, media=None, file_id=None, by=None, who=None, tid=None, kind=None):
    """Сообщение в обращение игрока; игрок написал → new (если мы не разбираемся), мы ответили → answered."""
    db, now = S["db"], int(time.time())
    tid = tid or open_ticket(user_id, who=who, kind=kind)
    db.execute("INSERT INTO support_msgs (user_id, ticket_id, dir, text, media, file_id, by_admin, at, seen) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
               (user_id, tid, direction, text, media, file_id, by, now, 1 if direction == "out" else 0))
    if direction == "out":
        db.execute("UPDATE support_msgs SET seen = 1 WHERE ticket_id = ? AND dir = 'in'", (tid,))
        db.execute("UPDATE support_tickets SET status = CASE WHEN status = 'new' THEN 'answered' ELSE status END, updated_at = ? WHERE id = ?", (now, tid))
    else:
        db.execute("UPDATE support_tickets SET status = CASE WHEN status = 'answered' THEN 'new' ELSE status END, updated_at = ? WHERE id = ?", (now, tid))
        if who:
            db.execute("UPDATE support_tickets SET name = ?, username = ? WHERE id = ?", (who[0], who[1], tid))
    db.commit()
    return tid


def briz_info(uid):
    r = q("SELECT briz, cur_streak, best_streak, created_at, seen_at, play_sec, platform FROM users WHERE id = ?", (uid,))
    if not r:
        return "В Briz не заходил"
    briz, cur, best, created, seen, play, pf = r[0]
    day = lambda ts: time.strftime("%d.%m", time.gmtime((ts or 0) + 3 * 3600)) if ts else "—"
    return (f"Briz {briz or 0} · серия {cur or 0} (лучшая {best or 0}) · в игре {round((play or 0) / 60)} мин · "
            f"с {day(created)}, был {day(seen)}" + (f" · {pf}" if pf else ""))


def too_fast(uid):
    t = time.time()
    if len(_flood) > 20000:
        _flood.clear()
    recent = [x for x in _flood.get(uid, []) if t - x < FLOOD_SEC] + [t]
    _flood[uid] = recent
    return len(recent) > FLOOD_MAX


WELCOME = ("👋 Поддержка Briz.\n\nЧто-то сломалось или непонятно — создай обращение, ответим здесь же.\n"
           "Придумал, как сделать Briz лучше, — предложи идею, мы читаем все.\n\nМы никогда не просим коды, пароли и доступ к аккаунту.")
MENU = {"inline_keyboard": [[{"text": "🆘 Создать обращение", "callback_data": "t_help"}], [{"text": "💡 Предложить идею", "callback_data": "t_idea"}]]}
ASK = {"t_help": "📝 Опиши проблему одним сообщением: что случилось, в какой игре, при необходимости — скриншот.",
       "t_idea": "💡 Напиши свою идею одним сообщением: новая игра, рамка, режим, что угодно. Можно со скриншотом или картинкой."}
_pending = {}  # uid -> "help" / "idea": какую кнопку нажал перед сообщением


async def on_message(m):
    fr, chat = m.get("from") or {}, (m.get("chat") or {})
    uid = fr.get("id")
    if not uid or chat.get("type") != "private":
        return
    text = m.get("text") or ""
    if uid in S["admins"]:
        reply = m.get("reply_to_message")
        if text.startswith("/start"):
            await call("sendMessage", {"chat_id": uid, "text": "Ты админ поддержки. Сюда приходят сообщения игроков — отвечай через «Ответить» "
                                                                 "(свайп влево по сообщению) или во вкладке «Поддержка» в админке."})
            return
        if not reply:
            await call("sendMessage", {"chat_id": uid, "text": "Чтобы ответить игроку, нажми «Ответить» на его сообщении."})
            return
        r = q("SELECT user_id FROM support_map WHERE chat_id = ? AND msg_id = ?", (uid, reply["message_id"]))
        if not r:
            await call("sendMessage", {"chat_id": uid, "text": "Не понял, кому это. Отвечай именно на сообщение игрока."})
            return
        to = r[0][0]
        try:
            await call("copyMessage", {"chat_id": to, "from_chat_id": uid, "message_id": m["message_id"]})
        except RuntimeError as e:
            await call("sendMessage", {"chat_id": uid, "text": f"❌ Не доставлено: {e}"})
            return
        media, fid = media_of(m)
        log_msg(to, "out", text or m.get("caption"), media, fid, by=fr.get("username") or fr.get("first_name"))
        await call("sendMessage", {"chat_id": uid, "text": "✅ Отправлено"})
        return
    if text.startswith("/start"):
        await call("sendMessage", {"chat_id": uid, "text": WELCOME, "reply_markup": MENU})
        return
    if too_fast(uid):
        if len(_flood[uid]) == FLOOD_MAX + 1:
            await call("sendMessage", {"chat_id": uid, "text": "Ты пишешь слишком часто. Подожди минуту — всё, что выше, мы уже получили."})
        return
    name = " ".join(x for x in (fr.get("first_name"), fr.get("last_name")) if x)
    kind = _pending.pop(uid, None)
    was_open = open_ticket(uid, create=False, kind=kind)
    media, fid = media_of(m)
    tid = log_msg(uid, "in", text or m.get("caption"), media, fid, who=(name, fr.get("username") or ""), kind=kind)
    idea = (q("SELECT kind FROM support_tickets WHERE id = ?", (tid,)) or [("help",)])[0][0] == "idea"
    head = (f"{'💡 Идея' if idea else '💬'} #{tid} <b>{esc(name) or 'Без имени'}</b>" + (f" @{esc(fr['username'])}" if fr.get("username") else "")
            + f" · <code>{uid}</code>\n{esc(briz_info(uid))}")
    delivered = 0
    for a in S["admins"]:
        try:
            h = await call("sendMessage", {"chat_id": a, "text": head, "parse_mode": "HTML"})
            remember(a, h["message_id"], uid)
            cp = await call("copyMessage", {"chat_id": a, "from_chat_id": uid, "message_id": m["message_id"]})
            remember(a, cp["message_id"], uid)
            delivered += 1
        except RuntimeError as e:
            log.warning("support → admin %s: %s", a, e)
    if not was_open:
        if idea:
            await call("sendMessage", {"chat_id": uid, "text": f"💡 Спасибо за идею! Записали её под номером #{tid} — мы читаем каждую. Можно дописать подробности."})
        else:
            await call("sendMessage", {"chat_id": uid, "text": f"✅ Обращение #{tid} создано. Ответим здесь в ближайшее время — можно дописать подробности или скриншот."
                                       if delivered else f"Обращение #{tid} создано. Ответим, как только сможем."})


async def loop():
    if not TOKEN:
        log.info("support bot off: no SUPPORT_BOT_TOKEN")
        return
    offset = 0
    while True:
        try:
            ups = await call("getUpdates", {"offset": offset, "timeout": 50, "allowed_updates": ["message", "callback_query"]})
        except RuntimeError as e:
            log.warning("support getUpdates: %s", e)
            await asyncio.sleep(10)
            continue
        for u in ups:
            offset = u["update_id"] + 1
            try:
                if u.get("message"):
                    await on_message(u["message"])
                elif u.get("callback_query"):
                    c = u["callback_query"]
                    await call("answerCallbackQuery", {"callback_query_id": c["id"]})
                    d = "t_help" if c.get("data") == "newticket" else c.get("data")
                    if d in ASK and c["from"]["id"] not in S["admins"]:
                        if len(_pending) > 20000:
                            _pending.clear()
                        _pending[c["from"]["id"]] = d[2:]
                        await call("sendMessage", {"chat_id": c["from"]["id"], "text": ASK[d]})
            except Exception as e:  # noqa: BLE001 — одно сообщение не должно останавливать бота
                log.warning("support update: %s", e)


# ---------- админка ----------
async def notify_status(t_user, tid, status):
    note = {"progress": f"🔎 Обращение #{tid} взято в работу. Разбираемся и напишем здесь, как только будет ответ.",
            "closed": f"✅ Обращение #{tid} закрыто.\n\nЕсли появится новый вопрос или идея — нажми кнопку ниже или просто напиши сюда."}.get(status)
    if note:
        payload = {"chat_id": t_user, "text": note}
        if status == "closed":
            payload["reply_markup"] = MENU
        try:
            await call("sendMessage", payload)
        except RuntimeError as e:
            log.warning("ticket note: %s", e)


async def api_list(request):
    S["need"](request)
    rows = q("""SELECT t.id, t.user_id, t.status, t.name, t.username, t.created_at, t.updated_at, t.kind,
                (SELECT COUNT(*) FROM support_msgs m WHERE m.ticket_id = t.id AND m.dir = 'in' AND m.seen = 0),
                (SELECT text FROM support_msgs m WHERE m.ticket_id = t.id ORDER BY id DESC LIMIT 1),
                (SELECT media FROM support_msgs m WHERE m.ticket_id = t.id ORDER BY id DESC LIMIT 1),
                (SELECT dir FROM support_msgs m WHERE m.ticket_id = t.id ORDER BY id DESC LIMIT 1)
                FROM support_tickets t ORDER BY (t.status = 'closed'), t.updated_at DESC LIMIT 500""")
    keys = ("id", "user_id", "status", "name", "username", "created_at", "updated_at", "kind", "unread", "last_text", "last_media", "last_dir")
    return web.json_response({"enabled": bool(TOKEN), "bot": "brizsupport_bot", "tickets": [dict(zip(keys, r)) for r in rows]})


def _int(v):
    v = str(v or "")
    return int(v) if v.isdigit() and len(v) <= 12 else 0


def _tid(request):
    return _int(request.query.get("id"))


async def api_ticket(request):
    S["need"](request)
    tid = _tid(request)
    t = q("SELECT id, user_id, status, name, username, created_at, updated_at, closed_at, kind FROM support_tickets WHERE id = ?", (tid,))
    if not t:
        return web.json_response({"error": "Нет такого обращения"}, status=404)
    t = dict(zip(("id", "user_id", "status", "name", "username", "created_at", "updated_at", "closed_at", "kind"), t[0]))
    msgs = [dict(zip(("id", "ticket_id", "dir", "text", "media", "by", "at"), r)) for r in
            q("SELECT id, ticket_id, dir, text, media, by_admin, at FROM support_msgs WHERE user_id = ? ORDER BY id DESC LIMIT 300", (t["user_id"],))][::-1]
    if request.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none"):  # прочитано — только со своей страницы
        S["db"].execute("UPDATE support_msgs SET seen = 1 WHERE ticket_id = ? AND dir = 'in'", (tid,))
        S["db"].commit()
    others = [dict(zip(("id", "status", "created_at"), r)) for r in
              q("SELECT id, status, created_at FROM support_tickets WHERE user_id = ? ORDER BY id DESC", (t["user_id"],))]
    return web.json_response({"ticket": t, "messages": msgs, "info": briz_info(t["user_id"]), "tickets": others})


async def _body(request):
    try:
        b = await request.json()
    except ValueError:
        b = None
    return b if isinstance(b, dict) else {}


async def api_status(request):
    S["need"](request)
    b = await _body(request)
    tid, status = _int(b.get("id")), b.get("status")
    t = q("SELECT user_id, status FROM support_tickets WHERE id = ?", (tid,))
    if not t or status not in STATUSES:
        return web.json_response({"error": "Нет такого обращения"}, status=400)
    uid, old = t[0]
    if status != "closed" and old == "closed":
        other = open_ticket(uid, create=False)
        if other and other != tid:
            return web.json_response({"error": f"У игрока уже открыто обращение #{other}"}, status=400)
    now = int(time.time())
    S["db"].execute("UPDATE support_tickets SET status = ?, updated_at = ?, closed_at = ? WHERE id = ?",
                    (status, now, now if status == "closed" else None, tid))
    S["db"].commit()
    if TOKEN and status != old:
        await notify_status(uid, tid, status)
    return web.json_response({"ok": True})


async def api_answer(request):
    admin_id = S["need"](request)
    b = await _body(request)
    tid, text = _int(b.get("id")), str(b.get("text") or "").strip()[:4000]
    t = q("SELECT user_id, status FROM support_tickets WHERE id = ?", (tid,))
    if not t:
        return web.json_response({"error": "Нет такого обращения"}, status=404)
    if not text:
        return web.json_response({"error": "Пустое сообщение"}, status=400)
    if not TOKEN:
        return web.json_response({"error": "Бот поддержки не подключён (нет SUPPORT_BOT_TOKEN)"}, status=400)
    uid, status = t[0]
    try:
        await call("sendMessage", {"chat_id": uid, "text": text})
    except RuntimeError as e:
        return web.json_response({"error": f"Не доставлено: {e}"}, status=400)
    if status == "closed" and not open_ticket(uid, create=False):  # ответ в закрытое (доставлен) — открываем его снова
        S["db"].execute("UPDATE support_tickets SET status = 'answered', closed_at = NULL WHERE id = ?", (tid,))
        S["db"].commit()
    log_msg(uid, "out", text, by="админка", tid=tid)
    for a in S["admins"] - {admin_id}:
        try:
            n = await call("sendMessage", {"chat_id": a, "text": f"↪️ Ответ из админки игроку <code>{uid}</code>:\n\n{esc(text)}", "parse_mode": "HTML"})
            remember(a, n["message_id"], uid)
        except RuntimeError:
            pass
    return web.json_response({"ok": True})


async def api_media(request):
    S["need"](request)
    r = q("SELECT media, file_id FROM support_msgs WHERE id = ?", (_tid(request),))
    if not r or r[0][0] not in ("photo", "sticker") or not r[0][1] or not TOKEN:
        raise web.HTTPNotFound()
    try:
        f = await call("getFile", {"file_id": r[0][1]})
        async with S["session"]().get(FILE_API + f["file_path"], timeout=ClientTimeout(total=30)) as resp:
            data = await resp.read()
    except Exception:  # noqa: BLE001
        raise web.HTTPNotFound() from None
    mime = "image/webp" if f["file_path"].endswith(".webp") else "image/jpeg"
    return web.Response(body=data, content_type=mime, headers={"Cache-Control": "private, max-age=86400"})


def routes(app):
    app.router.add_get("/admin/api/support", api_list)
    app.router.add_get("/admin/api/support/ticket", api_ticket)
    app.router.add_post("/admin/api/support/status", api_status)
    app.router.add_post("/admin/api/support/answer", api_answer)
    app.router.add_get("/admin/api/support/media", api_media)
