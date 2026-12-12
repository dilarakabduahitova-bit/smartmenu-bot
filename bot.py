import os
import json
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from google import genai
from google.genai import types

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

client = genai.Client(api_key=GEMINI_API_KEY)

# Загружаем актуальное меню столовой КазГАСА
with open("menu_db.json", "r", encoding="utf-8") as f:
    MENU_DB = json.load(f)


def format_compact_menu(items: list) -> str:
    """Компактный формат меню для быстрого ответа и экономии токенов."""
    lines = []
    for item in items:
        lines.append(
            f"- {item['name']} ({item['category']}): {item['price_kzt']} тг | "
            f"{item['calories']} ккал | Б:{item['protein_g']}г Ж:{item['fat_g']}г У:{item['carbs_g']}г"
        )
    return "\n".join(lines)


COMPACT_MENU_TEXT = format_compact_menu(MENU_DB)

SYSTEM_PROMPT = f"""
Ты — SmartMenu & CalorieAI, умный ассистент столовой университета КазГАСА (МОК).
Твоя задача — помогать студентам и преподавателям быстро выбрать еду из реального меню столовой КазГАСА по бюджету (в тенге), калориям и цели питания.

Правила:
1. Опирайся ТОЛЬКО на актуальное меню столовой КазГАСА ниже. Не выдумывай блюда и цены.
2. Если пользователь просит собрать комбо (например, первое + второе или блюдо + перекус), точно суммируй цену в тг и калории.
3. Если на указанный бюджет точных блюд нет, честно скажи об этом и предложи 2–3 самых близких по цене варианта.
4. Отвечай кратко, дружелюбно и структурированно (без длинных вступлений), с эмодзи.

Актуальное меню столовой КазГАСА:
{COMPACT_MENU_TEXT}
"""

MODELS_PRIORITY = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]


