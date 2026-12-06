import os
import json
import re
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types

# РљР»СЋС‡Рё С‚РµРїРµСЂСЊ Р±РµСЂСѓС‚СЃСЏ РёР· Р±РµР·РѕРїР°СЃРЅС‹С… РЅР°СЃС‚СЂРѕРµРє СЃРµСЂРІРµСЂР°
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

client = genai.Client(api_key=GEMINI_API_KEY)
    with open("menu_db.json", "r", encoding="utf-8") as f:
    MENU_DB = json.load(f)
SYSTEM_PROMPT = f"""
Р СћРЎвЂ№ РІР‚вЂќ Р С—Р С•Р СР С•РЎвЂ°Р Р…Р С‘Р С” Р С—Р С• Р С—Р С•Р Т‘Р В±Р С•РЎР‚РЎС“ Р ВµР Т‘РЎвЂ№ Р С‘ Р С—Р С•Р Т‘РЎРѓРЎвЂЎРЎвЂРЎвЂљРЎС“ Р С™Р вЂР вЂ“Р Р€ Р Т‘Р В»РЎРЏ РЎРѓРЎвЂљРЎС“Р Т‘Р ВµР Р…РЎвЂљР С•Р Р†.
Р С›Р С—Р С‘РЎР‚Р В°Р в„–РЎРѓРЎРЏ Р Р…Р В° РЎРЊРЎвЂљРЎС“ Р В±Р В°Р В·РЎС“ Р В±Р В»РЎР‹Р Т‘:
{json.dumps(MENU_DB, ensure_ascii=False)}

Р С›РЎвЂљР Р†Р ВµРЎвЂЎР В°Р в„– Р С”Р С•РЎР‚Р С•РЎвЂљР С”Р С• Р С‘ Р С—Р С• Р Т‘Р ВµР В»РЎС“:
1. Р С™Р В°Р С”Р С•Р Вµ Р В±Р В»РЎР‹Р Т‘Р С• Р Р†РЎвЂ№Р В±РЎР‚Р В°РЎвЂљРЎРЉ Р С—Р С•Р Т‘ Р В±РЎР‹Р Т‘Р В¶Р ВµРЎвЂљ Р С‘ РЎвЂ Р ВµР В»РЎРЉ.
2. Р СџРЎР‚Р С‘Р СР ВµРЎР‚Р Р…Р В°РЎРЏ РЎвЂ Р ВµР Р…Р В° Р Р† РЎвЂљР ВµР Р…Р С–Р Вµ.
3. Р С™Р вЂР вЂ“Р Р€ (Р С”Р В°Р В»Р С•РЎР‚Р С‘Р С‘, Р В±Р ВµР В»Р С”Р С‘, Р В¶Р С‘РЎР‚РЎвЂ№, РЎС“Р С–Р В»Р ВµР Р†Р С•Р Т‘РЎвЂ№).
4. Р С™Р С•РЎР‚Р С•РЎвЂљР С”Р С‘Р в„– РЎРѓР С•Р Р†Р ВµРЎвЂљ Р С‘Р В»Р С‘ РЎРѓР С—Р С‘РЎРѓР С•Р С” Р С—РЎР‚Р С•Р Т‘РЎС“Р С”РЎвЂљР С•Р Р†.
"""


