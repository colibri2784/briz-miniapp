"""«Правда или ложь» / Truth or lie: DeepSeek пишет наборы, Qwen/GLM вслепую ищет ложь."""
import json, os, random, re, sys, time, concurrent.futures as cf
import gen
TOP = {"ru": ["животные", "космос", "человеческое тело", "история", "еда", "география", "наука и изобретения", "спорт", "язык и слова", "технологии", "растения", "море и океаны", "Россия", "искусство и кино"],
       "en": ["animals", "space", "the human body", "history", "food", "geography", "science and inventions", "sports", "language and words", "technology", "plants", "seas and oceans", "famous myths", "art and movies"]}

def gen_batch(lang, topic, seed, avoid):
    if lang == "ru":
        prompt = f"""Составь 12 наборов для игры «Правда или ложь» на русском. Тема: {topic}.
В каждом наборе: f — одно ЛОЖНОЕ утверждение (лучше распространённый миф или правдоподобная выдумка), t — два удивительных, но БЕСПОРНО ВЕРНЫХ факта, why — коротко (до 100 символов), как на самом деле.
Утверждения до 90 символов, без «по некоторым данным», без устаревающих фактов, без цифр, которые легко оспорить.
Не повторяй эти (уже есть): {"; ".join(avoid[:50])}. Случайное число: {seed}.
Ответ — только JSON-массив: [{{"f": "...", "t": ["...", "..."], "why": "..."}}, ...]"""
    else:
        prompt = f"""Write 12 sets for a "Truth or lie" game in English. Topic: {topic}.
Each set: f — one FALSE statement (ideally a popular myth or a plausible fabrication), t — two surprising but INDISPUTABLY TRUE facts, why — short (up to 100 chars) explanation of the truth.
Statements up to 90 characters, nothing disputed or time-sensitive, no easily contested numbers.
Do not repeat these existing ones: {"; ".join(avoid[:50])}. Random seed: {seed}.
Reply with a JSON array only: [{{"f": "...", "t": ["...", "..."], "why": "..."}}, ...]"""
    out = []
    for it in gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": prompt}], max_tokens=5000)):
        if isinstance(it, dict) and all(isinstance(it.get(k), str) for k in ("f", "why")) and isinstance(it.get("t"), list) \
                and len(it["t"]) == 2 and all(isinstance(x, str) and 5 < len(x) <= 120 for x in it["t"]) and 5 < len(it["f"]) <= 120 and len(it["why"]) <= 160:
            out.append({"f": it["f"].strip(), "t": [x.strip() for x in it["t"]], "why": it["why"].strip()})
    return out

def check(items, lang):
    shown = []
    for it in items:
        o = [it["f"]] + it["t"]; random.shuffle(o); shown.append((it, o))
    lines = "\n".join(f"{i+1}. A) {o[0]}\n   B) {o[1]}\n   C) {o[2]}" for i, (it, o) in enumerate(shown))
    prompt = ("В каждом наборе ровно одно утверждение ложное. Найди его. Если ложных нет, их несколько или факт спорный — поставь X.\n"
              if lang == "ru" else "In each set exactly one statement is false. Find it. If none or several are false, or a fact is disputed, answer X.\n") \
        + lines + '\nОтвет — только JSON-массив букв по порядку, например ["A","C","X"].'
    ans = []
    for attempt in range(4):
        txt = gen.chat(gen.CHK if attempt % 2 == 0 else gen.CHK2, [{"role": "user", "content": prompt}], max_tokens=800, temperature=0.1)
        m = re.search(r"\[[^\[\]]*\]", txt, re.S)
        try: ans = json.loads(m.group(0)) if m else []
        except json.JSONDecodeError: ans = []
        if len(ans) == len(shown): break
        time.sleep(3)
    return [it for (it, o), a in zip(shown, ans) if isinstance(a, str) and a.strip().upper() in ("A", "B", "C") and o["ABC".index(a.strip().upper())] == it["f"]]

def main():
    lang, rounds = sys.argv[1], int(sys.argv[2])
    path = os.path.join(gen.OUT, f"lies_{lang}.json")
    have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    seen = {gen.norm(x["f"]) for x in have}
    jobs = [(tp, r) for r in range(rounds) for tp in TOP[lang]]
    random.shuffle(jobs)
    def job(j):
        items = gen_batch(lang, j[0], random.randint(1, 10**6), [x["f"] for x in have][-50:])
        return items, check(items, lang) if items else []
    with cf.ThreadPoolExecutor(5) as ex:
        for n, (items, kept) in enumerate(ex.map(job, jobs), 1):
            new = [x for x in kept if gen.norm(x["f"]) not in seen]
            for x in new: seen.add(gen.norm(x["f"]))
            have.extend(new)
            json.dump(have, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} total {len(have)}", flush=True)

if __name__ == "__main__":
    main()
