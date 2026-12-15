"""Химия и физика (ru + en) по пайплайну gen.py: DeepSeek пишет, Qwen/GLM вслепую отвечает."""
import json, os, random, sys, concurrent.futures as cf
import gen, gen_en
RU = {"chem": "Химия", "phys": "Физика"}
EN = {"chem": "Chemistry", "phys": "Physics"}
gen_en.CATS.update(EN)

def main():
    rounds = int(sys.argv[1])
    for lang in ("ru", "en"):
        path = os.path.join(gen.OUT, f"cp_{lang}.json")
        have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
        seen = {gen.norm(x["q"]) for x in have}
        jobs = [(c, d, r) for r in range(rounds) for c in RU for d in (1, 2, 3)]
        def job(j):
            c, d, _ = j
            avoid = [x["q"] for x in have if x["c"] == c and x["d"] == d][-40:]
            if lang == "ru":
                items = gen.gen_batch(RU[c], d, random.randint(1, 10**6), avoid)
                for x in items: x["c"] = c
            else:
                items = gen_en.gen_batch(c, d, random.randint(1, 10**6), avoid)
            return items, gen.check_batch(items) if items else []
        with cf.ThreadPoolExecutor(6) as ex:
            for n, (items, kept) in enumerate(ex.map(job, jobs), 1):
                new = [x for x in kept if gen.norm(x["q"]) not in seen]
                for x in new: seen.add(gen.norm(x["q"]))
                have.extend(new)
                json.dump(have, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
                print(lang, f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} total {len(have)}", flush=True)
    print("done", flush=True)

if __name__ == "__main__":
    main()
