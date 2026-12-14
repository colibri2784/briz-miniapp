"""
Спросить другую ИИ-модель (второе мнение / перепроверка).

Провайдеры (OpenAI-совместимый API):
  hf          — Hugging Face Inference Providers, ключ в переменной окружения HF_TOKEN
  openrouter  — OpenRouter, ключ в переменной окружения OPENROUTER_API_KEY

Примеры:
  py ask_model.py "Вопрос"                                   # hf, модель по умолчанию
  py ask_model.py -p openrouter -m openai/gpt-5 "Вопрос"
  py ask_model.py -f keys.py -f blockchain.py "Найди ошибки в этом коде"
  py ask_model.py --list                                     # доступные модели
Ключи никогда не печатаются.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

PROVIDERS = {
    "hf": {
        "url": "https://router.huggingface.co/v1",
        "env": "HF_TOKEN",
        "default_model": "Qwen/Qwen3-Coder-480B-A35B-Instruct",
    },
    "openrouter": {
        "url": "https://openrouter.ai/api/v1",
        "env": "OPENROUTER_API_KEY",
        "default_model": "openai/gpt-5",
    },
}


def get_key(provider):
    env = PROVIDERS[provider]["env"]
    key = os.environ.get(env)
    if not key and sys.platform == "win32":
        # ключ мог быть сохранён в Windows после запуска этого терминала
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                key, _ = winreg.QueryValueEx(k, env)
        except OSError:
            key = None
    if not key:
        sys.exit(f"Нет ключа: переменная окружения {env} не задана.")
    return key


def request(provider, path, payload=None):
    req = urllib.request.Request(
        PROVIDERS[provider]["url"] + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={
            "Authorization": f"Bearer {get_key(provider)}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"Ошибка API {e.code}: {e.read().decode(errors='replace')[:2000]}")
    except urllib.error.URLError as e:
        sys.exit(f"Сетевая ошибка: {e.reason}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Спросить другую ИИ-модель")
    ap.add_argument("prompt", nargs="?", help="вопрос (или передайте через stdin)")
    ap.add_argument("-p", "--provider", choices=PROVIDERS, default="hf")
    ap.add_argument("-m", "--model")
    ap.add_argument("-f", "--file", action="append", default=[], help="приложить файл (можно несколько)")
    ap.add_argument("-s", "--system", default="Ты внимательный эксперт-рецензент. Отвечай по делу, "
                    "прямо указывай на ошибки и неуверенность.")
    ap.add_argument("--max-tokens", type=int, default=16000)
    ap.add_argument("--list", action="store_true", help="показать доступные модели")
    args = ap.parse_args()

    if args.list:
        data = request(args.provider, "/models")
        for m in sorted(x["id"] for x in data.get("data", [])):
            print(m)
        return

    prompt = args.prompt if args.prompt is not None else sys.stdin.read()
    if not prompt.strip():
        sys.exit("Пустой вопрос.")
    for path in args.file:
        with open(path, encoding="utf-8", errors="replace") as f:
            prompt += f"\n\n--- файл: {os.path.basename(path)} ---\n{f.read()}"

    model = args.model or PROVIDERS[args.provider]["default_model"]
    data = request(args.provider, "/chat/completions", {
        "model": model,
        "messages": [{"role": "system", "content": args.system},
                     {"role": "user", "content": prompt}],
        "max_tokens": args.max_tokens,
    })
    try:
        choice = data["choices"][0]
        answer = choice["message"].get("content")
    except (KeyError, IndexError, TypeError, AttributeError):
        sys.exit("Неожиданный ответ API: " + json.dumps(data, ensure_ascii=False)[:2000])
    if not answer:
        sys.exit(f"Пустой ответ (finish_reason={choice.get('finish_reason')}). "
                 f"Если 'length' — модель потратила лимит на рассуждения: увеличьте --max-tokens.")
    print(f"[{args.provider} / {data.get('model', model)}]\n")
    print(answer)


if __name__ == "__main__":
    main()
