"""
Настольные игры Briz для комнат: шахматы, русские шашки, «4 в ряд», «точки и квадраты».

Сервер — единственный судья: он знает правила, проверяет каждый ход и сам считает время.
Клиенту отдаётся состояние (view) вместе со списком разрешённых ходов, поэтому
приложению не нужно знать правила — оно только подсвечивает то, что разрешил сервер.

Общий интерфейс игры:
  game.turn            — id игрока, который ходит
  game.move(uid, m)    — сделать ход; возвращает код ошибки или None
  game.view()          — состояние для отправки игрокам
  game.over, game.winner (None — ничья), game.reason
  game.tick(now)       — проверить время; True, если что-то изменилось
"""
import random
import re
import time

FILES = "abcdefgh"


def sq_name(i):
    return FILES[i % 8] + str(i // 8 + 1)


def sq_index(name):
    if not isinstance(name, str) or len(name) != 2 or name[0] not in FILES or name[1] not in "12345678":
        return None
    return (int(name[1]) - 1) * 8 + FILES.index(name[0])


# ======================= Шахматы =======================
KNIGHT = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
KING = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
ROOK_D = [(1, 0), (-1, 0), (0, 1), (0, -1)]
BISHOP_D = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


class ChessPos:
    """Позиция: board[64] — '' или цвет+фигура ('wK', 'bP'); ранг 1 — индексы 0..7."""

    def __init__(self):
        self.board = [""] * 64
        order = "RNBQKBNR"
        for f in range(8):
            self.board[f] = "w" + order[f]
            self.board[8 + f] = "wP"
            self.board[48 + f] = "bP"
            self.board[56 + f] = "b" + order[f]
        self.color = "w"
        self.castle = set("KQkq")
        self.ep = None        # поле для взятия на проходе
        self.halfmove = 0     # ходы без взятия и без хода пешкой (правило 50 ходов)

    def copy(self):
        p = ChessPos.__new__(ChessPos)
        p.board, p.color, p.castle, p.ep, p.halfmove = self.board[:], self.color, set(self.castle), self.ep, self.halfmove
        return p

    def key(self):  # для троекратного повторения
        return ("".join(x or "." for x in self.board), self.color, "".join(sorted(self.castle)), self.ep)

    def attacked(self, sq, by):
        r, c = divmod(sq, 8)
        pawn_r = r - 1 if by == "w" else r + 1  # пешка бьёт по диагонали вперёд
        for dc in (-1, 1):
            if 0 <= pawn_r < 8 and 0 <= c + dc < 8 and self.board[pawn_r * 8 + c + dc] == by + "P":
                return True
        for dr, dc in KNIGHT:
            rr, cc = r + dr, c + dc
            if 0 <= rr < 8 and 0 <= cc < 8 and self.board[rr * 8 + cc] == by + "N":
                return True
        for dr, dc in KING:
            rr, cc = r + dr, c + dc
            if 0 <= rr < 8 and 0 <= cc < 8 and self.board[rr * 8 + cc] == by + "K":
                return True
        for dirs, kinds in ((ROOK_D, "RQ"), (BISHOP_D, "BQ")):
            for dr, dc in dirs:
                rr, cc = r + dr, c + dc
                while 0 <= rr < 8 and 0 <= cc < 8:
                    x = self.board[rr * 8 + cc]
                    if x:
                        if x[0] == by and x[1] in kinds:
                            return True
                        break
                    rr, cc = rr + dr, cc + dc
        return False

    def king_sq(self, color):
        return self.board.index(color + "K")

    def in_check(self, color):
        return self.attacked(self.king_sq(color), "b" if color == "w" else "w")

    def pseudo(self):
        me, them = self.color, "b" if self.color == "w" else "w"
        out = []
        for sq, x in enumerate(self.board):
            if not x or x[0] != me:
                continue
            r, c, kind = sq // 8, sq % 8, x[1]
            if kind == "P":
                d, start, last = (1, 1, 7) if me == "w" else (-1, 6, 0)
                fwd = sq + 8 * d
                if 0 <= fwd < 64 and not self.board[fwd]:
                    self._pawn_add(out, sq, fwd, last)
                    if r == start and not self.board[sq + 16 * d]:
                        out.append((sq, sq + 16 * d, ""))
                for dc in (-1, 1):
                    rr, cc = r + d, c + dc
                    if 0 <= rr < 8 and 0 <= cc < 8:
                        t = rr * 8 + cc
                        if (self.board[t] and self.board[t][0] == them) or t == self.ep:
                            self._pawn_add(out, sq, t, last)
            elif kind in "NK":
                for dr, dc in (KNIGHT if kind == "N" else KING):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < 8 and 0 <= cc < 8:
                        t = rr * 8 + cc
                        if not self.board[t] or self.board[t][0] == them:
                            out.append((sq, t, ""))
                if kind == "K":
                    self._castles(out, sq)
            else:
                dirs = ROOK_D if kind == "R" else BISHOP_D if kind == "B" else ROOK_D + BISHOP_D
                for dr, dc in dirs:
                    rr, cc = r + dr, c + dc
                    while 0 <= rr < 8 and 0 <= cc < 8:
                        t = rr * 8 + cc
                        if self.board[t]:
                            if self.board[t][0] == them:
                                out.append((sq, t, ""))
                            break
                        out.append((sq, t, ""))
                        rr, cc = rr + dr, cc + dc
        return out

    @staticmethod
    def _pawn_add(out, a, b, last):
        if b // 8 == last:
            for p in "QRBN":
                out.append((a, b, p))
        else:
            out.append((a, b, ""))

    def _castles(self, out, sq):
        me = self.color
        them = "b" if me == "w" else "w"
        base = 0 if me == "w" else 56
        if sq != base + 4 or self.attacked(sq, them):
            return
        k, q = ("K", "Q") if me == "w" else ("k", "q")
        if k in self.castle and self.board[base + 7] == me + "R" and not self.board[base + 5] and not self.board[base + 6] \
                and not self.attacked(base + 5, them) and not self.attacked(base + 6, them):
            out.append((sq, base + 6, ""))
        if q in self.castle and self.board[base] == me + "R" and not any(self.board[base + i] for i in (1, 2, 3)) \
                and not self.attacked(base + 3, them) and not self.attacked(base + 2, them):
            out.append((sq, base + 2, ""))

    def play(self, mv):
        a, b, promo = mv
        p = self.copy()
        piece, target = p.board[a], p.board[b]
        me = piece[0]
        p.halfmove = 0 if piece[1] == "P" or target else p.halfmove + 1
        if piece[1] == "P" and b == self.ep:  # взятие на проходе
            p.board[b - 8 if me == "w" else b + 8] = ""
        p.board[b], p.board[a] = (me + promo) if promo else piece, ""
        if piece[1] == "K" and abs(b - a) == 2:  # рокировка — ладья тоже переходит
            if b > a:
                p.board[a + 1], p.board[a + 3] = p.board[a + 3], ""
            else:
                p.board[a - 1], p.board[a - 4] = p.board[a - 4], ""
        p.ep = (a + b) // 2 if piece[1] == "P" and abs(b - a) == 16 else None
        for s, right in ((0, "Q"), (7, "K"), (56, "q"), (63, "k")):
            if a == s or b == s:
                p.castle.discard(right)
        if piece[1] == "K":
            p.castle -= {"K", "Q"} if me == "w" else {"k", "q"}
        p.color = "b" if me == "w" else "w"
        return p

    def legal(self):
        out = []
        for mv in self.pseudo():
            if not self.play(mv).in_check(self.color):
                out.append(mv)
        return out

    def insufficient(self):
        pieces = [x for x in self.board if x and x[1] != "K"]
        if not pieces:
            return True
        if len(pieces) == 1 and pieces[0][1] in "NB":
            return True
        if all(x[1] == "B" for x in pieces):  # только слоны одного цвета полей
            colors = {(i // 8 + i % 8) % 2 for i, x in enumerate(self.board) if x and x[1] == "B"}
            return len(colors) == 1
        return False


def mv_str(mv):
    return sq_name(mv[0]) + sq_name(mv[1]) + mv[2].lower()


class Chess:
    kind = "chess"
    CLOCK = 300.0  # 5 минут на партию каждому

    TC = {"1+0": (60, 0), "3+2": (180, 2), "5+0": (300, 0), "10+0": (600, 0)}  # контроль времени: минуты + добавка за ход

    @staticmethod
    def parse_tc(tc):
        """Контроль времени «минуты+добавка»: готовые варианты или своё (1–60 мин, добавка 0–30 с)."""
        tc = str(tc or "")
        m = re.fullmatch(r"(\d{1,2})\+(\d{1,2})", tc)
        if m and 1 <= int(m.group(1)) <= 60 and 0 <= int(m.group(2)) <= 30:
            return f"{int(m.group(1))}+{int(m.group(2))}"
        return None

    def __init__(self, players, tc="5+0"):
        a, b = random.sample(players, 2)
        self.white, self.black = a, b
        self.players = [a, b]
        self.tc = self.parse_tc(tc) or "5+0"
        mins, inc = map(int, self.tc.split("+"))
        base, self.inc = mins * 60, inc
        self.pos = ChessPos()
        self.legal = self.pos.legal()
        self.history = {self.pos.key(): 1}
        self.clock = {a: float(base), b: float(base)}
        self.turn_started = time.time()
        self.over, self.winner, self.reason = False, None, ""
        self.last = None
        self.check = False
        self.plies = 0  # сколько ходов сделано (для защиты рейтинга от мгновенных сдач)
        self.log = []   # [ход, секунд на ход] — для проверки подозрительных партий

    @property
    def turn(self):
        return self.white if self.pos.color == "w" else self.black

    def color_of(self, uid):
        return "w" if uid == self.white else "b"

    def move(self, uid, m):
        if self.over or uid != self.turn:
            return "notyours"
        m = str(m or "").lower()[:5]
        mv = next((x for x in self.legal if mv_str(x) == m), None)
        if not mv:
            return "badmove"
        now = time.time()
        if self.plies >= 2:  # первый ход белых и чёрных время не тратит — часы возвращаются к полному
            self.clock[uid] -= max(0.0, now - self.turn_started)  # после восстановления комнат turn_started может быть чуть в будущем
            if self.clock[uid] <= 0:
                return self._flag(uid)
            self.clock[uid] += self.inc  # добавка за ход (например, 3+2)
        self.log.append([mv_str(mv), round(now - self.turn_started, 1)])
        self.turn_started = now
        self.pos = self.pos.play(mv)
        self.plies += 1
        self.last = mv_str(mv)
        k = self.pos.key()
        self.history[k] = self.history.get(k, 0) + 1
        self.legal = self.pos.legal()
        self.check = self.pos.in_check(self.pos.color)
        if not self.legal:
            self._end(uid if self.check else None, "mate" if self.check else "stalemate")
        elif self.pos.insufficient():
            self._end(None, "material")
        elif self.history[k] >= 3:
            self._end(None, "repetition")
        elif self.pos.halfmove >= 100:
            self._end(None, "fifty")
        return None

    def _flag(self, uid):
        other = self.black if uid == self.white else self.white
        self._end(other, "time")
        return None

    def _end(self, winner, reason):
        self.over, self.winner, self.reason = True, winner, reason

    def resign(self, uid):
        if not self.over and uid in self.players:
            self._end(self.black if uid == self.white else self.white, "resign")

    def tick(self, now):
        if self.over:
            return False
        if self.clock[self.turn] - (now - self.turn_started) <= 0:
            self.clock[self.turn] = 0
            self._flag(self.turn)
            return True
        return False

    def view(self):
        now = time.time()
        clocks = {str(u): max(0.0, round(self.clock[u] - (now - self.turn_started if u == self.turn and not self.over else 0), 1))
                  for u in self.players}
        return {"kind": "chess", "tc": self.tc, "board": self.pos.board, "white": self.white, "black": self.black, "turn": self.turn,
                "legal": [mv_str(x) for x in self.legal] if not self.over else [], "last": self.last, "check": self.check,
                "clocks": clocks, "over": self.over, "winner": self.winner, "reason": self.reason}


# ======================= Русские шашки =======================
DIAG = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


class Checkers:
    """Русские шашки: обязательное взятие (любой вариант, но до конца), бить можно назад,
    дамка ходит и бьёт на любое расстояние, дамка, появившаяся во время взятия, продолжает бить как дамка."""
    kind = "checkers"
    MOVE_TIME = 45.0

    def __init__(self, players):
        a, b = random.sample(players, 2)
        self.white, self.black = a, b  # белые снизу и ходят первыми
        self.players = [a, b]
        self.board = [""] * 64
        for i in range(64):
            r, c = divmod(i, 8)
            if (r + c) % 2 == 0:  # тёмные поля (a1 — тёмное)
                if r < 3:
                    self.board[i] = "w"
                elif r > 4:
                    self.board[i] = "b"
        self.color = "w"
        self.quiet = 0  # ходы без взятия
        self.over, self.winner, self.reason = False, None, ""
        self.last = None
        self.deadline = time.time() + self.MOVE_TIME
        self.legal = self._legal()

    @property
    def turn(self):
        return self.white if self.color == "w" else self.black

    def _caps(self, sq, piece, board, taken):
        """Все цепочки взятий из sq; каждая — список полей пути."""
        me = piece[0]
        king = piece.isupper()
        r, c = divmod(sq, 8)
        paths = []
        for dr, dc in DIAG:
            rr, cc = r + dr, c + dc
            if king:
                while 0 <= rr < 8 and 0 <= cc < 8 and not board[rr * 8 + cc]:
                    rr, cc = rr + dr, cc + dc
            if not (0 <= rr < 8 and 0 <= cc < 8):
                continue
            mid = rr * 8 + cc
            x = board[mid]
            if not x or x[0].lower() == me.lower() or mid in taken:
                continue
            lr, lc = rr + dr, cc + dc
            cont, stop = [], []  # приземления, откуда можно бить дальше, и где взятие заканчивается
            while 0 <= lr < 8 and 0 <= lc < 8 and not board[lr * 8 + lc]:
                land = lr * 8 + lc
                promote = not king and ((me == "w" and lr == 7) or (me == "b" and lr == 0))
                np = piece.upper() if promote else piece
                b2 = board[:]
                b2[sq], b2[land] = "", np
                more = self._caps(land, np, b2, taken | {mid})
                if more:
                    cont += [[sq] + m for m in more]
                else:
                    stop.append([sq, land])
                if not king:
                    break  # простая шашка приземляется сразу за побитой
                lr, lc = lr + dr, lc + dc
            paths += cont or stop  # если можно бить дальше — обязательно бить
        return paths

    def _legal(self):
        me = self.color
        caps, quiet = [], []
        for sq, x in enumerate(self.board):
            if not x or x.lower() != me:
                continue
            caps += self._caps(sq, x, self.board, frozenset())
            r, c = divmod(sq, 8)
            king = x.isupper()
            for dr, dc in DIAG:
                if not king and dr != (1 if me == "w" else -1):
                    continue
                rr, cc = r + dr, c + dc
                while 0 <= rr < 8 and 0 <= cc < 8 and not self.board[rr * 8 + cc]:
                    quiet.append([sq, rr * 8 + cc])
                    if not king:
                        break
                    rr, cc = rr + dr, cc + dc
        return caps or quiet

    @staticmethod
    def path_str(p):
        return "-".join(sq_name(x) for x in p)

    def move(self, uid, m):
        if self.over or uid != self.turn:
            return "notyours"
        path = next((p for p in self.legal if self.path_str(p) == str(m or "")[:60]), None)
        if not path:
            return "badmove"
        piece = self.board[path[0]]
        captured = False
        for a, b in zip(path, path[1:]):  # снимаем побитые шашки по пути
            ar, ac = divmod(a, 8)
            br, bc = divmod(b, 8)
            dr, dc = (1 if br > ar else -1), (1 if bc > ac else -1)
            rr, cc = ar + dr, ac + dc
            while (rr, cc) != (br, bc):
                if self.board[rr * 8 + cc]:
                    self.board[rr * 8 + cc] = ""
                    captured = True
                rr, cc = rr + dr, cc + dc
            if (piece == "w" and br == 7) or (piece == "b" and br == 0):
                piece = piece.upper()
        self.board[path[0]] = ""
        self.board[path[-1]] = piece
        self.last = self.path_str(path)
        self.quiet = 0 if captured else self.quiet + 1
        self.color = "b" if self.color == "w" else "w"
        self.deadline = time.time() + self.MOVE_TIME
        self.legal = self._legal()
        if not self.legal:  # нечем ходить — проигрыш
            self.over, self.winner, self.reason = True, uid, "nomoves"
        elif self.quiet >= 60:
            self.over, self.winner, self.reason = True, None, "fifty"
        return None

    def resign(self, uid):
        if not self.over and uid in self.players:
            self.over, self.winner, self.reason = True, self.black if uid == self.white else self.white, "resign"

    def tick(self, now):
        if not self.over and now >= self.deadline:
            self.over, self.winner, self.reason = True, self.black if self.turn == self.white else self.white, "time"
            return True
        return False

    def view(self):
        return {"kind": "checkers", "board": self.board, "white": self.white, "black": self.black, "turn": self.turn,
                "legal": [self.path_str(p) for p in self.legal] if not self.over else [], "last": self.last,
                "left": round(max(0.0, self.deadline - time.time()), 1), "over": self.over, "winner": self.winner, "reason": self.reason}


# ======================= 4 в ряд =======================
class Connect4:
    kind = "c4"
    ROWS, COLS = 6, 7
    MOVE_TIME = 30.0

    def __init__(self, players):
        self.players = random.sample(players, 2)
        self.grid = [[None] * self.COLS for _ in range(self.ROWS)]  # строка 0 — нижняя
        self.idx = 0
        self.over, self.winner, self.reason = False, None, ""
        self.last, self.line = None, []
        self.deadline = time.time() + self.MOVE_TIME

    @property
    def turn(self):
        return self.players[self.idx]

    def move(self, uid, m):
        if self.over or uid != self.turn:
            return "notyours"
        if not isinstance(m, int) or isinstance(m, bool) or not 0 <= m < self.COLS:
            return "badmove"
        row = next((r for r in range(self.ROWS) if self.grid[r][m] is None), None)
        if row is None:
            return "badmove"
        self.grid[row][m] = self.idx
        self.last = [row, m]
        line = self._line(row, m)
        if line:
            self.over, self.winner, self.reason, self.line = True, uid, "four", line
        elif all(self.grid[self.ROWS - 1][c] is not None for c in range(self.COLS)):
            self.over, self.winner, self.reason = True, None, "full"
        else:
            self.idx = 1 - self.idx
            self.deadline = time.time() + self.MOVE_TIME
        return None

    def _line(self, r, c):
        me = self.grid[r][c]
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            cells = [(r, c)]
            for s in (1, -1):
                rr, cc = r + dr * s, c + dc * s
                while 0 <= rr < self.ROWS and 0 <= cc < self.COLS and self.grid[rr][cc] == me:
                    cells.append((rr, cc))
                    rr, cc = rr + dr * s, cc + dc * s
            if len(cells) >= 4:
                return cells
        return []

    def resign(self, uid):
        if not self.over and uid in self.players:
            self.over, self.winner, self.reason = True, [p for p in self.players if p != uid][0], "resign"

    def tick(self, now):
        if not self.over and now >= self.deadline:
            self.over, self.winner, self.reason = True, self.players[1 - self.idx], "time"
            return True
        return False

    def view(self):
        return {"kind": "c4", "grid": self.grid, "players": self.players, "turn": self.turn, "last": self.last, "line": self.line,
                "left": round(max(0.0, self.deadline - time.time()), 1), "over": self.over, "winner": self.winner, "reason": self.reason}


# ======================= Точки и квадраты =======================
class Dots:
    """Поле 4×4 клетки. Закрыл клетку — ходишь ещё. Больше клеток — победа. 2–4 игрока."""
    kind = "dots"
    N = 4
    MOVE_TIME = 30.0

    def __init__(self, players):
        self.players = players[:4]
        random.shuffle(self.players)
        n = self.N
        self.h = [[None] * n for _ in range(n + 1)]   # горизонтальные линии: (n+1) рядов по n
        self.v = [[None] * (n + 1) for _ in range(n)]  # вертикальные: n рядов по n+1
        self.boxes = [[None] * n for _ in range(n)]
        self.idx = 0
        self.over, self.winner, self.reason = False, None, ""
        self.last = None
        self.deadline = time.time() + self.MOVE_TIME

    @property
    def turn(self):
        return self.players[self.idx]

    def free(self):
        n = self.N
        return [f"h{r}{c}" for r in range(n + 1) for c in range(n) if self.h[r][c] is None] + \
               [f"v{r}{c}" for r in range(n) for c in range(n + 1) if self.v[r][c] is None]

    def move(self, uid, m):
        if self.over or uid != self.turn:
            return "notyours"
        m = str(m or "")
        if m not in self.free():
            return "badmove"
        return self._apply(m)

    def _apply(self, m):
        kind, r, c = m[0], int(m[1]), int(m[2])
        me = self.idx
        (self.h if kind == "h" else self.v)[r][c] = me
        self.last = m
        n, closed = self.N, 0
        cand = [(r - 1, c), (r, c)] if kind == "h" else [(r, c - 1), (r, c)]
        for br, bc in cand:
            if 0 <= br < n and 0 <= bc < n and self.boxes[br][bc] is None and all(x is not None for x in (
                    self.h[br][bc], self.h[br + 1][bc], self.v[br][bc], self.v[br][bc + 1])):
                self.boxes[br][bc] = me
                closed += 1
        if not self.free():
            counts = [sum(row.count(i) for row in self.boxes) for i in range(len(self.players))]
            best = max(counts)
            self.over, self.reason = True, "full"
            self.winner = self.players[counts.index(best)] if counts.count(best) == 1 else None
        elif not closed:
            self.idx = (self.idx + 1) % len(self.players)
        self.deadline = time.time() + self.MOVE_TIME
        return None

    def drop(self, uid):
        """Игрок вышел: его ход переходит дальше; если остался один — партия окончена."""
        if self.over or uid not in self.players:
            return
        i = self.players.index(uid)
        self.players.pop(i)  # его линии и клетки становятся «ничьими» (-1), номера остальных сдвигаются
        for grid in (self.boxes, self.h, self.v):
            for row in grid:
                for k, x in enumerate(row):
                    if x == i:
                        row[k] = -1
                    elif x is not None and x > i:
                        row[k] = x - 1
        if self.players:
            if i < self.idx:
                self.idx -= 1
            self.idx %= len(self.players)  # если ходил вышедший — ход у следующего
            self.deadline = time.time() + self.MOVE_TIME
        if len(self.players) < 2:
            self.over, self.winner, self.reason = True, self.players[0] if self.players else None, "left"

    def resign(self, uid):
        self.drop(uid)

    def tick(self, now):
        if not self.over and now >= self.deadline:  # не успел — сервер ставит случайную линию
            self._apply(random.choice(self.free()))
            return True
        return False

    def score(self):
        return {str(p): sum(row.count(i) for row in self.boxes) for i, p in enumerate(self.players)}

    def view(self):
        return {"kind": "dots", "n": self.N, "h": self.h, "v": self.v, "boxes": self.boxes, "players": self.players,
                "turn": self.turn, "last": self.last, "score": self.score(),
                "left": round(max(0.0, self.deadline - time.time()), 1), "over": self.over, "winner": self.winner, "reason": self.reason}


# В приложении пока только шахматы (шашки, 4 в ряд и точки убраны по решению владельца, код оставлен)
GAMES = {"chess": (Chess, 2, 2)}
