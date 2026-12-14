"""
Комнаты и мультиплеер Briz (WebSocket).

Режимы:
  bomb  — «Бомба»: назови существительное, в котором есть слог (например «ра»).
  chain — «Цепочка»: слово на последнюю букву предыдущего (ь, ъ, ы пропускаем).
Общие правила: у бомбы скрытый фитиль 12–25 сек, на каждый ход не меньше 4 сек.
Взорвалась у тебя — минус жизнь (всего 3). Последний живой побеждает.

Сервер — единственный судья: он проверяет очередь хода, время, словарь и повторы.
"""
import asyncio
import json
import random
import re
import secrets
import time
from collections import Counter

MAX_PLAYERS = 8
MAX_SPECTATORS = 8
MAX_ROOMS = 300
MAX_CONNECTIONS = 1000
LIVES = 3
FUSE = (12.0, 25.0)       # начальный фитиль бомбы, сек
MIN_TURN = 4.0            # минимум времени на ход
RECONNECT_GRACE = 20.0    # сколько ждём отключившегося
PUBLIC_AUTOSTART = 15     # открытая комната стартует сама через N сек, если есть двое
CODE_ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # без похожих O/0, I/1
NAME_RE = re.compile(r"[^\w .\-]", re.U)

# ---------- Словарь и слоги ----------
WORDS = set()
TIERS = {"easy": [], "mid": [], "hard": []}
FIRST_LETTERS = []


def load_words(path):
    WORDS.update(w for w in path.read_text(encoding="utf-8").split() if w)
    cnt = Counter()
    for w in WORDS:
        seen = set()
        for n in (2, 3):
            for i in range(len(w) - n + 1):
                seen.add(w[i:i + n])
        cnt.update(seen)
    for s, c in cnt.items():
        if "ъ" in s or s[0] in "ьы":
            continue
        if c >= 600:
            TIERS["easy"].append(s)
        elif c >= 150:
            TIERS["mid"].append(s)
        elif c >= 40:
            TIERS["hard"].append(s)
    starts = Counter(w[0] for w in WORDS)
    FIRST_LETTERS.extend(ch for ch, c in starts.items() if c >= 300)


def chain_letter(word):
    for ch in reversed(word):
        if ch not in "ьъы":
            return ch
    return word[-1]


def norm(word):
    return str(word or "").strip().lower().replace("ё", "е")[:40]


# ---------- Модель ----------
class Player:
    def __init__(self, uid, name, frame):
        self.id, self.name, self.frame = uid, name, frame
        self.ws = None
        self.lives = LIVES
        self.alive = False
        self.spectator = False
        self.offline_since = None
        self.words = 0

    def view(self):
        return {"id": self.id, "name": self.name, "frame": self.frame, "lives": self.lives,
                "alive": self.alive, "online": self.ws is not None, "spectator": self.spectator}


class Room:
    def __init__(self, code, host, mode, public):
        self.code, self.host, self.mode, self.public = code, host, mode, public
        self.players = []          # порядок = очередь хода
        self.state = "lobby"       # lobby | play | over
        self.used = set()
        self.prompt = ""
        self.turn = None           # id игрока с бомбой
        self.deadline = 0.0
        self.bomb_no = 0
        self.typing = ""
        self.winner = None
        self.last_word = None
        self.autostart_at = None
        self.started_with = 0
        self.turn_no = 0           # номер хода: слово от прошлого хода не засчитывается
        self.participants = []     # (id, имя, рамка) — кто начал партию, для рейтинга
        self.touched = time.time()

    def get(self, uid):
        return next((p for p in self.players if p.id == uid), None)

    def active(self):
        return [p for p in self.players if not p.spectator]

    def alive(self):
        return [p for p in self.players if p.alive]

    def snapshot(self):
        return {
            "code": self.code, "host": self.host, "mode": self.mode, "public": self.public, "state": self.state,
            "players": [p.view() for p in self.players], "turn": self.turn, "prompt": self.prompt,
            "typing": self.typing, "winner": self.winner, "bombNo": self.bomb_no, "lastWord": self.last_word,
            "autostartIn": max(0, round(self.autostart_at - time.time())) if self.autostart_at else None,
            "used": len(self.used), "turnNo": self.turn_no,
        }


