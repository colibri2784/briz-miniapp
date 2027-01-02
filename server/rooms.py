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
import os
import json
import random
import re
import secrets
import time
import zlib

import math

import board
import langs

MAX_PLAYERS = 8
MAX_SPECTATORS = 8
MAX_ROOMS = 300
MAX_CONNECTIONS = 1000
LIVES = 3
FUSE = (12.0, 25.0)       # начальный фитиль бомбы, сек
MIN_TURN = 10.0           # минимум времени на ход
# «Бомба»/«Цепочка»: время на ход. Первый круг — старт, каждый следующий круг на 1 сек меньше, но не меньше минимума
TURN = {"easy": (14.0, 5.0), "normal": (10.0, 3.0), "hard": (8.0, 3.0)}
LEVELS = {"easy": ((16.0, 30.0), 10.0), "normal": (FUSE, 10.0), "hard": ((12.0, 20.0), 10.0)}  # фитиль и минимум на ход (не меньше 10 сек)
RECONNECT_GRACE = 20.0    # сколько ждём отключившегося
PUBLIC_AUTOSTART = 15     # открытая комната стартует сама через N сек, если есть двое
CODE_ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # без похожих O/0, I/1
NAME_RE = re.compile(r"[^\w .\-]", re.U)

# ---------- Словари и слоги (готовятся заранее: words/<язык>.txt и .json) ----------
WORDS = {}   # язык -> множество слов
TIERS = {}   # язык -> {"easy": [...], "mid": [...], "hard": [...], "first": [...]}
DRAW = {}     # язык -> [(слово, сложность)] для «Крокодила»
DRAW_REL = {} # язык -> {слово: {близкие слова}}
CHOOSE_SEC = 12.0  # «Крокодил»: сколько секунд художник выбирает слово
SALT = random.random()  # чтобы позиции подсказок нельзя было вычислить заранее
ANAGRAM = {}  # язык -> слова-загадки для «Анаграмм» (существительные и прилагательные в начальной форме)
COMMON = {}  # язык -> частые слова (для «Гонки» и «Анаграмм» — чтобы слова были знакомыми)
BOARD = board.GAMES                           # настольные: шахматы, шашки, 4 в ряд, точки и квадраты
MODES = ("bomb", "chain", "anagram", "quiz", "math", "draw") + tuple(BOARD)  # «Гонку» (type) убрали по решению владельца
SCORED = ("type", "anagram", "quiz", "math", "draw")          # режимы с раундами и очками (без бомбы)
ROUNDS = {"type": 3, "anagram": 7, "quiz": 8, "math": 10, "draw": 0}  # «Крокодил»: 0 — каждый рисует по 3 раза (макс. 24 раунда)  # по умолчанию; хозяин может выбрать 5–20


def parse_rounds(v):
    """Число раундов, выбранное игроком: 5–20, или None (как по умолчанию)."""
    return v if isinstance(v, int) and not isinstance(v, bool) and 5 <= v <= 20 else None
ROUND_TIME = {"type": 45.0, "anagram": 30.0, "quiz": 15.0, "math": 25.0, "draw": 80.0}
LEVEL_TIME = {"anagram": {"easy": 45.0, "normal": 30.0, "hard": 20.0},   # время раунда по уровню
              "quiz": {"easy": 20.0, "normal": 15.0, "hard": 10.0},
              "math": {"easy": 25.0, "normal": 35.0, "hard": 60.0}}


SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
TRIPLES = ((3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (6, 8, 10), (9, 12, 15), (12, 16, 20), (20, 21, 29), (9, 40, 41))


def math_hard(lang="ru"):
    """Сложный уровень: формулы, уравнения, степени, корни, проценты, производные. Ответ — целое ≥ 0."""
    r, ru = random.randint, lang == "ru"
    kind = random.choice(("lin", "quad", "pow", "root", "pct", "fact", "pyth", "func", "deriv", "sys", "sum", "log", "frac"))
    if kind == "lin":  # a·x + b = c
        x, a, b = r(2, 25), r(2, 12), r(1, 60)
        return f"{a}x + {b} = {a * x + b}\nx = ?", x
    if kind == "quad":  # x² − (p+q)x + pq = 0, больший корень
        p, q = sorted(random.sample(range(1, 13), 2))  # два разных корня
        return f"x² − {p + q}x + {p * q} = 0\n{'больший корень' if ru else 'larger root'}: x = ?", q
    if kind == "pow":
        a, n = random.choice(((2, r(6, 12)), (3, r(3, 6)), (4, r(3, 5)), (5, r(3, 4)), (r(11, 25), 2), (r(6, 12), 3)))
        return f"{a}{str(n).translate(SUP)} = ?", a ** n
    if kind == "root":
        if random.random() < .6:
            a = r(11, 40)
            return f"√{a * a} = ?", a
        a = r(3, 12)
        return f"∛{a ** 3} = ?", a
    if kind == "pct":
        p, n = random.choice((5, 12, 15, 25, 35, 40, 75, 120, 150)), r(2, 40) * 20
        while p * n % 100:
            n += 20
        return f"{p}% {'от' if ru else 'of'} {n} = ?", p * n // 100
    if kind == "fact":
        n = r(4, 8)
        if random.random() < .5:
            return f"{n}! = ?", __import__("math").factorial(n)
        k = r(2, n - 1)
        m = __import__("math")
        return f"{n}! ÷ {k}! = ?", m.factorial(n) // m.factorial(k)
    if kind == "comb":
        m = __import__("math")
        n = r(5, 10); k = r(2, 3)
        return (f"C({n}, {k}) = ?\n{'способов выбрать' if ru else 'ways to choose'} {k} {'из' if ru else 'of'} {n}"), m.comb(n, k)
    if kind == "pyth":
        a, b, c = random.choice(TRIPLES)
        if random.random() < .5:
            return f"{'катеты' if ru else 'legs'} {a}, {b}\n{'гипотенуза' if ru else 'hypotenuse'} = ?", c
        return f"{'гипотенуза' if ru else 'hypotenuse'} {c}, {'катет' if ru else 'leg'} {a}\n{'другой катет' if ru else 'other leg'} = ?", b
    if kind == "func":  # f(x) = ax² + bx + c
        a, b, c, x = r(1, 5), r(1, 9), r(1, 20), r(2, 6)
        return re.sub(r"(?<![\d])1x", "x", f"f(x) = {a}x² + {b}x + {c}\nf({x}) = ?"), a * x * x + b * x + c
    if kind == "deriv":  # f(x) = a·xⁿ + bx, f'(x0)
        a, n, b, x = r(1, 4), r(2, 3), r(1, 9), r(1, 4)
        f = re.sub(r"(?<![\d])1x", "x", f"{a}x{str(n).translate(SUP)} + {b}x")
        return f"f(x) = {f}\nf′({x}) = ?", a * n * x ** (n - 1) + b
    if kind == "sys":
        x, y = r(5, 30), r(1, 20)
        x, y = max(x, y), min(x, y)
        return f"x + y = {x + y}\nx − y = {x - y}\nx = ?", x
    if kind in ("gcd", "lcm"):
        m = __import__("math")
        g = r(2, 12)
        a, b = g * r(2, 9), g * r(2, 9)
        while a == b:
            b = g * r(2, 9)
        if kind == "gcd":
            return f"{'НОД' if ru else 'GCD'}({a}, {b}) = ?", m.gcd(a, b)
        a, b = r(4, 15), r(4, 15)
        while a == b:
            b = r(4, 15)
        return f"{'НОК' if ru else 'LCM'}({a}, {b}) = ?", a * b // m.gcd(a, b)
    if kind == "sum":
        n = r(10, 50)
        return f"1 + 2 + 3 + … + {n} = ?", n * (n + 1) // 2
    if kind == "log":
        b, k = random.choice(((2, r(3, 10)), (3, r(2, 5)), (5, r(2, 4)), (10, r(2, 6))))
        return f"log{str(b).translate(str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉'))} {b ** k} = ?", k
    # frac: a/b · n
    b = random.choice((3, 4, 5, 6, 8)); a = r(1, b - 1); n = b * r(3, 20)
    return f"{a}/{b} · {n} = ?", a * n // b


def math_problem(level, lang="ru"):
    """Пример и ответ. Лёгкий: ± до 20; средний: ×, ÷, скобки; сложный: формулы и уравнения (math_hard)."""
    r = random.randint
    if level == "easy":
        a, b = r(1, 20), r(1, 20)
        if random.random() < .5:
            return f"{a} + {b} = ?", a + b
        a, b = max(a, b), min(a, b)
        return f"{a} − {b} = ?", a - b
    if level == "hard":
        return math_hard(lang)
    kind = random.choice(("mul", "div", "paren", "mix", "add"))  # средний
    if kind == "mul":
        a, b = r(6, 19), r(6, 19)
        return f"{a} × {b} = ?", a * b
    if kind == "div":
        b, q = r(3, 15), r(3, 15)
        return f"{b * q} ÷ {b} = ?", q
    if kind == "paren":
        a, b, c = r(2, 20), r(2, 20), r(2, 9)
        return f"({a} + {b}) × {c} = ?", (a + b) * c
    if kind == "add":
        a, b = r(100, 999), r(10, 99)
        return f"{a} + {b} = ?", a + b
    a, b = r(3, 12), r(3, 12)
    c = r(5, min(60, a * b - 1))  # ответ всегда положительный (на цифровой клавиатуре нет минуса)
    return f"{a} × {b} − {c} = ?", a * b - c
AVA_SIG = lambda uid: ""  # подпись ссылки на аватарку (задаёт сервер)
CHAT_KEEP, CHAT_MAX = 40, 150   # чат комнаты: сколько хранить, длина сообщения
CHAT_LINK = re.compile(r"(https?://|www\.|t\.me/|telegram\.me|@[A-Za-z0-9_]{4,}|\b[a-z0-9-]+\s?\.\s?(?:[a-z]{2,}|рф)\b)", re.I)


def clean_chat(text):
    """Текст сообщения: без управляющих символов, без ссылок и @username (против спама), до CHAT_MAX символов."""
    if not isinstance(text, str):
        return ""
    text = "".join(ch for ch in text if ch.isprintable() or ch == " ")
    text = re.sub(r"\s+", " ", text).strip()[:CHAT_MAX]
    return "" if CHAT_LINK.search(text) else text


QTOPICS = ("all", "sci", "chem", "phys", "hist", "geo", "art", "film", "music", "sport", "nature", "tech", "food", "games", "health")
def parse_topic(v):
    """Темы «Викторины»: 'all' или несколько через запятую ('sci,hist'). Неизвестные отбрасываем."""
    if not isinstance(v, str) or len(v) > 120:
        return None
    ts = sorted({x for x in v.split(",") if x in QTOPICS and x != "all"})
    return ",".join(ts) if ts and len(ts) < len(QTOPICS) - 1 else "all"


QUIZ = {}  # язык -> вопросы викторины-битвы (content/quiz.json; первый вариант — верный)
BETWEEN = 3.0                              # пауза между раундами — показать ответ


def load_words(folder):
    QUIZ.update(json.loads((folder.parent / "content" / "quiz.json").read_text(encoding="utf-8")))
    qd = folder.parent / "content" / "qd_draw.json"
    if qd.exists():
        QD.update(json.loads(qd.read_text(encoding="utf-8")))
    for lang in langs.LANGS:
        order = (folder / f"{lang}.txt").read_text(encoding="utf-8").split()
        WORDS[lang] = set(order)
        TIERS[lang] = json.loads((folder / f"{lang}.json").read_text(encoding="utf-8"))
        n = max(2000, min(TIERS[lang].get("common", 6000), 8000))
        bad_p = folder / f"{lang}_bad.txt"  # неприличные слова: игра их сама не показывает (а введённые игроком — принимаются)
        bad = set(bad_p.read_text(encoding="utf-8").split()) if bad_p.exists() else set()
        COMMON[lang] = [w for w in order[150:n] if w not in bad]  # без самых служебных слов в начале
        BOT_WORDS[lang] = [w for w in order[150:40000] if w not in bad and 3 <= len(w) <= 10]  # Бризик: частые приличные слова
        ana = folder / f"{lang}_ana.txt"  # загадки «Анаграмм»: только существительные и прилагательные (ru, en)
        ANAGRAM[lang] = [w for w in ana.read_text(encoding="utf-8").split() if w and w not in bad] if ana.exists() else []
        rel = folder / f"draw_rel_{lang}.json"  # «Крокодил»: близкие по смыслу слова — для подсказки «близко!»
        if rel.exists():
            DRAW_REL[lang] = {k: set(v) for k, v in json.loads(rel.read_text(encoding="utf-8")).items()}
        dw = folder / f"draw_{lang}.txt"  # «Крокодил»: слова, которые легко нарисовать (слово<TAB>сложность)
        if dw.exists():
            DRAW[lang] = [(a, int(b)) for a, _, b in (l.partition("\t") for l in dw.read_text(encoding="utf-8").splitlines()) if a and b.isdigit() and a not in bad]


MORPH = None  # полный морфологический словарь русского (pymorphy3): все формы всех слов, ~20 МБ памяти
try:
    import pymorphy3
    MORPH = pymorphy3.MorphAnalyzer(lang="ru")
except Exception:  # нет библиотеки — работаем только со списком слов
    MORPH = None
NOT_WORD = {"Name", "Surn", "Patr", "Geox", "Orgn", "Abbr", "Init", "Erro", "Dist"}


def is_word(word, lang):
    """Есть ли слово: сначала большой список, для русского — ещё и полный словарь форм (без имён и названий)."""
    if word in WORDS[lang]:
        return True
    if lang == "ru" and MORPH is not None and len(word) <= 30:
        try:
            return any(p.is_known and not (NOT_WORD & p.tag.grammemes) for p in MORPH.parse(word))
        except Exception:
            return False
    return False


def chain_letter(word, lang):
    skip = langs.CHAIN_SKIP.get(lang, "")
    for ch in reversed(word):
        if ch not in skip:
            return ch
    return word[-1]


def near(a, b):
    """Опечатка: слова отличаются на одну букву (замена, лишняя или пропущенная)."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    s, l = (a, b) if len(a) < len(b) else (b, a)
    return any(l[:i] + l[i + 1:] == s for i in range(len(l)))


def draw_mask(word, n, salt=""):
    """«Крокодил»: «_ _ _ _» с n открытыми буквами (позиции свои в каждом раунде, но не меняются внутри раунда)."""
    rnd = random.Random(word + salt + str(SALT))
    idx = set(rnd.sample(range(len(word)), min(n, max(0, len(word) - 2))))
    return " ".join(ch if i in idx or not ch.isalpha() else "_" for i, ch in enumerate(word))


def norm(word, lang="ru"):
    return langs.norm(word, lang)


# ---------- Модель ----------
CC_OF = lambda uid: ""  # код страны игрока (задаёт сервер)
BOT_ID = -1  # шахматный бот — особый «игрок» без соединения
# ---------- Бризик: честный тренировочный бот, пока друг не пришёл (2.01.2027) ----------
# Играет средне (человек выигрывает чаще), ошибается и думает с разной скоростью; когда заходит человек — уходит.
# За партии с ним не даются Briz, очки недели и рейтинг.
TRAINER_MODES = ("quiz", "math", "anagram", "bomb", "chain", "draw")
QD = {}  # «Крокодил» для Бризика: язык -> слово -> несколько настоящих рисунков людей (Google Quick, Draw!, CC BY 4.0)
TRAINER_WAIT = 10  # сколько секунд одному в комнате, прежде чем предложить Бризика («Сыграть с Бризиком? Да/Нет»)
TRAINER_NAME = {"ru": "Бризик", "uk": "Бризік"}  # аватарка — робот Бризик (img/brizik_face.png), подпись «бот» в приложении
TRAINER_SAY = {
    "ru": {"hi": ["Привет! Сыграем, пока ждём друга? 🙂", "Я Бризик, тренировочный бот. Поехали!"],
           "oops": ["Упс 😅", "Ой, не то…", "Эх, чуть-чуть!"], "nice": ["Ого, быстро!", "Вот это да!", "Красиво 👏"],
           "win": ["Повезло мне 😄 Ещё одну?", "Хорошая партия! Реванш?"], "lose": ["Классная игра! 🎉", "Ты сильный! Ещё раз?"],
           "friend": ["Твой друг здесь! Удачной игры 👋"]},
    "en": {"hi": ["Hi! Let's play while we wait for your friend 🙂", "I'm Brizik, a practice bot. Let's go!"],
           "oops": ["Oops 😅", "Oh, not that…", "So close!"], "nice": ["Wow, fast!", "Nice one 👏"],
           "win": ["Lucky me 😄 One more?", "Good game! Rematch?"], "lose": ["Great game! 🎉", "You're good! Again?"],
           "friend": ["Your friend is here! Have fun 👋"]},
}
BOT_WORDS = {}  # язык -> частые слова для Бомбы и Цепочки (бот не называет редких слов)
BOT_NAMES = {"easy": "🤖 Бот · легко", "normal": "🤖 Бот · средне", "hard": "🤖 Бот · сложно"}
BOT_NAMES_EN = {"easy": "🤖 Bot · easy", "normal": "🤖 Bot · medium", "hard": "🤖 Bot · hard"}
BOT_POOL = None          # поток для расчёта ходов бота (один на сервер, чтобы не нагружать)
BOT_SEM = None


class BotWS:
    """Заглушка соединения для бота: «в сети», но сообщения ему не отправляются."""
    closed = False
    bot = True


class Player:
    def __init__(self, uid, name, frame, cos=None):
        self.id, self.name, self.frame = uid, name, frame
        self.cos = cos or {}  # украшения из магазина: сердечко, бомба, взрыв, стиль слога
        self.ws = None
        self.lives = LIVES
        self.alive = False
        self.spectator = False
        self.offline_since = None
        self.words = 0

    def view(self):
        return {"id": self.id, "name": self.name, "frame": self.frame, "lives": self.lives,
                "alive": self.alive, "online": self.ws is not None, "spectator": self.spectator, "cos": self.cos,
                "av": AVA_SIG(self.id) if self.id > 0 else None, "bot": self.id == BOT_ID, "cc": CC_OF(self.id)}


class Room:
    def __init__(self, code, host, mode, public, lang):
        self.code, self.host, self.mode, self.public, self.lang = code, host, mode, public, lang
        self.topic = "all"         # тема «Викторины»
        self.chat = []             # последние сообщения чата комнаты (до CHAT_KEEP)
        self.chat_seq = 0
        self.rounds = None         # своё число раундов (5–20) или None — по умолчанию для режима          # номер сообщения (клиент по нему убирает дубли)
        self.draw_offer = None     # кто предложил ничью в шахматах
        self.bot = None            # уровень шахматного бота, если играем против него
        self.bot_busy = False
        self.round_len = 0.0       # длина текущего раунда (для полоски времени)
        self.level = "normal"      # уровень «Бомбы»/«Цепочки»: easy, normal, hard
        self.tc = "5+0"            # контроль времени в шахматах
        self.ranked = False        # рейтинговая партия (только случайные соперники, 1 на 1)
        self.rating_delta = {}     # uid -> {"old": ..., "new": ...} после рейтинговой партии
        self.away = {}             # uid -> сколько раз сворачивал приложение на своём ходу (рейтинговая игра)
        self.away_since = {}       # uid -> когда свернул
        self.away_secs = {}        # uid -> сколько секунд был вне приложения на своём ходу
        self.log_id = None         # номер записи партии в журнале (для жалоб)
        self.auto = False          # автостарт — только у комнат «быстрой игры»; свою комнату ведущий запускает сам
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
        self.bomb_moves = 0        # ходов в текущем круге
        self.bomb_lap = 0          # номер круга: каждый круг время на ход на 1 сек меньше
        self.turn_no = 0           # номер хода: слово от прошлого хода не засчитывается
        self.participants = []     # (id, имя, рамка) — кто начал партию, для рейтинга
        self.scores, self.progress = {}, {}  # очки и прогресс в режимах с раундами
        self.game = None                      # настольная игра (board.py)
        self.round, self.answer, self.round_winner = 0, "", None
        self.options, self.correct, self.answers, self.gains, self.asked = [], -1, {}, {}, set()
        self.between_until = 0.0
        self.strokes = []          # «Крокодил»: линии текущего рисунка (для тех, кто зашёл посреди раунда)
        self.guessed = {}          # «Крокодил»: кто угадал в этом раунде -> очки
        self.drawn = set()         # «Крокодил»: какие слова уже были в партии
        self.hint_n = 0            # «Крокодил»: сколько букв подсказки открыто
        self.dsync_at = {}         # «Крокодил»: когда игрок последний раз просил рисунок
        self.tries = {}            # «Крокодил»: попыток угадать за раунд
        self.choices = []          # «Крокодил»: 3 слова на выбор художнику (пусто — слово уже выбрано)
        self.touched = time.time()
        self.created = self.touched   # для аналитики: сколько ждали до первой партии
        self.seen = {}                # uid -> имя: все люди, кто заходил (для «сыграть снова» по старой ссылке)
        self.games = 0                # сколько партий сыграли в комнате
        self.played = set()           # кто реально играл в партиях (не зрители) — только их зовёт «сыграть снова»
        self.idle_since = self.touched  # с какого момента комната ждёт в лобби (время ожидания до старта)

    def get(self, uid):
        return next((p for p in self.players if p.id == uid), None)

    def active(self):
        return [p for p in self.players if not p.spectator]

    def alive(self):
        return [p for p in self.players if p.alive]

    def snapshot(self):
        return {
            "code": self.code, "host": self.host, "mode": self.mode, "public": self.public, "auto": self.auto, "state": self.state,
            "ranked": self.ranked, "ratingDelta": {str(k): v for k, v in self.rating_delta.items()},
            "lang": self.lang, "level": self.level, "tc": self.tc, "total": self.round_len, "topic": self.topic, "pnames": {str(u): n for u, n, _ in (self.participants or [])}, "drawOffer": self.draw_offer, "left": round(max(0.0, self.deadline - time.time()), 1) if self.state == "play" else None,
            "players": [p.view() for p in self.players], "turn": self.turn, "prompt": self.prompt,
            "typing": self.typing, "winner": self.winner, "bombNo": self.bomb_no, "lastWord": self.last_word,
            "autostartIn": max(0, round(self.autostart_at - time.time())) if self.autostart_at else None,
            "used": len(self.used), "turnNo": self.turn_no,
            "scores": {str(k): v for k, v in self.scores.items()}, "progress": {str(k): v for k, v in self.progress.items()},
            "round": self.round, "rounds": self.rounds or ROUNDS.get(self.mode, 0) or min(24, 3 * max(1, len(self.alive()))), "roundsSet": self.rounds, "between": self.between_until > time.time(),
            "answer": self.answer if self.between_until > time.time() or self.state == "over" else "",
            "roundWinner": self.round_winner,
            "game": self.game.view() if self.game and self.mode in BOARD else None,
            "options": self.options if self.mode == "quiz" else [],
            "answered": [str(k) for k in self.answers] if self.mode == "quiz" else [],
            "correct": self.correct if self.mode == "quiz" and (self.between_until > time.time() or self.state == "over") else None,
            "picks": {str(k): v[0] for k, v in self.answers.items()} if self.mode == "quiz" and self.between_until > time.time() else {},
            "gains": {str(k): v for k, v in self.gains.items()} if self.between_until > time.time() else {},
            "guessed": [str(k) for k in self.guessed] if self.mode == "draw" else [],
            "choosing": bool(self.choices) if self.mode == "draw" else False,
            "againVotes": [str(u) for u in getattr(self, "again_votes", ())] if self.state == "over" else [],
            "trainer": bool(getattr(self, "trainer", False)),
            "botIn": self.bot_offer_in(),
        }

    def bot_offer_in(self):
        """Через сколько секунд предложить Бризика (None — не предлагаем)."""
        if self.mode not in TRAINER_MODES or self.state != "lobby" or self.ranked or self.bot or getattr(self, "trainer", False) or getattr(self, "trainer_declined", False):
            return None
        if len([p for p in self.players if p.id != BOT_ID and not p.spectator]) != 1:
            return None
        return max(0, round(TRAINER_WAIT - (time.time() - self.idle_since)))


class Hub:
    """Все комнаты и подключения. Живёт в памяти процесса (после перезапуска комнаты пропадают)."""

    def __init__(self, on_win, on_ranked=None, get_rating=None, on_log=None):
        self.rooms = {}
        self.user_room = {}   # uid -> code
        self.conns = {}       # uid -> ws
        self.on_win = on_win  # колбэк: запись результата в базу (обычная функция)
        self.on_ranked = on_ranked    # колбэк: пересчёт рейтинга после рейтинговой партии
        self.on_log = on_log          # колбэк: записать рейтинговую партию в журнал (защита от подсказок)
        self.get_rating = get_rating  # колбэк: текущий рейтинг игрока
        self.queue = {}               # (игра, язык) -> [(uid, имя, рамка, рейтинг, когда встал)] — очередь рейтинговой игры
        self.cos = {}         # uid -> украшения (присылает клиент при подключении)
        self.sending = set()
        self.queues = {}
        self.senders = {}
        self.chat_times = {}  # uid -> время последних сообщений в чат (антиспам)
        self.hidden = set()   # uid, у кого приложение свёрнуто (приглашение тогда шлёт бот)
        self.on_close = None  # колбэк: комната закрылась (запомнить для «сыграть снова» и аналитики)
        self.is_reserved = None  # колбэк: код занят недавно закрытой комнатой
        self.seen_get = None  # колбэк: (uids, kind) -> {ключ: когда видел} — что игроки уже видели (вопросы, слова)
        self.trainer_skill = {}  # uid -> сила Бризика для этого игрока (подстраивается после каждой партии)
        self.seen_add = None  # колбэк: (uids, kind, ключ) — запомнить
        self.frozen = False   # сервер останавливается: игровые команды больше не принимаем
        self.on_ev = None     # колбэк: событие аналитики (uid, ev, game, val)
        self.on_play = None   # колбэк: содержимое игры (слова, ответы, чат, рисунки) — для аналитики

    # ----- бесшовный перезапуск: комнаты переживают перезапуск сервера -----
    def save_state(self, path):
        """Перед остановкой: сохранить комнаты на диск (без соединений). После запуска load_state вернёт их."""
        import pickle
        keep = [(p, p.ws) for r in self.rooms.values() for p in r.players]
        try:
            for p, _ in keep:
                p.ws = None
            data = pickle.dumps({"ts": time.time(), "rooms": self.rooms, "user_room": self.user_room}, protocol=pickle.HIGHEST_PROTOCOL)
        finally:
            for p, ws in keep:
                p.ws = ws
        tmp = str(path) + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        return len(self.rooms)

    def load_state(self, path, max_age=180):
        """После запуска: поднять сохранённые комнаты. Все отметки времени сдвигаем на время простоя,
        игрокам даём время переподключиться (приложение само подключится и вернётся в комнату)."""
        import pickle
        try:
            with open(path, "rb") as f:
                data = pickle.load(f)
        except FileNotFoundError:
            return 0
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        now = time.time()
        down = now - data.get("ts", now)
        if down > max_age:
            return 0
        delta = down + 8  # +8 с сверх простоя: пока игроки переподключаются, таймеры фактически стоят

        def shift(obj, depth=0):
            d = getattr(obj, "__dict__", None)
            if d is None or depth > 2:
                return
            for k, v in list(d.items()):
                if isinstance(v, float) and 1.6e9 < v < 2.5e9:  # похоже на отметку времени
                    d[k] = v + delta
                elif isinstance(v, dict):
                    for kk, vv in list(v.items()):
                        if isinstance(vv, float) and 1.6e9 < vv < 2.5e9:
                            v[kk] = vv + delta
                elif hasattr(v, "__dict__") and not isinstance(v, type):
                    shift(v, depth + 1)
        for room in data["rooms"].values():
            shift(room)
            room.bot_busy = False  # ход бота, который считался при остановке, пересчитаем заново
            for p in room.players:
                p.ws = None
                if p.id != BOT_ID:
                    p.offline_since = now + 25  # ~45 с на переподключение
                else:
                    p.ws = BotWS()
        self.rooms.update(data["rooms"])
        self.user_room.update({u: c for u, c in data["user_room"].items() if c in self.rooms})
        return len(data["rooms"])

    # ----- Бризик -----
    def bot_say(self, room, kind):
        L = TRAINER_SAY["ru" if room.lang in ("ru", "uk", "be", "kk") else "en"]
        now = time.time()
        room.chat_seq += 1
        m = {"id": BOT_ID, "n": TRAINER_NAME.get(room.lang, "Brizik"), "x": random.choice(L[kind]), "ts": int(now), "s": room.chat_seq}
        room.chat = (room.chat + [m])[-CHAT_KEEP:]
        self.broadcast(room, {"t": "chat", "code": room.code, "m": m})

    def add_trainer(self, room):
        """Ведущий один в лобби 15 с — Бризик сам заходит в комнату (ведущий жмёт «Начать» или ждёт друга)."""
        if room.bot_offer_in() != 0 or getattr(room, "trainer_declined", False):
            return False
        bot = Player(BOT_ID, TRAINER_NAME.get(room.lang, "Brizik"), "breeze")
        bot.ws = BotWS()
        room.players.append(bot)
        room.trainer = True
        room.tskill = self.trainer_skill.get(room.host, 0.5)
        self.ev(room.host, "trainer", room.mode, {"code": room.code, "skill": room.tskill, "wait": round(time.time() - room.idle_since), "auto": True})
        self.bot_say(room, "hi")
        self.update_autostart(room)  # в быстрой игре партия с Бризиком стартует сама через 15 с (если не придёт живой соперник)
        self.push_room(room)
        return True

    async def start_trainer(self, room, uid):  # ведущий ответил «Да» на «Сыграть с Бризиком?» — Бризик заходит, партия начинается
        if uid != room.host:
            return "hostonly"
        if not getattr(room, "trainer", False) and not self.add_trainer(room):
            return None
        return await self.start(room, uid)

    def end_trainer(self, room, reason):
        """Бризик уходит (пришёл человек или ведущий закончил): партия с ним прекращается, комната — снова в лобби."""
        bot = room.get(BOT_ID)
        if not getattr(room, "trainer", False):
            return
        if reason == "friend":
            self.bot_say(room, "friend")
            self.ev(room.host, "trainer_off", room.mode, {"code": room.code, "why": "friend", "state": room.state})
        if bot:
            room.players.remove(bot)
        room.trainer, room.tplan, room.trainer_game = False, None, False
        if room.state in ("play", "over"):
            room.state, room.winner, room.turn, room.deadline, room.between_until, room.game = "lobby", None, None, 0.0, 0.0, None
            room.scores, room.progress, room.choices, room.participants = {}, {}, [], []
            room.typing, room.prompt, room.answer, room.answers, room.gains, room.options = "", "", "", {}, {}, []
            room.used, room.last_word, room.round, room.round_winner, room.correct = set(), None, 0, None, -1
            room.strokes, room.guessed, room.again_votes = [], {}, set()
            for p in room.players:
                p.alive, p.spectator, p.lives, p.words = False, False, LIVES, 0
        room.idle_since = time.time()

    def trainer_word(self, room):
        """Слово для Бомбы/Цепочки из частых слов: подходит к слогу/букве и ещё не было."""
        rx = langs.word_re(room.lang)
        fit = []
        for w in BOT_WORDS.get(room.lang) or COMMON.get(room.lang, []):  # только заранее очищенный список частых слов
            if (w.startswith(room.prompt) if room.mode == "chain" else room.prompt in w) and w not in room.used and rx.fullmatch(w):
                fit.append(w)
                if len(fit) >= 40:
                    break
        return random.choice(fit) if fit else None  # не нашёл — честно «не успел» (взрыв)

    async def trainer_act(self, room, now):
        """Раз в 0.2 с: что делает Бризик в этот момент. План на ход/раунд составляется один раз — без «подглядывания»."""
        bot = room.get(BOT_ID)
        if not bot or not bot.alive or room.state != "play":
            return
        if room.mode == "draw":
            return await self.trainer_draw(room, now)
        s = getattr(room, "tskill", 0.5)
        if room.mode in SCORED:  # резинка: отстаёт человек — Бризик чуть слабеет, ведёт — чуть сильнее
            me = max((v for u, v in room.scores.items() if u != BOT_ID), default=0)
            diff = room.scores.get(BOT_ID, 0) - me
            unit = 20 if room.mode == "quiz" else 1
            s = min(0.9, max(0.15, s - 0.15 * (diff >= 2 * unit) + 0.08 * (diff <= -2 * unit)))
        else:
            human = [p for p in room.alive() if p.id != BOT_ID]
            if human and bot.lives > human[0].lives:
                s -= 0.12
            elif human and bot.lives < human[0].lives:
                s += 0.06
        plan = getattr(room, "tplan", None)
        if room.mode in SCORED:
            if room.between_until or room.choices or not room.deadline:
                return
            key = ("r", room.round, room.turn_no)
        else:
            if room.turn != BOT_ID:
                return
            key = ("t", room.turn_no)
        if not plan or plan["key"] != key:
            left = max(1.0, room.deadline - now)
            if room.mode == "quiz":
                ok = random.random() < 0.3 + 0.55 * s
                wrong = [i for i in range(len(room.options)) if i != room.correct] or [room.correct]
                k = room.correct if ok else random.choice(wrong)
                at = now + min(left - 0.5, random.triangular(2.5, left - 0.5, 4 + 6 * (1 - s)))
                plan = {"key": key, "at": at, "do": "answer", "k": k, "skip": random.random() < 0.08}
            elif room.mode in ("math", "anagram"):
                ok = random.random() < (0.25 + 0.6 * s if room.mode == "math" else 0.2 + 0.6 * s)
                lo, mode_t = (4, 9) if room.mode == "math" else (6, 14)
                at = now + min(left - 0.8, random.triangular(lo, left, mode_t * (1.4 - 0.6 * s)))
                plan = {"key": key, "at": at, "do": "scored", "skip": not ok}
            else:  # Бомба / Цепочка
                word = self.trainer_word(room)
                ok = word is not None and random.random() < (0.55 + 0.4 * s) * min(1.0, left / 5)
                at = now + min(max(0.8, left - 0.6), random.uniform(1.2, 2.2 + 3.5 * (1 - s)))
                plan = {"key": key, "at": at, "do": "word", "w": word, "skip": not ok, "typed": 0}
            room.tplan = plan
        if plan.get("done"):
            return
        if plan["do"] == "word" and not plan["skip"] and plan["w"]:  # «печатает» слово — как человек
            frac = 1 - (plan["at"] - now) / 1.0
            n = max(0, min(len(plan["w"]), int(frac * len(plan["w"]))))
            if n > plan["typed"]:
                plan["typed"] = n
                room.typing = plan["w"][:n]
                for p in room.players:
                    if p.ws is not None:
                        self.send(p.ws, {"t": "typing", "text": room.typing})
        if now < plan["at"]:
            return
        plan["done"] = True
        if plan["skip"]:
            if random.random() < 0.3:
                self.bot_say(room, "oops")
            return
        if plan["do"] == "answer":
            await self.submit_answer(room, BOT_ID, plan["k"])
        elif plan["do"] == "scored":
            await self.submit_scored(room, BOT_ID, room.answer)
        else:
            await self.submit(room, BOT_ID, plan["w"], room.turn_no)

    async def trainer_draw(self, room, now):
        """Крокодил с Бризиком: рисует настоящий рисунок человека кусочками (как рукой) или угадывает рисунок игрока."""
        if room.between_until or not room.deadline:
            return
        s = getattr(room, "tskill", 0.5)
        plan = getattr(room, "tplan", None)
        if room.turn == BOT_ID:
            if room.choices:  # выбирает слово
                key = ("pick", room.round)
                if not plan or plan["key"] != key:
                    room.tplan = plan = {"key": key, "at": now + random.uniform(1.8, 3.5)}
                if now >= plan["at"]:
                    ok = [i for i, w in enumerate(room.choices) if w in QD.get(room.lang, {})]
                    self.draw_pick(room, random.choice(ok) if ok else -1)
                return
            key = ("draw", room.round)
            if not plan or plan["key"] != key:
                variants = QD.get(room.lang, {}).get(room.answer) or []
                chunks = []  # [(точки, последний кусок линии?)]
                for stroke in (random.choice(variants) if variants else []):
                    for i in range(0, len(stroke) - 2, 10):  # по 5–6 точек, с общей точкой — линия непрерывная
                        chunks.append((stroke[i:i + 12], i + 12 >= len(stroke)))
                room.tplan = plan = {"key": key, "q": chunks, "at": now + random.uniform(0.8, 1.6)}
            while plan["q"] and now >= plan["at"]:
                pts, last = plan["q"].pop(0)
                if len(pts) >= 4 and len(room.strokes) < 1500:
                    seg = {"p": pts, "c": 0, "w": 1, "s": False}
                    room.strokes.append(seg)
                    self.broadcast(room, dict(seg, t="stroke"))
                plan["at"] += random.uniform(0.45, 0.9) if last else random.uniform(0.09, 0.16)
            return
        if room.choices or BOT_ID in room.guessed:  # рисует человек — Бризик угадывает
            return
        drawn = sum(len(sg.get("p", [])) for sg in room.strokes) // 2  # сколько точек нарисовано
        key = ("guess", room.round)
        if not plan or plan["key"] != key:
            room.tplan = plan = {"key": key, "at": now + random.uniform(4, 7), "n": 0}
        if now < plan["at"] or drawn < 25 or plan["n"] >= 7:
            return  # пока почти ничего не нарисовано — смотрит
        plan["n"] += 1
        plan["at"] = now + random.uniform(3.5, 7.5)
        p = min(0.9, (0.15 + 0.6 * s) * min(1.0, drawn / 140) + 0.15 * room.hint_n + 0.05 * plan["n"])
        if random.random() < p:
            await self.submit_scored(room, BOT_ID, room.answer)
            return
        near = list(DRAW_REL.get(room.lang, {}).get(room.answer, ()))
        pool = near if near and random.random() < 0.5 else [w for w, _ in DRAW.get(room.lang, [])]
        wrong = [w for w in pool if w != room.answer]
        if wrong:
            await self.submit_scored(room, BOT_ID, random.choice(wrong))

    def pick_fresh(self, room, kind, items, key):
        """Выбрать то, чего игроки комнаты ещё не видели (в прошлых партиях тоже); если новое кончилось — давно виденное."""
        uids = [p.id for p in room.alive() if p.id > 0 and p.id != BOT_ID]
        cache = getattr(room, "seen_cache", None)
        if cache is None or cache.get("_uids") != uids:
            cache = {"_uids": uids}
            if self.seen_get and uids:
                try:
                    for k in ("quiz", "draw", "ana"):
                        cache[k] = self.seen_get(uids, k)
                except Exception:  # noqa: BLE001 — без памяти просто выбираем случайно
                    pass
            room.seen_cache = cache
        seen = cache.get(kind) or {}
        fresh = [x for x in items if key(x) not in seen]
        if fresh:
            return fresh
        old = sorted(items, key=lambda x: seen.get(key(x), 0))  # всё видели — берём самое давнее
        return old[:max(3, len(old) // 10)]

    def mark_seen(self, room, kind, k):
        cache = getattr(room, "seen_cache", None)
        if cache is not None:
            cache.setdefault(kind, {})[k] = time.time()
        if self.seen_add:
            try:
                self.seen_add([p.id for p in room.alive() if p.id > 0 and p.id != BOT_ID], kind, k)
            except Exception:  # noqa: BLE001
                pass

    def ev(self, uid, ev, game=None, val=None):
        if self.on_ev and uid and uid > 0:
            try:
                self.on_ev(uid, ev, game, val)
            except Exception:  # noqa: BLE001 — аналитика не должна ломать игру
                pass

    def play_log(self, room, uid, kind, data):
        if self.on_play and not room.ranked:
            try:
                self.on_play(room, uid, kind, data)
            except Exception:  # noqa: BLE001
                pass

    # ----- отправка -----
    # Отправка не ждёт сеть: игровая логика никогда не стоит из-за медленного игрока.
    # Кто не принимает сообщение 3 секунды — того отключаем (он переподключится).
    def send(self, ws, msg):
        if ws is None or ws.closed or getattr(ws, "bot", False):
            return
        q = self.queues.get(id(ws))
        if q is None:  # одна очередь и один отправитель на сокет
            q = self.queues[id(ws)] = asyncio.Queue(maxsize=60)
            task = asyncio.ensure_future(self._sender(ws, q))
            self.sending.add(task)
            self.senders[id(ws)] = task
            task.add_done_callback(self.sending.discard)
        try:
            q.put_nowait(json.dumps(msg, ensure_ascii=False))
        except asyncio.QueueFull:  # не успевает принимать — отключаем, он переподключится
            asyncio.ensure_future(ws.close())

    async def _sender(self, ws, q):
        try:
            while not ws.closed:
                data = await q.get()
                await asyncio.wait_for(ws.send_str(data), 3)
        except Exception:
            try:
                await ws.close()
            except Exception:
                pass
        finally:
            self.queues.pop(id(ws), None)
            self.senders.pop(id(ws), None)

    def drop_sender(self, ws):
        task = self.senders.pop(id(ws), None)
        self.queues.pop(id(ws), None)
        if task:
            task.cancel()

    def broadcast(self, room, msg, skip=None):
        for p in room.players:
            if p.ws is not None and p.id != skip:
                self.send(p.ws, msg)

    def on_chat(self, room, uid, text):
        """Сообщение в чат комнаты: не чаще раза в секунду и не больше 8 за 15 секунд."""
        p = room.get(uid)
        if not p or room.bot:
            return None
        now = time.time()
        if len(self.chat_times) > 500:  # забываем тех, кто давно не писал
            self.chat_times = {u: v for u, v in self.chat_times.items() if v and now - v[-1] < 15}
        times = [x for x in self.chat_times.get(uid, []) if now - x < 15]
        if (times and now - times[-1] < 1.0) or len(times) >= 8:
            return {"t": "error", "code": "chatfast"}
        text = clean_chat(text)
        if not text:
            return {"t": "error", "code": "chatbad"} if isinstance(text, str) else None
        times.append(now)
        self.chat_times[uid] = times
        room.chat_seq += 1
        room.touched = now  # переписка тоже держит комнату живой
        m = {"id": uid, "n": p.name, "x": text, "ts": int(now), "s": room.chat_seq}
        room.chat = (room.chat + [m])[-CHAT_KEEP:]
        self.broadcast(room, {"t": "chat", "code": room.code, "m": m})
        self.play_log(room, uid, "chat", {"x": text})
        return None

    def game_over(self, room, winner):
        """Конец партии с живыми игроками: статистика + Briz за игру с друзьями (тем, кто дождался конца)."""
        started = getattr(room, "play_started", 0) or 0
        room.idle_since = time.time()  # партия кончилась — отсюда считаем ожидание следующей
        if getattr(room, "rewarded_at", None) == started:  # эта партия уже засчитана — второй вызов ничего не даёт
            return
        room.rewarded_at = started
        secs = time.time() - (started or time.time())
        if getattr(room, "trainer_game", False):  # партия с Бризиком — без наград; подстраиваем его силу
            human_won = winner is not None and winner != BOT_ID
            host = room.host
            sk = self.trainer_skill.get(host, getattr(room, "tskill", 0.5))
            sk = min(0.85, max(0.2, sk + (0.07 if human_won else -0.1)))
            if len(self.trainer_skill) > 5000:
                self.trainer_skill.clear()
            self.trainer_skill[host] = room.tskill = sk
            self.ev(host, "trainer_end", room.mode, {"code": room.code, "win": human_won, "secs": round(secs),
                                                     "score": {str(k): v for k, v in (room.scores or {}).items()}, "skill": round(sk, 2)})
            if room.get(BOT_ID):
                self.bot_say(room, "lose" if human_won else "win")
            return
        # «играл по-настоящему»: в Бомбе/Цепочке назвал слово, в режимах на очки набрал очки, в шахматах сделал 5+ ходов
        if room.mode in BOARD:
            acted = {u for u, n in getattr(room, "moves_by", {}).items() if n >= 5}
        elif room.mode in SCORED:
            acted = {u for u, v in (room.scores or {}).items() if v > 0}
        else:
            acted = {p.id for p in room.players if p.words >= 1}
        present = {p.id for p in room.players if not p.spectator and p.ws is not None} & acted
        gains = self.on_win(winner, room.mode, room.participants, secs=secs, present=present) or {}
        for uid, (n, total) in gains.items():
            p = room.get(uid)
            if p and p.ws is not None:
                self.send(p.ws, {"t": "mpbriz", "n": n, "earned": total})

    def push_room(self, room):
        room.touched = time.time()
        self.broadcast(room, {"t": "room", "room": room.snapshot()})

    def public_list(self):
        out = []
        for r in self.rooms.values():
            if r.public and len(r.active()) < MAX_PLAYERS:
                out.append({"code": r.code, "mode": r.mode, "lang": r.lang, "level": r.level, "tc": r.tc, "state": r.state, "players": len(r.active()),
                            "host": (r.get(r.host).name if r.get(r.host) else ""),
                            "ps": [{k: v for k, v in p.view().items() if k in ("id", "name", "frame", "av")} for p in r.active()[:3]]})  # аватарки на главной
        out.sort(key=lambda x: (x["state"] != "lobby", -x["players"]))
        return out[:20]

    # ----- вход и выход -----
    def new_code(self):
        while True:
            code = "".join(secrets.choice(CODE_ABC) for _ in range(5))
            if code not in self.rooms and not (self.is_reserved and self.is_reserved(code)):  # код недавно закрытой комнаты не отдаём: по старой ссылке попали бы в чужую
                return code

    async def create(self, uid, name, frame, mode, public, lang, level="normal", tc="5+0"):
        await self.leave(uid)
        if len(self.rooms) >= MAX_ROOMS:
            return "busy"
        room = Room(self.new_code(), uid, mode, public, lang)
        room.level, room.tc = level, tc
        room.was_public = bool(public)
        self.rooms[room.code] = room
        self.ev(uid, "rcreate", mode, {"code": room.code, "public": bool(public)})
        return await self.join(uid, name, frame, room.code)

    async def join(self, uid, name, frame, code):
        room = self.rooms.get(str(code or "").upper())
        if not room:
            return "notfound"
        p = room.get(uid)
        if not p and (room.ranked or room.bot):
            return "full"  # в рейтинговую партию и партию с ботом посторонние не входят  # в рейтинговую партию входят только подобранные соперники
        if not p and uid != BOT_ID and getattr(room, "trainer", False):
            self.end_trainer(room, "friend")  # пришёл живой игрок — Бризик уступает место
        if not p:
            if self.user_room.get(uid) and self.user_room[uid] != room.code:
                await self.leave(uid)
            playing = room.state == "play"
            if playing and len([x for x in room.players if x.spectator]) >= MAX_SPECTATORS:
                return "full"
            cap = BOARD[room.mode][2] if room.mode in BOARD else MAX_PLAYERS  # в шахматах — двое
            if not playing and len(room.active()) >= cap:
                return "full"
            p = Player(uid, name, frame, self.cos.get(uid))
            p.spectator = playing  # во время партии — смотрим, со следующей играем
            room.players.append(p)
            if uid != BOT_ID:
                if uid != room.host:
                    self.ev(uid, "rjoin", room.mode, {"code": room.code, "host": room.host, "n": len(room.players), "wait": round(time.time() - room.created)})
                room.seen[uid] = name
        p.name, p.frame, p.cos = name, frame, self.cos.get(uid, p.cos)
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
            self.ev(uid, "rquit" if room.state == "play" and not p.spectator else "rleave", room.mode,
                    {"code": room.code, "state": room.state, "games": room.games, "in": round(time.time() - (getattr(room, "play_started", 0) or room.created))})
            if room.state == "play" and p.alive and room.turn == uid:
                await self.pass_bomb(room)  # бомба уходит следующему
            self.forfeit(room, uid)
            room.players.remove(p)
            getattr(room, "again_votes", set()).discard(uid)
            if room.state == "lobby":
                room.idle_since = time.time()  # кто-то ушёл — Бризик не прыгает в комнату сразу, снова ждём 15 с
        await self.after_change(room)

    def close_room(self, room):
        if self.on_close and room.code in self.rooms:
            try:
                self.on_close(room)
            except Exception:  # noqa: BLE001
                pass
        for p in room.players:
            if self.user_room.get(p.id) == room.code:
                self.user_room.pop(p.id, None)
        self.rooms.pop(room.code, None)

    def forfeit(self, room, uid):
        """Вышел или не вернулся во время раунда — техническое поражение, очки не считаются."""
        if room.state == "play" and room.mode in BOARD and room.game and uid in room.game.players:
            room.game.resign(uid)  # ушёл из партии — сдался
            room.turn = None if room.game.over else room.game.turn
        if room.state == "play" and room.mode in SCORED:
            room.scores.pop(uid, None)
            room.progress.pop(uid, None)
            room.gains.pop(uid, None)
            room.answers.pop(uid, None)

    async def after_change(self, room):
        if not [p for p in room.players if p.id != BOT_ID and (p.ws is not None or p.offline_since)]:
            self.close_room(room)
            return
        if room.ranked and room.state == "lobby" and len(room.players) < 2:  # соперник пропал до старта
            for p in room.players:
                self.send(p.ws, {"t": "error", "code": "rk_cancel"})
            self.close_room(room)
            return
        if not room.get(room.host):
            humans = [p for p in room.players if p.id != BOT_ID]
            room.host = (humans or room.players)[0].id
        if room.state == "play":
            await self.check_winner(room)
        self.update_autostart(room)
        self.push_room(room)

    async def disconnected(self, uid, ws):
        self.drop_sender(ws)
        if self.conns.get(uid) is ws:
            self.conns.pop(uid, None)
            self.cos.pop(uid, None)
            self.hidden.discard(uid)
            self.rq_leave(uid)
        room = self.rooms.get(self.user_room.get(uid))
        p = room.get(uid) if room else None
        if p and p.ws is ws:
            p.ws, p.offline_since = None, time.time()
            self.push_room(room)

    # ----- игра -----
    def update_autostart(self, room):
        if room.ranked:  # рейтинговая стартует сама; после партии — без реванша
            if room.state != "lobby":
                room.autostart_at = None
            elif not room.autostart_at and len([p for p in room.players if p.ws]) >= 2:
                room.autostart_at = time.time() + 3  # оба снова на связи — новый отсчёт
            return
        ready = room.state == "lobby" and room.public and room.auto and len([p for p in room.active() if p.ws]) >= 2
        if ready and not room.autostart_at:
            room.autostart_at = time.time() + PUBLIC_AUTOSTART
        elif not ready:
            room.autostart_at = None

    def pick_prompt(self, room):
        t = TIERS[room.lang]
        if room.mode == "chain":
            return chain_letter(room.last_word, room.lang) if room.last_word else random.choice(t["first"])
        n = room.bomb_no
        if room.level == "easy":  # только частые слоги
            pool = t["easy"]
        elif room.level == "hard":  # сразу редкие слоги
            pool = random.choice([t["mid"], t["hard"], t["hard"]])
        else:
            pool = t["easy"] if n < 2 else random.choice([t["easy"], t["mid"]]) if n < 4 else \
                random.choice([t["easy"], t["mid"], t["mid"], t["hard"]])
        return random.choice(pool)

    async def start(self, room, uid=None):
        if room.state != "lobby":
            return None  # уже идёт (двойное нажатие или автостарт)
        if uid is not None and uid != room.host:
            return "hostonly"
        online = [p for p in room.players if p.ws is not None]
        if len(online) < 2:
            return "need2"
        cap = BOARD[room.mode][2] if room.mode in BOARD else MAX_PLAYERS
        host = [p for p in online if p.id == room.host]
        playing = (host + [p for p in online if p.id != room.host])[:cap]  # в настольных — ведущий и первые зашедшие
        for p in room.players:
            p.spectator = p not in playing
            p.alive, p.lives, p.words = not p.spectator, LIVES, 0
        room.participants = [(p.id, p.name, p.frame) for p in playing]
        room.away, room.away_since, room.away_secs, room.log_id = {}, {}, {}, None
        random.shuffle(room.players)
        room.state, room.used, room.winner, room.last_word = "play", set(), None, None
        room.bomb_no, room.autostart_at, room.started_with = 0, None, len(room.alive())
        room.play_started, room.moves_by = time.time(), {}  # для Briz за игру с друзьями: короткие партии и бездействие не считаются
        room.trainer_game = any(p.id == BOT_ID for p in playing) and bool(getattr(room, "trainer", False))
        room.tplan = None
        room.again_votes = set()
        if not room.trainer_game:  # тренировки с Бризиком не считаются совместными партиями
            room.games += 1
            room.played |= {p.id for p in playing if p.id != BOT_ID}
            for p in playing:
                self.ev(p.id, "rstart", room.mode, {"code": room.code, "n": len(playing), "wait": round(room.play_started - room.idle_since), "game": room.games})
        if room.mode in BOARD:
            room.game = BOARD[room.mode][0]([p.id for p in playing], room.tc)
            room.draw_offer = None
            room.turn, room.round = room.game.turn, 0
        elif room.mode in SCORED:
            room.game = None
            room.turn, room.round = None, 0
            room.scores = {p.id: 0 for p in room.alive()}
            self.start_round(room)
        else:
            room.turn = room.alive()[0].id
            room.bomb_moves = room.bomb_lap = 0
            self.new_bomb(room)
        self.push_room(room)
        return None

    # ----- режимы с раундами: «Гонка» и «Анаграммы» -----
    def start_round(self, room):
        room.round += 1
        room.round_winner, room.answer, room.between_until, room.typing = None, "", 0.0, ""
        room.answers, room.gains = {}, {}
        pool = COMMON[room.lang]
        if room.mode == "draw":  # «Крокодил»: рисуют по очереди, остальные угадывают
            alive = room.alive()
            drawer = alive[(room.round - 1) % len(alive)]
            words = DRAW.get(room.lang) or DRAW.get("en") or [("кот", 1)]
            want = {"easy": (1,), "normal": (2,), "hard": (3,)}.get(room.level, (2,))  # каждый уровень — только свои слова (26.12)
            cands = [w for w, d in words if d in want and w not in room.drawn] or [w for w, _ in words if w not in room.drawn] or [w for w, _ in words]
            if drawer.id == BOT_ID and QD.get(room.lang):  # рисует Бризик — только слова, для которых есть настоящие рисунки
                cands = [w for w in QD[room.lang] if w not in room.drawn] or list(QD[room.lang])
            cands = self.pick_fresh(room, "draw", cands, lambda w: w)  # слова, которых эти игроки ещё не рисовали и не угадывали
            room.choices = random.sample(cands, min(3, len(cands)))
            room.drawn.update(room.choices)
            room.turn, room.answer, room.strokes, room.guessed, room.hint_n, room.tries = drawer.id, "", [], {}, 0, {}
            room.prompt = ""
            self.broadcast(room, {"t": "dclear"})  # новый раунд — у всех чистый лист (работает и в старых версиях приложения)
            self.send(drawer.ws, {"t": "draw_choices", "words": room.choices, "round": room.round})
            room.round_len = CHOOSE_SEC
            room.deadline = time.time() + CHOOSE_SEC
            room.turn_no += 1
            return
        elif room.mode == "math":  # пример одинаковый для всех; кто первый впишет ответ — берёт раунд
            room.prompt, ans = math_problem(room.level, room.lang)
            room.answer = str(ans)
        elif room.mode == "quiz":  # вопросы есть на русском и английском
            qs = QUIZ.get(room.lang) or QUIZ["en"]
            want = {"easy": (1,), "normal": (1, 2), "hard": (2, 3)}.get(room.level, (1, 2))  # сложность по уровню
            tset = None if room.topic == "all" else set(room.topic.split(","))
            fit = [i for i, q in enumerate(qs) if q.get("d", 1) in want and (tset is None or q.get("c") in tset)
                   and (tset is not None or q.get("c") != "games" or zlib.crc32(q["q"].encode()) % 3 == 0)]  # «Игр» в базе в разы больше — в общей теме берём треть
            if len(fit) < 10:  # мало вопросов такой темы/сложности — берём тему целиком, потом все
                fit = [i for i, q in enumerate(qs) if tset is None or q.get("c") in tset] or list(range(len(qs)))
            free = [i for i in fit if i not in room.asked] or fit
            qkey = lambda i: str(zlib.crc32(qs[i]["q"].encode()))
            i = random.choice(self.pick_fresh(room, "quiz", free, qkey))  # вопросы, которых никто из игроков ещё не видел
            room.asked.add(i)
            self.mark_seen(room, "quiz", qkey(i))
            q = qs[i]
            opts = list(q["a"])
            if room.level == "easy" and len(opts) > 3:  # лёгкий: на один неверный вариант меньше
                opts = [opts[0]] + random.sample(opts[1:], len(opts) - 2)
            random.shuffle(opts)
            room.prompt, room.options, room.correct = q["q"], opts, opts.index(q["a"][0])
            room.answer = q["a"][0]
        elif room.mode == "anagram":
            cands = ANAGRAM.get(room.lang) or [w for w in pool if 5 <= len(w) <= 7 and len(set(w)) > 2]
            if room.level == "easy":    # частые короткие слова
                cands = [w for w in cands[:900] if len(w) <= 6] or cands
            elif room.level == "hard":  # длинные или редкие слова
                cands = [w for i, w in enumerate(cands) if len(w) >= 7 or (i > len(cands) // 2 and len(w) >= 6)] or cands
            word = random.choice(self.pick_fresh(room, "ana", cands, lambda w: w))
            self.mark_seen(room, "ana", word)
            letters = list(word)
            for _ in range(10):
                random.shuffle(letters)
                if "".join(letters) != word:
                    break
            room.prompt, room.answer = "".join(letters), word
        else:  # type
            cands = [w for w in pool if 4 <= len(w) <= 8]
            room.prompt = " ".join(random.sample(cands, 5))
            room.answer = room.prompt
            room.progress = {p.id: 0 for p in room.alive()}
        room.round_len = LEVEL_TIME.get(room.mode, {}).get(room.level, ROUND_TIME[room.mode])
        room.deadline = time.time() + room.round_len
        room.turn_no += 1

    async def end_round(self, room, winner):
        if room.mode == "quiz":  # очки за раунд начисляем только после показа ответа
            present = {p.id for p in room.alive()}
            room.gains = {u: v for u, v in room.gains.items() if u in present}
            for uid, pts in room.gains.items():
                room.scores[uid] = room.scores.get(uid, 0) + pts
                if pts and room.get(uid):
                    room.get(uid).words += 1
            best = max(room.gains.items(), key=lambda kv: kv[1], default=(None, 0))
            winner = best[0] if best[1] > 0 else None
            room.round_winner, room.deadline = winner, 0.0
            room.between_until = time.time() + BETWEEN + 1
            self.push_room(room)
            return
        if room.mode == "draw":
            room.prompt = room.answer  # показать слово всем
            winner = next(iter(room.guessed), None)
            if room.strokes:
                self.play_log(room, room.turn, "drawing", {"word": room.answer, "strokes": room.strokes, "guessed": list(room.guessed)})
        elif winner is not None:
            room.scores[winner] = room.scores.get(winner, 0) + 1
            p = room.get(winner)
            if p:
                p.words += 1
        room.round_winner = winner
        room.deadline = 0.0
        room.between_until = time.time() + BETWEEN
        self.push_room(room)

    async def finish_scored(self, room):
        room.state, room.turn, room.between_until = "over", None, 0.0
        ranked = sorted(room.scores.items(), key=lambda kv: -kv[1])
        best = ranked[0] if ranked else None
        tie = len(ranked) > 1 and ranked[1][1] == best[1]
        room.winner = best[0] if best and best[1] > 0 and not tie else None
        if room.started_with >= 2 and room.participants and room.mode != "type":
            self.game_over(room, room.winner)  # «Гонку» легко пройти скриптом — в рейтинг не идёт
            self.rate(room, room.winner)
        free = MAX_PLAYERS
        for p in room.players:
            p.spectator = free <= 0
            free -= 0 if p.spectator else 1
        self.push_room(room)

    def draw_pick(self, room, i):
        """«Крокодил»: художник выбрал слово (или время вышло) — начинаем рисовать."""
        word = room.choices[i] if 0 <= i < len(room.choices) else random.choice(room.choices)
        room.choices, room.answer = [], word
        self.mark_seen(room, "draw", word)
        room.prompt = draw_mask(word, 0, f"{room.code}{room.round}")
        room.round_len = ROUND_TIME["draw"]
        room.deadline = time.time() + room.round_len
        p = room.get(room.turn)
        if p:
            self.send(p.ws, {"t": "draw_word", "word": word, "round": room.round})
        self.push_room(room)

    def on_draw(self, room, uid, msg):
        """«Крокодил»: линии от художника — всем остальным; dsync — прислать рисунок (и слово художнику) после переподключения."""
        t = msg.get("t")
        p = room.get(uid)
        if not p:
            return
        if t == "dpick":
            if room.state == "play" and uid == room.turn and room.choices and isinstance(msg.get("i"), int):
                self.draw_pick(room, msg["i"])
            return
        if t == "dsync":
            now = time.time()
            if now - room.dsync_at.get(uid, 0) < 2:  # не чаще раза в 2 секунды
                return
            room.dsync_at[uid] = now
            self.send(p.ws, {"t": "draw_sync", "strokes": room.strokes, "round": room.round})
            if room.state == "play" and uid == room.turn and not room.between_until:
                if room.choices:
                    self.send(p.ws, {"t": "draw_choices", "words": room.choices, "round": room.round})
                else:
                    self.send(p.ws, {"t": "draw_word", "word": room.answer, "round": room.round})
            return
        if room.state != "play" or uid != room.turn or room.between_until or room.choices:
            return
        if t == "dclear":
            room.strokes = []
            self.broadcast(room, {"t": "dclear"}, skip=uid)
            return
        pts = msg.get("p")
        if not (isinstance(pts, list) and 2 <= len(pts) <= 120 and len(pts) % 2 == 0 and all(isinstance(v, int) and 0 <= v <= 1000 for v in pts)):
            return
        c, w = msg.get("c"), msg.get("w")
        seg = {"p": pts, "c": c if isinstance(c, int) and 0 <= c < 12 else 0, "w": w if isinstance(w, int) and 0 <= w < 4 else 1,
               "s": bool(msg.get("s"))}
        if len(room.strokes) < 1500:  # рисунок раунда — не больше ~1500 отрезков (снимок для переподключившихся)
            room.strokes.append(seg)
        self.broadcast(room, dict(seg, t="stroke"), skip=uid)

    async def submit_answer(self, room, uid, k):
        """Викторина-битва: один ответ за раунд; верно — 10 очков + бонус за скорость (до 15)."""
        p = room.get(uid)
        if not p or not p.alive or room.mode != "quiz" or room.between_until or uid in room.answers:
            return
        left = room.deadline - time.time()
        if left <= 0 or not isinstance(k, int) or not 0 <= k < len(room.options):
            return
        ok = k == room.correct
        room.answers[uid] = (k, ok)
        self.play_log(room, uid, "qans", {"q": room.prompt[:120], "k": k, "ok": ok, "t": round(room.round_len - left, 1)})
        room.gains[uid] = 10 + min(15, math.ceil(left)) if ok else 0
        if all(q.id in room.answers for q in room.alive()):
            await self.end_round(room, None)  # ответили все — показываем ответ сразу
        else:
            self.push_room(room)

    async def submit_scored(self, room, uid, raw):
        p = room.get(uid)
        if not p or not p.alive or room.between_until or time.time() >= room.deadline:
            return
        if room.mode == "math":
            txt = str(raw or "").strip().replace("−", "-").replace(" ", "")[:8]
            if not re.fullmatch(r"-?\d+", txt):
                return self.send(p.ws, {"t": "word", "id": uid, "word": txt, "ok": False, "reason": "num"})
            self.play_log(room, uid, "word", {"w": txt, "ok": txt.lstrip("+") == room.answer or str(int(txt)) == room.answer, "p": room.prompt[:60]})
            if txt.lstrip("+") != room.answer and str(int(txt)) != room.answer:
                return self.send(p.ws, {"t": "word", "id": uid, "word": txt, "ok": False, "reason": "wrongnum"})
            self.broadcast(room, {"t": "word", "id": uid, "word": room.answer, "ok": True})
            await self.end_round(room, uid)
            return
        word = norm(raw, room.lang)
        if room.mode == "draw":
            if uid == room.turn or uid in room.guessed or not word or room.choices:
                return
            room.tries[uid] = room.tries.get(uid, 0) + 1
            if room.tries[uid] > 20:  # перебор словаря не пройдёт: 20 попыток за раунд
                return self.send(p.ws, {"t": "guess", "id": uid, "ok": False, "text": "", "limit": True})
            self.play_log(room, uid, "guess", {"w": str(raw or "").strip()[:24], "ok": word.replace("ё", "е") == norm(room.answer, room.lang).replace("ё", "е"), "ans": room.answer})
            if word.replace("ё", "е") == norm(room.answer, room.lang).replace("ё", "е"):
                left = max(0.0, room.deadline - time.time())
                pts = 10 + math.ceil(left / 8) + (5 if not room.guessed else 0)  # быстрее — больше, первому +5
                room.guessed[uid] = pts
                room.scores[uid] = room.scores.get(uid, 0) + pts
                room.scores[room.turn] = room.scores.get(room.turn, 0) + 5  # художнику — за каждого угадавшего
                p.words += 1
                self.broadcast(room, {"t": "guess", "id": uid, "ok": True})
                guessers = [q for q in room.alive() if q.id != room.turn]
                if all(q.id in room.guessed for q in guessers):
                    await self.end_round(room, uid)
                else:
                    self.push_room(room)
            else:
                ans = norm(room.answer, room.lang)
                close = (word in DRAW_REL.get(room.lang, {}).get(room.answer, ()) or near(word, ans)
                         or (len(word) >= 4 and len(ans) >= 4 and (word in ans or ans in word)))
                self.broadcast(room, {"t": "guess", "id": uid, "ok": False, "text": str(raw or "").strip()[:24], "close": close})
            return
        if room.mode == "anagram":
            self.play_log(room, uid, "word", {"w": word[:24], "p": room.prompt, "ok": sorted(word) == sorted(room.prompt) and is_word(word, room.lang)})
            if sorted(word) != sorted(room.prompt):
                return self.send(p.ws, {"t": "word", "id": uid, "word": word, "ok": False, "reason": "letters"})
            if not is_word(word, room.lang):
                return self.send(p.ws, {"t": "word", "id": uid, "word": word, "ok": False, "reason": "nodict"})
            room.answer = word
            self.broadcast(room, {"t": "word", "id": uid, "word": word, "ok": True})
            await self.end_round(room, uid)
        else:
            words = room.prompt.split()
            i = room.progress.get(uid, 0)
            if i >= len(words) or word != words[i]:
                return self.send(p.ws, {"t": "word", "id": uid, "word": word, "ok": False, "reason": "typo"})
            room.progress[uid] = i + 1
            self.send(p.ws, {"t": "word", "id": uid, "word": word, "ok": True})
            if i + 1 >= len(words):
                await self.end_round(room, uid)
            else:
                self.push_room(room)

    def turn_time(self, room):
        """Сколько секунд на ход: круг = все живые игроки сходили по разу."""
        start, low = TURN.get(room.level, TURN["normal"])
        return max(low, start - room.bomb_lap)

    def count_move(self, room):
        """Ход сделан (слово или взрыв). Круг закончен, когда сходили столько раз, сколько живых игроков."""
        room.bomb_moves += 1
        if room.bomb_moves >= max(1, len(room.alive())):
            room.bomb_lap, room.bomb_moves = room.bomb_lap + 1, 0

    def new_bomb(self, room):
        room.round_len = self.turn_time(room)
        room.deadline = time.time() + room.round_len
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
        if room.mode == "draw":  # художник ушёл — раунд заканчивается, слово никому не передаётся
            if room.state == "play" and not room.between_until:
                room.turn = None
                if room.choices:  # ушёл, пока выбирал: показывать нечего
                    room.choices, room.answer = [], "—"
                await self.end_round(room, None)
            return
        room.turn = self.next_alive(room, room.turn)
        self.count_move(room)
        room.round_len = self.turn_time(room)
        room.deadline = time.time() + room.round_len
        room.typing = ""
        room.turn_no += 1

    async def submit(self, room, uid, raw, turn_no=None):
        if room.state != "play" or room.turn != uid or (turn_no is not None and turn_no != room.turn_no):
            p = room.get(uid)
            if p:
                self.send(p.ws, {"t": "error", "code": "notyours" if room.turn != uid else "late"})
            return
        word = norm(raw, room.lang)
        reason = None
        if time.time() >= room.deadline:
            p = room.get(uid)
            if p:
                self.send(p.ws, {"t": "error", "code": "late"})
            return  # опоздал — бомбу обработает таймер
        # причины — кодами: приложение покажет их на языке игрока
        if not langs.word_re(room.lang).fullmatch(word):
            reason = "short"
        elif room.mode == "bomb" and room.prompt not in word:
            reason = "nosyl"
        elif room.mode == "chain" and not word.startswith(room.prompt):
            reason = "nostart"
        elif word in room.used:
            reason = "used"
        elif not is_word(word, room.lang):
            reason = "nodict"
        self.play_log(room, uid, "word", {"w": word[:24], "p": room.prompt, "ok": not reason, "why": reason})
        if reason:
            self.broadcast(room, {"t": "word", "id": uid, "word": word, "ok": False, "reason": reason, "p": room.prompt})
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
        self.count_move(room)
        self.new_bomb(room)
        self.push_room(room)

    def rate(self, room, winner):
        if room.ranked and self.on_ranked and len(room.participants) == 2 and not room.rating_delta:
            # «быстрая» партия: сдался/вышел почти сразу — победителю не начисляем (защита от накрутки вторым аккаунтом)
            early = (room.game.plies < 4) if room.mode in BOARD and room.game else (len(room.used) < 2)
            room.rating_delta = self.on_ranked(room.mode, [p[0] for p in room.participants], winner, early)
            if self.on_log:
                now = time.time()
                for u, since in room.away_since.items():  # всё ещё свёрнуто на момент конца
                    room.away_secs[u] = room.away_secs.get(u, 0) + now - since
                room.away_since = {}
                moves = room.game.log if room.mode in BOARD and room.game else []
                room.log_id = self.on_log(room.mode, [p[0] for p in room.participants], winner,
                                          {str(u): [n, round(room.away_secs.get(u, 0))] for u, n in room.away.items()}, moves)

    def on_vis(self, uid, hidden):
        """Приложение свернули/развернули. В рейтинговой игре считаем, сколько раз — на своём ходу."""
        room = self.rooms.get(self.user_room.get(uid))
        if not room or not room.ranked or room.state != "play":
            return
        now = time.time()
        if hidden and room.turn == uid and uid not in room.away_since:
            room.away[uid] = room.away.get(uid, 0) + 1
            room.away_since[uid] = now
        elif not hidden and uid in room.away_since:
            room.away_secs[uid] = room.away_secs.get(uid, 0) + now - room.away_since.pop(uid)

    # ----- рейтинговая игра: очередь и подбор соперника -----
    def rq_join(self, uid, name, frame, game, lang):
        self.rq_leave(uid)
        key = (game, lang if game == "bomb" else "")
        rating = self.get_rating(uid, game) if self.get_rating else 500
        self.queue.setdefault(key, []).append((uid, name, frame, rating, time.time()))
        return {"t": "rq", "state": "wait", "game": game, "rating": rating, "n": len(self.queue[key])}

    def rq_leave(self, uid):
        for key in list(self.queue):
            self.queue[key] = [x for x in self.queue[key] if x[0] != uid]
            if not self.queue[key]:
                del self.queue[key]

    async def match(self):
        """Пары с близким рейтингом; чем дольше ждёшь, тем шире разрешённая разница."""
        now = time.time()
        if len(self.rooms) >= MAX_ROOMS - 1:
            return  # нет места для новой комнаты — очередь ждёт, никого не теряем
        for (game, lang), q in list(self.queue.items()):
            q = [x for x in q if x[0] in self.conns]
            q.sort(key=lambda x: x[3])
            used = set()
            for i in range(len(q) - 1):
                a, b = q[i], q[i + 1]
                if a[0] in used or b[0] in used:
                    continue
                wait = now - min(a[4], b[4])
                if abs(a[3] - b[3]) <= 100 + 20 * wait:
                    used |= {a[0], b[0]}
                    await self.start_ranked(game, lang or "ru", a, b)
            self.queue[(game, lang)] = [x for x in q if x[0] not in used]
            if not self.queue[(game, lang)]:
                del self.queue[(game, lang)]

    async def start_ranked(self, game, lang, a, b):
        for x in (a, b):
            await self.leave(x[0])
        if len(self.rooms) >= MAX_ROOMS:
            return
        room = Room(self.new_code(), a[0], game, False, lang)
        room.ranked, room.level, room.tc = True, "normal", "15+0"
        self.rooms[room.code] = room
        for uid, name, frame, _, _ in (a, b):
            p = Player(uid, name, frame, self.cos.get(uid))
            p.ws = self.conns.get(uid)
            room.players.append(p)
            self.user_room[uid] = room.code
        room.autostart_at = time.time() + 5  # короткий отсчёт и старт
        self.push_room(room)

    async def bot_game(self, uid, name, frame, level, tc, lang):
        """Шахматы против бота: закрытая комната, партия начинается сразу."""
        self.rq_leave(uid)
        err = await self.create(uid, name, frame, "chess", False, lang, level, tc)
        room = self.rooms.get(self.user_room.get(uid))
        if err or not room:
            return {"t": "error", "code": err or "busy"}
        room.bot = level
        bot = Player(BOT_ID, (BOT_NAMES if lang in ("ru", "uk") else BOT_NAMES_EN)[level], "breeze")
        bot.ws = BotWS()
        room.players.append(bot)
        err = await self.start(room, uid)
        self.push_room(room)
        return {"t": "error", "code": err} if err else None

    async def bot_move(self, room, game):
        """Ход бота считается в отдельном потоке (по одному на сервер) с лимитом времени."""
        global BOT_POOL, BOT_SEM
        import chessbot
        from concurrent.futures import ThreadPoolExecutor
        try:
            if BOT_POOL is None:
                BOT_POOL, BOT_SEM = ThreadPoolExecutor(max_workers=1), asyncio.Semaphore(1)
            started = time.time()
            left = game.clock.get(BOT_ID, 60) - (started - game.turn_started)
            budget = max(0.1, min(left / 40, 2.0))  # не тратить больше 1/40 оставшегося времени
            pos = game.pos.copy()
            async with BOT_SEM:
                if room.game is not game or game.over or self.rooms.get(room.code) is not room:
                    return  # пока ждали очереди, партия закончилась или комнату закрыли
                mv = await asyncio.get_running_loop().run_in_executor(BOT_POOL, chessbot.best_move, pos, room.bot, budget)
            if left > 10:
                await asyncio.sleep(max(0.0, 0.6 - (time.time() - started)))  # пауза, чтобы ход бота было видно
            if mv and not self.frozen and room.game is game and not game.over and game.turn == BOT_ID and self.rooms.get(room.code) is room:
                game.move(BOT_ID, mv)
                room.turn = game.turn
                if game.over:
                    await self.finish_board(room)
                else:
                    self.push_room(room)
        except Exception:
            import logging
            logging.getLogger("briz").exception("bot move failed")
        finally:
            room.bot_busy = False

    async def finish_board(self, room):
        g = room.game
        room.state, room.turn, room.winner = "over", None, g.winner
        if room.participants and not room.bot:  # партии с ботом не идут в статистику
            self.game_over(room, g.winner)
            self.rate(room, g.winner)
        for p in room.players:
            p.spectator = False
        self.push_room(room)

    async def check_winner(self, room):
        alive = room.alive()
        if room.mode in BOARD and room.state == "play" and room.game:
            if not room.game.over:
                return False
            await self.finish_board(room)
            return True
        if room.mode in SCORED and room.state == "play":
            if len(alive) > 1:
                return False
            if room.mode == "quiz" and not room.between_until:  # засчитать уже принятые ответы
                for uid, pts in room.gains.items():
                    if any(p.id == uid for p in alive):
                        room.scores[uid] = room.scores.get(uid, 0) + pts
                room.gains = {}
            await self.finish_scored(room)  # остался один — партия заканчивается по очкам
            return True
        if len(alive) > 1:
            return False
        room.state = "over"
        room.winner = alive[0].id if alive else None
        room.turn, room.typing = None, ""
        if room.started_with >= 2 and room.participants:
            winner = alive[0].id if alive and alive[0].words >= 1 else None
            self.game_over(room, winner)  # все участники, включая вышедших
            self.rate(room, room.winner)  # в рейтинге — тот же победитель, что на экране
        free = MAX_PLAYERS
        for p in room.players:  # в следующую партию — не больше 8 игроков, остальные смотрят
            p.spectator = free <= 0
            free -= 0 if p.spectator else 1
        self.push_room(room)
        return True

    async def tick(self):
        """Раз в 0.2 сек: взрывы, автостарт, выбывание отключившихся, уборка пустых комнат, подбор соперников."""
        while True:
            await asyncio.sleep(0.2)
            now = time.time()
            try:
                await self.match()
            except Exception:
                import logging
                logging.getLogger("briz").exception("matchmaking failed")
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
                            self.forfeit(room, p.id)
                            room.players.remove(p)  # не вернулся — выбывает совсем
                            getattr(room, "again_votes", set()).discard(p.id)
                            if self.user_room.get(p.id) == room.code:
                                self.user_room.pop(p.id, None)
                            await self.after_change(room)
                    if room.code not in self.rooms:
                        continue
                    if room.state == "play" and getattr(room, "trainer", False):
                        await self.trainer_act(room, now)

                    if room.state == "play" and room.bot and room.game and not room.game.over \
                            and room.game.turn == BOT_ID and not room.bot_busy:
                        room.bot_busy = True
                        asyncio.ensure_future(self.bot_move(room, room.game))
                    if room.state == "play" and room.mode in BOARD and room.game:
                        if room.game.tick(now):  # закончилось время на ход
                            room.turn = room.game.turn
                            if room.game.over:
                                await self.finish_board(room)
                            else:
                                self.push_room(room)
                    elif room.state == "play" and room.mode in SCORED:
                        if room.between_until and now >= room.between_until:
                            top = max(room.scores.values(), default=0)
                            total = room.rounds or ROUNDS[room.mode] or min(24, 3 * max(1, len(room.alive())))
                            # своё число раундов играем до конца; по умолчанию — досрочно, если победитель уже ясен
                            if room.round >= total or (not room.rounds and room.mode in ("anagram", "math") and top > total // 2):
                                await self.finish_scored(room)
                            else:
                                self.start_round(room)
                                self.push_room(room)
                        elif room.mode == "draw" and room.choices and now >= room.deadline:
                            self.draw_pick(room, -1)  # художник не выбрал — выбираем за него
                        elif room.deadline and now >= room.deadline:
                            await self.end_round(room, None)  # никто не успел — показываем ответ
                        elif room.mode == "draw" and room.deadline and not room.between_until and not room.choices:
                            frac = 1 - (room.deadline - now) / max(1.0, room.round_len)  # подсказки: буква на 50% и 75% времени
                            n = (1 if frac >= .5 else 0) + (1 if frac >= .75 and len(room.answer) >= 5 else 0)
                            if n > room.hint_n:
                                room.hint_n = n
                                room.prompt = draw_mask(room.answer, n, f"{room.code}{room.round}")
                                self.push_room(room)
                    elif room.state == "play" and now >= room.deadline:
                        await self.explode(room)
                    elif room.state == "lobby" and room.autostart_at and now >= room.autostart_at:
                        if await self.start(room):
                            room.autostart_at = None
                    if now - room.touched > 3600:  # комната без событий час — закрываем
                        self.close_room(room)
                except Exception:
                    import logging
                    logging.getLogger("briz").exception("room tick failed")

    async def quick(self, uid, name, frame, mode, lang, level="normal", tc="5+0"):
        cap = BOARD[mode][2] if mode in BOARD else MAX_PLAYERS
        for r in sorted(self.rooms.values(), key=lambda r: -len(r.active())):
            same = (r.tc == tc) if mode in BOARD else (r.lang == lang and r.level == level)
            if r.public and r.auto and r.mode == mode and same and (r.state == "lobby" or getattr(r, "trainer", False)) and len(r.active()) < cap:  # играет с Бризиком — живой соперник важнее
                return await self.join(uid, name, frame, r.code)
        err = await self.create(uid, name, frame, mode, True, lang, level, tc)
        room = self.rooms.get(self.user_room.get(uid))
        if room and not err:
            room.auto = True  # комната быстрой игры стартует сама
            self.update_autostart(room)
            self.push_room(room)
        return err

    # ----- сообщения от клиента -----
    async def handle(self, uid, name, frame, msg):
        t = msg.get("t")
        code = self.user_room.get(uid)
        room = self.rooms.get(code)
        mode = msg.get("mode") if msg.get("mode") in MODES else "bomb"
        lang = msg.get("lang") if msg.get("lang") in langs.LANGS else "ru"
        level = msg.get("level") if msg.get("level") in LEVELS else "normal"
        tc = board.Chess.parse_tc(msg.get("tc")) or "5+0"
        err = None
        if t in ("create", "join", "quick"):
            self.rq_leave(uid)
        if t == "create":
            err = await self.create(uid, name, frame, mode, bool(msg.get("public")), lang, level, tc)
            new = self.rooms.get(self.user_room.get(uid))
            if new and not err and parse_topic(msg.get("topic")):
                new.topic = parse_topic(msg.get("topic"))
            if new and not err and not new.ranked:
                new.rounds = parse_rounds(msg.get("rounds"))
            if new and not err:
                self.push_room(new)  # тема и раунды — уже в комнате
        elif t == "join":
            err = await self.join(uid, name, frame, msg.get("code"))
        elif t == "quick":
            err = await self.quick(uid, name, frame, mode, lang, level, tc)
        elif t == "leave":
            await self.leave(uid)
            return {"t": "left"}
        elif t == "rooms":
            return {"t": "rooms", "list": self.public_list()}
        elif t == "rq_join":
            game = msg.get("game") if msg.get("game") in ("bomb", "chess") else "bomb"
            return self.rq_join(uid, name, frame, game, lang)
        elif t == "rq_leave":
            self.rq_leave(uid)
            return {"t": "rq", "state": "off"}
        elif t == "trainer" and room is not None and not self.frozen:
            err = await self.start_trainer(room, uid)
            if err is None:
                return None
        elif t == "trainer_no" and room is not None and uid == room.host and not getattr(room, "trainer", False):
            room.trainer_declined = True  # «Нет» — в этой комнате больше не предлагаем
            self.ev(uid, "trainer_off", room.mode, {"code": room.code, "why": "no"})
            self.push_room(room)
            return None
        elif t == "trainer_off" and room is not None and uid == room.host and getattr(room, "trainer", False) and room.state != "play":
            self.end_trainer(room, "host")
            room.trainer_declined = True  # убрали Бризика — в этой комнате он больше сам не зайдёт
            self.ev(uid, "trainer_off", room.mode, {"code": room.code, "why": "host"})
            self.update_autostart(room)
            self.push_room(room)
            return None
        elif t == "botchess":
            return await self.bot_game(uid, name, frame, level, tc, lang)
        elif room is not None and room.bot and t in ("mode", "public", "lang"):
            return None  # комната с ботом — только шахматы, закрытая
        elif room is not None and room.ranked and t in ("again", "mode", "set", "public", "lang", "start"):
            return None  # в рейтинговой партии всё решает сервер
        elif room is None:
            return None
        elif t == "chat":
            return self.on_chat(room, uid, msg.get("text"))
        elif t == "chathist":
            return {"t": "chathist", "code": room.code, "list": room.chat}
        elif t == "start":
            err = await self.start(room, uid)
        elif t == "again" and room.state == "over":
            if uid != room.host:  # не ведущий — голос «хочу реванш»: ведущий видит его и запускает одним нажатием
                votes = getattr(room, "again_votes", set())
                if uid not in votes:
                    self.ev(uid, "again", room.mode, {"code": room.code, "host": False})
                votes.add(uid)
                room.again_votes = votes
                self.push_room(room)
                return None
            self.ev(uid, "again", room.mode, {"code": room.code, "host": True, "votes": len(getattr(room, "again_votes", ()))})
            room.again_votes = set()
            room.state, room.winner = "lobby", None
            self.update_autostart(room)
            err = await self.start(room, uid)
            if err:
                self.push_room(room)
        elif t == "mode" and uid == room.host and room.state != "play":
            if (mode in BOARD) == (room.mode in BOARD):  # словесные режимы и шахматы не смешиваем
                room.mode = mode
                if getattr(room, "trainer", False) and mode not in TRAINER_MODES:
                    self.end_trainer(room, "mode")  # в этом режиме Бризик играть не умеет
            self.push_room(room)
        elif t == "set" and uid == room.host and room.state != "play":  # уровень или время партии
            if "level" in msg:
                room.level = level
            if "tc" in msg:
                room.tc = tc
            if parse_topic(msg.get("topic")):
                room.topic = parse_topic(msg.get("topic"))
            if "rounds" in msg:
                room.rounds = parse_rounds(msg.get("rounds"))
            self.push_room(room)
        elif t == "public" and uid == room.host and room.state != "play":  # открыть/закрыть комнату
            room.public = bool(msg.get("on"))
            room.was_public = getattr(room, "was_public", False) or room.public  # была открытой — «сыграть снова» для неё не работает
            self.update_autostart(room)
            self.push_room(room)
        elif t == "lang" and uid == room.host and room.state != "play":
            room.lang = lang
            self.push_room(room)
        elif t == "type" and room.state == "play" and room.turn == uid and room.mode not in SCORED:
            room.typing = norm(msg.get("text"))[:30]
            for p in room.players:
                if p.ws is not None and p.id != uid:
                    self.send(p.ws, {"t": "typing", "text": room.typing})
        elif t == "draw" and room.mode in BOARD and room.state == "play" and room.game and uid in room.game.players:
            if room.game.tick(time.time()):  # время уже вышло — засчитываем проигрыш, а не ничью
                room.turn = room.game.turn
                await self.finish_board(room)
                return None
            if msg.get("accept") and room.draw_offer in (None, uid):
                return {"t": "error", "code": "late"}  # предложение уже снято ходом
            if room.draw_offer not in (None, uid):  # соперник уже предлагал — соглашаемся
                room.game._end(None, "agreed")
                room.draw_offer = None
                room.turn = None
                await self.finish_board(room)
            elif not room.bot:  # бот ничью не принимает
                room.draw_offer = uid
                self.push_room(room)
            else:
                return {"t": "error", "code": "botnodraw"}
        elif t == "move" and room.mode in BOARD and room.state == "play" and room.game:
            err = room.game.move(uid, msg.get("m"))
            if err:
                return {"t": "error", "code": err}
            room.draw_offer = None  # ход снимает предложение ничьей
            room.moves_by[uid] = room.moves_by.get(uid, 0) + 1  # для Briz: награда только тем, кто реально играл
            room.turn = room.game.turn
            if room.game.over:
                await self.finish_board(room)
            else:
                self.push_room(room)
        elif t == "resign" and room.mode in BOARD and room.state == "play" and room.game:
            room.game.resign(uid)
            room.turn = room.game.turn
            if room.game.over:
                await self.finish_board(room)
            else:
                self.push_room(room)
        elif t in ("stroke", "dclear", "dsync", "dpick") and room.mode == "draw":
            self.on_draw(room, uid, msg)
        elif t == "answer":
            tn = msg.get("turn")
            if isinstance(tn, int) and tn == room.turn_no:
                await self.submit_answer(room, uid, msg.get("k"))
        elif t == "word":
            tn = msg.get("turn")
            if not isinstance(tn, int) or tn != room.turn_no:
                return {"t": "error", "code": "late"}  # ответ на прошлый ход/раунд — не засчитываем, но сообщаем
            if room.mode in SCORED:
                await self.submit_scored(room, uid, msg.get("word"))
            else:
                await self.submit(room, uid, msg.get("word"), tn)
        return {"t": "error", "code": err} if err else None
