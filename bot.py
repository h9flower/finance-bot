import asyncio
import sqlite3
import os
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command
from aiohttp import web

# Твой рабочий токен
BOT_TOKEN = "8641763883:AAE3mgzx90F4qHrdrmT4e8EgFrMAzPEC9SE"

# Белый список ID для двух человек
ALLOWED_USERS = [368596885, 595199210]

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Инициализация базы данных (хранится локально на сервере в файле finance.db)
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

# Функция проверки доступа
def is_allowed(user_id: int) -> bool:
    return user_id in ALLOWED_USERS

# Команда /start
@dp.message(Command("start"))
async def start_cmd(message: Message):
    if not is_allowed(message.from_user.id):
        await message.answer(f"🔒 Доступ ограничен. Твой ID: `{message.from_user.id}`", parse_mode="Markdown")
        return
    
    await message.answer(
        "Привет! Я ваш личный бот для учета финансов 💸\n\n"
        "**Как записывать расходы/доходы:**\n"
        "Формат: `[знак] [сумма] [категория]`\n"
        "👉 `+ 5000 Зарплата` или `плюс 5000`\n"
        "👉 `- 350 Продукты` или `минус 350`\n\n"
        "📊 Посмотреть общие итоги и баланс: /stats"
    )

# Обработка входящих сообщений с расходами и доходами
@dp.message(F.text & ~F.text.startswith('/'))
async def process_finance(message: Message):
    if not is_allowed(message.from_user.id): 
        return

    text = message.text.lower().strip()
    parts = text.split(maxsplit=2)
    
    if len(parts) < 2: 
        await message.answer("⚠ Не понял команду. Пиши например: `- 250 такси` или `+ 1000 кэшбек`")
        return

    sign, amount_str = parts[0], parts[1]
    category = parts[2] if len(parts) > 2 else "Разное"
    
    # Определяем тип операции
    if sign in ['+', 'плюс', 'доход']:
        op_type = "Доход"
    elif sign in ['-', 'минус', 'расход']:
        op_type = "Расход"
    else:
        await message.answer("⚠ Начни сообщение с `+` (доход) или `-` (расход)")
        return

    # Проверяем корректность суммы
    try:
        amount = float(amount_str.replace(',', '.'))
    except ValueError:
        await message.answer("❌ Неверный формат суммы. Нужно ввести число!")
        return

    # Запись в базу данных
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

# Команда /stats для вывода баланса и детализации
@dp.message(Command("stats"))
async def get_stats(message: Message):
    if not is_allowed(message.from_user.id): 
        return

    conn = sqlite3.connect("finance.db")
    cursor = conn.cursor()
    
    # Считаем общие итоги по доходам и расходам
    cursor.execute("SELECT type, SUM(amount) FROM transactions GROUP BY type")
    totals = dict(cursor.fetchall())
    
    inc = totals.get("Доход", 0.0)
    exp = totals.get("Расход", 0.0)
    balance = inc - exp

    # Получаем детализацию: кто сколько внес/потратил
    cursor.execute("SELECT username, type, SUM(amount) FROM transactions GROUP BY username, type")
    user_data = cursor.fetchall()
    conn.close()

    report = f"📊 **Финансовый отчет:**\n\n"
    report += f"💰 Всего пришло: {inc} грн.\n"
    report += f"📉 Всего потрачено: {exp} грн.\n"
    report += f"💳 Текущий баланс: **{balance} грн.**\n\n"
    
    report += "👤 **Детализация по участникам:**\n"
    for user, op, sum_val in user_data:
        report += f"- {user} ({op}): {sum_val} грн.\n"

    await message.answer(report, parse_mode="Markdown")

# --- ФЕЙКОВЫЙ ВЕБ-СЕРВЕР ДЛЯ RENDER (чтобы не тушил бесплатный тариф) ---
async def handle(request):
    return web.Response(text="Бот онлайн и работает 24/7!")

async def start_web_server():
    app = web.Application()
    app.router.add_get('/', handle)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()

# Главная функция запуска
async def main():
    init_db()  # Создаем БД, если её нет
    asyncio.create_task(start_web_server())  # Запускаем фоновый веб-сервер
    print("🚀 Бот запущен и готов к работе...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