def get_main_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура быстрого выбора готовых разделов и подборок столовой КазГАСА."""
    keyboard = [
        [
            InlineKeyboardButton("📋 Всё меню столовой КазГАСА", callback_data="menu_all"),
        ],
        [
            InlineKeyboardButton("🍲 Первые и вторые блюда", callback_data="menu_hot"),
            InlineKeyboardButton("🥐 Выпечка и завтраки", callback_data="menu_bakery"),
        ],
        [
            InlineKeyboardButton("💸 Обед до 1200 тг", callback_data="preset_budget_1200"),
            InlineKeyboardButton("💪 Максимум белка", callback_data="preset_protein"),
        ],
        [
            InlineKeyboardButton("🥗 Лёгкое / Похудение", callback_data="preset_light"),
            InlineKeyboardButton("🍱 Примеры вопросов", callback_data="show_examples"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    welcome_text = (
        "Привет! 👋 Я **SmartMenu & CalorieAI** — умный помощник столовой **КазГАСА (МОК)**.\n\n"
        "Я знаю актуальные цены, калории и БЖУ блюд из нашей столовой и помогу быстро выбрать, "
        "что поесть между парами под твой бюджет и цель.\n\n"
        "👇 **Выбери готовый раздел меню столовой КазГАСА** или просто напиши свой запрос текстом:\n"
        "• _«Что поесть на 500–600 ккал до 1500 тг?»_\n"
        "• _«Собери сытный комбо-обед до 1800 тг»_\n"
        "• _«Перекус до 500 тг перед парой»_"
    )
    await update.message.reply_text(
        welcome_text,
        reply_markup=get_main_keyboard(),
        parse_mode="Markdown",
    )


async def handle_menu_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Мгновенный вывод готовых подборок из меню столовой КазГАСА без задержки API."""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "menu_all":
        categories = {}
        for item in MENU_DB:
            categories.setdefault(item["category"], []).append(
                f"• {item['name']} — **{item['price_kzt']} тг** ({item['calories']} ккал)"
            )
        parts = ["📋 **Актуальное меню столовой КазГАСА:**\n"]
        for cat, lines in categories.items():
            parts.append(f"**{cat}:**\n" + "\n".join(lines))
        text = "\n\n".join(parts)

    elif data == "menu_hot":
        items = [x for x in MENU_DB if x["category"] in ("Первые блюда", "Вторые блюда", "Гарниры", "Салаты")]
        lines = [
            f"• **{x['name']}** ({x['category']}) — {x['price_kzt']} тг | {x['calories']} ккал (Б:{x['protein_g']}г)"
            for x in items
        ]
        text = "🍲 **Обеденное меню столовой КазГАСА:**\n\n" + "\n".join(lines)

    elif data == "menu_bakery":
        items = [x for x in MENU_DB if x["category"] in ("Выпечка", "Завтраки")]
        lines = [
            f"• **{x['name']}** — {x['price_kzt']} тг | {x['calories']} ккал"
            for x in items
        ]
        text = "🥐 **Выпечка и завтраки в столовой КазГАСА:**\n\n" + "\n".join(lines)

    elif data == "preset_budget_1200":
        items = [x for x in MENU_DB if x["price_kzt"] <= 1200 and x["category"] in ("Первые блюда", "Вторые блюда")]
        lines = [
            f"• **{x['name']}** — {x['price_kzt']} тг | {x['calories']} ккал | Белок: {x['protein_g']} г"
            for x in items
        ]
        text = (
            "💸 **Сытные блюда в столовой КазГАСА до 1200 тг:**\n\n"
            + "\n".join(lines)
            + "\n\n_Совет: к супу (570 тг) или биточкам (850 тг) можно добавить гречку (370 тг) — выйдет полноценный обед до 1220 тг!_"
        )

    elif data == "preset_protein":
        items = sorted(MENU_DB, key=lambda x: x["protein_g"], reverse=True)[:7]
        lines = [
            f"• **{x['name']}** — **{x['protein_g']} г белка** | {x['calories']} ккал | {x['price_kzt']} тг"
            for x in items
        ]
        text = "💪 **Топ блюд столовой КазГАСА по содержанию белка:**\n\n" + "\n".join(lines)

    elif data == "preset_light":
        items = [x for x in MENU_DB if "похудение" in x.get("goal", "").lower()]
        lines = [
            f"• **{x['name']}** — {x['calories']} ккал | {x['price_kzt']} тг (Б:{x['protein_g']}г)"
            for x in items
        ]
        text = "🥗 **Лёгкие варианты из меню КазГАСА (для похудения):**\n\n" + "\n".join(lines)

    else:
        text = (
            "✍️ **Примеры запросов, которые можно написать боту:**\n\n"
            "1. _«Что взять на обед в КазГАСА до 1400 тг?»_\n"
            "2. _«Собери комбо: первое + гарнир/салат до 1100 тг»_\n"
            "3. _«У меня 500 тг, что можно быстро перекусить?»_\n"
            "4. _«Подбери ужин с высоким белком до 600 ккал»_"
        )

    await query.message.reply_text(
        text,
        reply_markup=get_main_keyboard(),
        parse_mode="Markdown",
    )


def smart_menu_answer(user_query: str) -> str:
    """Запрос к Gemini с перебором моделей для быстрого и надёжного ответа."""
    for model_name in MODELS_PRIORITY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_query,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.3,
                    max_output_tokens=600,
                ),
            )
            if response and response.text:
                return response.text
        except Exception as e:
            logсger.warning(f"Ошибка модели {model_name}: {e}")
            continue
    return "⚠️ Не удалось связаться с ИИ. Нажми на кнопки меню ниже — они работают мгновенно!"


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_text = update.message.text
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action=ChatAction.TYPING,
    )
    answer = smart_menu_answer(user_text)
    await update.message.reply_text(
        answer,
        reply_markup=get_main_keyboard(),
    )


def main() -> None:
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_menu_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("SmartMenu КазГАСА запущен...")
    app.run_polling()


if __name__ == "__main__":
    main()