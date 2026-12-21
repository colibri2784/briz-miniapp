"""Слово дня (ru): отбор загадываемых слов из 5 букв. Кандидаты — WORDS5 (существительные), по частоте (server/words/ru.txt).
Qwen и GLM независимо оставляют только известные всем слова; берём слово, если согласны обе. Результат: out/ru5_answers.json"""
import json, os, re, sys, subprocess, concurrent.futures as cf
import gen
APP = os.path.expanduser("~/briz-miniapp")
w5 = set(json.loads(subprocess.run(["node", "-e", "const s=require('fs').readFileSync(process.argv[1],'utf8');console.log(JSON.stringify([...new Function(s+';return WORDS5')()]))",
                                     os.path.join(APP, "words5.js")], capture_output=True, text=True).stdout))
rank = {}
for i, w in enumerate(open(os.path.join(APP, "server/words/ru.txt"), encoding="utf-8").read().split()):
    rank.setdefault(w.replace("ё", "е"), i)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
cand = sorted((w for w in w5 if w in rank), key=rank.get)[:N]
print("candidates", len(cand), cand[:10], cand[-10:], flush=True)

PROMPT = """Отбираем загадываемые слова для русской игры «Слово дня» (как Wordle). Из списка оставь только слова, которые:
- обычное существительное в единственном числе, именительном падеже (не имя, не фамилия, не город, не аббревиатура);
- знает любой взрослый носитель русского языка, слово не устаревшее, не узкий термин, не жаргон;
- не грубое, не неприличное, не обидное, не мрачное (смерть, болезни, насилие — убрать).
Список: {words}
Ответ — только JSON-массив оставленных слов."""

def judge(model, words):
    for _ in range(3):
        txt = gen.chat(model, [{"role": "user", "content": PROMPT.format(words=", ".join(words))}], max_tokens=2500, temperature=0.1)
        m = re.search(r"\[[^\[\]]*\]", txt, re.S)
        try:
            return {w.strip().lower() for w in json.loads(m.group(0))} if m else set()
        except json.JSONDecodeError:
            pass
    return set()

def job(chunk):
    return [w for w in chunk if w in judge(gen.CHK, chunk) and w in judge(gen.CHK2, chunk)]

chunks = [cand[i:i + 80] for i in range(0, len(cand), 80)]
keep = []
with cf.ThreadPoolExecutor(4) as ex:
    for n, k in enumerate(ex.map(job, chunks), 1):
        keep += k
        print(f"{n}/{len(chunks)} kept {len(k)} total {len(keep)}", flush=True)
json.dump(keep, open(os.path.join(gen.OUT, "ru5_answers.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("done", len(keep))
