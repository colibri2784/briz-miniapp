"""Собирает вопросы и эмодзи-загадки в файлы приложения: qdb.js, emojidb.js, server/content/quiz.json."""
import json, os, re
Q = os.path.dirname(os.path.abspath(__file__))
APP = os.path.expanduser("~/briz-miniapp")
CAT = {"Наука": "sci", "История": "hist", "География": "geo", "Литература и искусство": "art", "Кино и сериалы": "film",
       "Музыка": "music", "Спорт": "sport", "Природа и животные": "nature", "Технологии и интернет": "tech",
       "Еда и быт": "food", "Видеоигры": "games", "Человек и здоровье": "health"}
OLD = {"Игры": "games", "Кино": "film", "Мемы": "tech", "Музыка": "music", "Наука": "sci", "География": "geo", "Спорт": "sport",
       "История": "hist", "Интернет": "tech", "Животные": "nature", "Еда": "food"}
src = open(os.path.join(APP, "data.js"), encoding="utf-8").read()
old = []
for m in re.finditer(r"\{ c: '([^']*)', q: '((?:[^'\\]|\\.)*)', a: \[([^\]]*)\] \}", src):
    a = re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(3))
    if len(a) == 4:
        old.append({"c": OLD.get(m.group(1), "games"), "d": 1, "q": m.group(2).replace("\\'", "'"), "a": [x.replace("\\'", "'") for x in a]})
new = json.load(open(os.path.join(Q, "out", "quiz_ru.json"), encoding="utf-8"))
qs, seen = [], set()
cp_ru_p = os.path.join(Q, "out", "cp_ru.json")  # химия и физика (темы уже кодами chem/phys)
new += json.load(open(cp_ru_p, encoding="utf-8")) if os.path.exists(cp_ru_p) else []
gm_ru_p = os.path.join(Q, "out", "games_ru.json")  # тема «Игры», дополнительный набор
new += json.load(open(gm_ru_p, encoding="utf-8")) if os.path.exists(gm_ru_p) else []
for x in old + [{"c": CAT.get(x["c"], x["c"]), "d": x["d"], "q": x["q"], "a": x["a"]} for x in new]:
    k = re.sub(r"[^а-яёa-z0-9]", "", x["q"].lower())
    if k not in seen:
        seen.add(k); qs.append(x)
en_p = os.path.join(Q, "out", "quiz_en.json")
qen = json.load(open(en_p, encoding="utf-8")) if os.path.exists(en_p) else []
cp_en_p = os.path.join(Q, "out", "cp_en.json")
qen += json.load(open(cp_en_p, encoding="utf-8")) if os.path.exists(cp_en_p) else []
gm_en_p = os.path.join(Q, "out", "games_en.json")
qen += json.load(open(gm_en_p, encoding="utf-8")) if os.path.exists(gm_en_p) else []
# Вопросов «угадай год» слишком много — оставляем примерно треть (в каждой сложности), стабильно по хешу
import hashlib
YEAR = re.compile(r"^(в\s)?\d{3,4}(\s?(год|году|г\.?|year|гг?\.?))?(\s?\(.*\))?$", re.I)
def is_year_q(x):
    return all(YEAR.match(a.strip()) for a in x["a"])
def thin_years(lst):
    out = []
    for x in lst:
        if is_year_q(x) and int(hashlib.md5(x["q"].encode()).hexdigest(), 16) % 3:
            continue
        out.append(x)
    return out
qs = thin_years(qs)
qen = thin_years(qen)
open(os.path.join(APP, "qdb.js"), "w", encoding="utf-8").write(
    "// База вопросов викторины: c — тема, d — сложность 1–3, a[0] — верный ответ. QDB — русские, QDB_EN — английские.\n"
    "// Составлено DeepSeek V3.2, каждый вопрос вслепую проверен второй моделью (Qwen3 / GLM) и GPT.\n"
    "const QDB = " + json.dumps(qs, ensure_ascii=False, separators=(",", ":")) + ";\n"
    "const QDB_EN = " + json.dumps(qen, ensure_ascii=False, separators=(",", ":")) + ";\n")
srv = os.path.join(APP, "server", "content", "quiz.json")
d = json.load(open(srv, encoding="utf-8"))
d["ru"] = qs
OLD_EN = {"Animals": "nature", "Food": "food", "Games": "games", "Geography": "geo", "History": "hist", "Internet": "tech",
          "Movies": "film", "Music": "music", "Science": "sci", "Sports": "sport"}
if qen:
    base = [x for x in d["en"] if x.get("orig")] or [dict(x, orig=1) for x in d["en"] if "d" not in x]
    en_all, seen_en = [], set()
    for x in [{"c": OLD_EN.get(x["c"], x["c"]), "d": 1, "q": x["q"], "a": x["a"], "orig": 1} for x in base] + qen:
        k = re.sub(r"[^a-z0-9]", "", x["q"].lower())
        if k not in seen_en:
            seen_en.add(k); en_all.append(x)
    d["en"] = en_all
open(srv, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
emo_p = os.path.join(Q, "out", "emoji_ru.json")
emo = json.load(open(emo_p, encoding="utf-8")) if os.path.exists(emo_p) else []
open(os.path.join(APP, "emojidb.js"), "w", encoding="utf-8").write(
    "// Дополнительные эмодзи-загадки: c — категория, d — сложность 1–3. Проверены второй моделью на угадываемость.\n"
    "const EMOJI2 = " + json.dumps(emo, ensure_ascii=False, separators=(",", ":")) + ";\n"
    "const EMOJI_EN = " + json.dumps(json.load(open(os.path.join(Q, "out", "emoji_en.json"), encoding="utf-8")) if os.path.exists(os.path.join(Q, "out", "emoji_en.json")) else [], ensure_ascii=False, separators=(",", ":")) + ";\n")
from collections import Counter
print("quiz", len(qs), Counter(x["d"] for x in qs), Counter(x["c"] for x in qs))
print("emoji", len(emo), Counter(x["c"] for x in emo))
lies = {}
for lg in ("ru", "en"):
    lp = os.path.join(Q, "out", f"lies_{lg}.json")
    lies[lg] = json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else []
open(os.path.join(APP, "liesdb.js"), "w", encoding="utf-8").write(
    "// «Правда или ложь»: f — ложь, t — две правды, why — как на самом деле. Проверено второй моделью и GPT.\n"
    "const LIES2 = " + json.dumps(lies, ensure_ascii=False, separators=(",", ":")) + ";\n")
print("quiz en", len(qen), "lies", {k: len(v) for k, v in lies.items()})
