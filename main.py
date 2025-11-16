import logging
import sqlite3
import pytesseract
import cv2
import numpy as np
from PIL import Image
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)
from gtts import gTTS
from fpdf import FPDF
import pandas as pd
import requests
import os

# تنظیمات اولیه
logging.basicConfig(level=logging.INFO)
TOKEN = '7560654364:AAESKSoLxJmtBZiNW_i7dYKT1NRA45SLgSs'

# دیتابیس
conn = sqlite3.connect("db.sqlite3", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS faktors (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT);
""")
cursor.execute("""
CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    item TEXT,
    price REAL,
    payer TEXT
);
""")
conn.commit()

# دکمه‌ها
def get_main_buttons():
    buttons = [
        [InlineKeyboardButton("📷 ارسال فاکتور", callback_data='upload')],
        [InlineKeyboardButton("📄 دریافت PDF", callback_data='get_pdf')],
        [InlineKeyboardButton("📊 دریافت Excel", callback_data='get_excel')],
        [InlineKeyboardButton("📘 دفترچه خرید شخصی", callback_data='personal_log')],
        [InlineKeyboardButton("🔊 تبدیل متن به صدا", callback_data='tts_lang')],
        [InlineKeyboardButton("🧮 ماشین‌حساب", callback_data='calc')],
        [InlineKeyboardButton("📷 عکس پروفایل اینستا/تلگرام", callback_data='get_profile_pic')],
        [InlineKeyboardButton("ℹ️ درباره ما", callback_data='about')],
    ]
    return InlineKeyboardMarkup(buttons)

# شروع ربات
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("سلام! لطفاً یکی از گزینه‌ها را انتخاب کنید:", reply_markup=get_main_buttons())

# مدیریت دکمه‌ها
async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "upload":
        await query.edit_message_text("لطفاً عکس فاکتور را ارسال کنید.")
        context.user_data['awaiting_image'] = True

    elif query.data == "get_pdf":
        cursor.execute("SELECT text FROM faktors")
        rows = cursor.fetchall()
        if rows:
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Arial", size=12)
            for row in rows:
                pdf.multi_cell(0, 10, row[0])
            pdf.output("faktors.pdf")
            await query.message.reply_document(open("faktors.pdf", "rb"))
            os.remove("faktors.pdf")
        else:
            await query.message.reply_text("❗️هیچ داده‌ای برای تولید فایل PDF موجود نیست.")

    elif query.data == "get_excel":
        cursor.execute("SELECT * FROM faktors")
        rows = cursor.fetchall()
        if rows:
            df = pd.DataFrame(rows, columns=["ID", "Text"])
            df.to_excel("faktors.xlsx", index=False)
            await query.message.reply_document(open("faktors.xlsx", "rb"))
            os.remove("faktors.xlsx")
        else:
            await query.message.reply_text("❗️هیچ داده‌ای برای تولید فایل Excel موجود نیست.")

    elif query.data == "tts_lang":
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🇮🇷 فارسی", callback_data='tts_fa')],
            [InlineKeyboardButton("🇬🇧 انگلیسی", callback_data='tts_en')]
        ])
        await query.edit_message_text("لطفاً زبان مورد نظر برای تبدیل متن به صدا را انتخاب کنید:", reply_markup=keyboard)

    elif query.data == "tts_fa":
        context.user_data['tts_lang'] = 'fa'
        context.user_data['tts_mode'] = True
        await query.edit_message_text("متن فارسی خود را ارسال کنید تا به صدا تبدیل شود.")

    elif query.data == "tts_en":
        context.user_data['tts_lang'] = 'en'
        context.user_data['tts_mode'] = True
        await query.edit_message_text("Please send the English text to convert to voice.")

    elif query.data == "calc":
        await query.edit_message_text("ماشین حساب فعال است. یک عبارت ریاضی ارسال کنید (مثلاً 2+2).")
        context.user_data['calc_mode'] = True

    elif query.data == "get_profile_pic":
        await query.edit_message_text("لطفاً آیدی اینستاگرام یا تلگرام را وارد کنید (مثلاً: instagram:USERNAME یا telegram:@USERNAME)")
        context.user_data['profile_mode'] = True

    elif query.data == "personal_log":
        await query.edit_message_text("لطفاً اطلاعات خرید را به این صورت وارد کن: \nنام کالا - قیمت - نام پرداخت‌کننده\nیا بنویس pdf یا excel برای دریافت گزارش.")
        context.user_data['personal_log'] = True

    elif query.data == "about":
        await query.edit_message_text("🤖 ربات حسابدار هوشمند\n👨‍💻 سازنده: مهدی\n📆 نسخه: 2.0")

# مدیریت پیام‌ها
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip().lower()

    if context.user_data.get('calc_mode'):
        try:
            result = eval(text)
            await update.message.reply_text(f"نتیجه: {result}")
        except:
            await update.message.reply_text("عبارت نامعتبر است.")
        context.user_data['calc_mode'] = False

    elif context.user_data.get('tts_mode'):
        lang = context.user_data.get('tts_lang', 'en')
        try:
            tts = gTTS(text, lang=lang)
            filename = f"voice_{lang}.mp3"
            tts.save(filename)
            await update.message.reply_voice(voice=open(filename, 'rb'))
            os.remove(filename)
        except Exception as e:
            await update.message.reply_text(f"❌ خطا در تبدیل به صدا: {e}")
        context.user_data['tts_mode'] = False

    elif context.user_data.get('profile_mode'):
        try:
            if text.startswith("instagram:"):
                await update.message.reply_text("❌ دریافت عکس پروفایل اینستاگرام فقط با API رسمی ممکن است.")
            elif text.startswith("telegram:@"):
                await update.message.reply_text("❌ دریافت عکس پروفایل کاربران تلگرام فقط از طرف خودشان ممکن است.")
            else:
                await update.message.reply_text("❌ فرمت آیدی معتبر نیست.")
        except Exception as e:
            await update.message.reply_text(f"❌ خطا در پردازش آیدی: {e}")
        context.user_data['profile_mode'] = False

    elif context.user_data.get('personal_log'):
        try:
            if text == "excel":
                cursor.execute("SELECT item, price, payer FROM purchases WHERE user_id=?", (update.message.from_user.id,))
                rows = cursor.fetchall()
                if rows:
                    df = pd.DataFrame(rows, columns=["کالا", "قیمت", "پرداخت‌کننده"])
                    filename = f"personal_log_{update.message.from_user.id}.xlsx"
                    df.to_excel(filename, index=False)
                    await update.message.reply_document(open(filename, 'rb'))
                    os.remove(filename)
                else:
                    await update.message.reply_text("📂 داده‌ای برای ساخت فایل Excel وجود ندارد.")

            elif text == "pdf":
                cursor.execute("SELECT item, price, payer FROM purchases WHERE user_id=?", (update.message.from_user.id,))
                rows = cursor.fetchall()
                if rows:
                    pdf = FPDF()
                    pdf.add_page()
                    pdf.set_font("Arial", size=12)
                    for row in rows:
                        pdf.cell(0, 10, txt=f"کالا: {row[0]} - قیمت: {row[1]} - پرداخت‌کننده: {row[2]}", ln=True)
                    filename = f"personal_log_{update.message.from_user.id}.pdf"
                    pdf.output(filename)
                    await update.message.reply_document(open(filename, 'rb'))
                    os.remove(filename)
                else:
                    await update.message.reply_text("📂 داده‌ای برای ساخت فایل PDF وجود ندارد.")
            else:
                parts = [x.strip() for x in update.message.text.split('-')]
                if len(parts) == 3:
                    item, price, payer = parts
                    cursor.execute("INSERT INTO purchases (user_id, item, price, payer) VALUES (?, ?, ?, ?)",
                                   (update.message.from_user.id, item, float(price), payer))
                    conn.commit()
                    await update.message.reply_text("✅ خرید با موفقیت ثبت شد.")
                else:
                    await update.message.reply_text("❌ فرمت اشتباه است. لطفاً مثل این وارد کنید: کالا - قیمت - پرداخت‌کننده")
        except Exception as e:
            await update.message.reply_text(f"❌ خطا در ثبت یا تبدیل اطلاعات: {e}")
        context.user_data['personal_log'] = False

    else:
        await update.message.reply_text("❗️ لطفاً از دکمه‌ها استفاده کنید:", reply_markup=get_main_buttons())

# OCR از عکس
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get('awaiting_image'):
        file = await update.message.photo[-1].get_file()
        photo_path = "photo.jpg"
        await file.download_to_drive(photo_path)

        img = cv2.imread(photo_path)
        text = pytesseract.image_to_string(img, lang='eng+fas')

        cursor.execute("INSERT INTO faktors (text) VALUES (?)", (text,))
        conn.commit()

        await update.message.reply_text("متن فاکتور:\n" + text)
        context.user_data['awaiting_image'] = False
    else:
        await update.message.reply_text("لطفاً ابتدا دکمه 'ارسال فاکتور' را بزنید.")

# راه‌اندازی ربات
if __name__ == '__main__':
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_buttons))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🤖 ربات در حال اجراست...")
    app.run_polling()
