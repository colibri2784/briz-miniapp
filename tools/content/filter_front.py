"""Убирает неприличные слова (server/words/{ru,en}_bad.txt) из ЗАГАДЫВАЕМЫХ слов «Слова» в js-файлах.
Списки допустимых для ввода слов (WORDS5X, WORDS8X, *_X) не трогаем."""
import json, os, re, subprocess
APP = os.path.expanduser("~/briz-miniapp")
bad = {lg: set(open(os.path.join(APP, f"server/words/{lg}_bad.txt"), encoding="utf-8").read().split()) for lg in ("ru", "en")}
for f, name, lg in (("data.js", "WORDS", "ru"), ("words8.js", "WORDS8", "ru"), ("wordsen.js", "WORDS_EN", "en"), ("words8en.js", "WORDS8_EN", "en")):
    p = os.path.join(APP, f); src = open(p, encoding="utf-8").read()
    m = re.search(r"const " + name + r" = \[", src)
    start = m.start(); end = src.index("];", m.end()) + 2
    arr = json.loads(subprocess.run(["node", "-e", f"console.log(JSON.stringify({src[m.end()-1:end-1]}))"], capture_output=True, text=True).stdout)
    keep = [w for w in arr if w.lower() not in bad[lg]]
    if len(keep) != len(arr):
        src = src[:start] + f"const {name} = " + json.dumps(keep, ensure_ascii=False) + ";" + src[end:]
        open(p, "w", encoding="utf-8").write(src)
    print(f, name, len(arr), "->", len(keep), sorted(set(arr) - set(keep))[:25])
