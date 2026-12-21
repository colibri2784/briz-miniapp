"""«Викторина про меня»: автор отвечает на 10 вопросов о себе (из банка aboutq.js), друзья угадывают его ответы.

Ответы автора хранятся только на сервере и показываются игроку после того, как он ответил. Свой текст нельзя —
только вопросы из банка (нечего модерировать). Один игрок проходит чужую викторину один раз.
Сообщения (WebSocket): aq_new, aq_mine, aq_get, aq_answer.
"""
import asyncio
import json
import re
import secrets
import sqlite3
import time

N_Q = 10
MAX_TID = 40  # сколько вопросов в банке aboutq.js (увеличить, когда добавишь новые)
CODE_ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
# свои вопросы: без мата, ссылок и упоминаний (их видят только те, кому автор отправил ссылку, но спам не нужен)
BAD_RE = re.compile(r"(ху[йяеёию]|пизд|п[еи]зд|(^|[^а-яё])[её]б[аеиуоыя]|[её]бл|бля|сук[аиу]|мудак|залуп|дроч|пид[оа]р|гандон|шлюх|"
                    r"fuck|shit|cunt|dick|bitch|nigg|fag|whore|slut|porn|порн|https?:|www\.|t\.me|@\w|\.(com|ru|org|net)\b)", re.I)


def clean_text(v, lo, hi):
    if not isinstance(v, str):
        return None
    v = " ".join(v.split())
    return v if lo <= len(v) <= hi and not BAD_RE.search(v) else None
S = {}


def setup(db, notify):
    """notify(owner_id, text, code) — бот пишет автору, когда кто-то прошёл его викторину (если можно писать)."""
    S.update(db=db, notify=notify)
    db.execute("""CREATE TABLE IF NOT EXISTS about_quiz (code TEXT PRIMARY KEY, owner INTEGER, lang TEXT, qs TEXT, created INTEGER, active INTEGER DEFAULT 1)""")
    db.execute("CREATE INDEX IF NOT EXISTS about_quiz_owner ON about_quiz (owner, active)")
    db.execute("""CREATE TABLE IF NOT EXISTS about_result (code TEXT, uid INTEGER, name TEXT, score INTEGER, picks TEXT, ts INTEGER,
                  PRIMARY KEY (code, uid))""")
    db.commit()


async def _notify(*a):
    try:
        await S["notify"](*a)
    except Exception:
        pass


def _name(uid):
    r = S["db"].execute("SELECT COALESCE(nick, first_name) FROM users WHERE id = ?", (uid,)).fetchone()
    return (r[0] if r and r[0] else "Игрок")[:24]


def _top(code, limit=20):
    return [{"id": u, "name": n, "score": s} for u, n, s in S["db"].execute(
        "SELECT uid, name, score FROM about_result WHERE code = ? ORDER BY score DESC, ts ASC LIMIT ?", (code, limit))]


def _mine(uid):
    db = S["db"]
    r = db.execute("SELECT code, lang, qs, created FROM about_quiz WHERE owner = ? AND active = 1 ORDER BY created DESC LIMIT 1", (uid,)).fetchone()
    if not r:
        return {"t": "aq_mine", "quiz": None, "results": []}
    return {"t": "aq_mine", "quiz": {"code": r[0], "lang": r[1], "qs": json.loads(r[2]), "created": r[3]}, "results": _top(r[0], 100)}


