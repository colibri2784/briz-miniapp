"""English quiz: same pipeline as gen.py (DeepSeek generates, Qwen/GLM answers blind)."""
import json, os, random, sys, concurrent.futures as cf
import gen
CATS = {"sci": "Science", "hist": "History", "geo": "Geography", "art": "Literature and art", "film": "Movies and TV",
        "music": "Music", "sport": "Sports", "nature": "Nature and animals", "tech": "Technology and the internet",
        "food": "Food and everyday life", "games": "Video games", "health": "Human body and health"}
DIFF = {1: "easy — almost any 12–14 year old knows it", 2: "medium — a well-read adult knows it, but not everyone",
        3: "hard — for a real trivia buff; specific facts, dates, names, but not obscure minutiae"}

def gen_batch(c, d, seed, avoid):
    prompt = f"""Write 15 trivia quiz questions in English.
Topic: "{CATS[c]}". Level: {DIFF[d]}.
Rules:
- each question has exactly one indisputably correct answer, a verified fact (no disputed, time-sensitive or "according to some sources" facts);
- 4 options: the first is correct, three plausible wrong ones of the same type;
- options short (up to 4–5 words), no "all of the above"/"none";
- question up to 140 characters, no hint in wording;
- international audience, the whole world;
- variety, do NOT repeat these existing questions: {"; ".join(avoid[:40])}
- random seed for variety: {seed}.
Reply with a JSON array only: [{{"q": "...", "a": ["correct", "wrong", "wrong", "wrong"]}}, ...]"""
    items = gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": prompt}]))
    out = []
    for it in items:
        if isinstance(it, dict) and isinstance(it.get("q"), str) and isinstance(it.get("a"), list) and len(it["a"]) == 4 \
                and all(isinstance(x, str) and 0 < len(x) <= 60 for x in it["a"]) and len(set(map(str.lower, it["a"]))) == 4 and len(it["q"]) <= 200:
            out.append({"c": c, "d": d, "q": it["q"].strip(), "a": [x.strip() for x in it["a"]]})
    return out

def main():
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    path = os.path.join(gen.OUT, "quiz_en.json")
    have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    seen = {gen.norm(x["q"]) for x in have}
    jobs = [(c, d, r) for r in range(rounds) for c in CATS for d in (1, 2, 3)]
    random.shuffle(jobs)
    def job(j):
        c, d, r = j
        avoid = [x["q"] for x in have if x["c"] == c and x["d"] == d][-40:]
        items = gen_batch(c, d, random.randint(1, 10 ** 6), avoid)
        return items, gen.check_batch(items) if items else []
    with cf.ThreadPoolExecutor(6) as ex:
        for n, (items, kept) in enumerate(ex.map(job, jobs), 1):
            new = [x for x in kept if gen.norm(x["q"]) not in seen]
            for x in new: seen.add(gen.norm(x["q"]))
            have.extend(new)
            json.dump(have, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} total {len(have)}", flush=True)

if __name__ == "__main__":
    main()
