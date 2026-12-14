"""Генерация вопросов викторины (DeepSeek) + слепая проверка второй моделью (Qwen).
Результат: out/quiz_ru.json — [{c, d, q, a:[верный, 3 неверных]}]."""
import json, os, re, sys, time, random, concurrent.futures as cf, urllib.request

URL = "https://router.huggingface.co/v1/chat/completions"
KEY = os.environ["HF_TOKEN"]
GEN = "deepseek-ai/DeepSeek-V3.2"
CHK = "Qwen/Qwen3-235B-A22B-Instruct-2507"
CHK2 = "zai-org/GLM-4.6"  # запасная проверяющая (другое семейство)
OUT = os.path.join(os.path.dirname(__file__), "out")
os.makedirs(OUT, exist_ok=True)

CATS = ["Наука", "История", "География", "Литература и искусство", "Кино и сериалы", "Музыка", "Спорт",
        "Природа и животные", "Технологии и интернет", "Еда и быт", "Видеоигры", "Человек и здоровье"]
DIFF = {1: "лёгкий — ответ знает почти любой школьник 12–14 лет",
        2: "средний — знает начитанный взрослый, но не каждый",
        3: "сложный — для настоящего эрудита; конкретные факты, даты, имена, но не узкоспециальные мелочи"}


def chat(model, messages, max_tokens=7000, temperature=0.8):
    body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature,
                       "reasoning": {"enabled": False}}).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request(URL, body, {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)["choices"][0]["message"].get("content") or ""
        except Exception as e:
            print("retry", model, type(e).__name__, e, file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    return ""


def parse_json(txt):
    m = re.search(r"\[.*\]", txt, re.S)
    if not m:
        return []
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return []


def gen_batch(cat, d, seed, avoid):
    prompt = f"""Составь 15 вопросов для викторины на русском языке.
Тема: «{cat}». Уровень: {DIFF[d]}.
Требования:
- у каждого вопроса ровно один бесспорно верный ответ, проверенный факт (никаких спорных, устаревающих или «по некоторым данным» фактов);
- 4 варианта ответа: первый — верный, три правдоподобных неверных того же типа (если ответ — год, то все варианты годы и т.д.);
- варианты короткие (до 4–5 слов), без «все перечисленные»/«ни один»;
- вопрос до 140 символов, без подсказки в формулировке;
- примерно треть вопросов про Россию, остальные — про весь мир;
- разнообразие: не повторяй темы, вот примеры уже существующих вопросов, их НЕ повторяй: {"; ".join(avoid[:40])}
- случайное число для разнообразия: {seed}.
Ответ — только JSON-массив без пояснений: [{{"q": "...", "a": ["верный", "неверный", "неверный", "неверный"]}}, ...]"""
    items = parse_json(chat(GEN, [{"role": "user", "content": prompt}]))
    out = []
    for it in items:
        if isinstance(it, dict) and isinstance(it.get("q"), str) and isinstance(it.get("a"), list) and len(it["a"]) == 4 \
                and all(isinstance(x, str) and 0 < len(x) <= 60 for x in it["a"]) and len(set(map(str.lower, it["a"]))) == 4 and len(it["q"]) <= 200:
            out.append({"c": cat, "d": d, "q": it["q"].strip(), "a": [x.strip() for x in it["a"]]})
    return out


def check_batch(items):
    """Вторая модель отвечает вслепую (варианты перемешаны). Оставляем, если выбрала верный."""
    shown = []
    for i, it in enumerate(items):
        opts = it["a"][:]
        random.shuffle(opts)
        shown.append((it, opts))
    lines = "\n".join(f"{i + 1}. {it['q']}\n   A) {o[0]}  B) {o[1]}  C) {o[2]}  D) {o[3]}" for i, (it, o) in enumerate(shown))
    prompt = f"""Ответь на вопросы викторины. Для каждого выбери одну букву. Если вопрос некорректен (нет верного варианта, верных несколько, факт спорный или устарел) — поставь X.
{lines}
Ответ — только JSON-массив букв по порядку, например ["A","C","X",...]."""
    ans = []
    for attempt in range(4):  # пустой/битый ответ под нагрузкой — повторяем
        txt = chat(CHK if attempt % 2 == 0 else CHK2, [{"role": "user", "content": prompt}], max_tokens=1500, temperature=0.1)
        m = re.search(r"\[[^\[\]]*\]", txt, re.S)
        try:
            ans = json.loads(m.group(0)) if m else []
        except json.JSONDecodeError:
            ans = []
        if len(ans) == len(shown):
            break
        print("check retry", attempt, len(ans), len(shown), repr(txt[:120]), file=sys.stderr)
        time.sleep(3)
    keep = []
    for (it, opts), a in zip(shown, ans):
        if isinstance(a, str) and a.strip().upper() in "ABCD" and len(a.strip()) == 1:
            if opts["ABCD".index(a.strip().upper())] == it["a"][0]:
                keep.append(it)
    return keep


def norm(q):
    return re.sub(r"[^а-яёa-z0-9]", "", q.lower())


def main():
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    path = os.path.join(OUT, "quiz_ru.json")
    have = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    seen = {norm(x["q"]) for x in have}
    jobs = [(c, d, r) for r in range(rounds) for c in CATS for d in (1, 2, 3)]
    random.shuffle(jobs)

    def job(j):
        c, d, r = j
        avoid = [x["q"] for x in have if x["c"] == c and x["d"] == d][-40:]
        items = gen_batch(c, d, random.randint(1, 10 ** 6), avoid)
        return items, check_batch(items) if items else []

    with cf.ThreadPoolExecutor(6) as ex:
        for n, (items, kept) in enumerate(ex.map(job, jobs), 1):
            new = [x for x in kept if norm(x["q"]) not in seen]
            for x in new:
                seen.add(norm(x["q"]))
            have.extend(new)
            json.dump(have, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print(f"{n}/{len(jobs)} generated {len(items)} kept {len(kept)} new {len(new)} total {len(have)}", flush=True)


if __name__ == "__main__":
    main()