class Hub:
    """Все комнаты и подключения. Живёт в памяти процесса (после перезапуска комнаты пропадают)."""

    def __init__(self, on_win):
        self.rooms = {}
        self.user_room = {}   # uid -> code
        self.conns = {}       # uid -> ws
        self.on_win = on_win  # колбэк: запись результата в базу (обычная функция)
        self.sending = set()

    # ----- отправка -----
    # Отправка не ждёт сеть: игровая логика никогда не стоит из-за медленного игрока.
    # Кто не принимает сообщение 3 секунды — того отключаем (он переподключится).
    def send(self, ws, msg):
        if ws is None or ws.closed:
            return
        task = asyncio.ensure_future(self._send(ws, json.dumps(msg, ensure_ascii=False)))
        self.sending.add(task)
        task.add_done_callback(self.sending.discard)

    async def _send(self, ws, data):
        try:
            await asyncio.wait_for(ws.send_str(data), 3)
        except Exception:
            try:
                await ws.close()
            except Exception:
                pass

    def broadcast(self, room, msg):
        for p in room.players:
            if p.ws is not None:
                self.send(p.ws, msg)

    def push_room(self, room):
        room.touched = time.time()
        self.broadcast(room, {"t": "room", "room": room.snapshot()})

    def public_list(self):
        out = []
        for r in self.rooms.values():
            if r.public and len(r.active()) < MAX_PLAYERS:
                out.append({"code": r.code, "mode": r.mode, "state": r.state, "players": len(r.active()),
                            "host": (r.get(r.host).name if r.get(r.host) else "")})
        out.sort(key=lambda x: (x["state"] != "lobby", -x["players"]))
        return out[:20]

    # ----- вход и выход -----
    def new_code(self):
        while True:
            code = "".join(secrets.choice(CODE_ABC) for _ in range(5))
            if code not in self.rooms:
                return code

    async def create(self, uid, name, frame, mode, public):
        await self.leave(uid)
        if len(self.rooms) >= MAX_ROOMS:
            return "Сейчас слишком много комнат, попробуй через минуту"
        room = Room(self.new_code(), uid, mode, public)
        self.rooms[room.code] = room
        return await self.join(uid, name, frame, room.code)

    async def join(self, uid, name, frame, code):
        room = self.rooms.get(str(code or "").upper())
        if not room:
            return "Комната не найдена — возможно, игра уже закончилась"
        p = room.get(uid)
        if not p:
            if self.user_room.get(uid) and self.user_room[uid] != room.code:
                await self.leave(uid)
            playing = room.state == "play"
            if playing and len([x for x in room.players if x.spectator]) >= MAX_SPECTATORS:
                return "Комната заполнена"
            if not playing and len(room.active()) >= MAX_PLAYERS:
                return "Комната заполнена"
            p = Player(uid, name, frame)
            p.spectator = playing  # во время партии — смотрим, со следующей играем
            room.players.append(p)
        p.name, p.frame = name, frame
        p.ws, p.offline_since = self.conns.get(uid), None
        self.user_room[uid] = room.code
        self.update_autostart(room)
        self.push_room(room)
        return None

    async def leave(self, uid):
        code = self.user_room.pop(uid, None)
        room = self.rooms.get(code)
        if not room:
            return
        p = room.get(uid)
        if p:
            if room.state == "play" and p.alive and room.turn == uid:
                await self.pass_bomb(room)  # бомба уходит следующему
            room.players.remove(p)
        await self.after_change(room)

    def close_room(self, room):
        for p in room.players:
            if self.user_room.get(p.id) == room.code:
                self.user_room.pop(p.id, None)
        self.rooms.pop(room.code, None)

    async def after_change(self, room):
        if not [p for p in room.players if p.ws is not None or p.offline_since]:
            self.close_room(room)
            return
        if not room.get(room.host):
            room.host = room.players[0].id
        if room.state == "play":
            await self.check_winner(room)
        self.update_autostart(room)
        self.push_room(room)

    async def disconnected(self, uid, ws):
        if self.conns.get(uid) is ws:
            self.conns.pop(uid, None)
        room = self.rooms.get(self.user_room.get(uid))
        p = room.get(uid) if room else None
        if p and p.ws is ws:
            p.ws, p.offline_since = None, time.time()
            self.push_room(room)

    # ----- игра -----
    def update_autostart(self, room):
        ready = room.state == "lobby" and room.public and len([p for p in room.active() if p.ws]) >= 2
        if ready and not room.autostart_at:
            room.autostart_at = time.time() + PUBLIC_AUTOSTART
        elif not ready:
            room.autostart_at = None

    def pick_prompt(self, room):
        if room.mode == "chain":
            return chain_letter(room.last_word) if room.last_word else random.choice(FIRST_LETTERS)
        n = room.bomb_no
        pool = TIERS["easy"] if n < 2 else random.choice([TIERS["easy"], TIERS["mid"]]) if n < 4 else \
            random.choice([TIERS["easy"], TIERS["mid"], TIERS["mid"], TIERS["hard"]])
        return random.choice(pool)

    async def start(self, room, uid=None):
        if room.state != "lobby":
            return None  # уже идёт (двойное нажатие или автостарт)
        if uid is not None and uid != room.host:
            return "Начать может только ведущий"
        online = [p for p in room.players if p.ws is not None]
        if len(online) < 2:
            return "Нужно хотя бы двое игроков"
        playing = online[:MAX_PLAYERS]
        for p in room.players:
            p.spectator = p not in playing
            p.alive, p.lives, p.words = not p.spectator, LIVES, 0
        room.participants = [(p.id, p.name, p.frame) for p in playing]
        random.shuffle(room.players)
        room.state, room.used, room.winner, room.last_word = "play", set(), None, None
        room.bomb_no, room.autostart_at, room.started_with = 0, None, len(room.alive())
        room.turn = room.alive()[0].id
        self.new_bomb(room)
        self.push_room(room)
        return None

    def new_bomb(self, room):
        room.deadline = time.time() + random.uniform(*FUSE)
        room.prompt = self.pick_prompt(room)
        room.typing = ""
        room.turn_no += 1

    def next_alive(self, room, after_id):
        order = room.players
        idx = next((i for i, p in enumerate(order) if p.id == after_id), -1)
        for k in range(1, len(order) + 1):
            p = order[(idx + k) % len(order)]
            if p.alive:
                return p.id
        return None

    async def pass_bomb(self, room):
        room.turn = self.next_alive(room, room.turn)
        room.deadline = max(room.deadline, time.time() + MIN_TURN)
        room.typing = ""
        room.turn_no += 1

    async def submit(self, room, uid, raw, turn_no=None):
        if room.state != "play" or room.turn != uid or (turn_no is not None and turn_no != room.turn_no):
            return
        word = norm(raw)
        reason = None
        if time.time() >= room.deadline:
            return  # опоздал — бомбу обработает таймер
        if not re.fullmatch(r"[а-я]{3,}", word):
            reason = "Нужно русское слово от 3 букв"
        elif room.mode == "bomb" and room.prompt not in word:
            reason = f"В слове нет «{room.prompt.upper()}»"
        elif room.mode == "chain" and not word.startswith(room.prompt):
            reason = f"Нужно слово на «{room.prompt.upper()}»"
        elif word in room.used:
            reason = "Это слово уже было"
        elif word not in WORDS:
            reason = "Такого слова нет в словаре"
        if reason:
            self.broadcast(room, {"t": "word", "id": uid, "word": word, "ok": False, "reason": reason})
            return
        room.used.add(word)
        room.last_word = word
        p = room.get(uid)
        p.words += 1
        self.broadcast(room, {"t": "word", "id": uid, "word": word, "ok": True})
        await self.pass_bomb(room)
        room.prompt = self.pick_prompt(room)
        self.push_room(room)

    async def explode(self, room):
        victim = room.get(room.turn)
        if victim:
            victim.lives -= 1
            if victim.lives <= 0:
                victim.alive = False
        self.broadcast(room, {"t": "boom", "id": room.turn})
        room.bomb_no += 1
        if await self.check_winner(room):
            return
        room.turn = self.next_alive(room, room.turn)
        self.new_bomb(room)
        self.push_room(room)

    async def check_winner(self, room):
        alive = room.alive()
        if len(alive) > 1:
            return False
        room.state = "over"
        room.winner = alive[0].id if alive else None
        room.turn, room.typing = None, ""
        if room.started_with >= 2 and room.participants:
            winner = alive[0].id if alive and alive[0].words >= 1 else None
            self.on_win(winner, room.mode, room.participants)  # все участники, включая вышедших
        free = MAX_PLAYERS
        for p in room.players:  # в следующую партию — не больше 8 игроков, остальные смотрят
            p.spectator = free <= 0
            free -= 0 if p.spectator else 1
        self.push_room(room)
        return True

    async def tick(self):
        """Раз в 0.2 сек: взрывы, автостарт, выбывание отключившихся, уборка пустых комнат."""
        while True:
            await asyncio.sleep(0.2)
            now = time.time()
            for room in list(self.rooms.values()):
                try:
                    for p in list(room.players):
                        if p.ws is None and p.offline_since and now - p.offline_since > RECONNECT_GRACE:
                            p.offline_since = None
                            if room.state == "play" and p.alive:
                                p.alive, p.lives = False, 0
                                if room.turn == p.id:
                                    await self.pass_bomb(room)
                                    room.prompt = self.pick_prompt(room)
                            room.players.remove(p)  # не вернулся — выбывает совсем
                            if self.user_room.get(p.id) == room.code:
                                self.user_room.pop(p.id, None)
                            await self.after_change(room)
                    if room.code not in self.rooms:
                        continue
                    if room.state == "play" and now >= room.deadline:
                        await self.explode(room)
                    elif room.state == "lobby" and room.autostart_at and now >= room.autostart_at:
                        if await self.start(room):
                            room.autostart_at = None
                    if now - room.touched > 3600:  # комната без событий час — закрываем
                        self.close_room(room)
                except Exception:
                    import logging
                    logging.getLogger("briz").exception("room tick failed")

    async def quick(self, uid, name, frame, mode):
        for r in sorted(self.rooms.values(), key=lambda r: -len(r.active())):
            if r.public and r.mode == mode and r.state == "lobby" and len(r.active()) < MAX_PLAYERS:
                return await self.join(uid, name, frame, r.code)
        return await self.create(uid, name, frame, mode, True)

    # ----- сообщения от клиента -----
    async def handle(self, uid, name, frame, msg):
        t = msg.get("t")
        code = self.user_room.get(uid)
        room = self.rooms.get(code)
        mode = msg.get("mode") if msg.get("mode") in ("bomb", "chain") else "bomb"
        err = None
        if t == "create":
            err = await self.create(uid, name, frame, mode, bool(msg.get("public")))
        elif t == "join":
            err = await self.join(uid, name, frame, msg.get("code"))
        elif t == "quick":
            err = await self.quick(uid, name, frame, mode)
        elif t == "leave":
            await self.leave(uid)
            return {"t": "left"}
        elif t == "rooms":
            return {"t": "rooms", "list": self.public_list()}
        elif room is None:
            return None
        elif t == "start":
            err = await self.start(room, uid)
        elif t == "again" and room.state == "over":
            if uid != room.host:
                return {"t": "error", "text": "Новую партию запускает ведущий"}
            room.state, room.winner = "lobby", None
            self.update_autostart(room)
            err = await self.start(room, uid)
            if err:
                self.push_room(room)
        elif t == "mode" and uid == room.host and room.state != "play":
            room.mode = mode
            self.push_room(room)
        elif t == "type" and room.state == "play" and room.turn == uid:
            room.typing = norm(msg.get("text"))[:30]
            for p in room.players:
                if p.ws is not None and p.id != uid:
                    self.send(p.ws, {"t": "typing", "text": room.typing})
        elif t == "word":
            tn = msg.get("turn")
            await self.submit(room, uid, msg.get("word"), tn if isinstance(tn, int) else None)
        return {"t": "error", "text": err} if err else None
