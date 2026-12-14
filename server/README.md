# Сервер Briz

Бот @brizgames_bot (ответ на /start) и API для Mini App: сохранение прогресса и «Поделиться» картинкой.

- Код: `briz_server.py` (Python 3, aiohttp + Pillow). Сервер: `/opt/briz`, служба `briz` (systemd), адрес https://briz.5-129-233-156.sslip.io
- Настройки — `/opt/briz/.env` (только на сервере, в репозиторий не класть): `BOT_TOKEN`, `PUBLIC_URL`, `WEBAPP_URL`, `APP_LINK`.
- Лимиты в `briz.service`: CPU 30%, память 500 МБ — чтобы не мешать VPN-боту на том же сервере.
- Обновить код: скопировать **все** файлы `briz_server.py`, `rooms.py`, `words_ru.txt` в `/opt/briz/`, `chown briz:briz`, затем `systemctl restart briz` и проверить `systemctl is-active briz vpn-bot`.
- Мультиплеер (комнаты «Бомба»/«Цепочка») — `rooms.py`, WebSocket `/ws`. Комнаты живут в памяти: после рестарта пропадают.
- Логи: `journalctl -u briz -n 100`.
