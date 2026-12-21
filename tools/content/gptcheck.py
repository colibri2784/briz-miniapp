"""Строгая проверка GPT (Codex CLI, только чтение): python3 gptcheck.py KIND LANG IN.json OUT.json [START]
KIND: quiz | lies | groups. Элементы IN[START:] проверяются кусками; в OUT пишутся прошедшие (+ IN[:START] без изменений)."""
import json, os, re, subprocess, sys, concurrent.futures as cf
kind, lang, src, dst = sys.argv[1:5]
start = int(sys.argv[5]) if len(sys.argv) > 5 else 0
items = json.load(open(src, encoding="utf-8"))
old, new = items[:start], items[start:]
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "gpt"); os.makedirs(D, exist_ok=True)
RULES = {
 "quiz": "Each item: q = trivia question, a[0] = the intended CORRECT answer, a[1..3] = wrong options. Reject an item if: a[0] is not correct, "
         "or any wrong option is also correct/arguably correct, or the fact is disputed/outdated/time-sensitive, or the question is ambiguous, "
         "or it has spelling/grammar errors, or the question gives away the answer.",
 "lies": "Each item: f = statement that must be FALSE, t = two statements that must be TRUE, why = explanation of the truth. Reject if f is actually true "
         "or debatable, if any t is false/debatable/exaggerated, if why is wrong, or there are spelling/grammar errors.",
 "detective": "Each item is a short detective riddle: story, question q, options a (a[0] is the intended answer), why = explanation. Reject if the answer does not "
              "follow UNAMBIGUOUSLY and convincingly from the story alone, if another option is equally defensible, if the logic/physics in 'why' is wrong or weak, "
              "if the story has contradictions or spelling/grammar errors, or if it is unsuitable for ages 12+.",
 "groups": "Each item is a 'Connections'-style puzzle: 4 groups [name, [4 words]]. Reject if any word does not genuinely fit its group, if any word fits "
           "another group of the same puzzle equally well (ambiguity), if a group name is wrong/vague, a word is misspelled/invented/not a real word, "
           "a fact is wrong, or the puzzle is offensive.",
}
def run(ci, chunk):
    f = os.path.join(D, f"{kind}_{lang}_{start}_{ci}.json")
    json.dump([{"id": i, **(x if isinstance(x, dict) else {"p": x})} for i, x in chunk], open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    prompt = (f"You are a strict fact-checker for a trivia game ({'Russian' if lang == 'ru' else 'English'} language). Read file {os.path.basename(f)}. "
              f"{RULES[kind]} Be strict: when in doubt, reject. Output ONLY one line at the end: BAD: [list of rejected ids]")
    for _ in range(2):
        r = subprocess.run(["codex", "exec", "--skip-git-repo-check", "-s", "read-only", "-C", D, prompt], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=1800)
        m = re.findall(r"BAD:\s*(\[[\d,\s]*\])", r.stdout)
        if m:
            bad = set(json.loads(m[-1]))
            print(f"chunk {ci}: {len(chunk)} items, bad {len(bad)}", flush=True)
            return bad
    print(f"chunk {ci}: FAILED, rejecting all", r.stderr[-300:], flush=True)
    return {i for i, _ in chunk}
idx = list(enumerate(new))
size = {"quiz": 120, "lies": 80, "groups": 40, "detective": 30}[kind]
chunks = [idx[i:i + size] for i in range(0, len(idx), size)]
bad = set()
with cf.ThreadPoolExecutor(1) as ex:  # квота Codex маленькая — строго по одному
    for b in ex.map(lambda a: run(*a), enumerate(chunks)): bad |= b
keep = old + [x for i, x in idx if i not in bad]
json.dump(keep, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(f"done: checked {len(new)}, rejected {len(bad)}, total {len(keep)}")
