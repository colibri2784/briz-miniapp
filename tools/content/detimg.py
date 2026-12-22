"""Картинки к «Мини-детективу»: Z-Image Turbo (Hugging Face Space) → img/det/<id>.webp (900px). Уже готовые не перерисовывает.
Запуск: python detimg.py detective_hand_ru.json (нужны gradio_client, pillow, HF_TOKEN)."""
import json, os, sys, time
from gradio_client import Client
from PIL import Image
APP = os.path.expanduser("~/briz-miniapp")
STYLE = ("Flat cartoon illustration for a detective riddle, bright friendly colors, clean thick outlines, simple shapes, children's book style, "
         "full scene, characters clearly separated. ")
cases = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), sys.argv[1]), encoding="utf-8"))
c = Client("mcp-tools/Z-Image-Turbo", token=os.environ["HF_TOKEN"])
for x in cases:
    out = os.path.join(APP, "img", "det", x["id"] + ".webp")
    if os.path.exists(out):
        continue
    for attempt in range(3):
        try:
            r = c.predict(prompt=STYLE + x["img"] + ". No text, no letters, no numbers.", resolution="1152x864 ( 4:3 )", seed=1, steps=8, shift=3,
                          random_seed=True, api_name="/generate")
            Image.open(r[0]).convert("RGB").resize((900, 675), Image.LANCZOS).save(out, "WEBP", quality=78)
            print(x["id"], "ok", os.path.getsize(out) // 1024, "KB", flush=True)
            break
        except Exception as e:
            print(x["id"], "retry", type(e).__name__, str(e)[:120], flush=True)
            time.sleep(20)
