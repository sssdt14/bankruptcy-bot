import asyncio
from telegram import Bot

BOT_TOKEN = "ТВОЙ_ТОКЕН"
CHAT_ID = 6450217288

async def main():
    bot = Bot(token=BOT_TOKEN)
    await bot.send_message(chat_id=CHAT_ID, text="✅ Проверка: бот пишет в твой чат")

asyncio.run(main())
