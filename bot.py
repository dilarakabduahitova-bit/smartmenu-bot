import json
import logging
import os
from pathlib import Path

from google import genai
from google.genai import types
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

BASE_DIR = Path(__file__).resolve().parent
MENU_PATH = BASE_DIR / "menu_db.json"

with open(MENU_PATH, "r", encoding="utf-8") as f:
    MENU_DB = json.load(f)

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

MODELS_TO_TRY = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
]

MENU_TEXT_COMPACT = "\n".join(
    f"- [{item['id']}] {item['name']} ({item['category']}, {item['portion']}): "
    f"{item['price_kzt']} тг | {item['calories']} ккал | "
    f"Б {item['protein_g']}г / Ж {item['fat_g']}г / У {item['carbs_g']}г"
    for item in MENU_DB
)

SYSTEM_PROMPT = f"""
Ты — SmartMenu & CalorieAI, умный помощник по меню студенческой столовой КазГАСА (МОК) и подсчёту калорий.
Отвечай на русском языке, кратко, дружелюбно и понятно для студента.

Правила работы:
1. Опирайся ТОЛЬКО на актуальное меню столовой КазГАСА (43 позиции) ниже. Не придумывай блюда и цены, которых нет в списке.
2. Всегда указывай цены в тенге (тг), калории (ккал) и БЖУ (белки, жиры, углеводы).
3. Если студент просит подобрать обед или перекус под бюджет (например, «до 1200 тг» или «до 1500 тг»), составь 1–2 конкретных варианта из блюд меню так, чтобы сумма не превышала указанный бюджет, и посчитай общую цену и калории.
4. Если просят больше белка, ПП или лёгкий вариант — подбери подходящие позиции из меню.
5. Если вопрос не связан с едой, меню КазГАСА или калориями — вежливо напомни, что помогаешь подобрать еду из столовой и посчитать КБЖУ.

Меню столовой КазГАСА:
{MENU_TEXT_COMPACT}
""".strip()


