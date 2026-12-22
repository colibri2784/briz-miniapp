"""Покупки за Telegram Stars (рамки). Сервер — единственный источник правды о том, что оплачено:
ключи frame:<id> для платных рамок клиент сам добавить не может — они берутся только из таблицы purchases."""
import asyncio
import json
import re
import time

# рамка → цена в звёздах. Цену меняем только здесь (клиент показывает то, что пришлёт сервер).
STAR_FRAMES = {"stars": 50, "chess": 50, "comic": 75, "plane": 75, "hero": 100}
NAMES = {"stars": ("Звёздная", "Starry"), "chess": ("Шахматист", "Chess master"), "comic": ("Комикс", "Comic"),
         "plane": ("Бумажный самолётик", "Paper plane"), "hero": ("Супергерой", "Superhero")}
PAYLOAD_RE = re.compile(r"\Afr:([a-z]{1,16}):([0-9]{1,15})\Z")
pending = {}  # (uid, item) → время одобренного pre_checkout: второй счёт за то же не пропускаем, пока не придёт оплата

db = tg = hub = log = None
admin_ids = set()


def setup(_db, _tg, _hub, _admin_ids, _log):
    global db, tg, hub, admin_ids, log
    db, tg, hub, admin_ids, log = _db, _tg, _hub, _admin_ids, _log
    db.execute("""CREATE TABLE IF NOT EXISTS purchases (charge_id TEXT PRIMARY KEY, uid INTEGER, item TEXT, stars INTEGER,
                  ts INTEGER, refunded INTEGER DEFAULT 0)""")
    db.execute("CREATE INDEX IF NOT EXISTS purchases_uid ON purchases (uid)")
    db.commit()


def paid(uid):
    """Оплаченные ключи игрока: {'frame:hero', ...} (возвраты не считаются)."""
    return {r[0] for r in db.execute("SELECT item FROM purchases WHERE uid = ? AND refunded = 0", (uid,))}


def is_star_key(key):
    return isinstance(key, str) and key.startswith("frame:") and key[6:] in STAR_FRAMES


def fix_owned(uid, owned):
    """Убрать платные ключи, которых нет в purchases, и добавить оплаченные."""
    have = paid(uid)
    out = [x for x in owned if isinstance(x, str) and (not is_star_key(x) or x in have)]
    return list(dict.fromkeys(sorted(have) + out))[:300]  # оплаченное — первым, чтобы не обрезалось лимитом


def _ru(lang):
    return (lang or "")[:2] in ("ru", "uk", "be", "kk", "uz", "ky", "tg")


async def invoice(uid, msg, lang):
    """Ссылка на оплату рамки (открывается в приложении через openInvoice)."""
    item = msg.get("item")
    if not isinstance(item, str) or item not in STAR_FRAMES:
        return {"t": "star_err", "e": "item"}
    if f"frame:{item}" in paid(uid):
        return {"t": "star_owned", "key": f"frame:{item}"}
    ru = _ru(lang)
    title = ("Рамка «%s»" if ru else "Frame “%s”") % NAMES[item][0 if ru else 1]
    url = await tg("createInvoiceLink", {
        "title": title[:32], "description": ("Анимированная рамка для аватарки в Briz." if ru else "Animated avatar frame in Briz."),
        "payload": f"fr:{item}:{uid}", "currency": "XTR", "prices": [{"label": title[:32], "amount": STAR_FRAMES[item]}],
    }, timeout=10)
    if not isinstance(url, str):
        return {"t": "star_err", "item": item, "e": "tg"}
    return {"t": "star_invoice", "item": item, "url": url}


def _safe(fn):
    """Ошибка в обработчике оплаты не должна останавливать цикл бота."""
    async def w(*a):
        try:
            return await fn(*a)
        except Exception as e:
            log.warning("stars %s: %s", fn.__name__, type(e).__name__)
            return True
    w.__name__ = fn.__name__
    return w


def _notify_admins(text):
    for a in admin_ids:  # в фоне: не задерживаем ответ Telegram (на pre_checkout у нас 10 секунд)
        asyncio.ensure_future(tg("sendMessage", {"chat_id": a, "text": text}, timeout=8))


