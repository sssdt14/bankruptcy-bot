import csv
import subprocess
from pathlib import Path

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = "8770941364:AAEsVv-Hp7WfORYnu409VDzAlS8i6G1X5tk"
CHAT_ID = 6450217288

CSV_FILE = Path("sec_professional_signal.csv")


# --- читаем CSV ---
def load_rows():
    rows = []
    if not CSV_FILE.exists():
        return rows

    with CSV_FILE.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter=";")
        for r in reader:
            rows.append(r)
    return rows


# --- формат ---
def format_rows(rows):
    if not rows:
        return ""

    blocks = []
    for r in rows:
        block = (
            f"🚨 {r['Event']}\n"
            f"🏢 {r['Company']}\n"
            f"📄 {r['Form']}\n"
            f"📅 {r['Date']}\n"
            f"🔗 {r['Link']}"
        )
        blocks.append(block)

    return "\n\n".join(blocks)


# --- автопроверка ---
async def auto_check(context: ContextTypes.DEFAULT_TYPE):
    print("🔍 RUN SEC SCAN")

    subprocess.run(["python3", "sec_professional_signal.py"])

    rows = load_rows()

    if not rows:
        print("❌ NO SIGNALS")
        return

    text = format_rows(rows)

    await context.bot.send_message(
        chat_id=CHAT_ID,
        text="🚨 BANKRUPTCY ALERT\n\n" + text,
        disable_web_page_preview=True
    )

    print("✅ ALERT SENT")


# --- команды ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🚀 BOT STARTED")

async def test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔥 TEST OK")


def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("test", test))

    # 🔥 автозапуск через 5 сек после старта
    app.job_queue.run_once(auto_check, when=5)

    # 🔥 потом каждые 30 минут
    app.job_queue.run_repeating(auto_check, interval=1800, first=60)

    print("BOT STARTED 🚀")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