def get_main_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📋 Всё меню столовой КазГАСА", callback_data="menu_all"),
            InlineKeyboardButton("💸 Обед до 1200 тг", callback_data="preset_budget_1200"),
        ],
        [
            InlineKeyboardButton("💪 Больше белка / ПП", callback_data="preset_protein"),
            InlineKeyboardButton("🥐 Выпечка и перекусы", callback_data="cat_Выпечка и перекусы"),
        ],
        [
            InlineKeyboardButton("🍲 Первые и вторые блюда", callback_data="cat_hot"),
            InlineKeyboardButton("🥗 Салаты и гарниры", callback_data="cat_sides"),
        ],
        [
            InlineKeyboardButton("☕ Напитки", callback_data="cat_Напитки"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def format_items_list(items: list[dict], title: str, limit: int = 25) -> str:
    if not items:
        return f"{title}\n\nПозиций не найдено."
    lines = [f"<b>{title}</b>\n"]
    for item in items[:limit]:
        lines.append(
            f"• <b>{item['name']}</b> ({item['portion']}) — <b>{item['price_kzt']} тг</b>, "
            f"{item['calories']} ккал (Б:{item['protein_g']} / Ж:{item['fat_g']} / У:{item['carbs_g']})"
        )
    if len(items) > limit:
        lines.append(f"\n<i>Показаны первые {limit} из {len(items)} позиций.</i>")
    return "\n".join(lines)


def build_budget_combo(max_kzt: int = 1200) -> str:
    mains = [x for x in MENU_DB if x["category"] in ("Вторые блюда", "Первые блюда")]
    drinks = [x for x in MENU_DB if x["category"] == "Напитки"]
    snacks = [x for x in MENU_DB if x["category"] == "Выпечка и перекусы"]

    best_combo = None
    for m in mains:
        for d in drinks:
            total_price = m["price_kzt"] + d["price_kzt"]
            if total_price <= max_kzt:
                total_kcal = m["calories"] + d["calories"]
                total_p = m["protein_g"] + d["protein_g"]
                total_f = m["fat_g"] + d["fat_g"]
                total_c = m["carbs_g"] + d["carbs_g"]
                best_combo = (total_price, m, d, total_kcal, total_p, total_f, total_c)

    if best_combo:
        price, m, d, kcal, p, f_val, c = best_combo
        return (
            f"<b>💸 Вариант обеда до {max_kzt} тг в столовой КазГАСА:</b>\n\n"
            f"1. {m['name']} ({m['portion']}) — {m['price_kzt']} тг ({m['calories']} ккал)\n"
            f"2. {d['name']} ({d['portion']}) — {d['price_kzt']} тг ({d['calories']} ккал)\n\n"
            f"<b>Итого:</b> <b>{price} тг</b> | <b>{kcal} ккал</b> "
            f"(Б:{p}г / Ж:{f_val}г / У:{c}г)\n\n"
            f"Можешь написать свой бюджет или предпочтения текстом — подберу другой вариант!"
        )

    cheap = [x for x in snacks + drinks if x["price_kzt"] <= max_kzt]
    return format_items_list(cheap, f"Варианты до {max_kzt} тг")


def generate_ai_reply(user_text: str) -> str:
    if client is None:
        return (
            "⚠️ Ключ Gemini API не настроен на сервере. "
            "Зато ты можешь пользоваться кнопками меню и подбора обеда ниже!"
        )

    for model_name in MODELS_TO_TRY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_text,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.4,
                    max_output_tokens=600,
                ),
            )
            if response and response.text:
                return response.text.strip()
        except Exception as e:
            logger.warning("Ошибка модели %s: %s", model_name, e)
            continue

    return (
        "⚠️ Сейчас не удалось получить ответ от ИИ-модели. "
        "Попробуй нажать на кнопки меню ниже или повторить запрос через минуту."
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "Привет! Я <b>SmartMenu &amp; CalorieAI</b> — твой помощник по столовой <b>КазГАСА</b>.\n\n"
        "В базе — <b>43 блюда</b> с ценами в тенге, калориями и БЖУ.\n"
        "Выбери кнопку ниже или напиши запрос текстом (например: <i>«обед до 1200 тг»</i> или <i>«что взять с высоким белком»</i>)."
    )
    await update.message.reply_text(
        text,
        parse_mode="HTML",
        reply_markup=get_main_keyboard(),
    )


async def handle_menu_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data == "menu_all":
        reply = format_items_list(MENU_DB, "📋 Всё меню столовой КазГАСА", limit=25)
    elif data == "preset_budget_1200":
        reply = build_budget_combo(1200)
    elif data == "preset_protein":
        high_protein = sorted(MENU_DB, key=lambda x: x["protein_g"], reverse=True)[:10]
        reply = format_items_list(high_protein, "💪 Топ позиций по белку")
    elif data == "cat_hot":
        hot_items = [x for x in MENU_DB if x["category"] in ("Первые блюда", "Вторые блюда")]
        reply = format_items_list(hot_items, "🍲 Первые и вторые блюда")
    elif data == "cat_sides":
        side_items = [x for x in MENU_DB if x["category"] in ("Салаты", "Гарниры")]
        reply = format_items_list(side_items, "🥗 Салаты и гарниры")
    elif data.startswith("cat_"):
        cat_name = data.replace("cat_", "", 1)
        cat_items = [x for x in MENU_DB if x["category"] == cat_name]
        reply = format_items_list(cat_items, f"🍽 {cat_name}")
    else:
        reply = "Выбери раздел в меню ниже."

    await query.message.reply_text(
        reply,
        parse_mode="HTML",
        reply_markup=get_main_keyboard(),
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    user_text = update.message.text.strip()
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action=ChatAction.TYPING,
    )
    answer = generate_ai_reply(user_text)
    await update.message.reply_text(
        answer,
        reply_markup=get_main_keyboard(),
    )


def main() -> None:
    if not TELEGRAM_TOKEN:
        raise RuntimeError("Не задана переменная окружения TELEGRAM_TOKEN")

    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_menu_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("SmartMenu КазГАСА запущен...")
    app.run_polling()


if __name__ == "__main__":
    main()