async def on_pre_checkout(q):
    """True — если это наш платёж (ответ отправлен)."""
    m = PAYLOAD_RE.match(str(q.get("invoice_payload") or ""))
    if not m or not q.get("id"):
        return False
    try:
        item, uid = m.group(1), int(m.group(2))
        who = (q.get("from") or {}).get("id")
        now = time.time()
        busy = now - pending.get((uid, item), 0) < 120
        ok = (item in STAR_FRAMES and q.get("currency") == "XTR" and q.get("total_amount") == STAR_FRAMES[item]
              and who == uid and f"frame:{item}" not in paid(uid) and not busy)
    except Exception as e:  # не роняем цикл бота
        log.warning("stars pre_checkout: %s", type(e).__name__)
        ok = False
    payload = {"pre_checkout_query_id": q["id"], "ok": ok, **({} if ok else {"error_message": "Эта покупка недоступна / This purchase is unavailable"})}
    if await tg("answerPreCheckoutQuery", payload, timeout=5) is None:
        await tg("answerPreCheckoutQuery", payload, timeout=4)  # одна повторная попытка
    if ok:
        pending[(uid, item)] = now
    return True


@_safe
async def on_refund(msg):
    """Telegram сообщил о возврате звёзд — рамку забираем."""
    r = msg.get("refunded_payment") or {}
    charge = str(r.get("telegram_payment_charge_id") or "")[:128]
    if not charge:
        return
    row = db.execute("SELECT uid, item FROM purchases WHERE charge_id = ? AND refunded = 0", (charge,)).fetchone()
    if not row:
        return
    db.execute("UPDATE purchases SET refunded = 1 WHERE charge_id = ?", (charge,))
    st_row = db.execute("SELECT state FROM users WHERE id = ?", (row[0],)).fetchone()
    try:
        st = json.loads(st_row[0]) if st_row and st_row[0] else None
    except ValueError:
        st = None
    if isinstance(st, dict):
        st["owned"] = fix_owned(row[0], st.get("owned") if isinstance(st.get("owned"), list) else [])
        if st.get("frame") == row[1][6:]:
            st["frame"] = "breeze"
        db.execute("UPDATE users SET state = ?, rev = rev + 1 WHERE id = ?", (json.dumps(st, ensure_ascii=False), row[0]))
    db.commit()
    log.info("stars: refund %s %s", row[0], row[1])
    _notify_admins(f"↩️ Возврат: {row[1]} у id {row[0]}")


@_safe
async def on_payment(msg):
    """True — если это оплата рамки (записали покупку и выдали рамку)."""
    p = msg.get("successful_payment") or {}
    m = PAYLOAD_RE.match(str(p.get("invoice_payload") or ""))
    if not m:
        return False
    item, uid = m.group(1), int(m.group(2))
    pending.pop((uid, item), None)
    charge = str(p.get("telegram_payment_charge_id") or "")[:128]
    amount = p.get("total_amount")
    if (not charge or (msg.get("from") or {}).get("id") != uid or item not in STAR_FRAMES or p.get("currency") != "XTR"
            or not isinstance(amount, int) or amount < STAR_FRAMES[item]):
        log.warning("stars: odd payment uid=%s item=%s amount=%s cur=%s", uid, item, amount, p.get("currency"))
        _notify_admins(f"⚠️ Странная оплата: {item} от id {uid}, сумма {amount} {p.get('currency')}. Рамка не выдана — проверь вручную.")
        return True
    cur = db.execute("INSERT OR IGNORE INTO purchases (charge_id, uid, item, stars, ts) VALUES (?, ?, ?, ?, ?)",
                     (charge, uid, f"frame:{item}", amount, int(time.time())))
    if cur.rowcount == 0:  # этот платёж уже учтён (повтор события)
        return True
    # сразу дописать в сохранённый прогресс, чтобы рамка была на всех устройствах
    row = db.execute("SELECT state, rev FROM users WHERE id = ?", (uid,)).fetchone()
    if row and row[0]:
        try:
            st = json.loads(row[0])
            if isinstance(st, dict):
                st["owned"] = fix_owned(uid, st.get("owned") if isinstance(st.get("owned"), list) else [])
                db.execute("UPDATE users SET state = ?, rev = rev + 1 WHERE id = ?", (json.dumps(st, ensure_ascii=False), uid))
        except ValueError:
            pass
    db.commit()
    log.info("stars: %s bought %s for %s", uid, item, p.get("total_amount"))
    hub.send(hub.conns.get(uid), {"t": "star_paid", "key": f"frame:{item}"})
    name = (msg.get("from") or {}).get("first_name", "")
    _notify_admins(f"💰 Покупка: рамка «{NAMES[item][0]}» за {amount} ⭐ — {name} (id {uid})")
    return True
