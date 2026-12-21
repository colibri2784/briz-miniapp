"""«Мини-детектив»: короткие детективные загадки (как у Just Think). DeepSeek пишет дело, Qwen и GLM вслепую его решают —
оставляем только дела, которые ОБЕ модели решили верно (значит, ответ однозначно следует из текста).
python3 detective.py ru|en ROUNDS → out/detective_{lang}.json: [{d, title, story, q, a:[верный, 3 неверных], why}]"""
import json, os, random, re, sys, time, concurrent.futures as cf
import gen

THEMES = {
    "ru": ["кража в музее", "алиби подозреваемого", "кто разбил окно", "пропажа в школе", "ограбление банка", "отравленный чай",
           "поддельное письмо", "кража на вечеринке", "пропавший кот", "кто съел торт", "загадка в поезде", "лжесвидетель",
           "зимний вечер и следы на снегу", "кража в гостинице", "шпион среди сотрудников", "пропажа в лагере"],
    "en": ["museum theft", "a suspect's alibi", "who broke the window", "missing item at school", "bank robbery", "poisoned tea",
           "forged letter", "theft at a party", "the missing cat", "who ate the cake", "mystery on a train", "the lying witness",
           "a winter evening and footprints in the snow", "hotel theft", "a spy among the staff", "missing item at summer camp"],
}
DIFF = {"ru": {1: "лёгкая — улика бросается в глаза", 2: "средняя — надо внимательно перечитать", 3: "сложная — улика тонкая, но честная"},
        "en": {1: "easy — the clue is obvious", 2: "medium — read carefully", 3: "hard — the clue is subtle but fair"}}

RU = """Придумай 6 коротких детективных загадок на русском, как в роликах «Детективные загадки» (Just Think). Тема: {theme}. Сложность: {diff}.
Правила:
- история 350–650 символов: сыщик, преступление, ровно 4 подозреваемых с именами, каждый что-то говорит или делает;
- ответ ОДНОЗНАЧНО следует из детали в тексте (противоречие в словах, физика, время, погода, левша/правша, свет, звук, дата и т.п.);
- никаких сверхъестественных объяснений, никакой информации, которой нет в тексте; не нужно знать редкие факты;
- без жестокости и крови (подходит детям 12+);
- q — ровно «Кто лжёт?» или «Кто преступник?»;
- a — ровно 4 подозреваемых из истории (имя и роль, например «Уборщица Лида»): первый — верный ответ;
- улика должна быть убедительной для взрослого: не «пыль», а явное противоречие (лёд не мог растаять, в темноте нельзя прочитать, левой рукой и т.п.);
- why — объяснение до 200 символов: какая деталь выдаёт.
Не повторяй сюжеты: {avoid}. Случайное число: {seed}.
Ответ — только JSON: [{{"title": "...", "story": "...", "q": "...", "a": ["...", "...", "...", "..."], "why": "..."}}, ...]"""
EN = """Write 6 short detective riddles in English, like "detective riddles" videos (Just Think). Theme: {theme}. Difficulty: {diff}.
Rules:
- story 350–650 characters: a detective, a crime, exactly 4 named suspects, each says or does something;
- the answer follows UNAMBIGUOUSLY from a detail in the text (a contradiction, physics, timing, weather, left/right-handed, light, sound, date, etc.);
- nothing supernatural, no information missing from the text, no obscure trivia needed;
- no gore or cruelty (suitable for ages 12+);
- q — exactly "Who is lying?" or "Who is the culprit?";
- a — exactly 4 suspects from the story (name and role, e.g. "Janitor Lisa"): the first is correct;
- the clue must convince an adult: a clear contradiction (ice couldn't have melted, can't read in the dark, left hand, etc.), not something vague;
- why — explanation up to 200 chars: which detail gives it away.
Do not repeat these plots: {avoid}. Random seed: {seed}.
Reply with JSON only: [{{"title": "...", "story": "...", "q": "...", "a": ["...", "...", "...", "..."], "why": "..."}}, ...]"""


def gen_batch(lang, theme, d, avoid):
    p = (RU if lang == "ru" else EN).format(theme=theme, diff=DIFF[lang][d], avoid="; ".join(avoid[:40]), seed=random.randint(1, 10 ** 6))
    out = []
    for it in gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": p}], max_tokens=7000)):
        if not isinstance(it, dict):
            continue
        a = it.get("a")
        if all(isinstance(it.get(k), str) for k in ("title", "story", "q", "why")) and isinstance(a, list) and len(a) == 4 \
                and all(isinstance(x, str) and 0 < len(x) <= 70 for x in a) and len({x.lower() for x in a}) == 4 \
                and 250 <= len(it["story"]) <= 900 and len(it["q"]) <= 120 and len(it["title"]) <= 60 and len(it["why"]) <= 260:
            out.append({"d": d, "title": it["title"].strip(), "story": it["story"].strip(), "q": it["q"].strip(),
                        "a": [x.strip() for x in a], "why": it["why"].strip()})
    return out


def solve(items, model, lang):
    shown = []
    for it in items:
        o = it["a"][:]
        random.shuffle(o)
        shown.append(o)
    head = ("Реши детективные загадки. Отвечай только по тексту. Для каждой выбери букву; если ответ не следует однозначно из текста — X.\n"
            if lang == "ru" else "Solve the detective riddles using only the text. Pick a letter for each; if the answer doesn't follow unambiguously — X.\n")
    body = "\n\n".join(f"{i + 1}. {it['story']}\n{it['q']}\nA) {o[0]}  B) {o[1]}  C) {o[2]}  D) {o[3]}" for i, (it, o) in enumerate(zip(items, shown)))
    for _ in range(3):
        txt = gen.chat(model, [{"role": "user", "content": head + body + '\nОтвет — только JSON-массив букв, например ["A","C"].'}],
                       max_tokens=600, temperature=0.1)
        m = re.search(r"\[[^\[\]]*\]", txt, re.S)
        try:
            ans = json.loads(m.group(0)) if m else []
        except json.JSONDecodeError:
            ans = []
        if len(ans) == len(items):
            return [isinstance(x, str) and x.strip().upper() in "ABCD" and len(x.strip()) == 1 and o["ABCD".index(x.strip().upper())] == it["a"][0]
                    for it, o, x in zip(items, shown, ans)]
        time.sleep(3)
    return [False] * len(items)


def main():
    lang, rounds = sys.argv[1], int(sys.argv[2])
    path = os.path.join(gen.OUT, f"detective_{lang}.json")
    have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    seen = {gen.norm(x["story"][:80]) for x in have}
    jobs = [(t, d) for _ in range(rounds) for t in THEMES[lang] for d in (1, 2, 3)]
    random.shuffle(jobs)

    def job(j):
        items = gen_batch(lang, j[0], j[1], [x["title"] for x in have][-40:])
        if not items:
            return items, []
        a, b = solve(items, gen.CHK, lang), solve(items, gen.CHK2, lang)
        return items, [it for it, x, y in zip(items, a, b) if x and y]

    with cf.ThreadPoolExecutor(4) as ex:
        for n, (items, kept) in enumerate(ex.map(job, jobs), 1):
            new = [x for x in kept if gen.norm(x["story"][:80]) not in seen]
            for x in new:
                seen.add(gen.norm(x["story"][:80]))
            have.extend(new)
            json.dump(have, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(lang, f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} total {len(have)}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
