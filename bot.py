import asyncio
import sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command

# Твой рабочий токен
BOT_TOKEN = "8641763883:AAE3mgzx90F4qHrdrmT4e8EgFrMAzPEC9SE"

# !!! Сюда впиши ваш список ID (один твой, второй — партнера)
# Когда кто-то чужой напишет боту, его ID отобразится в консоли
ALLOWED_USERS = [368596885, 595199210]  # Добавь второй ID через запятую, например: [1319932903, 987654321]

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

# Проверка на доступ (мидлварь или простой фильтр)
def is_allowed(user_id: int) -> bool:
    if not ALLOWED_USERS or user_id in ALLOWED_USERS:
        return True
    print(f"⚠️ Попытка доступа! Неизвестный юзер пытался написать боту. Его ID: {user_id}")
    return False

@dp.message(Command("start"))
async def start_cmd(message: Message):
    if not is_allowed(message.from_user.id):
        await message.answer(f"🔒 Доступ ограничен. Скажи админу свой ID: `{message.from_user.id}`", parse_mode="Markdown")
        return

    await message.answer(
        "Привет! Я твой личный бот для учета финансов 💸\n\n"
        "**Как записывать расходы/доходы:**\n"
        "Формат: `[знак] [сумма] [категория]`\n"
        "👉 `+ 5000 Зарплата` или `плюс 5000`\n"
        "👉 `- 350 Продукты` или `минус 350`\n\n"
        "📊 Посмотреть общие итоги: /stats"
    )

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

    if sign in ['+', 'плюс', 'доход']:
        op_type = "Доход"
    elif sign in ['-', 'минус', 'расход']:
        op_type = "Расход"
    else:
        await message.answer("⚠ Начни сообщение с `+` (доход) или `-` (расход)")
        return

    try:
        amount = float(amount_str.replace(',', '.'))
    except ValueError:
        await message.answer("❌ Неверный формат суммы. Нужно ввести число!")
        return

    # Запись в локальную базу данных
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
    if not is_allowed(message.from_user.id):
        return

    conn = sqlite3.connect("finance.db")
    cursor = conn.cursor()
    
    # Считаем общие итоги
    cursor.execute("SELECT type, SUM(amount) FROM transactions GROUP BY type")
    totals = dict(cursor.fetchall())
    
    inc = totals.get("Доход", 0.0)
    exp = totals.get("Расход", 0.0)
    balance = inc - exp

    # Детализация по пользователям
    cursor.execute("SELECT username, type, SUM(amount) FROM transactions GROUP BY username, type")
    user_data = cursor.fetchall()
    conn.close()

    report = f"📊 **Финансовый отчет:**\n\n"
    report += f"💰 Всего пришло: {inc} грн.\n"
    report += f"📉 Всего потрачено: {exp} грн.\n"
    report += f"💳 Текущий баланс: **{balance} грн.**\n\n"
    
    report += "👤 **Детализация по участникам:**\n"
    current_user = ""
    for user, op, sum_val in user_data:
        report += f"- {user} ({op}): {sum_val} грн.\n"

    await message.answer(report, parse_mode="Markdown")

async def main():
    init_db()
    print("🚀 Бот успешно запущен локально и слушает команды...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Бот остановлен.")
