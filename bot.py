import os
import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
import yt_dlp
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()

def download_video(url: str) -> str:
    ydl_opts = {
        'format': 'best[filesize<50M]/best',
        'outtmpl': 'downloads/%(id)s.%(ext)s',
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)
        return filename

@dp.message(Command("start"))
class StartHandler:
    async def __call__(self, message: types.Message):
        await message.answer("Привіт! Надішли мені посилання на відео (YouTube, TikTok, Instagram тощо), і я завантажу його для тебе.")

@dp.message()
async def handle_url(message: types.Message):
    url = message.text.strip()
    if not url.startswith("http"):
        await message.answer("Будь ласка, надішліть коректне посилання.")
        return

    msg = await message.answer("⏳ Завантажую відео...")
    
    try:
        os.makedirs("downloads", exist_ok=True)
        filename = await asyncio.to_thread(download_video, url)
        
        await message.answer_video(types.FSInputFile(filename))
        
        # Видаляємо файл після відправки
        if os.path.exists(filename):
            os.remove(filename)
            
        await bot.delete_message(chat_id=message.chat.id, message_id=msg.message_id)
    except Exception as e:
        logging.error(f"Помилка завантаження: {e}")
        await message.answer(f"❌ Не вдалося завантажити відео. Перевірте посилання або спробуйте інше.")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
