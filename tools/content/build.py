"""Собирает вопросы и эмодзи-загадки в файлы приложения: qdb.js, emojidb.js, server/content/quiz.json."""
import json, os, re
Q = os.path.dirname(__file__)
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
for x in old + [{"c": CAT[x["c"]], "d": x["d"], "q": x["q"], "a": x["a"]} for x in new]:
    k = re.sub(r"[^а-яёa-z0-9]", "", x["q"].lower())
    if k not in seen:
        seen.add(k); qs.append(x)
open(os.path.join(APP, "qdb.js"), "w", encoding="utf-8").write(
    "// База вопросов викторины (ru): c — тема, d — сложность 1–3, a[0] — верный ответ.\n"
    "// Составлено DeepSeek V3.2, каждый вопрос вслепую проверен второй моделью (Qwen3 / GLM).\n"
    "const QDB = " + json.dumps(qs, ensure_ascii=False, separators=(",", ":")) + ";\n")
srv = os.path.join(APP, "server", "content", "quiz.json")
d = json.load(open(srv, encoding="utf-8"))
d["ru"] = qs
open(srv, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
emo_p = os.path.join(Q, "out", "emoji_ru.json")
emo = json.load(open(emo_p, encoding="utf-8")) if os.path.exists(emo_p) else []
open(os.path.join(APP, "emojidb.js"), "w", encoding="utf-8").write(
    "// Дополнительные эмодзи-загадки: c — категория, d — сложность 1–3. Проверены второй моделью на угадываемость.\n"
    "const EMOJI2 = " + json.dumps(emo, ensure_ascii=False, separators=(",", ":")) + ";\n")
from collections import Counter
print("quiz", len(qs), Counter(x["d"] for x in qs), Counter(x["c"] for x in qs))
print("emoji", len(emo), Counter(x["c"] for x in emo))