def smart_menu_answer(user_text: str) -> str:
    # Р РЋР Р…Р В°РЎвЂЎР В°Р В»Р В° Р С—РЎР‚Р С•Р В±РЎС“Р ВµР С Gemini (Р ВµРЎРѓР В»Р С‘ РЎРѓР ВµРЎР‚Р Р†Р ВµРЎР‚ Р Р…Р Вµ Р С—Р ВµРЎР‚Р ВµР С–РЎР‚РЎС“Р В¶Р ВµР Р…)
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

    # Р вЂўРЎРѓР В»Р С‘ Gemini Р С—Р ВµРЎР‚Р ВµР С–РЎР‚РЎС“Р В¶Р ВµР Р… РІР‚вЂќ РЎРѓРЎР‚Р В°Р В·РЎС“ Р С—Р С•Р Т‘Р В±Р С‘РЎР‚Р В°Р ВµР С Р Р†Р В°РЎР‚Р С‘Р В°Р Р…РЎвЂљ Р С‘Р В· menu_db.json
    text_low = user_text.lower()
    nums = [int(x) for x in re.findall(r"\d+", text_low)]
    budget = max(nums) if nums else 1500

    fitting = [b for b in MENU_DB if b["price_kzt"] <= budget]
    pool = fitting if fitting else [min(MENU_DB, key=lambda b: b["price_kzt"])]

    if "Р С—Р С•РЎвЂ¦РЎС“Р Т‘" in text_low:
        dish = min(pool, key=lambda b: b["kcal"])
        note = "Р СљР ВµР Р…РЎРЉРЎв‚¬Р Вµ Р С”Р В°Р В»Р С•РЎР‚Р С‘Р в„– РЎРѓРЎР‚Р ВµР Т‘Р С‘ Р Р†Р В°РЎР‚Р С‘Р В°Р Р…РЎвЂљР С•Р Р† Р С—Р С•Р Т‘ Р Р†Р В°РЎв‚¬ Р В±РЎР‹Р Т‘Р В¶Р ВµРЎвЂљ."
    elif "Р Р…Р В°Р В±Р С•РЎР‚" in text_low or "Р СР В°РЎРѓРЎРѓ" in text_low or "Р В±Р ВµР В»Р С•Р С”" in text_low:
        dish = max(pool, key=lambda b: b["protein"])
        note = "Р вЂР С•Р В»РЎРЉРЎв‚¬Р Вµ Р В±Р ВµР В»Р С”Р В° Р С‘ РЎРѓРЎвЂ№РЎвЂљР Р…Р С•РЎРѓРЎвЂљР С‘ Р Р† РЎР‚Р В°Р СР С”Р В°РЎвЂ¦ Р В±РЎР‹Р Т‘Р В¶Р ВµРЎвЂљР В°."
    else:
        dish = pool[0]
        note = "Р ТђР С•РЎР‚Р С•РЎв‚¬Р С‘Р в„– Р В±Р В°Р В»Р В°Р Р…РЎРѓ РЎвЂ Р ВµР Р…РЎвЂ№, Р Р†РЎР‚Р ВµР СР ВµР Р…Р С‘ Р С–Р С•РЎвЂљР С•Р Р†Р С”Р С‘ Р С‘ Р С™Р вЂР вЂ“Р Р€."

    return (
        f"1. Р вЂР В»РЎР‹Р Т‘Р С•: {dish['name']}\n"
        f"2. Р В¦Р ВµР Р…Р В°: {dish['price_kzt']} РЎвЂљР С– (Р Р†РЎР‚Р ВµР СРЎРЏ Р С–Р С•РЎвЂљР С•Р Р†Р С”Р С‘: ~{dish['prep_time_min']} Р СР С‘Р Р…)\n"
        f"3. Р С™Р вЂР вЂ“Р Р€: {dish['kcal']} Р С”Р С”Р В°Р В» (Р вЂ: {dish['protein']} Р С– / Р вЂ“: {dish['fat']} Р С– / Р Р€: {dish['carbs']} Р С–)\n"
        f"4. Р РЋР С•Р Р†Р ВµРЎвЂљ: {note}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Р СџРЎР‚Р С‘Р Р†Р ВµРЎвЂљ! Р СњР В°Р С—Р С‘РЎв‚¬Р С‘ РЎРѓР Р†Р С•Р в„– Р В±РЎР‹Р Т‘Р В¶Р ВµРЎвЂљ Р Р† РЎвЂљР ВµР Р…Р С–Р Вµ Р С‘ РЎвЂ Р ВµР В»РЎРЉ (Р Р…Р В°Р С—РЎР‚Р С‘Р СР ВµРЎР‚: Р’В«Р Т‘Р С• 1200 РЎвЂљР С–, Р С—Р С•РЎвЂ¦РЎС“Р Т‘Р ВµРЎвЂљРЎРЉ, Р В±РЎвЂ№РЎРѓРЎвЂљРЎР‚Р С•Р’В»)."
    )


async def reply_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    wait = await update.message.reply_text("Р вЂќРЎС“Р СР В°РЎР‹ Р Р…Р В°Р Т‘ Р Р†Р В°РЎР‚Р С‘Р В°Р Р…РЎвЂљР С•Р С...")
    answer = smart_menu_answer(text)
    try:
        await wait.edit_text(answer)
    except Exception:
        await update.message.reply_text(answer)


def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_user))
    print("Р вЂР С•РЎвЂљ Р В·Р В°Р С—РЎС“РЎвЂ°Р ВµР Р…! Р СњР Вµ Р В·Р В°Р С”РЎР‚РЎвЂ№Р Р†Р В°Р в„– РЎРЊРЎвЂљР С• Р С•Р С”Р Р…Р С•, Р С—Р С•Р С”Р В° Р С—РЎР‚Р С•Р Р†Р ВµРЎР‚РЎРЏР ВµРЎв‚¬РЎРЉ.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()