"""Emoji movies in English: DeepSeek generates, Qwen/GLM checks guessability (choose among 4 titles of the same category)."""
import json, os, random, re, sys, concurrent.futures as cf
import gen, emo
CATS = {
    "Movies": "famous worldwide blockbusters and classic movies most people know (1980–2025)",
    "Cartoons": "famous animated movies (Disney, Pixar, DreamWorks, Ghibli, Illumination)",
    "TV series": "very popular TV series known worldwide",
    "Anime & games": "the most famous anime and video game adaptations / video game titles",
}
DIFF = {1: "very famous, guessed instantly", 2: "famous, but need to think", 3: "famous, but the emoji clue is tricky"}
OUT = os.path.join(gen.OUT, "emoji_en.json")

def gen_batch(cat, d, avoid):
    prompt = f"""Create 20 "guess the movie by emoji" riddles. Category: {CATS[cat]}. Difficulty: {DIFF[d]}.
Rules: 2–4 emoji, no letters or digits, emoji hint at the plot or characters but don't spell the title literally;
title = official English title; only real, popular works.
Don't use these (already have): {", ".join(avoid[:150])}.
Reply with a JSON array only: [{{"e": "🦁👑", "a": "The Lion King"}}, ...]"""
    items = gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": prompt}], max_tokens=4000))
    out = []
    for it in items:
        if isinstance(it, dict) and isinstance(it.get("e"), str) and isinstance(it.get("a"), str) \
                and 0 < len(it["a"]) <= 45 and not re.search(r"[A-Za-zА-Яа-я0-9]", it["e"]) and 2 <= len(it["e"]) <= 24:
            out.append({"c": cat, "d": d, "e": it["e"].strip(), "a": it["a"].strip()})
    return out

def main():
    have = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else []
    titles = {x["a"].lower() for x in have}
    jobs = [(c, d) for _ in range(int(sys.argv[1])) for c in CATS for d in (1, 2, 3)]
    def job(j):
        return gen_batch(j[0], j[1], [x["a"] for x in have if x["c"] == j[0]])
    with cf.ThreadPoolExecutor(4) as ex:
        for n, items in enumerate(ex.map(job, jobs), 1):
            items = [x for x in items if x["a"].lower() not in titles]
            pool = list({x["a"] for x in have + items if x["c"] == items[0]["c"]}) if items else []
            kept = emo.check(items, pool) if len(pool) >= 4 else []
            for x in kept: titles.add(x["a"].lower())
            have.extend(kept)
            json.dump(have, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} total {len(have)}", flush=True)
    print("done", flush=True)

if __name__ == "__main__":
    main()
