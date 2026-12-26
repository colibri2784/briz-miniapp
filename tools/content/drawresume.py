"""Досчитать drawmore.py после обрыва 26.12: ru — только шаг 4 (близкие слова для новых слов)."""
import json, os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "drawmore.py"), encoding="utf-8").read()
exec(src.split("\nos.makedirs(OUT")[0])  # только функции и константы
lang = "ru"
wpath = os.path.join(APP, f"server/words/draw_{lang}.txt"); rpath = os.path.join(APP, f"server/words/draw_rel_{lang}.json")
final = {a: int(b) for a, _, b in (l.partition("\t") for l in open(wpath, encoding="utf-8").read().splitlines()) if a and b.isdigit()}
old = {l.split("\t")[0] for l in open(os.path.join(OUT, f"draw_{lang}.txt"), encoding="utf-8").read().splitlines() if l}
rel = json.load(open(rpath, encoding="utf-8"))
need = [w for w in sorted(final) if w not in old and w not in rel]
print("нужно близких", len(need), flush=True)
with cf.ThreadPoolExecutor(6) as ex:
    for d in ex.map(lambda c: rel_job(lang, c), chunks(need, 40)):
        for k, v in d.items():
            if k in final and k not in rel: rel[k] = [x for x in v if x != k]
json.dump(rel, open(rpath, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(lang, "близкие слова есть у", sum(1 for w in final if w in rel), "из", len(final), flush=True)
