"""Тема «Игры» (ru + en): DeepSeek пишет, Qwen/GLM вслепую отвечает — остаются вопросы с верным ответом.
Результат: out/games_{lang}_raw.json (потом строгая проверка GPT → out/games_{lang}.json)."""
import json, os, random, sys, concurrent.futures as cf
import gen, gen_en
RU = ("Игры: видеоигры (Minecraft, GTA, Roblox, Fortnite, Dota 2, Counter-Strike, The Witcher, Mario, Pokémon, Tetris, "
      "консоли и компании — Nintendo, Sony, Valve; история игр, персонажи, жанры, термины геймеров), "
      "а также настольные и карточные игры (шахматы, шашки, «Монополия», Уно, покер, головоломки). "
      "Только устоявшиеся факты — без результатов турниров, цен, рекордов продаж и того, что меняется со временем")
EN = ("Games: video games (Minecraft, GTA, Roblox, Fortnite, Dota 2, Counter-Strike, The Witcher, Mario, Pokémon, Tetris, "
      "consoles and companies — Nintendo, Sony, Valve; game history, characters, genres, gamer slang), "
      "plus board and card games (chess, checkers, Monopoly, Uno, poker, puzzles). "
      "Only settled facts — no tournament results, prices, sales records or anything that changes over time")
gen_en.CATS["games_x"] = EN


def main():
    rounds = int(sys.argv[1])
    langs = sys.argv[2:] or ["ru", "en"]
    for lang in langs:
        path = os.path.join(gen.OUT, f"games_{lang}_raw.json")
        have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
        # не повторять уже существующие вопросы темы
        exist = json.load(open(os.path.join(gen.OUT, "..", "existing_games.json"), encoding="utf-8"))[lang]
        seen = {gen.norm(x) for x in exist} | {gen.norm(x["q"]) for x in have}
        jobs = [(d, r) for r in range(rounds) for d in (1, 2, 3)]

        def job(j):
            d, _ = j
            avoid = random.sample(exist, min(30, len(exist))) + [x["q"] for x in have if x["d"] == d][-15:]
            if lang == "ru":
                items = gen.gen_batch(RU, d, random.randint(1, 10 ** 6), avoid)
            else:
                items = gen_en.gen_batch("games_x", d, random.randint(1, 10 ** 6), avoid)
            for x in items:
                x["c"] = "games"
            return items, gen.check_batch(items) if items else []

        with cf.ThreadPoolExecutor(6) as ex:
            for n, (items, kept) in enumerate(ex.map(job, jobs), 1):
                new = [x for x in kept if gen.norm(x["q"]) not in seen]
                for x in new:
                    seen.add(gen.norm(x["q"]))
                have.extend(new)
                json.dump(have, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
                print(lang, f"{n}/{len(jobs)} gen {len(items)} kept {len(kept)} total {len(have)}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
