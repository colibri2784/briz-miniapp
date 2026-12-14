"""
Шахматный бот Briz: поиск альфа-бета с оценкой материала и положения фигур.

Уровни:
  easy   — смотрит на 1 ход, часто ошибается (случайные ходы) — для новичков;
  normal — 2 хода + размен до конца, иногда неточен;
  hard   — углубляется, пока есть время (обычно 3–4 хода), без случайностей.
Ход считается в отдельном потоке с жёстким лимитом времени, чтобы не грузить сервер.
"""
import random
import time

from board import ChessPos, mv_str

VAL = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0}

# Таблицы положения (для белых, индекс 0 = a1). Для чёрных доска зеркалится.
PST = {
    "P": [0, 0, 0, 0, 0, 0, 0, 0,
          5, 10, 10, -20, -20, 10, 10, 5,
          5, -5, -10, 0, 0, -10, -5, 5,
          0, 0, 0, 20, 20, 0, 0, 0,
          5, 5, 10, 25, 25, 10, 5, 5,
          10, 10, 20, 30, 30, 20, 10, 10,
          50, 50, 50, 50, 50, 50, 50, 50,
          0, 0, 0, 0, 0, 0, 0, 0],
    "N": [-50, -40, -30, -30, -30, -30, -40, -50,
          -40, -20, 0, 5, 5, 0, -20, -40,
          -30, 5, 10, 15, 15, 10, 5, -30,
          -30, 0, 15, 20, 20, 15, 0, -30,
          -30, 5, 15, 20, 20, 15, 5, -30,
          -30, 0, 10, 15, 15, 10, 0, -30,
          -40, -20, 0, 0, 0, 0, -20, -40,
          -50, -40, -30, -30, -30, -30, -40, -50],
    "B": [-20, -10, -10, -10, -10, -10, -10, -20,
          -10, 5, 0, 0, 0, 0, 5, -10,
          -10, 10, 10, 10, 10, 10, 10, -10,
          -10, 0, 10, 10, 10, 10, 0, -10,
          -10, 5, 5, 10, 10, 5, 5, -10,
          -10, 0, 5, 10, 10, 5, 0, -10,
          -10, 0, 0, 0, 0, 0, 0, -10,
          -20, -10, -10, -10, -10, -10, -10, -20],
    "R": [0, 0, 0, 5, 5, 0, 0, 0,
          -5, 0, 0, 0, 0, 0, 0, -5,
          -5, 0, 0, 0, 0, 0, 0, -5,
          -5, 0, 0, 0, 0, 0, 0, -5,
          -5, 0, 0, 0, 0, 0, 0, -5,
          -5, 0, 0, 0, 0, 0, 0, -5,
          5, 10, 10, 10, 10, 10, 10, 5,
          0, 0, 0, 0, 0, 0, 0, 0],
    "Q": [-20, -10, -10, -5, -5, -10, -10, -20,
          -10, 0, 5, 0, 0, 0, 0, -10,
          -10, 5, 5, 5, 5, 5, 0, -10,
          0, 0, 5, 5, 5, 5, 0, -5,
          -5, 0, 5, 5, 5, 5, 0, -5,
          -10, 0, 5, 5, 5, 5, 0, -10,
          -10, 0, 0, 0, 0, 0, 0, -10,
          -20, -10, -10, -5, -5, -10, -10, -20],
    "K": [20, 30, 10, 0, 0, 10, 30, 20,
          20, 20, 0, 0, 0, 0, 20, 20,
          -10, -20, -20, -20, -20, -20, -20, -10,
          -20, -30, -30, -40, -40, -30, -30, -20,
          -30, -40, -40, -50, -50, -40, -40, -30,
          -30, -40, -40, -50, -50, -40, -40, -30,
          -30, -40, -40, -50, -50, -40, -40, -30,
          -30, -40, -40, -50, -50, -40, -40, -30],
}
MATE = 100000


class Timeout(Exception):
    pass


