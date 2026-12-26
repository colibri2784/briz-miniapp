"""«Крокодил»: больше слов и чёткие уровни (26.12).
1) DeepSeek придумывает новые слова по темам и уровням; 2) Qwen и GLM оставляют только рисуемые и известные (оба «за»);
3) все слова (старые + новые) заново получают сложность 1–3 от двух моделей; 4) для новых — близкие слова для «близко!».
→ server/words/draw_{lang}.txt (слово<TAB>сложность), draw_rel_{lang}.json; старые файлы — в tools/content/out/draw_bak/"""
import json, os, re, sys, shutil, random, concurrent.futures as cf
import gen
APP = os.path.expanduser("~/briz-miniapp")
OUT = os.path.join(APP, "tools/content/out/draw_bak")
LANGS = sys.argv[1:] or ["ru", "en"]
TOP = ["домашние животные", "дикие животные", "морские обитатели", "птицы", "насекомые", "фрукты и овощи", "еда и сладости", "напитки и посуда",
       "дом и мебель", "кухня", "ванная и уборка", "одежда и обувь", "аксессуары", "транспорт", "город и улица", "здания и места", "природа и пейзаж",
       "погода и небо", "космос", "спорт и спортинвентарь", "игрушки и игры", "школа и канцелярия", "профессии (люди)", "инструменты", "техника и гаджеты",
       "музыкальные инструменты", "праздники и Новый год", "сказки, мифы, фантастика", "море и пляж", "лес и поход", "ферма и деревня", "больница и здоровье",
       "магазин и деньги", "цирк и развлечения", "история (рыцари, пираты, динозавры)", "лагерь и отдых", "растения и цветы", "зима", "известные предметы-символы"]
LVL = {1: "очень простые: рисуются за 10 секунд, их знает и 7-летний (кот, дом, солнце, яблоко)",
       2: "средние: нужно 2–3 детали, чтобы узнали (жираф, маяк, гитара, пингвин)",
       3: "сложные, но рисуемые: нужна сцена или точная деталь, знает любой 12-летний (телескоп, водолаз, водопад, светофор, акваланг)"}
RE_W = {"ru": r"[а-яё]{3,14}", "en": r"[a-z]{3,14}"}

def gen_batch(lang, topic, d):
    p = (f"Придумай 40 слов для игры «Крокодил/рисовалка» на {'русском' if lang == 'ru' else 'английском'} языке. Тема: {topic}. Уровень: {LVL[d]}.\n"
         "Только конкретные существительные в единственном числе (кроме слов, которые бывают только во множественном), одно слово без дефиса, "
         "без имён собственных и брендов, без грубых, неприличных и пугающих детей слов. Каждое слово можно узнаваемо нарисовать.\n"
         "Ответ — только JSON-массив слов" + ("" if lang == "ru" else " in English") + ".")
    try:
        out = gen.parse_json(gen.chat(gen.GEN, [{"role": "user", "content": p}], max_tokens=1500, temperature=0.9))
    except Exception:
        return []
    return [w.strip().lower() for w in (out or []) if isinstance(w, str) and re.fullmatch(RE_W[lang], w.strip().lower())]

FILT = ("Игра «Крокодил»: один игрок рисует слово, остальные угадывают. Из списка оставь только слова, которые: конкретный предмет/животное/место/персонаж "
        "(не абстракция, не эмоция, не действие), знает любой 12-летний, можно узнаваемо нарисовать за минуту, и уместны для детей "
        "(ничего неприличного, нижнего белья, анатомии, оружия для убийства, наркотиков, алкоголя). Язык слов: {lang}.\nСписок: {w}\nОтвет — только JSON-массив оставленных слов.")
def keep_by(model, lang, ws):
    for _ in range(3):
        try:
            t = gen.chat(model, [{"role": "user", "content": FILT.format(w=", ".join(ws), lang=lang)}], max_tokens=2000, temperature=0.1)
        except Exception:
            continue
        x = re.search(r"\[[^\[\]]*\]", t, re.S)
        try:
            if x: return {str(v).strip().lower() for v in json.loads(x.group(0))}
        except json.JSONDecodeError: pass
    return None  # не смогли спросить — слово не берём

GRADE = ("Игра «Крокодил» (рисуешь слово — друзья угадывают). Оцени сложность каждого слова для рисования и угадывания:\n"
         "1 — {l1};\n2 — {l2};\n3 — {l3}.\nСлова ({lang}): {w}\nОтвет — только JSON-объект {{\"слово\": 1|2|3}} для всех слов.")
def grade_by(model, lang, ws):
    for _ in range(3):
        try:
            t = gen.chat(model, [{"role": "user", "content": GRADE.format(l1=LVL[1], l2=LVL[2], l3=LVL[3], lang=lang, w=", ".join(ws))}], max_tokens=4000, temperature=0.1)
        except Exception:
            continue
        m = re.search(r"\{.*\}", t, re.S)
        try:
            d = json.loads(m.group(0)) if m else {}
            return {str(k).strip().lower(): int(v) for k, v in d.items() if str(v).strip() in ("1", "2", "3")}
        except (json.JSONDecodeError, ValueError): pass
    return {}

