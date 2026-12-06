import os
import json
import re
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from google import genai
from google.genai import types

# Ключи теперь берутся из безопасных настроек сервера
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

client = genai.Client(api_key=GEMINI_API_KEY)with open("menu_db.json", "r", encoding="utf-8") as f:
    MENU_DB = json.load(f)
SYSTEM_PROMPT = f"""
РўС‹ вЂ” РїРѕРјРѕС‰РЅРёРє РїРѕ РїРѕРґР±РѕСЂСѓ РµРґС‹ Рё РїРѕРґСЃС‡С‘С‚Сѓ РљР‘Р–РЈ РґР»СЏ СЃС‚СѓРґРµРЅС‚РѕРІ.
РћРїРёСЂР°Р№СЃСЏ РЅР° СЌС‚Сѓ Р±Р°Р·Сѓ Р±Р»СЋРґ:
{json.dumps(MENU_DB, ensure_ascii=False)}

РћС‚РІРµС‡Р°Р№ РєРѕСЂРѕС‚РєРѕ Рё РїРѕ РґРµР»Сѓ:
1. РљР°РєРѕРµ Р±Р»СЋРґРѕ РІС‹Р±СЂР°С‚СЊ РїРѕРґ Р±СЋРґР¶РµС‚ Рё С†РµР»СЊ.
2. РџСЂРёРјРµСЂРЅР°СЏ С†РµРЅР° РІ С‚РµРЅРіРµ.
3. РљР‘Р–РЈ (РєР°Р»РѕСЂРёРё, Р±РµР»РєРё, Р¶РёСЂС‹, СѓРіР»РµРІРѕРґС‹).
4. РљРѕСЂРѕС‚РєРёР№ СЃРѕРІРµС‚ РёР»Рё СЃРїРёСЃРѕРє РїСЂРѕРґСѓРєС‚РѕРІ.
"""


def smart_menu_answer(user_text: str) -> str:
    # РЎРЅР°С‡Р°Р»Р° РїСЂРѕР±СѓРµРј Gemini (РµСЃР»Рё СЃРµСЂРІРµСЂ РЅРµ РїРµСЂРµРіСЂСѓР¶РµРЅ)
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

    # Р•СЃР»Рё Gemini РїРµСЂРµРіСЂСѓР¶РµРЅ вЂ” СЃСЂР°Р·Сѓ РїРѕРґР±РёСЂР°РµРј РІР°СЂРёР°РЅС‚ РёР· menu_db.json
    text_low = user_text.lower()
    nums = [int(x) for x in re.findall(r"\d+", text_low)]
    budget = max(nums) if nums else 1500

    fitting = [b for b in MENU_DB if b["price_kzt"] <= budget]
    pool = fitting if fitting else [min(MENU_DB, key=lambda b: b["price_kzt"])]

    if "РїРѕС…СѓРґ" in text_low:
        dish = min(pool, key=lambda b: b["kcal"])
        note = "РњРµРЅСЊС€Рµ РєР°Р»РѕСЂРёР№ СЃСЂРµРґРё РІР°СЂРёР°РЅС‚РѕРІ РїРѕРґ РІР°С€ Р±СЋРґР¶РµС‚."
    elif "РЅР°Р±РѕСЂ" in text_low or "РјР°СЃСЃ" in text_low or "Р±РµР»РѕРє" in text_low:
        dish = max(pool, key=lambda b: b["protein"])
        note = "Р‘РѕР»СЊС€Рµ Р±РµР»РєР° Рё СЃС‹С‚РЅРѕСЃС‚Рё РІ СЂР°РјРєР°С… Р±СЋРґР¶РµС‚Р°."
    else:
        dish = pool[0]
        note = "РҐРѕСЂРѕС€РёР№ Р±Р°Р»Р°РЅСЃ С†РµРЅС‹, РІСЂРµРјРµРЅРё РіРѕС‚РѕРІРєРё Рё РљР‘Р–РЈ."

    return (
        f"1. Р‘Р»СЋРґРѕ: {dish['name']}\n"
        f"2. Р¦РµРЅР°: {dish['price_kzt']} С‚Рі (РІСЂРµРјСЏ РіРѕС‚РѕРІРєРё: ~{dish['prep_time_min']} РјРёРЅ)\n"
        f"3. РљР‘Р–РЈ: {dish['kcal']} РєРєР°Р» (Р‘: {dish['protein']} Рі / Р–: {dish['fat']} Рі / РЈ: {dish['carbs']} Рі)\n"
        f"4. РЎРѕРІРµС‚: {note}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "РџСЂРёРІРµС‚! РќР°РїРёС€Рё СЃРІРѕР№ Р±СЋРґР¶РµС‚ РІ С‚РµРЅРіРµ Рё С†РµР»СЊ (РЅР°РїСЂРёРјРµСЂ: В«РґРѕ 1200 С‚Рі, РїРѕС…СѓРґРµС‚СЊ, Р±С‹СЃС‚СЂРѕВ»)."
    )


async def reply_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    wait = await update.message.reply_text("Р”СѓРјР°СЋ РЅР°Рґ РІР°СЂРёР°РЅС‚РѕРј...")
    answer = smart_menu_answer(text)
    try:
        await wait.edit_text(answer)
    except Exception:
        await update.message.reply_text(answer)


def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_user))
    print("Р‘РѕС‚ Р·Р°РїСѓС‰РµРЅ! РќРµ Р·Р°РєСЂС‹РІР°Р№ СЌС‚Рѕ РѕРєРЅРѕ, РїРѕРєР° РїСЂРѕРІРµСЂСЏРµС€СЊ.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()