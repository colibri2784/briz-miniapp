"""Картинки-приглашения Briz в новом стиле (26.12, по образцу владельца):
тёмно-синий фон со свечением в центре, светящиеся волны снизу, логотип и надписи по центру,
3D-иконки игр по углам, золотые звёздочки, @brizgames_bot внизу."""
import math
import os
import secrets
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ASSETS = Path(__file__).resolve().parent / "assets"
F_BOLD = str(ASSETS / "fonts" / "Montserrat-ExtraBold.ttf")
F_SEMI = str(ASSETS / "fonts" / "Montserrat-SemiBold.ttf")
GI = {"bomb": "bomb", "chain": "chain", "anagram": "anagrams", "quiz": "quiz", "math": "math", "chess": "chess", "draw": "crocodile"}
FRIEND_ICONS = ["bomb", "crocodile", "anagrams", "chess"]  # верх-лево, верх-право, низ-лево, низ-право
W, H = 1200, 675
_fonts, _icons = {}, {}


def _font(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]


def _icon(name, size):
    k = (name, size)
    if k not in _icons:
        _icons[k] = Image.open(ASSETS / "gi" / f"{name}.png").convert("RGBA").resize((size, size), Image.LANCZOS)
    return _icons[k]


def _fit(d, text, path, size, width, min_size=28):
    while size > min_size and d.textlength(text, font=_font(path, size)) > width:
        size -= 2
    return _font(path, size)


def _background():
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):  # тёмно-синий, к низу чуть темнее
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(8 + 4 * k), int(18 + 6 * k), int(58 - 12 * k), 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W / 2 - 430, H / 2 - 260, W / 2 + 430, H / 2 + 240], fill=(30, 90, 230, 120))  # свечение за текстом
    gd.ellipse([W / 2 - 220, H / 2 - 120, W / 2 + 220, H / 2 + 140], fill=(60, 150, 255, 70))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(110)))
    return img


def _waves(img):
    """Светящиеся волны внизу: несколько синусоид от синего к бирюзовому со свечением."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    bands = [(H - 70, 26, 0.0055, 0.3, (25, 80, 230, 255)), (H - 52, 20, 0.0068, 1.7, (30, 140, 255, 255)), (H - 36, 16, 0.0042, 3.1, (40, 200, 255, 255))]
    for base, amp, f, ph, col in bands:
        pts = [(x, base + amp * math.sin(x * f + ph) + 10 * math.sin(x * f * 2.3 + ph * 1.7)) for x in range(-10, W + 11, 6)]
        ld.polygon(pts + [(W + 10, H + 10), (-10, H + 10)], fill=col[:3] + (190,))
        ld.line(pts, fill=(170, 235, 255, 255), width=4)
    glow = layer.filter(ImageFilter.GaussianBlur(26))
    img = Image.alpha_composite(img, glow)
    img = Image.alpha_composite(img, glow)  # двойное свечение — неон
    return Image.alpha_composite(img, layer.filter(ImageFilter.GaussianBlur(1.2)))


def _sparkle(d, cx, cy, r, col=(255, 214, 92, 255)):
    pts = []
    for i in range(8):
        a = i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.28
        pts.append((cx + rr * math.sin(a), cy - rr * math.cos(a)))
    d.polygon(pts, fill=col)


def _place(img, name, size, x, y, angle=0):
    ic = _icon(name, size)
    if angle:
        ic = ic.rotate(angle, resample=Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))  # мягкая тень и синее свечение под иконкой
    sh.paste((0, 0, 0, 0), (0, 0, W, H))
    a = ic.split()[3]
    sh.paste(Image.new("RGBA", ic.size, (10, 30, 90, 200)), (int(x), int(y + 14)), a)
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(16)))
    img.alpha_composite(ic, (int(x), int(y)))
    return img


def draw(file, out_dir, head, sub, icons, pill=None):
    """head — крупно по центру, sub — бирюзовая строка, icons — 4 иконки для углов (имена файлов из assets/gi),
    pill — плашка над заголовком (код комнаты)."""
    img = _waves(_background())
    # иконки по углам (чуть выходят за край, как на образце)
    spots = [(-20, -6, 300, 8), (W - 300, -10, 300, -8), (-34, H - 330, 290, -6), (W - 300, H - 350, 320, 6)]
    for (x, y, sz, ang), name in zip(spots, icons):
        img = _place(img, name, sz, x, y, ang)
    d = ImageDraw.Draw(img)
    for cx, cy, r in ((W - 330, 86, 16), (290, 385, 14), (870, 560, 11), (420, 120, 9)):
        _sparkle(d, cx, cy, r)
    # логотип + Briz по центру сверху
    logo = Image.open(ASSETS / "logo.png").convert("RGBA").resize((110, 110), Image.LANCZOS)
    bf = _font(F_BOLD, 84)
    tw = d.textlength("Briz", font=bf)
    x0 = int(W / 2 - (110 + 22 + tw) / 2)
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([x0 + 6, 66, x0 + 104, 166], 28, fill=(40, 160, 255, 160))
    img = Image.alpha_composite(img, gl.filter(ImageFilter.GaussianBlur(18)))
    img.alpha_composite(logo, (x0, 60))
    d = ImageDraw.Draw(img)
    d.text((x0 + 110 + 22, 115), "Briz", font=bf, fill="white", anchor="lm")
    y = 250
    if pill:
        pf = _font(F_SEMI, 30)
        pw = d.textlength(pill, font=pf) + 56
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rounded_rectangle([W / 2 - pw / 2, 196, W / 2 + pw / 2, 248], 26, fill=(255, 255, 255, 30), outline=(150, 210, 255, 110), width=2)
        img = Image.alpha_composite(img, ov)
        d = ImageDraw.Draw(img)
        d.text((W / 2, 222), pill, font=pf, fill=(225, 240, 255), anchor="mm")
        y = 270
    hf = _fit(d, head, F_BOLD, 108, 640, 52)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((W / 2, y + 70 + 6), head, font=hf, fill=(0, 10, 40, 200), anchor="mm")
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(img)
    d.text((W / 2, y + 70), head, font=hf, fill="white", anchor="mm")
    d.text((W / 2, y + 175), sub, font=_fit(d, sub, F_SEMI, 50, 600, 26), fill=(150, 236, 250), anchor="mm")
    d.text((W / 2, y + 268), "@brizgames_bot", font=_font(F_SEMI, 34), fill=(235, 242, 255), anchor="mm")
    out_dir = Path(out_dir)
    tmp = out_dir / f".{file}.{secrets.token_hex(4)}.part"
    img.convert("RGB").save(tmp, "JPEG", quality=90)
    os.replace(tmp, out_dir / file)
    return file


def room_icons(mode):
    """Иконка игры — первая (верх-лево), остальные три — другие игры."""
    main = GI.get(mode, "bomb")
    rest = [n for n in ("crocodile", "quiz", "bomb", "chess", "anagrams") if n != main]
    return [main] + rest[:3]
