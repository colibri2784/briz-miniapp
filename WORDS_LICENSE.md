Словарь server/words_ru.txt и words5.js сделаны из списка Harrix/Russian-Nouns: https://github.com/Harrix/Russian-Nouns
(приведены к нижнему регистру, ё→е, только слова от 3 букв). Лицензия оригинала:

# The MIT License

Copyright © 2018-present Sergienko Anton

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
---

Словари `server/words/{en,es,pt,fr,de,it,tr,id,uk}.txt` (и списки слогов `.json`) сделаны из частотных списков
hermitdave/FrequencyWords (2018, по субтитрам OpenSubtitles): https://github.com/hermitdave/FrequencyWords
Изменения: нижний регистр, снята диакритика (для латиницы), только слова от 3 букв, первые 40 000 слов.
Лицензия данных — Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0): https://creativecommons.org/licenses/by-sa/4.0/
Эти производные списки распространяются на тех же условиях (CC BY-SA 4.0).

---

Списки загадок «Анаграмм» `server/words/ru_ana.txt` и `en_ana.txt` (только существительные и прилагательные в начальной форме)
отобраны из частотных списков FrequencyWords с помощью морфологического анализатора pymorphy3 (MIT) и словаря OpenCorpora
(https://opencorpora.org, CC BY-SA 3.0) для русского и словаря WordNet (Princeton WordNet License) для английского.

---

Иконки `img/fx/*.png` — Microsoft Fluent Emoji 3D (https://github.com/microsoft/fluentui-emoji), MIT License © Microsoft Corporation.
Уменьшены до 128 px. Монетка Briz, логотип и шахматные фигуры нарисованы для Briz (SVG в `icons.js` и `app.js`).

## Страны по IP
IP Geolocation by DB-IP (https://db-ip.com) — DB-IP Country Lite, CC BY 4.0. Используется только код страны для флажка; IP-адреса не сохраняются.

## Дополнительные словари
- Английский: dwyl/english-words (words_alpha.txt), Unlicense — https://github.com/dwyl/english-words
- Русский на сервере: полный словарь форм OpenCorpora через pymorphy3 (MIT) / pymorphy3-dicts-ru (CC BY-SA).
- «Слово»: words5x.js — формы из 5 букв из OpenCorpora и FrequencyWords.

## Рисунки Бризика в «Крокодиле»

Рисунки, которые тренировочный бот Бризик рисует в «Крокодиле» (`server/content/qd_draw.json`), взяты из открытого набора
[Quick, Draw! The Data](https://github.com/googlecreativelab/quickdraw-dataset) © Google LLC, лицензия
[Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). Мы отобрали по 8 распознанных рисунков
на слово и перевели координаты в формат холста Briz.
