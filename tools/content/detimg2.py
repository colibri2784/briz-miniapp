"""Картинки к «Мини-детективу» v2: Qwen-Image (через Hugging Face Inference Providers, кредиты HF) рисует сцену,
где 4 подозреваемых стоят в ряд слева направо; подписи с именами накладываем сами (нейросети плохо пишут буквы).
→ img/det/<id>.webp (ru) и img/det/<id>_en.webp (en). python detimg2.py [id ...] — только эти (иначе все без готовых base)."""
import json, os, sys
from huggingface_hub import InferenceClient
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.expanduser("~/briz-miniapp")
OUT = os.path.join(APP, "img", "det"); BASE = os.path.join(HERE, "out", "detbase"); os.makedirs(BASE, exist_ok=True)
cast = json.load(open(os.path.join(HERE, "detective_cast.json"), encoding="utf-8"))
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
STYLE = "Flat cartoon illustration, bright friendly colors, clean thick outlines, simple shapes, children's book style. "
cli = InferenceClient(provider="auto", api_key=os.environ["HF_TOKEN"])

def prompt(c):
    people = " ".join(f"{i + 1}) {d}." for i, (_, _, d) in enumerate(c["cast"]))
    return (STYLE + f"Background: {c['bg']}. Exactly four characters standing side by side in one row in the foreground, evenly spaced across the "
            f"whole width, full body, facing the viewer, clearly separated, from left to right: {people} Leave some empty floor at the bottom. "
            "No text, no letters, no numbers, no signs.")

def positions(path):
    """Где стоят 4 персонажа: Qwen3-VL смотрит на картинку и называет центры (доли ширины) и уровень ног."""
    import base64, re, urllib.request
    img = base64.b64encode(open(path, "rb").read()).decode()
    body = {"model": "Qwen/Qwen3-VL-235B-A22B-Instruct", "max_tokens": 200, "temperature": 0, "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}},
        {"type": "text", "text": "There are 4 main characters standing in a row. For each, from left to right, give the horizontal center as a fraction of image width (0..1) and the y of their feet as a fraction of image height. Reply JSON only: [[x,y],[x,y],[x,y],[x,y]]"}]}]}
    for _ in range(3):
        try:
            req = urllib.request.Request("https://router.huggingface.co/v1/chat/completions", json.dumps(body).encode(),
                                         {"Authorization": "Bearer " + os.environ["HF_TOKEN"], "Content-Type": "application/json"})
            txt = json.load(urllib.request.urlopen(req, timeout=120))["choices"][0]["message"]["content"]
            pts = json.loads(re.search(r"\[\s*\[.*\]\s*\]", txt, re.S).group(0))
            if len(pts) == 4 and all(0 < x < 1 and 0 < y <= 1 for x, y in pts) and all(pts[i][0] < pts[i + 1][0] for i in range(3)):
                return pts
        except Exception as e:
            print("vl retry", str(e)[:80], flush=True)
    return [[(2 * i + 1) / 8, 0.92] for i in range(4)]

def label(img, names, out, pts):
    im = img.copy().convert("RGB"); d = ImageDraw.Draw(im); W, H = im.size
    xs = [x * W for x, _ in pts]
    gap = min([xs[i + 1] - xs[i] for i in range(3)] + [2 * xs[0], 2 * (W - xs[3])])
    size = int(H * 0.042)
    while size > 14 and max(d.textlength(n, font=ImageFont.truetype(FONT, size)) for n in names) + 28 > gap - 6:
        size -= 1
    f = ImageFont.truetype(FONT, size)
    feet = max(y for _, y in pts) * H
    for cx, n in zip(xs, names):
        tw = d.textlength(n, font=f); th = f.size
        y0 = min(H - th - 22, feet + 8)
        x0 = max(4, min(W - tw - 32, cx - tw / 2 - 14))
        d.rounded_rectangle([x0, y0, x0 + tw + 28, y0 + th + 16], radius=12, fill=(255, 255, 255), outline=(30, 40, 70), width=3)
        d.text((x0 + 14, y0 + 6), n, font=f, fill=(25, 30, 50))
    im.save(out, "WEBP", quality=80)

ids = [a for a in sys.argv[1:] if not a.startswith("--")] or list(cast)
for i in ids:
    c = cast[i]; base = os.path.join(BASE, i + ".png")
    if not os.path.exists(base) or "--redraw" in sys.argv:
        for attempt in range(3):
            try:
                cli.text_to_image(prompt(c), model="Qwen/Qwen-Image", width=1152, height=864).convert("RGB").resize((900, 675), Image.LANCZOS).save(base)
                break
            except Exception as e:
                print(i, "retry", type(e).__name__, str(e)[:120], flush=True)
    if not os.path.exists(base):
        continue
    img = Image.open(base)
    pp = os.path.join(BASE, i + ".pos.json")
    pts = json.load(open(pp)) if os.path.exists(pp) and i not in sys.argv[1:] else positions(base)
    json.dump(pts, open(pp, "w"))
    label(img, [x[0] for x in c["cast"]], os.path.join(OUT, i + ".webp"), pts)
    label(img, [x[1] for x in c["cast"]], os.path.join(OUT, i + "_en.webp"), pts)
    print(i, "ok", flush=True)
