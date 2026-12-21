import json, os, re, concurrent.futures as cf
import gen
APP = os.path.expanduser("~/briz-miniapp")
P = ("Игра «Крокодил»: один игрок рисует слово, остальные угадывают. Из списка оставь только слова, которые: конкретный предмет/животное/место/персонаж "
     "(не абстракция, не эмоция, не действие), знает любой 12-летний, можно узнаваемо нарисовать за минуту, и уместны для детей (ничего неприличного, нижнего белья, анатомии). "
     "Список: {w}\nОтвет — только JSON-массив оставленных слов.")
def ask(m, ws):
    for _ in range(3):
        t = gen.chat(m, [{"role": "user", "content": P.format(w=", ".join(ws))}], max_tokens=1500, temperature=0.1)
        x = re.search(r"\[[^\[\]]*\]", t, re.S)
        try:
            if x: return {str(v).strip().lower() for v in json.loads(x.group(0))}
        except json.JSONDecodeError: pass
    return set()
for lang in ("ru", "en"):
    path = os.path.join(APP, f"server/words/draw_{lang}.txt")
    rows = [l.split("\t") for l in open(path, encoding="utf-8").read().split("\n") if l]
    ws = [r[0] for r in rows]
    chunks = [ws[i:i + 100] for i in range(0, len(ws), 100)]
    keep = set()
    with cf.ThreadPoolExecutor(6) as ex:
        for c, a, b in ex.map(lambda c: (c, ask(gen.CHK, c), ask(gen.CHK2, c)), chunks):
            keep |= set(c) & a & b
    out = [r for r in rows if r[0] in keep]
    open(path, "w", encoding="utf-8").write("\n".join("\t".join(r) for r in out) + "\n")
    print(lang, len(rows), "->", len(out), flush=True)
