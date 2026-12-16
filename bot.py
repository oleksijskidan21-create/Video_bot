
import os
import asyncio
import logging

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
import yt_dlp
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN не знайдено!")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

# Збільшуємо HTTP timeout Telegram до 180 секунд
api = TelegramAPIServer.from_base(
    "http://videobot.railway.internal:8081",
    is_local=True
)

session = AiohttpSession(
    api=api,
    timeout=180
)

bot = Bot(token=TOKEN, session=session)
dp = Dispatcher()

MAX_FILE_SIZE = 49 * 1024 * 1024


def download_video(url: str) -> str:
    os.makedirs("downloads", exist_ok=True)

    ydl_opts = {
        "format": "best[filesize<=49M]/best",
        "outtmpl": "downloads/%(id)s.%(ext)s",
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 3,
        "extractor_retries": 2,
        "file_access_retries": 2,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": False,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)

    if not os.path.isfile(filename):
        raise FileNotFoundError("Завантажений файл не знайдено")

    return filename


@dp.message(Command("start"))
async def start_handler(message: types.Message):
    await message.answer(
        "Привіт! Надішли мені посилання на відео "
        "з будь-якого сайту, і я завантажу його для тебе."
    )


@dp.message()
async def handle_url(message: types.Message):
    url = (message.text or "").strip()

    if not url.startswith(("http://", "https://")):
        await message.answer("Надішліть коректне посилання.")
        return

    status = await message.answer("⏳ Завантажую відео...")
    filename = None

    try:
        # ЕТАП 1: Завантаження
        try:
            logging.info("Початок завантаження: %s", url)

            filename = await asyncio.to_thread(
                download_video, url
            )

            logging.info(
                "Завантаження успішне: %s", filename
            )

        except Exception:
            logging.exception("DOWNLOAD_ERROR")

            await status.edit_text(
                "❌ Не вдалося завантажити відео. "
                "Перевірте доступність посилання."
            )
            return

        # ЕТАП 2: Перевірка розміру
        size = os.path.getsize(filename)

        if size > MAX_FILE_SIZE:
            await status.edit_text(
                "❌ Відео перевищує допустимий "
                "розмір для відправлення через Telegram."
            )
            return

        # ЕТАП 3: Відправлення в Telegram
        try:
            logging.info(
                "Початок відправлення в Telegram. Розмір: %s байт",
                size
            )

            await message.answer_video(
                types.FSInputFile(filename),
                request_timeout=180
            )

            logging.info("Відправлення успішне")

            await status.delete()

        except Exception:
            logging.exception("TELEGRAM_SEND_ERROR")

            await status.edit_text(
                "❌ Відео завантажено, але не вдалося "
                "відправити його в Telegram. "
                "Перевірте журнал помилок."
            )

    finally:
        if filename and os.path.exists(filename):
            try:
                os.remove(filename)
                logging.info("Тимчасовий файл видалено")
            except OSError:
                logging.exception("FILE_CLEANUP_ERROR")


async def main():
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
