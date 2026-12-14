"""Эмодзи-кино, заход 2: сначала список реально популярных названий, потом эмодзи к каждому, потом проверка."""
import json, os, re, random, concurrent.futures as cf
import gen, emo

OUT = os.path.join(gen.OUT, "emoji2_ru.json")
CATS = {"Фильмы": "зарубежные фильмы-хиты", "Мультфильмы": "мультфильмы (Disney, Pixar, DreamWorks, советские, российские)",
        "Сериалы": "сериалы", "Наше кино": "советские и российские фильмы", "Аниме и игры": "аниме и известные экранизации игр"}


def titles(cat, exclude):
    p = f"""Перечисли 80 самых известных в России произведений категории «{CATS[cat]}» — те, что знает большинство людей 14–40 лет.
Только официальные русские названия, как в прокате/на русских сайтах, без годов и пояснений. Не включай: {", ".join(exclude[:200])}.
Ответ — только JSON-массив строк."""
    items = gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": p}], max_tokens=3000, temperature=0.5))
    return [x.strip() for x in items if isinstance(x, str) and 0 < len(x.strip()) <= 45]


def emojis(cat, names):
    p = f"""Для каждого произведения придумай загадку из 2–4 эмодзи, по которой его можно угадать (герои, ключевые предметы, сюжет).
Без букв и цифр, не повторяй одну и ту же загадку. Произведения: {json.dumps(names, ensure_ascii=False)}
Ответ — только JSON-массив: [{{"a": "название как дано", "e": "эмодзи"}}, ...]"""
    items = gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": p}], max_tokens=4000, temperature=0.6))
    ok = set(names)
    return [{"c": cat, "d": 2, "e": x["e"].strip(), "a": x["a"].strip()} for x in items if isinstance(x, dict)
            and x.get("a") in ok and isinstance(x.get("e"), str) and not re.search(r"[A-Za-zА-Яа-я0-9]", x["e"]) and 2 <= len(x["e"]) <= 24]


def main():
    have = []
    for f in ("emoji_ru.json",):
        p = os.path.join(gen.OUT, f)
        if os.path.exists(p):
            have += json.load(open(p, encoding="utf-8"))
    known = {x["a"].lower() for x in have}
    res = []

    def do_cat(cat):
        names = [n for n in titles(cat, [x["a"] for x in have if x["c"] == cat]) if n.lower() not in known]
        names = list(dict.fromkeys(names))
        out = []
        for i in range(0, len(names), 20):
            out += emojis(cat, names[i:i + 20])
        pool = list({x["a"] for x in out} | {x["a"] for x in have if x["c"] == cat})
        kept = []
        for i in range(0, len(out), 15):
            kept += emo.check(out[i:i + 15], pool)
        print(cat, "titles", len(names), "emoji", len(out), "kept", len(kept), flush=True)
        return kept

    with cf.ThreadPoolExecutor(5) as ex:
        for kept in ex.map(do_cat, CATS):
            res += kept
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("total", len(res))


if __name__ == "__main__":
    main()
