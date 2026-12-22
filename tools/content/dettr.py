import json, os, re, concurrent.futures as cf
import gen
import sys
SRC = sys.argv[1] if len(sys.argv) > 1 else "detective_hand_ru.json"
src = [{k: v for k, v in x.items() if k not in ("bg", "cast")} for x in json.load(open(SRC, encoding="utf-8"))]
P = ("Translate these detective riddles from Russian to natural English for a game (ages 12+). Keep JSON structure and keys exactly, keep 'id' and 'd' unchanged, "
     "translate title, story, q, every option in a (same order!), and why. Adapt Russian names to the same names in Latin letters; adapt units naturally but keep the logic identical "
     "(e.g. Murmansk polar night stays). Reply with the JSON array only.\n")
def tr(chunk):
    for _ in range(3):
        t = gen.chat(gen.GEN, [{"role": "user", "content": P + json.dumps(chunk, ensure_ascii=False)}], max_tokens=8000, temperature=0.2)
        m = re.search(r"\[.*\]", t, re.S)
        try:
            out = json.loads(m.group(0)) if m else []
            if len(out) == len(chunk) and all(o.get("id") == c["id"] and len(o.get("a", [])) == 4 for o, c in zip(out, chunk)):
                return out
        except json.JSONDecodeError:
            pass
    return []
chunks = [src[i:i + 5] for i in range(0, len(src), 5)]
with cf.ThreadPoolExecutor(6) as ex:
    res = [x for r in ex.map(tr, chunks) for x in r]
json.dump(res, open(SRC.replace("_ru", "_en"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(res))
