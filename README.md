# SASHA UP Recruiter

Telegram AI-помощник на локальной Ollama-модели. Модель работает на компьютере, поэтому для ответов Telegram-бота компьютер, Ollama и процесс бота должны быть включены и подключены к интернету.

## Что понадобится

- Windows 10/11
- Python 3.11+
- Ollama for Windows: https://ollama.com/download/windows
- Токен отдельного Telegram-бота из BotFather

## Первый запуск (Windows PowerShell)

1. Установи Ollama и открой её.
2. Открой PowerShell в папке проекта.
3. Скачай модель:

   ```powershell
   ollama pull qwen2.5:3b
   ```

4. Создай виртуальное окружение и установи зависимости:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

5. Скопируй `.env.example` в `.env` и впиши токен Telegram-бота в `TELEGRAM_BOT_TOKEN`. Никогда не загружай `.env` в GitHub и не отправляй токен в чаты.
6. В той же PowerShell-сессии задай переменные:

   ```powershell
   Get-Content .env | ForEach-Object {
     if ($_ -match '^\s*([^#][^=]*)=(.*)$') {
       [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), 'Process')
     }
   }
   ```

7. Запусти бота:

   ```powershell
   python bot.py
   ```

## Важно о Telegram webhook

Этот вариант использует Telegram long polling. При первом запуске Telegram polling удаляет webhook, назначенный этому же боту. Поэтому не запускай его, пока не готов переключить `@SashaUpRecruiterBot` с Supabase webhook на локальный компьютер. Фитнес-бот `@SashaUpFitnessBot` не затрагивается.

## Память

История хранится локально в `data/conversations.sqlite3`, отдельно для каждого Telegram-чата. Команда `/reset` очищает историю этого чата. Не удаляй папку `data`, если хочешь сохранить переписки.

## Модель и ресурсы

По умолчанию используется `qwen2.5:3b` как более лёгкий стартовый вариант. Скорость зависит от процессора, оперативной памяти и видеокарты. Для более качественных ответов можно позже подобрать модель побольше.

## GitHub Actions

Workflow `.github/workflows/pr-agent.yaml` проверяет синтаксис Python и зависимости при push / pull request. Он не запускает постоянного Telegram-бота и не предоставляет Ollama-сервер.
