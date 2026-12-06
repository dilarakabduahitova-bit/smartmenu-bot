import os
import json
import re
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types

# ����� ������ ������� �� ���������� �������� �������
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

client = genai.Client(api_key=GEMINI_API_KEY)
SYSTEM_PROMPT = f"""
Ты — помощник по подбору еды и подсчёту КБЖУ для студентов.
Опирайся на эту базу блюд:
{json.dumps(MENU_DB, ensure_ascii=False)}

Отвечай коротко и по делу:
1. Какое блюдо выбрать под бюджет и цель.
2. Примерная цена в тенге.
3. КБЖУ (калории, белки, жиры, углеводы).
4. Короткий совет или список продуктов.
"""


def smart_menu_answer(user_text: str) -> str:
    # Сначала пробуем Gemini (если сервер не перегружен)
    try:
        res = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=user_text,
            config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
        )
        if res and res.text:
            return res.text.strip()
    except Exception:
        pass

    # Если Gemini перегружен — сразу подбираем вариант из menu_db.json
    text_low = user_text.lower()
    nums = [int(x) for x in re.findall(r"\d+", text_low)]
    budget = max(nums) if nums else 1500

    fitting = [b for b in MENU_DB if b["price_kzt"] <= budget]
    pool = fitting if fitting else [min(MENU_DB, key=lambda b: b["price_kzt"])]

    if "похуд" in text_low:
        dish = min(pool, key=lambda b: b["kcal"])
        note = "Меньше калорий среди вариантов под ваш бюджет."
    elif "набор" in text_low or "масс" in text_low or "белок" in text_low:
        dish = max(pool, key=lambda b: b["protein"])
        note = "Больше белка и сытности в рамках бюджета."
    else:
        dish = pool[0]
        note = "Хороший баланс цены, времени готовки и КБЖУ."

    return (
        f"1. Блюдо: {dish['name']}\n"
        f"2. Цена: {dish['price_kzt']} тг (время готовки: ~{dish['prep_time_min']} мин)\n"
        f"3. КБЖУ: {dish['kcal']} ккал (Б: {dish['protein']} г / Ж: {dish['fat']} г / У: {dish['carbs']} г)\n"
        f"4. Совет: {note}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Напиши свой бюджет в тенге и цель (например: «до 1200 тг, похудеть, быстро»)."
    )


async def reply_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    wait = await update.message.reply_text("Думаю над вариантом...")
    answer = smart_menu_answer(text)
    try:
        await wait.edit_text(answer)
    except Exception:
        await update.message.reply_text(answer)


def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_user))
    print("Бот запущен! Не закрывай это окно, пока проверяешь.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()