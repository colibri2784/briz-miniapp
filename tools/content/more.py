"""Догенерация викторины по выбранным темам: python3 more.py ru|en ROUNDS [тема ...].
Пишет только новые вопросы в out/new_quiz_{lang}.json (потом строгая проверка GPT → дописываются в quiz_{lang}.json)."""
import json, os, random, sys, concurrent.futures as cf
import gen, gen_en
RU = {"sci": "Наука", "hist": "История", "geo": "География", "art": "Литература и искусство", "film": "Кино и сериалы",
      "music": "Музыка", "sport": "Спорт", "nature": "Природа и животные", "tech": "Технологии и интернет",
      "food": "Еда и быт", "health": "Человек и здоровье"}

def main():
    lang, rounds = sys.argv[1], int(sys.argv[2])
    cats = sys.argv[3:] or list(RU)
    base = json.load(open(os.path.join(gen.OUT, f"quiz_{lang}.json"), encoding="utf-8"))
    path = os.path.join(gen.OUT, f"new_quiz_{lang}.json")
    have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    seen = {gen.norm(x["q"]) for x in base + have}
    jobs = [(c, d) for _ in range(rounds) for c in cats for d in (1, 2, 3)]
    random.shuffle(jobs)

    def job(j):
        c, d = j
        pool = [x["q"] for x in base + have if x["c"] == c and x["d"] == d]
        avoid = random.sample(pool, min(40, len(pool)))
        if lang == "ru":
            items = gen.gen_batch(RU[c], d, random.randint(1, 10 ** 6), avoid)
            for x in items: x["c"] = c
        else:
            items = gen_en.gen_batch(c, d, random.randint(1, 10 ** 6), avoid)
        return items, gen.check_batch(items) if items else []

    with cf.ThreadPoolExecutor(5) as ex:
        for n, (items, kept) in enumerate(ex.map(job, jobs), 1):
            new = [x for x in kept if gen.norm(x["q"]) not in seen]
            for x in new: seen.add(gen.norm(x["q"]))
            have.extend(new)
            json.dump(have, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(lang, f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} total {len(have)}", flush=True)
    print("done", flush=True)

if __name__ == "__main__":
    main()