async def handle(uid, name, msg):
    db = S["db"]
    t = msg.get("t")
    if t == "aq_mine":
        return _mine(uid)
    if t == "aq_new":
        qs, lang = msg.get("qs"), msg.get("lang")
        if lang not in ("ru", "en") or not isinstance(qs, list) or len(qs) != N_Q:
            return {"t": "error", "code": "aq_bad"}
        clean, seen = [], set()
        for x in qs:
            if isinstance(x, list) and len(x) == 4 and x[0] == -1:  # свой вопрос: [-1, ответ, текст, [варианты]]
                q, opts = clean_text(x[2], 3, 120), x[3]
                if not q or not isinstance(opts, list) or not 2 <= len(opts) <= 4:
                    return {"t": "error", "code": "aq_text"}
                opts = [clean_text(o, 1, 40) for o in opts]
                if not all(opts) or len({o.lower() for o in opts}) != len(opts) or not (isinstance(x[1], int) and 0 <= x[1] < len(opts)):
                    return {"t": "error", "code": "aq_text"}
                clean.append([-1, x[1], q, opts])
                continue
            if not (isinstance(x, list) and len(x) == 2 and all(isinstance(v, int) and not isinstance(v, bool) for v in x)
                    and 0 <= x[0] < MAX_TID and 0 <= x[1] < 4 and x[0] not in seen):
                return {"t": "error", "code": "aq_bad"}
            seen.add(x[0])
            clean.append([x[0], x[1]])
        recent = db.execute("SELECT COUNT(*) FROM about_quiz WHERE owner = ? AND created > ?", (uid, int(time.time()) - 86400)).fetchone()[0]
        if recent >= 10:  # не больше 10 новых викторин в сутки
            return {"t": "error", "code": "aq_limit"}
        for _ in range(20):  # код уникальный: при совпадении — другой
            code = "".join(secrets.choice(CODE_ABC) for _ in range(6))
            if not db.execute("SELECT 1 FROM about_quiz WHERE code = ?", (code,)).fetchone():
                break
        try:
            db.execute("UPDATE about_quiz SET active = 0 WHERE owner = ?", (uid,))
            db.execute("INSERT INTO about_quiz (code, owner, lang, qs, created) VALUES (?, ?, ?, ?, ?)",
                       (code, uid, lang, json.dumps(clean), int(time.time())))
            db.commit()
        except sqlite3.Error:
            db.rollback()
            return {"t": "error", "code": "aq_bad"}
        return _mine(uid)
    code = str(msg.get("code") or "").upper()[:8]
    row = db.execute("SELECT owner, lang, qs, active FROM about_quiz WHERE code = ?", (code,)).fetchone()
    if not row:
        return {"t": "aq_quiz", "code": code, "missing": True}
    owner, lang, qs, active = row[0], row[1], json.loads(row[2]), row[3]
    played = db.execute("SELECT score, picks FROM about_result WHERE code = ? AND uid = ?", (code, uid)).fetchone()
    base = {"code": code, "owner": {"id": owner, "name": _name(owner)}, "lang": lang, "ids": [q[0] if q[0] >= 0 else {"q": q[2], "o": q[3]} for q in qs], "mine": owner == uid, "old": not active}
    if t == "aq_get":
        if played or owner == uid:
            return dict(base, t="aq_quiz", answers=[q[1] for q in qs], played={"score": played[0], "picks": json.loads(played[1])} if played else None,
                        top=_top(code))
        return dict(base, t="aq_quiz", played=None)
    if t == "aq_answer":
        if owner == uid:
            return {"t": "error", "code": "aq_own"}
        if not played:
            picks = msg.get("picks")
            if not (isinstance(picks, list) and len(picks) == len(qs) and all(isinstance(p, int) and not isinstance(p, bool) and 0 <= p < 4 for p in picks)):
                return {"t": "error", "code": "aq_bad"}
            score = sum(1 for p, q in zip(picks, qs) if p == q[1])
            db.execute("INSERT OR IGNORE INTO about_result (code, uid, name, score, picks, ts) VALUES (?, ?, ?, ?, ?, ?)",
                       (code, uid, (name or "Игрок")[:24], score, json.dumps(picks), int(time.time())))
            db.commit()
            played = (score, json.dumps(picks))
            asyncio.ensure_future(_notify(owner, name, score, len(qs), code))  # ответ игроку не ждёт Telegram
        return dict(base, t="aq_quiz", answers=[q[1] for q in qs], played={"score": played[0], "picks": json.loads(played[1])}, top=_top(code))
    return None