def evaluate(pos):
    """Оценка с точки зрения того, кто ходит."""
    s = 0
    for i, x in enumerate(pos.board):
        if x:
            k = x[1]
            v = VAL[k] + PST[k][i if x[0] == "w" else (7 - i // 8) * 8 + i % 8]
            s += v if x[0] == "w" else -v
    return s if pos.color == "w" else -s


def order(pos, moves):
    """Сначала взятия (дорогая жертва дешёвым нападающим), превращения."""
    def score(mv):
        t = pos.board[mv[1]]
        return (VAL[t[1]] * 10 - VAL[pos.board[mv[0]][1]] if t else 0) + (800 if mv[2] == "Q" else 0)
    return sorted(moves, key=score, reverse=True)


class Search:
    def __init__(self, deadline, quiesce=True):
        self.deadline, self.quiesce, self.nodes = deadline, quiesce, 0

    def tick(self):
        self.nodes += 1
        if self.nodes & 255 == 0 and time.time() > self.deadline:
            raise Timeout

    def qs(self, pos, alpha, beta, depth=0):
        self.tick()
        stand = evaluate(pos)
        if not self.quiesce or depth >= 6:
            return stand
        if stand >= beta:
            return beta
        alpha = max(alpha, stand)
        me = pos.color
        for mv in order(pos, [m for m in pos.pseudo() if pos.board[m[1]] or m[2]]):
            nxt = pos.play(mv)
            if nxt.in_check(me):
                continue
            score = -self.qs(nxt, -beta, -alpha, depth + 1)
            if score >= beta:
                return beta
            alpha = max(alpha, score)
        return alpha

    def ab(self, pos, depth, alpha, beta, ply):
        self.tick()
        if depth <= 0:
            return self.qs(pos, alpha, beta)
        me, any_legal = pos.color, False
        for mv in order(pos, pos.pseudo()):
            nxt = pos.play(mv)
            if nxt.in_check(me):
                continue
            any_legal = True
            score = -self.ab(nxt, depth - 1, -beta, -alpha, ply + 1)
            if score >= beta:
                return beta
            alpha = max(alpha, score)
        if not any_legal:
            return -(MATE - ply) if pos.in_check(me) else 0
        return alpha

    def root(self, pos, moves, depth, exact=False):
        """exact=True — честная оценка каждого хода (для выбора «почти лучшего»), иначе с отсечением."""
        best, best_score = moves[0], -MATE - 1
        scored = []
        for mv in moves:
            alpha = -MATE - 1 if exact else best_score
            nxt = pos.play(mv)
            if not nxt.legal():  # мат или пат сразу после хода — видим на любом уровне
                score = MATE - 1 if nxt.in_check(nxt.color) else 0
            else:
                score = -self.ab(nxt, depth - 1, -MATE - 1, -alpha, 1)
            scored.append((score, mv))
            if score > best_score:
                best, best_score = mv, score
        return best, best_score, scored


LEVELS = {  # глубина, время на ход (сек), шанс случайного хода, размен до конца
    "easy": (1, 0.3, 0.35, False),
    "normal": (2, 0.8, 0.08, True),
    "hard": (5, 1.6, 0.0, True),
}


def best_move(pos: ChessPos, level="normal", budget=None):
    """Лучший ход в формате 'e2e4' (или None, если ходов нет)."""
    depth_max, t, blunder, quiesce = LEVELS.get(level, LEVELS["normal"])
    if budget is not None:
        t = min(t, budget)
    moves = pos.legal()
    if not moves:
        return None
    if len(moves) == 1:
        return mv_str(moves[0])
    if random.random() < blunder:
        return mv_str(random.choice(moves))
    s = Search(time.time() + t, quiesce)
    moves = order(pos, moves)
    random.shuffle(moves)  # разнообразие среди равных ходов
    moves = order(pos, moves)
    best = moves[0]
    for depth in range(1, depth_max + 1):
        try:
            mv, score, scored = s.root(pos, moves, depth, exact=(level == "normal"))
        except Timeout:
            break
        best = mv
        if level == "normal":  # иногда выбирает не лучший, а почти лучший ход
            near = [m for sc, m in scored if sc >= score - 40]
            best = random.choice(near)
        if abs(score) >= MATE - 100:
            break
        moves = [mv] + [m for m in moves if m != mv]  # лучший ход — первым на следующей глубине
    return mv_str(best)