REL = {"ru": "Игра «Крокодил»: игрок угадывает нарисованное слово. Для каждого слова дай 6–10 слов, на которые игрок скорее всего напишет, «думая в нужном русле»: "
             "синонимы, близкие предметы, части, то, с чем легко спутать на рисунке (например пианино → рояль, синтезатор, клавиши, фортепиано, орган). "
             "Только существительные в начальной форме, строчными, без самого слова.\nСлова: {w}\nОтвет — только JSON-объект {{\"слово\": [\"...\"]}}.",
       "en": "Pictionary-style game: players guess a drawn word. For each word give 6–10 words a player would likely type when 'on the right track': "
             "synonyms, related objects, parts, things easily confused in a drawing (e.g. piano → keyboard, organ, keys, synthesizer, harpsichord). "
             "Nouns only, lowercase, not the word itself.\nWords: {w}\nReply with a JSON object only {{\"word\": [\"...\"]}}."}
def rel_job(lang, ws):
    for _ in range(3):
        try:
            t = gen.chat(gen.GEN, [{"role": "user", "content": REL[lang].format(w=", ".join(ws))}], max_tokens=6000, temperature=0.3)
        except Exception:
            continue
        m = re.search(r"\{.*\}", t, re.S)
        try:
            d = json.loads(m.group(0)) if m else {}
            return {k.strip().lower(): [x.strip().lower() for x in v if isinstance(x, str) and 2 < len(x) < 25][:12] for k, v in d.items() if isinstance(v, list)}
        except json.JSONDecodeError: pass
    return {}

def chunks(xs, n): return [xs[i:i + n] for i in range(0, len(xs), n)]

os.makedirs(OUT, exist_ok=True)
for lang in LANGS:
    wpath = os.path.join(APP, f"server/words/draw_{lang}.txt")
    rpath = os.path.join(APP, f"server/words/draw_rel_{lang}.json")
    shutil.copy(wpath, os.path.join(OUT, f"draw_{lang}.txt")); shutil.copy(rpath, os.path.join(OUT, f"draw_rel_{lang}.json"))
    bad = set(open(os.path.join(APP, f"server/words/{lang}_bad.txt"), encoding="utf-8").read().split())
    old = {a: int(b) for a, _, b in (l.partition("\t") for l in open(wpath, encoding="utf-8").read().splitlines()) if a and b.isdigit()}
    # 1) новые кандидаты
    jobs = [(t, d) for t in TOP for d in (1, 2, 3)]
    cand = set()
    with cf.ThreadPoolExecutor(6) as ex:
        for res in ex.map(lambda j: gen_batch(lang, *j), jobs):
            cand |= {w for w in res if w not in bad and w not in old}
    cand = sorted(cand)
    print(lang, "кандидатов", len(cand), flush=True)
    # 2) фильтр: оба проверяющих «за»
    new = set()
    with cf.ThreadPoolExecutor(6) as ex:
        for c, a, b in ex.map(lambda c: (c, keep_by(gen.CHK, lang, c), keep_by(gen.CHK2, lang, c)), chunks(cand, 80)):
            if a is not None and b is not None:
                new |= set(c) & a & b
    print(lang, "прошли фильтр", len(new), flush=True)
    # 3) сложность для всех: Qwen + DeepSeek, среднее; нет оценок — старая сложность или 2
    allw = sorted(set(old) | new)
    random.seed(7); random.shuffle(allw)  # перемешиваем, чтобы в пачке были слова разной сложности
    g1, g2 = {}, {}
    with cf.ThreadPoolExecutor(6) as ex:
        for a, b in ex.map(lambda c: (grade_by(gen.CHK, lang, c), grade_by(gen.GEN, lang, c)), chunks(allw, 60)):
            g1.update(a); g2.update(b)
    final = {}
    for w in allw:
        xs = [g[w] for g in (g1, g2) if w in g]
        final[w] = round(sum(xs) / len(xs) + 1e-9) if xs else old.get(w, 2)  # 1.5 → 2, 2.5 → 3
    open(wpath, "w", encoding="utf-8").write("\n".join(f"{w}\t{d}" for w, d in sorted(final.items())) + "\n")
    print(lang, "итого", len(final), {d: sum(1 for v in final.values() if v == d) for d in (1, 2, 3)},
          "оценили обе модели", sum(1 for w in allw if w in g1 and w in g2), flush=True)
    # 4) близкие слова для новых
    rel = json.load(open(rpath, encoding="utf-8"))
    need = [w for w in sorted(new) if w not in rel]
    with cf.ThreadPoolExecutor(6) as ex:
        for d in ex.map(lambda c: rel_job(lang, c), chunks(need, 40)):
            for k, v in d.items():
                if k in final and k not in rel: rel[k] = [x for x in v if x != k]
    json.dump(rel, open(rpath, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(lang, "близкие слова есть у", sum(1 for w in final if w in rel), "из", len(final), flush=True)
