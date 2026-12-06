import asyncio
import logging
import os
import re
import tempfile
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path

import yt_dlp
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# ---------- НАЛАШТУВАННЯ (можна змінювати) ----------
WELCOME = (
    "👋 Привіт! Надішли мені посилання на відео з Instagram, "
    "TikTok, YouTube або іншого сайту, і я його скачаю."
)
QUALITIES = (480, 720, 1080)   # кнопки якості
MAX_FILE_MB = 49               # ліміт Telegram для ботів ~50 МБ
MAX_DURATION_SEC = 15 * 60     # відео довші за 15 хв не качаємо
LIMIT_PER_HOUR = 10            # завантажень на людину за годину
PARALLEL_DOWNLOADS = 2         # скільки завантажень одночасно
# -----------------------------------------------------

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO
)

URL_RE = re.compile(r"https?://\S+")
pending = {}                      # короткий id -> посилання
history = defaultdict(deque)      # user_id -> час запитів
slots = asyncio.Semaphore(PARALLEL_DOWNLOADS)


class TooLong(Exception):
    pass


class TooBig(Exception):
    pass


def allowed(user_id: int) -> bool:
    now = time.time()
    q = history[user_id]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= LIMIT_PER_HOUR:
        return False
    q.append(now)
    return True


def estimate_size(info):
    """Приблизний розмір файлу в байтах (або None, якщо невідомо)."""
    parts = info.get("requested_formats") or [info]
    total = 0
    for f in parts:
        s = f.get("filesize") or f.get("filesize_approx")
        if not s:
            return None
        total += s
    return total


def download(url: str, height: int, folder: str):
    """Качає у вибраній якості; якщо файл завеликий, пробує нижчу.
    Повертає (шлях до файлу, використана якість)."""
    base = {
        "merge_output_format": "mp4",
        "outtmpl": str(Path(folder) / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    if os.path.exists("cookies.txt"):
        base["cookiefile"] = "cookies.txt"

    limit = MAX_FILE_MB * 1024 * 1024
    heights = [h for h in (1080, 720, 480, 360, 240) if h <= height]
    used = heights[-1]

    for h in heights:
        opts = dict(
            base,
            format=f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best",
        )
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if (info.get("duration") or 0) > MAX_DURATION_SEC:
                raise TooLong()
            size = estimate_size(info)
            if size and size > limit:
                if h == heights[-1]:
                    raise TooBig()
                continue  # пробуємо нижчу якість
            ydl.process_info(info)
            used = h
            break

    files = sorted(Path(folder).glob("*"), key=lambda p: p.stat().st_size)
    if not files:
        raise RuntimeError("file not found")
    return files[-1], used


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(WELCOME)


async def on_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = URL_RE.search(update.message.text or "")
    if not m:
        await update.message.reply_text("Надішли посилання на відео 🙂")
        return
    key = uuid.uuid4().hex[:8]
    pending[key] = m.group(0)
    if len(pending) > 500:
        pending.pop(next(iter(pending)))
    kb = InlineKeyboardMarkup(
        [[InlineKeyboardButton(f"{h}p", callback_data=f"dl:{key}:{h}")
          for h in QUALITIES]]
    )
    await update.message.reply_text("Обери якість:", reply_markup=kb)


async def on_quality(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    _, key, h = q.data.split(":")
    url = pending.get(key)
    if not url:
        await q.edit_message_text("Посилання застаріло, надішли його ще раз.")
        return
    if not allowed(q.from_user.id):
        await q.edit_message_text(
            f"Ліміт {LIMIT_PER_HOUR} завантажень на годину вичерпано. "
            "Спробуй пізніше."
        )
        return

    await q.edit_message_text("⏳ Завантажую...")
    async with slots:
        # тимчасова папка сама видаляється після відправки
        with tempfile.TemporaryDirectory() as folder:
            try:
                path, used = await asyncio.to_thread(
                    download, url, int(h), folder
                )
                size_mb = path.stat().st_size / 1024 / 1024
                if size_mb > MAX_FILE_MB:
                    await q.edit_message_text(
                        f"Файл завеликий ({size_mb:.0f} МБ) навіть у "
                        "нижчій якості. Спробуй коротше відео."
                    )
                    return
                await q.edit_message_text("📤 Відправляю...")
                caption = None
                if used != int(h):
                    caption = (
                        f"Надіслано у {used}p: у вищій якості файл "
                        f"перевищує ліміт Telegram ({MAX_FILE_MB} МБ)."
                    )
                with open(path, "rb") as f:
                    await context.bot.send_video(
                        chat_id=q.message.chat_id,
                        video=f,
                        caption=caption,
                        supports_streaming=True,
                        read_timeout=300,
                        write_timeout=300,
                        connect_timeout=60,
                    )
                await q.message.delete()
            except TooBig:
                await q.edit_message_text(
                    "Файл завеликий навіть у найнижчій якості. "
                    "Спробуй коротше відео."
                )
            except TooLong:
                await q.edit_message_text(
                    f"Відео задовге (максимум {MAX_DURATION_SEC // 60} хв)."
                )
            except yt_dlp.utils.DownloadError:
                await q.edit_message_text(
                    "Не вдалося скачати: відео закрите, видалене "
                    "або сайт блокує завантаження."
                )
            except Exception:
                logging.exception("Помилка")
                await q.edit_message_text("Сталася помилка. Спробуй ще раз.")


def main():
    if not TOKEN:
        raise SystemExit("Не знайдено BOT_TOKEN у файлі .env")
    app = (
        Application.builder()
        .token(TOKEN)
        .concurrent_updates(True)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_link))
    app.add_handler(CallbackQueryHandler(on_quality, pattern=r"^dl:"))
    app.run_polling()


if __name__ == "__main__":
    main()
