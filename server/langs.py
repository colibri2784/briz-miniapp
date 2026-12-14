"""Языки «Бомбы» и «Цепочки»: нормализация слов (одинаковая для словаря и для ввода игрока)."""
import re
import unicodedata

LANGS = ["ru", "en", "es", "pt", "fr", "de", "it", "tr", "id", "uk"]
ALPHA = {"ru": "а-я", "uk": "а-щьюяєіїґ"}  # для остальных — латиница a-z (диакритика снимается)
CHAIN_SKIP = {"ru": "ьъы", "uk": "ь"}       # на эти буквы слова не начинаются — берём предыдущую


def norm(word, lang):
    w = str(word or "").strip().lower()[:40]
    if lang == "ru":
        return w.replace("ё", "е")
    if lang == "uk":
        return w
    # латинские языки: é→e, ñ→n, ç→c, ü→u, ß→ss, турецкая ı→i — чтобы удобно печатать с любой клавиатуры
    w = w.replace("ß", "ss").replace("ı", "i")
    w = unicodedata.normalize("NFKD", w)
    return "".join(c for c in w if not unicodedata.combining(c))


def word_re(lang):
    return re.compile(f"[{ALPHA.get(lang, 'a-z')}]{{3,}}")
