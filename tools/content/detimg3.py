"""Картинки к «Мини-детективу» v3: Z-Image Turbo (через Hugging Face Inference Providers, кредиты HF) рисует сцену,
где 4 подозреваемых стоят в ряд слева направо; подписи с именами накладываем сами (нейросети плохо пишут буквы).
→ img/det/<id>.webp (ru) и img/det/<id>_en.webp (en). python detimg2.py [id ...] — только эти (иначе все без готовых base)."""
import json, os, sys
from huggingface_hub import InferenceClient
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.expanduser("~/briz-miniapp")
OUT = os.path.join(APP, "img", "det"); BASE = os.path.join(HERE, "out", "detbase_z"); os.makedirs(BASE, exist_ok=True)
import glob
cast = json.load(open(os.path.join(HERE, "detective_cast.json"), encoding="utf-8"))
for f in sorted(glob.glob(os.path.join(HERE, "detective_hand_ru*.json"))):  # дела с полями bg/cast (31–150)
    for x in json.load(open(f, encoding="utf-8")):
        if "cast" in x:
            cast[x["id"]] = {"bg": x["bg"], "cast": x["cast"]}
FONT = os.path.join(HERE, "fonts", "Nunito.ttf")  # Google Fonts, OFL; округлый, с кириллицей
STYLE = ("Modern flat vector illustration, soft pastel colors, thin dark colored outlines, subtle soft shading, detailed background, "
         "stock illustration style, normal body proportions. ")  # стиль «A», выбран 22.12
cli = InferenceClient(provider="auto", api_key=os.environ["HF_TOKEN"])

def prompt(c):
    people = " ".join(f"{i + 1}) {d}." for i, (_, _, d) in enumerate(c["cast"]))
    return (STYLE + f"Scene: {c['bg']}. Exactly four characters, all clearly visible with their heads fully in frame and some free space above their heads, "
            f"not overlapping each other, spread across the picture: {people} No text, no letters, no numbers, no signs.")

def positions(path, descs):
    """Где голова каждого из 4 персонажей (по описанию): Qwen3-VL → [[x центра, y макушки], ...] в долях картинки."""
    import base64, re, urllib.request
    img = base64.b64encode(open(path, "rb").read()).decode()
    lst = "\n".join(f"{i + 1}. {d}" for i, d in enumerate(descs))
    body = {"model": "Qwen/Qwen3-VL-235B-A22B-Instruct", "max_tokens": 200, "temperature": 0, "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}},
        {"type": "text", "text": f"Find these 4 characters in the picture:\n{lst}\nFor each, in this order, give the horizontal center of the HEAD and the y of the TOP of the head (hat included), as fractions of image width/height (0..1). Reply JSON only: [[x,y],[x,y],[x,y],[x,y]]"}]}]}
    for _ in range(3):
        try:
            req = urllib.request.Request("https://router.huggingface.co/v1/chat/completions", json.dumps(body).encode(),
                                         {"Authorization": "Bearer " + os.environ["HF_TOKEN"], "Content-Type": "application/json"})
            txt = json.load(urllib.request.urlopen(req, timeout=120))["choices"][0]["message"]["content"]
            pts = json.loads(re.search(r"\[\s*\[.*\]\s*\]", txt, re.S).group(0))
            if len(pts) == 4 and all(0 <= x <= 1 and 0 <= y <= 1 for x, y in pts):
                return pts
        except Exception as e:
            print("vl retry", str(e)[:80], flush=True)
    return None

def label(img, names, out, pts):
    """Подписи как в мультике: кремовая «таблетка» над головой, коричневый округлый шрифт, мягкая тень."""
    im = img.copy().convert("RGBA"); W, H = im.size
    f = ImageFont.truetype(FONT, int(H * 0.044)); f.set_variation_by_axes([850])
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    boxes = []
    for (x, y), n in sorted(zip(pts, names), key=lambda p: p[0][1]):
        tw = d.textlength(n, font=f); th = f.size; pw, ph = tw + 34, th + 18
        x0 = max(6, min(W - pw - 6, x * W - pw / 2)); y0 = max(6, y * H - ph - 10)
        for bx0, by0, bx1, by1 in boxes:  # не налезать на соседнюю подпись
            if x0 < bx1 + 6 and x0 + pw > bx0 - 6 and y0 < by1 + 4 and y0 + ph > by0 - 4:
                y0 = max(6, by0 - ph - 6) if y0 <= by0 else by1 + 6
        boxes.append((x0, y0, x0 + pw, y0 + ph))
        d.rounded_rectangle([x0 + 2, y0 + 4, x0 + pw + 2, y0 + ph + 4], radius=ph / 2, fill=(60, 35, 10, 70))
        d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=ph / 2, fill=(255, 243, 214, 255), outline=(238, 214, 168, 255), width=2)
        d.text((x0 + 17, y0 + 4), n, font=f, fill=(74, 44, 23, 255))
    Image.alpha_composite(im, layer).convert("RGB").save(out, "WEBP", quality=82)

ids = [a for a in sys.argv[1:] if not a.startswith("--")] or list(cast)
for i in ids:
    c = cast[i]; base = os.path.join(BASE, i + ".png")
    if not os.path.exists(base) or "--redraw" in sys.argv:
        for attempt in range(3):
            try:
                cli.text_to_image(prompt(c), model="Tongyi-MAI/Z-Image-Turbo", width=1152, height=864, num_inference_steps=8, guidance_scale=0.0).convert("RGB").resize((900, 675), Image.LANCZOS).save(base)
                break
            except Exception as e:
                print(i, "retry", type(e).__name__, str(e)[:120], flush=True)
    if not os.path.exists(base):
        continue
    img = Image.open(base)
    pp = os.path.join(BASE, i + ".pos.json")
    pts = json.load(open(pp)) if os.path.exists(pp) and "--redraw" not in sys.argv and "--repos" not in sys.argv else positions(base, [x[2] for x in c["cast"]])
    tries = 0
    while not pts and tries < 2:  # модель не нашла 4 персонажей — рисуем сцену заново
        tries += 1
        try:
            cli.text_to_image(prompt(c), model="Tongyi-MAI/Z-Image-Turbo", width=1152, height=864, num_inference_steps=8, guidance_scale=0.0).convert("RGB").resize((900, 675), Image.LANCZOS).save(base)
            img = Image.open(base); pts = positions(base, [x[2] for x in c["cast"]])
        except Exception as e:
            print(i, "redraw fail", str(e)[:80], flush=True)
    if not pts:
        print(i, "no positions", flush=True); continue
    json.dump(pts, open(pp, "w"))
    label(img, [x[0] for x in c["cast"]], os.path.join(OUT, i + ".webp"), pts)
    label(img, [x[1] for x in c["cast"]], os.path.join(OUT, i + "_en.webp"), pts)
    print(i, "ok", flush=True)
