"""Неприличные слова: находим среди слов, которые игра САМА показывает или загадывает (анаграммы, «Гонка», «Слово»).
В «Бомбе»/«Цепочке» введённые игроком слова по-прежнему принимаются (проверка по полному словарю не меняется).
Источники: список LDNOOBW + корни + проверка Qwen (и GLM для ru/en). Результат: server/words/{lang}_bad.txt"""
import json, os, re, sys, subprocess, concurrent.futures as cf
import gen
APP = os.path.expanduser("~/briz-miniapp"); W = os.path.join(APP, "server", "words")
LD = sys.argv[1]  # папка со списками LDNOOBW
LANGS = sys.argv[2:] or ["ru", "en", "es", "pt", "fr", "de", "it", "tr", "id", "uk"]
STEMS = {"ru": r"ху[йяеёи]|пизд|п[еи]зд|[её]б[аеиуы]|бля|сперм|секс|порн|минет|оргазм|пенис|вагин|анус|анал|нарко|героин|кокаин|шлюх|проститу|педик|педер|мудак|мудил|залуп|дроч|сучк|сука|сучар|гандон|презерв|эрекц|клитор|мастурб|задниц|жоп|говн|дерьм|срат|сран|ссать|ссыт|пидор|гомик|сиськ|сись|трах|соски?\b|грудь|интим|эротик|насил|изнас|самоуб|труп",
         "uk": r"ху[йяеєі]|пизд|[єї]б|бля|сперм|секс|порн|мінет|оргазм|пеніс|вагін|нарко|героїн|кокаїн|повій|дуп|лайн|сра|трах|педик|підор|сись",
         "en": r"fuck|shit|cunt|dick|cock|pussy|penis|vagin|sperm|semen|sex|porn|orgasm|nude|naked|anal|anus|rape|whore|slut|bitch|bastard|nigg|fag|dildo|boob|tits|ass$|^ass|butt|cocaine|heroin|drug|suicid|corpse|erect|masturb|condom|horny|piss|crap|kill|murder|nazi",
         }
def ld(lang):
    p = os.path.join(LD, f"{lang}.txt")
    return {x.strip().lower() for x in open(p, encoding="utf-8")} if os.path.exists(p) else set()

def js_list(f, name):
    s = subprocess.run(["node", "-e", "const s=require('fs').readFileSync(process.argv[1],'utf8');const v=new Function(s+';return '+process.argv[2])();console.log(JSON.stringify([...v]))",
                        os.path.join(APP, f), name], capture_output=True, text=True).stdout
    return json.loads(s or "[]")

def shown(lang):
    """Слова, которые игрок может увидеть, не набрав их сам."""
    order = open(os.path.join(W, f"{lang}.txt"), encoding="utf-8").read().split()
    tiers = json.load(open(os.path.join(W, f"{lang}.json"), encoding="utf-8"))
    n = max(2000, min(tiers.get("common", 6000), 8000))
    out = [w for w in order[150:n] if 4 <= len(w) <= 8]
    ana = os.path.join(W, f"{lang}_ana.txt")
    if os.path.exists(ana): out += open(ana, encoding="utf-8").read().split()
    if lang == "ru":
        out += js_list("words8.js", "WORDS8") + js_list("data.js", "WORDS")
        p = os.path.join(gen.OUT, "ru5_answers.json")
        if os.path.exists(p): out += json.load(open(p, encoding="utf-8"))
    if lang == "en": out += js_list("words8en.js", "WORDS8_EN") + js_list("wordsen.js", "WORDS_EN")
    return list(dict.fromkeys(out))

PROMPT = """Это слова, которые детская/семейная игра (12+) сама показывает игрокам (язык: {lang}). Выпиши из списка ВСЕ слова, которые неуместно показывать:
мат и грубые слова, всё сексуальное и интимные части тела, физиология «туалетного» типа, наркотики, оскорбления и слюры, насилие и самоубийство, трупы.
Обычные слова (война, водка, болезнь, смерть как понятие) можно оставить. Если таких слов нет — верни [].
Список: {words}
Ответ — только JSON-массив найденных слов."""
def ask(model, lang, chunk):
    for _ in range(3):
        txt = gen.chat(model, [{"role": "user", "content": PROMPT.format(lang=lang, words=", ".join(chunk))}], max_tokens=1200, temperature=0.1)
        m = re.search(r"\[[^\[\]]*\]", txt, re.S)
        try:
            if m: return {str(w).strip().lower() for w in json.loads(m.group(0))}
        except json.JSONDecodeError: pass
    return set()

for lang in LANGS:
    words = shown(lang)
    bad = {w for w in words if w in ld(lang)}
    if lang in STEMS: bad |= {w for w in words if re.search(STEMS[lang], w)}
    chunks = [words[i:i + 200] for i in range(0, len(words), 200)]
    models = [gen.CHK, gen.CHK2] if lang in ("ru", "en") else [gen.CHK]
    with cf.ThreadPoolExecutor(4) as ex:
        for res in ex.map(lambda a: set().union(*(ask(m, lang, a) for m in models)) & set(a), chunks):
            bad |= res
    path = os.path.join(W, f"{lang}_bad.txt")
    old = set(open(path, encoding="utf-8").read().split()) if os.path.exists(path) else set()
    open(path, "w", encoding="utf-8").write("\n".join(sorted(bad | old)) + "\n")
    print(lang, "shown", len(words), "bad", len(bad | old), sorted(bad)[:40], flush=True)
