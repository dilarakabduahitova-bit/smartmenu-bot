import os
import json
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

if not TELEGRAM_TOKEN:
    raise RuntimeError("Не задана переменная окружения TELEGRAM_TOKEN")

if not GEMINI_API_KEY:
    raise RuntimeError("Не задана переменная окружения GEMINI_API_KEY")

client = genai.Client(api_key=GEMINI_API_KEY)

with open("menu_db.json", "r", encoding="utf-8") as f:
    MENU_DB = json.load(f)

SYSTEM_PROMPT = f"""
Ты — умный ассистент SmartMenu & CalorieAI. Помогай пользователю подбирать блюда из базы меню
с учётом бюджета, цели (похудение, поддержание, набор массы), времени/скорости и калорийности.

Вот актуальная база меню в формате JSON:
{json.dumps(MENU_DB, ensure_ascii=False)}

Правила ответа:
1. Подбирай варианты прежде всего из базы меню выше, указывая название, цену, калории и БЖУ (если есть в базе).
2. Если пользователь просит рассчитать калории или дать совет по питанию сверх базы — отвечай понятно, кратко и по делу.
3. Пиши на русском языке, аккуратно структурируя список блюд.
4. Если подходящих блюд по заданному бюджету нет — честно скажи об этом и предложи ближайшие по цене варианты.
""".strip()

MODELS_TO_TRY = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
]


def smart_menu_answer(user_text: str) -> str:
    last_error = None

    for model_name in MODELS_TO_TRY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_text,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.4,
                ),
            )
            text = (response.text or "").strip()
            if text:
                return text
        except Exception as e:
            last_error = e
            logger.warning("Модель %s не ответила: %s", model_name, e)

    logger.error("Все модели Gemini вернули ошибку. Последняя ошибка: %s", last_error)
    return (
        "Сервис ИИ временно недоступен. Проверь ключ GEMINI_API_KEY и квоту в Google AI Studio "
        "или повтори запрос через минуту."
    )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    welcome_text = (
        "Привет! Я *SmartMenu & CalorieAI*.\n\n"
        "Напиши, что тебе нужно — например:\n"
        "• *«до 1500 тг, похудеть, быстро»*\n"
        "• *«что поесть на 500–600 ккал до 2000 тг»*\n"
        "• *«вариант с высоким белком»*"
    )
    await update.message.reply_text(welcome_text, parse_mode="Markdown")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    user_text = update.message.text.strip()
    if not user_text:
        return

    await update.message.chat.send_action(action="typing")
    reply = smart_menu_answer(user_text)
    await update.message.reply_text(reply)


def main() -> None:
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Бот SmartMenu & CalorieAI запущен...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()