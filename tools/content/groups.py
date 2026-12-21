"""«Четыре группы»: DeepSeek составляет головоломки, Qwen/GLM вслепую раскладывают 16 слов — оставляем только решённые однозначно.
python3 groups.py ru|en ROUNDS → out/groups_{lang}.json: [[[название, [4 слова]], ×4], ...] (группы от простой к хитрой)."""
import json, os, random, re, sys, time, concurrent.futures as cf
import gen
THEMES = {"ru": ["природа и животные", "еда и кухня", "кино, мультфильмы и сериалы", "спорт", "география и города", "наука и техника",
                 "музыка и литература", "дом и быт", "школа и язык", "игры и интернет", "история и Россия", "игра слов и буквы"],
          "en": ["nature and animals", "food and cooking", "movies, cartoons and TV", "sports", "geography and cities", "science and tech",
                 "music and books", "home and everyday life", "school and language", "games and the internet", "history", "wordplay and letters"]}
RU = """Составь 8 головоломок для игры «Четыре группы» (как Connections) на русском. Основная тема набора: {theme}.
В каждой головоломке 4 группы по 4 слова. Группы идут по сложности: 1 — очевидная, 2 — средняя, 3 — нужно подумать, 4 — хитрая
(игра слов, «слова, которые бывают перед/после ...», скрытое слово, общее свойство). Можно 1–2 слова-обманки, которые как будто подходят в другую группу,
но каждое слово должно бесспорно относиться ровно к одной группе. Слова — 1 слово (максимум 12 букв), с большой буквы, без повторов,
знакомые обычному взрослому; факты — бесспорные. Название группы — короткое (до 30 символов) и точно объясняет связь.
Не повторяй эти группы (уже есть): {avoid}. Случайное число: {seed}.
Ответ — только JSON: [[["Название", ["Слово", "Слово", "Слово", "Слово"]], ...4 группы], ...]"""
EN = """Create 8 puzzles for a "Four groups" game (like Connections) in English. Main theme of this set: {theme}.
Each puzzle has 4 groups of 4 words, ordered by difficulty: 1 — obvious, 2 — medium, 3 — needs thought, 4 — tricky
(wordplay, "___ words that go before/after X", hidden words, shared property). 1–2 red herrings that seem to fit another group are welcome,
but every word must indisputably belong to exactly one group. Single words (max 12 letters), capitalized, no repeats,
familiar to an average adult; facts must be indisputable. Group name short (up to 30 chars) and precisely explains the link.
Do not repeat these existing groups: {avoid}. Random seed: {seed}.
Reply with JSON only: [[["Name", ["Word", "Word", "Word", "Word"]], ...4 groups], ...]"""

def ok(p):
    if not (isinstance(p, list) and len(p) == 4): return False
    ws = []
    for g in p:
        if not (isinstance(g, list) and len(g) == 2 and isinstance(g[0], str) and 0 < len(g[0]) <= 40 and isinstance(g[1], list) and len(g[1]) == 4): return False
        if not all(isinstance(w, str) and 0 < len(w.strip()) <= 12 and " " not in w.strip() for w in g[1]): return False
        ws += [w.strip().lower() for w in g[1]]
    return len(set(ws)) == 16

def gen_batch(lang, theme, avoid):
    txt = gen.chat(gen.GEN, [{"role": "user", "content": (RU if lang == "ru" else EN).format(theme=theme, avoid="; ".join(avoid[:60]), seed=random.randint(1, 10**6))}], max_tokens=6000)
    m = re.search(r"\[.*\]", txt, re.S)
    try: items = json.loads(m.group(0)) if m else []
    except json.JSONDecodeError: items = []
    return [[[g[0].strip(), [w.strip() for w in g[1]]] for g in p] for p in items if ok(p)]

CHK = {"ru": "Разложи 16 слов на 4 группы по 4 слова так, чтобы в каждой группе была общая связь. Каждое слово — ровно в одной группе.\nСлова: {w}\n"
             "Ответ — только JSON: [[\"слово\",\"слово\",\"слово\",\"слово\"], ...4 группы]. Если однозначного решения нет — ответь [].",
       "en": "Split these 16 words into 4 groups of 4 so each group shares a connection. Each word in exactly one group.\nWords: {w}\n"
             "Reply with JSON only: [[\"word\",\"word\",\"word\",\"word\"], ...4 groups]. If there is no unambiguous solution, reply []."}

def solved(lang, p, model):
    words = [w for g in p for w in g[1]]; random.shuffle(words)
    truth = sorted(sorted(w.lower() for w in g[1]) for g in p)
    for _ in range(2):
        txt = gen.chat(model, [{"role": "user", "content": CHK[lang].format(w=", ".join(words))}], max_tokens=600, temperature=0.1)
        m = re.search(r"\[\s*\[.*\]\s*\]", txt, re.S)
        try:
            ans = json.loads(m.group(0)) if m else None
            return sorted(sorted(str(w).strip().lower() for w in g) for g in ans) == truth
        except Exception:
            time.sleep(2)
    return False

def main():
    lang, rounds = sys.argv[1], int(sys.argv[2])
    path = os.path.join(gen.OUT, f"groups_{lang}.json")
    have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    names = {g[0].lower() for p in have for g in p}
    jobs = [t for _ in range(rounds) for t in THEMES[lang]]; random.shuffle(jobs)
    def job(theme):
        items = gen_batch(lang, theme, random.sample(sorted(names), min(60, len(names))))
        return items, [p for p in items if solved(lang, p, gen.CHK) or solved(lang, p, gen.CHK2)]
    with cf.ThreadPoolExecutor(4) as ex:
        for n, (items, kept) in enumerate(ex.map(job, jobs), 1):
            new = []
            for p in kept:
                key = frozenset(w.lower() for g in p for w in g[1])
                if sum(g[0].lower() in names for g in p) <= 1 and not any(len(key & frozenset(w.lower() for g in q for w in g[1])) > 8 for q in have):
                    new.append(p); names.update(g[0].lower() for g in p)
            have.extend(new)
            json.dump(have, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(lang, f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} new {len(new)} total {len(have)}", flush=True)
    print("done", flush=True)

if __name__ == "__main__":
    main()
