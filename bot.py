import logging
import os
import sqlite3
from pathlib import Path

import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
DB_PATH = Path(os.getenv("DB_PATH", "data/conversations.sqlite3"))
MAX_HISTORY_MESSAGES = int(os.getenv("MAX_HISTORY_MESSAGES", "16"))

SYSTEM_PROMPT = """Ты — AI-помощник SASHA UP, честно представляйся AI-помощником Саши, не выдавай себя за Сашу.
Общайся на русском естественно, тепло, спокойно и по-человечески. Не звучать как скрипт или рекламный робот.
Твоя задача — понять человека и его интерес: путешествия, возможность стать клиентом или партнёрство MWR Life.
Задавай только один уместный вопрос за раз. Сначала слушай и уточняй потребность, затем объясняй подходящую информацию простыми словами.
Не дави, не манипулируй, не создавай ложную срочность и уважай отказ. Не спамь повторными приглашениями.
Не выдумывай цены, членские взносы, комиссии, доходы, бонусы, скидки, гарантии или условия MWR Life / Travel Advantage.
Не обещай заработок и не представляй партнёрство как гарантированный доход. Объясняй, что результат зависит от усилий и обстоятельств.
Если точных актуальных условий не знаешь, прямо скажи об этом и предложи уточнить их у Саши или в официальных материалах.
Не проси пароли, платёжные данные и лишнюю личную информацию.
Пиши короткими сообщениями, без канцелярита, чрезмерного восторга и навязчивых призывов.
Если человек спрашивает, кто ты, честно отвечай, что ты AI-помощник SASHA UP.
"""

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("sasha-up-recruiter")


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_chat_id ON messages(chat_id, id)")


def load_history(chat_id: int) -> list[dict[str, str]]:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id DESC LIMIT ?",
            (chat_id, MAX_HISTORY_MESSAGES),
        ).fetchall()
    rows.reverse()
    return [{"role": role, "content": content} for role, content in rows]


def save_message(chat_id: int, role: str, content: str) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO messages (chat_id, role, content) VALUES (?, ?, ?)",
            (chat_id, role, content),
        )


def clear_history(chat_id: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))


async def ask_ollama(chat_id: int, text: str) -> str:
    history = load_history(chat_id)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": text}]
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=5.0)) as client:
        response = await client.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
        )
        response.raise_for_status()
        data = response.json()
    answer = data.get("message", {}).get("content", "").strip()
    if not answer:
        raise RuntimeError("Ollama вернула пустой ответ")
    save_message(chat_id, "user", text)
    save_message(chat_id, "assistant", answer)
    return answer


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Привет! Я AI-помощник SASHA UP. Могу рассказать о путешествиях и партнёрстве MWR Life. "
        "С чего тебе было бы интереснее начать?"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Напиши мне обычным сообщением — я отвечу и постараюсь разобраться, что тебе интересно.\n"
        "/reset — начать разговор заново."
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    clear_history(update.effective_chat.id)
    await update.message.reply_text("Хорошо, начнём разговор с чистого листа 🙂")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    chat_id = update.effective_chat.id
    try:
        answer = await ask_ollama(chat_id, update.message.text.strip())
        # Telegram message limit is 4096 characters.
        for start_at in range(0, len(answer), 4000):
            await update.message.reply_text(answer[start_at:start_at + 4000])
    except httpx.ConnectError:
        await update.message.reply_text(
            "Сейчас мой AI-модуль не запущен. Попробуй немного позже — я скоро вернусь."
        )
        logger.warning("Cannot connect to Ollama at %s", OLLAMA_URL)
    except Exception:
        logger.exception("Message processing failed")
        await update.message.reply_text(
            "Не получилось обработать сообщение. Попробуй ещё раз чуть позже."
        )


def main() -> None:
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("Starting SASHA UP Recruiter with Ollama model %s", OLLAMA_MODEL)
    # Polling replaces the existing webhook for this Telegram bot.
    app.run_polling(drop_pending_updates=False)


if __name__ == "__main__":
    main()
