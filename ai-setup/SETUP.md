# Подключение других ИИ к Claude Code (инструкция для Claude)

Цель: чтобы Claude Code на этом компьютере мог советоваться с GPT и открытыми моделями так же, как на основном.
Выполняй шаги по порядку. Где нужен браузер или ввод ключа — остановись и попроси пользователя сделать это самому.
**Никогда не проси вставлять ключи и токены в чат** — пользователь вводит их сам в своём терминале.

Пути вида `~/.claude/...` работают в Bash (Git Bash). В PowerShell вместо `~` писать `$HOME`, например `py "$HOME\.claude\tools\ask_model.py" --list`.

## 1. Программы

- **Node.js 18+** и **Git** (Windows: `winget install OpenJS.NodeJS.LTS` и `winget install Git.Git`).
- **Python 3.8+** (Windows: `winget install Python.Python.3.12 --scope user`; запускать через `py`, т.к. `python` может открывать Microsoft Store).
- **GitHub CLI**: `winget install GitHub.cli`, затем пользователь сам: `gh auth login`.

## 2. GPT через Codex CLI (подписка ChatGPT Plus пользователя)

```
npm install -g @openai/codex
codex login          # пользователь входит в свой аккаунт ChatGPT в браузере
codex login status   # должно быть "Logged in using ChatGPT"
```
В PowerShell `codex` может блокироваться политикой скриптов — использовать `codex.cmd`
или пользователь выполняет `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
Вызов вне git-репозитория: `codex exec --skip-git-repo-check -s read-only -C <папка> "<задача>" < /dev/null` (через Bash).

## 3. Открытые модели через Hugging Face (и OpenRouter по желанию)

1. Скопировать `ai-setup/ask_model.py` в `~/.claude/tools/ask_model.py`.
2. Пользователь создаёт токен на https://huggingface.co/settings/tokens (тип **Fine-grained**, право *Make calls to Inference Providers*)
   и сам сохраняет его в переменную окружения (не в чат!). Лучше через окно Windows: Пуск → «Изменение переменных среды текущего пользователя» →
   Создать → имя `HF_TOKEN`, значение — токен (так токен не попадёт в историю команд PowerShell). Затем перезапустить терминал и Claude Code.
3. Проверка: `py ~/.claude/tools/ask_model.py --list` — должен показать список моделей.
4. OpenRouter — по желанию: ключ в переменную `OPENROUTER_API_KEY`, вызов с `-p openrouter`.

## 4. Hugging Face MCP (поиск моделей, датасетов, Spaces)

```
claude mcp add --transport http --scope user hf-mcp-server "https://huggingface.co/mcp?login"
```
После этого перезапустить Claude Code и в нём выполнить `/mcp` → войти в Hugging Face.

## 5. Скилл security-audit (поиск уязвимостей от Cloudflare)

```
git clone https://github.com/cloudflare/security-audit-skill.git ~/src/security-audit-skill
```
Скопировать папку `skills/security-audit` из клона в `~/.claude/skills/security-audit/`
(внутри должны лежать `SKILL.md` и файлы вроде `HUNTING.md`). Перезапустить Claude Code.
Полный аудит дорогой (десятки долларов, 1–2 часа) — перед запуском спрашивать пользователя.

## 6. Правила работы

Скопировать `ai-setup/CLAUDE-global.md` в `~/.claude/CLAUDE.md` (если файл уже есть — дописать в конец, не затирая).
Там описано, когда и как советоваться с другими ИИ и как отчитываться.

## 7. Проверка

- `codex login status` — вход выполнен;
- `py ~/.claude/tools/ask_model.py "Скажи привет одним словом"` — ответ от модели;
- `/mcp` в Claude Code — hf-mcp-server подключён;
- коротко сообщить пользователю, что работает, а что нет.
