"""«Крокодил»: слова, которые легко нарисовать. DeepSeek предлагает по темам, Qwen оставляет рисуемые и известные всем.
→ server/words/draw_{ru,en}.txt (строка: слово<TAB>сложность 1–3)"""
import json, os, re, sys, concurrent.futures as cf
import gen
APP = os.path.expanduser("~/briz-miniapp")
TOP = ["животные", "еда и напитки", "дом и мебель", "одежда", "транспорт", "природа и погода", "спорт", "профессии", "инструменты и предметы",
       "праздники и Новый год", "музыка", "техника и гаджеты", "сказки и фантастика", "город и здания", "части тела (приличные)", "действия и эмоции (как существительные)"]
def batch(lang, topic, d):
    lvl = {1: "очень простые (рисуются за 10 секунд)", 2: "средние", 3: "посложнее, но всё ещё рисуемые"}[d]
    p = (f"Придумай 40 слов для игры «Крокодил/рисовалка» на {'русском' if lang == 'ru' else 'английском'} языке. Тема: {topic}. Уровень: {lvl}.\n"
         "Только существительные в единственном числе (кроме слов, которые бывают только во множественном), 1 слово, без имён собственных и брендов, "
         "без грубых и неприличных слов. Каждое слово можно узнаваемо нарисовать.\nОтвет — только JSON-массив слов" + ("" if lang == "ru" else " in English") + ".")
    out = gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": p}], max_tokens=1500))
    return [(w.strip().lower(), d) for w in out if isinstance(w, str) and re.fullmatch(r"[а-яё]{3,12}" if lang == "ru" else r"[a-z]{3,12}", w.strip().lower())]
for lang in ("ru", "en"):
    bad = set(open(os.path.join(APP, f"server/words/{lang}_bad.txt"), encoding="utf-8").read().split())
    jobs = [(t, d) for t in TOP for d in (1, 2, 3)]
    words = {}
    with cf.ThreadPoolExecutor(6) as ex:
        for res in ex.map(lambda j: batch(lang, *j), jobs):
            for w, d in res:
                if w not in bad and w not in words:
                    words[w] = d
    path = os.path.join(APP, f"server/words/draw_{lang}.txt")
    open(path, "w", encoding="utf-8").write("\n".join(f"{w}\t{d}" for w, d in sorted(words.items())) + "\n")
    print(lang, len(words), {d: sum(1 for v in words.values() if v == d) for d in (1, 2, 3)}, flush=True)
