"""Усложнение дел «Мини-детектива»: DeepSeek переписывает дело, Qwen решает вслепую.
Принимаем, только если Qwen решил верно, ответ однозначный, не выдан в тексте прямо и сложность выросла.
Результат: out/det_hard_ru.json — {id: {...переписанное дело..., chk: {...}}}. Можно перезапускать — готовые пропускаются.
Запуск: python3 harden.py [id ...]"""
import json, os, re, sys, time, random, glob, threading, concurrent.futures as cf, urllib.request

URL = "https://router.huggingface.co/v1/chat/completions"
KEY = os.environ["HF_TOKEN"]
GEN = "deepseek-ai/DeepSeek-V3.2"
CHK = "Qwen/Qwen3-235B-A22B-Instruct-2507"
HERE = os.path.dirname(os.path.abspath(__file__))
OUTF = os.path.join(HERE, "out", "det_hard_ru.json")
lock = threading.Lock()

LEVEL = {1: "средняя: нужно связать 2 улики, ответ не виден с первого взгляда",
         2: "сложная: нужно связать 2–3 улики и отбросить ложный след",
         3: "очень сложная: цепочка из 3 шагов (время, физика, порядок событий), есть ложные следы у всех невиновных"}


def call(model, prompt, reasoning, max_tokens=8000, temperature=0.7):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
                       "temperature": temperature, "reasoning": {"enabled": reasoning}}).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request(URL, body, {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=400) as r:
                return json.load(r)["choices"][0]["message"].get("content") or ""
        except Exception as e:
            print("retry", model, type(e).__name__, str(e)[:120], file=sys.stderr)
            time.sleep(6 * (attempt + 1))
    return ""


def obj(txt):
    m = re.search(r"\{.*\}", txt, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def write_prompt(c, feedback):
    cast = "; ".join(f"{x[0]} — {x[2]}" for x in c.get("cast", []))
    lvl = LEVEL[min(3, c["d"] + 1) if c["d"] < 3 else 3]
    return f"""Ты автор детективных головоломок для взрослых (как в YouTube-роликах «Мини-детектив»). Перепиши дело так, чтобы над ним нужно было ДУМАТЬ.

Исходное дело (ответ — первый вариант в "a"):
{json.dumps({k: c[k] for k in ("title", "story", "q", "a", "why")}, ensure_ascii=False)}

На иллюстрации к делу (её менять нельзя): место — {c.get("bg", "")}; люди — {cast}.

Правила:
1. Виновный / правильный ответ остаётся тем же по смыслу. Имена, место и внешность людей — как на иллюстрации, ничего им не противоречь.
2. НИКОГДА не называй вывод прямо. Нельзя писать «левша», «он солгал», «значит», «это странно», «обратите внимание», «как пишут левши» и т. п. Улики — нейтральные наблюдения, перемешанные с неважными деталями.
3. Чтобы ответить, нужно СВЯЗАТЬ несколько улик и/или применить бытовые знания (лёд тает, тень от солнца, время суток, следы, порядок событий, кто что мог видеть).
4. У каждого невиновного должна быть правдоподобная причина казаться виноватым (мотив, возможность), но одна деталь его исключает — неочевидно.
5. Сложность: {lvl}.
6. Варианты ответа: 4 штуки, все правдоподобные и в одном стиле (для «кто?» — имена; для «что не так?» — четыре разумных утверждения, без глупых). Первый — верный.
7. Название не должно подсказывать ответ.
8. Текст 80–150 слов, живо и понятно, без канцелярита. Вопрос короткий.
9. "why" — 2–3 предложения: цепочка рассуждения от улик к ответу.
{feedback}
Ответь ТОЛЬКО JSON: {{"title": "...", "story": "...", "q": "...", "a": ["верный", "неверный", "неверный", "неверный"], "why": "..."}}"""


def check_prompt(case, opts):
    letters = "ABCD"
    o = "\n".join(f"{letters[i]}) {x}" for i, x in enumerate(opts))
    return f"""Реши детективную загадку. Подумай внимательно.

{case["story"]}

Вопрос: {case["q"]}
{o}

Ответь ТОЛЬКО JSON: {{"answer": "A|B|C|D", "unique": true/false (ровно один вариант можно обоснованно защитить), "direct": true/false (ответ почти прямо написан в тексте, думать не надо), "difficulty": 1-5 (сколько нужно думать обычному взрослому: 1 — сразу видно, 5 — очень трудно), "reason": "коротко"}}"""


def verify(case):
    opts = case["a"][:]
    random.shuffle(opts)
    r = obj(call(CHK, check_prompt(case, opts), False, 1500, 0.2)) or {}
    ans = str(r.get("answer", "")).strip()[:1]
    idx = "ABCD".find(ans) if ans else -1
    ok_ans = idx >= 0 and opts[idx] == case["a"][0]
    return {"ok": ok_ans and r.get("unique") is True and r.get("direct") is False, "solved": ok_ans,
            "unique": r.get("unique"), "direct": r.get("direct"), "diff": r.get("difficulty"), "reason": str(r.get("reason", ""))[:300]}


def harden(c):
    need = 2 if c["d"] == 1 else 3
    feedback, best = "", None
    for attempt in range(3):
        new = obj(call(GEN, write_prompt(c, feedback), True))
        if not new or not all(k in new for k in ("story", "q", "a", "why")) or len(new["a"]) != 4:
            feedback = "\nПрошлый ответ был не в формате JSON — верни строго JSON."
            continue
        chk = verify(new)
        diff = chk["diff"] if isinstance(chk["diff"], int) else 0
        new["chk"] = chk
        if chk["ok"] and diff >= need:
            return new
        if chk["ok"] and (best is None or diff > best["chk"]["diff"]):
            best = new
        why = ("решатель ответил неверно — улик не хватает или они противоречивы" if not chk["solved"] else
               "ответ почти прямо написан в тексте" if chk["direct"] else
               "можно обосновать больше одного варианта" if chk["unique"] is not True else
               f"слишком просто (сложность {diff} из 5)")
        feedback = f"\nПрошлая версия не подошла: {why}. Отзыв решателя: {chk['reason']}. Исправь это."
    return best  # лучшая из верно решённых (может быть проще цели) или None


def main():
    cases = []
    for f in sorted(glob.glob(os.path.join(HERE, "detective_hand_ru*.json"))):
        cases += json.load(open(f))
    done = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
    only = set(sys.argv[1:])
    todo = [c for c in cases if (c["id"] in only) if only] or [c for c in cases if c["id"] not in done and not only]
    print(len(todo), "to do", flush=True)

    def job(c):
        r = harden(c)
        with lock:
            if r:
                done[c["id"]] = r
                json.dump(done, open(OUTF, "w"), ensure_ascii=False, indent=1)
            print(c["id"], "ok" if r else "FAIL", (r or {}).get("chk", {}).get("diff"), flush=True)

    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(job, todo))


if __name__ == "__main__":
    main()
