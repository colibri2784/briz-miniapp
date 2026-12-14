"""Эмодзи-кино: генерация (DeepSeek) + проверка угадываемости (Qwen выбирает из 4 названий той же категории)."""
import json, os, random, re, sys, time, concurrent.futures as cf
import gen

CATS = {
    "Фильмы": "популярные зарубежные фильмы, которые знает большинство зрителей в России (блокбастеры, классика, хиты 1990–2025)",
    "Мультфильмы": "популярные мультфильмы и анимационные фильмы (Disney, Pixar, DreamWorks, советские и российские)",
    "Сериалы": "очень популярные сериалы (зарубежные и российские)",
    "Наше кино": "популярные советские и российские фильмы (комедии, классика, хиты)",
    "Аниме и игры": "самые известные аниме и экранизации видеоигр",
}
DIFF = {1: "очень известные, угадываются сразу", 2: "известные, но нужно подумать", 3: "известные, но эмодзи — хитрая подсказка"}
OUT = os.path.join(gen.OUT, "emoji_ru.json")


def gen_batch(cat, d, avoid):
    prompt = f"""Придумай 20 загадок «угадай фильм по эмодзи». Категория: {CATS[cat]}. Сложность: {DIFF[d]}.
Правила: 2–4 эмодзи, без букв и цифр, эмодзи подсказывают сюжет или героев, но не повторяют название дословно;
название — официальное русское название, как его знают в России; только реально существующие и популярные произведения.
Не используй эти (уже есть): {", ".join(avoid[:150])}.
Ответ — только JSON-массив: [{{"e": "🦁👑", "a": "Король Лев"}}, ...]"""
    items = gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": prompt}], max_tokens=4000))
    out = []
    for it in items:
        if isinstance(it, dict) and isinstance(it.get("e"), str) and isinstance(it.get("a"), str) \
                and 0 < len(it["a"]) <= 45 and not re.search(r"[A-Za-zА-Яа-я0-9]", it["e"]) and 2 <= len(it["e"]) <= 24:
            out.append({"c": cat, "d": d, "e": it["e"].strip(), "a": it["a"].strip()})
    return out


def check(items, pool):
    shown = []
    for it in items:
        wrong = random.sample([t for t in pool if t != it["a"]], 3)
        opts = wrong + [it["a"]]
        random.shuffle(opts)
        shown.append((it, opts))
    lines = "\n".join(f"{i + 1}. {it['e']}\n   A) {o[0]}  B) {o[1]}  C) {o[2]}  D) {o[3]}" for i, (it, o) in enumerate(shown))
    prompt = f"Угадай фильм/мультфильм/сериал по эмодзи. Для каждого выбери одну букву.\n{lines}\nОтвет — только JSON-массив букв по порядку."
    for attempt in range(4):
        txt = gen.chat(gen.CHK if attempt % 2 == 0 else gen.CHK2, [{"role": "user", "content": prompt}], max_tokens=800, temperature=0.1)
        m = re.search(r"\[[^\[\]]*\]", txt, re.S)
        try:
            ans = json.loads(m.group(0)) if m else []
        except json.JSONDecodeError:
            ans = []
        if len(ans) == len(shown):
            break
        time.sleep(3)
    return [it for (it, o), a in zip(shown, ans) if isinstance(a, str) and a.strip().upper() in ("A", "B", "C", "D")
            and o["ABCD".index(a.strip().upper())] == it["a"]]


def main():
    have = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else []
    titles = {x["a"].lower() for x in have}
    jobs = [(c, d) for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 2) for c in CATS for d in (1, 2, 3)]

    def job(j):
        c, d = j
        return gen_batch(c, d, [x["a"] for x in have if x["c"] == c])

    with cf.ThreadPoolExecutor(4) as ex:
        for n, items in enumerate(ex.map(job, jobs), 1):
            items = [x for x in items if x["a"].lower() not in titles]
            pool = list({x["a"] for x in have + items if x["c"] == items[0]["c"]}) if items else []
            kept = check(items, pool) if len(pool) >= 4 else []
            for x in kept:
                titles.add(x["a"].lower())
            have.extend(kept)
            json.dump(have, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} total {len(have)}", flush=True)


if __name__ == "__main__":
    main()
