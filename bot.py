import asyncio
import sqlite3
import os
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command
from aiohttp import web

BOT_TOKEN = "8641763883:AAE3mgzx90F4qHrdrmT4e8EgFrMAzPEC9SE"
ALLOWED_USERS = [368596885, 595199210]

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

def init_db():
    conn = sqlite3.connect("finance.db")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            type TEXT,
            amount REAL,
            category TEXT,
            date TEXT
        )
    ''')
    conn.commit()
    conn.close()

def is_allowed(user_id: int) -> bool:
    return user_id in ALLOWED_USERS

@dp.message(Command("start"))
async def start_cmd(message: Message):
    if not is_allowed(message.from_user.id):
        await message.answer(f"🔒 Доступ ограничен. Твой ID: `{message.from_user.id}`", parse_mode="Markdown")
        return
    await message.answer(
        "Привет! Я ваш личный бот для учета финансов 💸\n\n"
        "**Как записывать расходы/доходы:**\n"
        "👉 `+ 5000 Зарплата` или `плюс 5000`\n"
        "👉 `- 350 Продукты` или `минус 350`\n\n"
        "📊 Посмотреть общие итоги и баланс: /stats"
    )

@dp.message(F.text & ~F.text.startswith('/'))
async def process_finance(message: Message):
    if not is_allowed(message.from_user.id): return
    text = message.text.lower().strip()
    parts = text.split(maxsplit=2)
    if len(parts) < 2: 
        await message.answer("⚠ Не понял команду. Пиши например: `- 250 такси`")
        return

    sign, amount_str = parts[0], parts[1]
    category = parts[2] if len(parts) > 2 else "Разное"
    op_type = "Доход" if sign in ['+', 'плюс', 'доход'] else "Расход" if sign in ['-', 'минус', 'расход'] else None
    if not op_type:
        await message.answer("⚠ Начни сообщение с `+` или `-`")
        return

    try:
        amount = float(amount_str.replace(',', '.'))
    except ValueError:
        await message.answer("❌ Неверный формат суммы.")
        return

    conn = sqlite3.connect("finance.db")
    cursor = conn.cursor()
    name = message.from_user.first_name or "User"
    cursor.execute(
        "INSERT INTO transactions (user_id, username, type, amount, category, date) VALUES (?, ?, ?, ?, ?, ?)",
        (message.from_user.id, name, op_type, amount, category, datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    conn.commit()
    conn.close()
    await message.answer(f"✅ Записано: **{op_type}** {amount} грн. в категорию '{category}'", parse_mode="Markdown")

@dp.message(Command("stats"))
async def get_stats(message: Message):
    if not is_allowed(message.from_user.id): return
    conn = sqlite3.connect("finance.db")
    cursor = conn.cursor()
    cursor.execute("SELECT type, SUM(amount) FROM transactions GROUP BY type")
    totals = dict(cursor.fetchall())
    inc, exp = totals.get("Доход", 0.0), totals.get("Расход", 0.0)
    
    cursor.execute("SELECT username, type, SUM(amount) FROM transactions GROUP BY username, type")
    user_data = cursor.fetchall()
    conn.close()

    report = f"📊 **Финансовый отчет:**\n\n💰 Всего пришло: {inc} грн.\n📉 Всего потрачено: {exp} грн.\n💳 Текущий баланс: **{inc - exp} грн.**\n\n👤 **По участникам:**\n"
    for user, op, sum_val in user_data:
        report += f"- {user} ({op}): {sum_val} грн.\n"
    await message.answer(report, parse_mode="Markdown")

# --- НАДЁЖНЫЙ ЗАПУСК ВЕБ-СЕРВЕРА ---
async def handle(request):
    return web.Response(text="Бот онлайн 24/7")

# Эта функция запускается ОДНОВРЕМЕННО со стартом веб-сервера аиоhttp
async def on_startup(app):
    init_db()
    # Запускаем поллинг ТГ-бота в фоновом режиме внутри веб-сервера
    asyncio.create_task(dp.start_polling(bot))
    print("🚀 Telegram бот успешно запущен параллельно с веб-сервером!")

def main():
    app = web.Application()
    app.router.add_get('/', handle)
    app.on_startup.append(on_startup) # Привязываем старт бота к старту сервера
    
    port = int(os.environ.get("PORT", 8080))
    web.run_app(app, host='0.0.0.0', port=port)

if __name__ == "__main__":
    main()
