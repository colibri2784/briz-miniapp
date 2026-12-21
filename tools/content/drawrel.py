"""«Крокодил»: для каждого слова — близкие по смыслу слова (синонимы, части, то, с чем путают), чтобы писать «близко!».
→ server/words/draw_rel_{lang}.json {слово: [близкие]}"""
import json, os, re, concurrent.futures as cf
import gen
APP = os.path.expanduser("~/briz-miniapp")
P = {"ru": "Игра «Крокодил»: игрок угадывает нарисованное слово. Для каждого слова дай 6–10 слов, на которые игрок скорее всего напишет, «думая в нужном русле»: "
           "синонимы, близкие предметы, части, то, с чем легко спутать на рисунке (например пианино → рояль, синтезатор, клавиши, фортепиано, орган). "
           "Только существительные в начальной форме, строчными, без самого слова.\nСлова: {w}\nОтвет — только JSON-объект {{\"слово\": [\"...\"]}}.",
     "en": "Pictionary-style game: players guess a drawn word. For each word give 6–10 words a player would likely type when 'on the right track': "
           "synonyms, related objects, parts, things easily confused in a drawing (e.g. piano → keyboard, organ, keys, synthesizer, harpsichord). "
           "Nouns only, lowercase, not the word itself.\nWords: {w}\nReply with a JSON object only {{\"word\": [\"...\"]}}."}
def job(lang, ws):
    for _ in range(3):
        t = gen.chat(gen.GEN, [{"role": "user", "content": P[lang].format(w=", ".join(ws))}], max_tokens=6000, temperature=0.3)
        m = re.search(r"\{.*\}", t, re.S)
        try:
            d = json.loads(m.group(0)) if m else {}
            return {k.strip().lower(): [x.strip().lower() for x in v if isinstance(x, str) and 2 < len(x) < 25][:12] for k, v in d.items() if isinstance(v, list)}
        except json.JSONDecodeError:
            pass
    return {}
for lang in ("ru", "en"):
    words = [l.split("\t")[0] for l in open(os.path.join(APP, f"server/words/draw_{lang}.txt"), encoding="utf-8") if l.strip()]
    out = {}
    with cf.ThreadPoolExecutor(6) as ex:
        for d in ex.map(lambda c: job(lang, c), [words[i:i + 40] for i in range(0, len(words), 40)]):
            out.update({k: v for k, v in d.items() if k in words})
    json.dump(out, open(os.path.join(APP, f"server/words/draw_rel_{lang}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(lang, len(out), "of", len(words), list(out.items())[:2], flush=True)
