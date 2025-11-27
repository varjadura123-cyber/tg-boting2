# bot.py
import os
import asyncio
import random
import subprocess
from datetime import datetime
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.filters import CommandStart
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set in environment variables")

CHANNEL_ID = int(os.environ.get("CHANNEL_ID", "0")) if os.environ.get("CHANNEL_ID") else None
CHANNEL_LINK = os.environ.get("CHANNEL_LINK", "https://t.me/your_channel_here")
FILE_PATH = os.environ.get("FILE_PATH", "").strip()

FFMPEG_CMD = os.environ.get("FFMPEG_CMD", "ffmpeg")
YTDLP_CMD = os.environ.get("YTDLP_CMD", "yt-dlp")

BASE_DIR = Path(os.environ.get("BASE_DIR", "/data")).resolve()
DOWNLOADS_DIR = BASE_DIR / "downloads"
USER_VIDEOS_DIR = BASE_DIR / "user_videos"
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
USER_VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

MAX_VIDEO_SECONDS = int(os.environ.get("MAX_VIDEO_SECONDS", "60"))
ALLOWED_DOWNLOAD_EXTS = {".mp4", ".mkv", ".webm", ".mp3", ".m4a", ".jpg", ".png", ".pdf", ".zip"}

bot = Bot(BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

class CaptchaState(StatesGroup):
    waiting_for_code = State()
    waiting_for_emoji = State()
    waiting_for_video = State()
    waiting_for_url = State()

def log_time():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

def get_username(user) -> str:
    if getattr(user, "username", None):
        return f"@{user.username}"
    name = getattr(user, "first_name", "") or "Неизвестный"
    if getattr(user, "last_name", None):
        name += f" {user.last_name}"
    return name

async def is_subscribed(user_id: int) -> bool:
    if not CHANNEL_ID:
        return True
    try:
        member = await bot.get_chat_member(CHANNEL_ID, user_id)
        return member.status in ("creator", "administrator", "member", "restricted")
    except Exception as e:
        print(f"[{log_time()}] [WARN] subscription check failed: {e}")
        return False

def gate_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📎 Подписаться на канал", url=CHANNEL_LINK)],
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data="check_sub")]
    ])

def main_keyboard():
    kb = [
        [InlineKeyboardButton(text="🎬 Сделать кружок из видео", callback_data="send_video")],
        [InlineKeyboardButton(text="📥 Скачать видео с TikTok/YouTube", callback_data="download_menu")]
    ]
    if FILE_PATH:
        kb.insert(0, [InlineKeyboardButton(text="📁 Получить файл", callback_data="get_file")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def safe_file_allowed(path: Path) -> bool:
    ext = path.suffix.lower()
    blocked = {".exe", ".bat", ".cmd", ".scr", ".msi", ".dll", ".vbs", ".ps1"}
    if ext in blocked:
        return False
    if ALLOWED_DOWNLOAD_EXTS:
        return ext in ALLOWED_DOWNLOAD_EXTS
    return True

@dp.message(CommandStart())
async def start(message: Message):
    username = get_username(message.from_user)
    print(f"[{log_time()}] /start from {username} ({message.from_user.id})")
    await message.answer(
        "👋 Чтобы получить доступ, подпишитесь на канал и нажмите «Подтвердить».",
        reply_markup=gate_keyboard()
    )

@dp.callback_query(F.data == "check_sub")
async def on_check_sub(call: CallbackQuery, state: FSMContext):
    if await is_subscribed(call.from_user.id):
        code = str(random.randint(1000, 9999))
        await state.update_data(captcha_code=code)
        await call.message.answer(f"🔒 Введите этот код для подтверждения: {code}")
        await state.set_state(CaptchaState.waiting_for_code)
    else:
        await call.answer("❌ Вы не подписались или проверка не удалась.", show_alert=True)

@dp.message(CaptchaState.waiting_for_code)
async def check_captcha(message: Message, state: FSMContext):
    data = await state.get_data()
    correct = data.get("captcha_code")
    if message.text.strip() == correct:
        emojis = ["🍎", "🍌", "🍇", "🍒", "🍉"]
        random.shuffle(emojis)
        correct_emoji = random.choice(emojis)
        await state.update_data(correct_emoji=correct_emoji)
        markup = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=e, callback_data=f"emoji_{e}") for e in emojis]]
        )
        await message.answer(f"Нажмите правильный эмодзи: {correct_emoji}", reply_markup=markup)
        await state.set_state(CaptchaState.waiting_for_emoji)
    else:
        new_code = str(random.randint(1000, 9999))
        await state.update_data(captcha_code=new_code)
        await message.answer(f"❌ Неверно! Новый код: {new_code}")

@dp.callback_query(F.data.startswith("emoji_"))
async def check_emoji(call: CallbackQuery, state: FSMContext):
    picked = call.data.replace("emoji_", "")
    data = await state.get_data()
    if picked == data.get("correct_emoji"):
        await call.message.answer("Выберите действие:", reply_markup=main_keyboard())
        await state.clear()
    else:
        emojis = ["🍎", "🍌", "🍇", "🍒", "🍉"]
        random.shuffle(emojis)
        new_correct = random.choice(emojis)
        await state.update_data(correct_emoji=new_correct)
        markup = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=e, callback_data=f"emoji_{e}") for e in emojis]]
        )
        await call.message.answer(f"❌ Неверно! Новый правильный: {new_correct}", reply_markup=markup)

@dp.callback_query(F.data == "get_file")
async def send_file(call: CallbackQuery):
    if not FILE_PATH:
        await call.message.answer("❌ Файл не настроен на сервере.")
        return
    path = Path(FILE_PATH)
    if not path.exists():
        await call.message.answer("❌ Файл не найден на сервере.")
        return
    if not safe_file_allowed(path):
        await call.message.answer("❌ Отправка этого типа файла запрещена для безопасности.")
        return
    try:
        await bot.send_document(chat_id=call.from_user.id, document=FSInputFile(str(path)), caption="🎁 Ваш файл")
    except Exception as e:
        await call.message.answer("❌ Ошибка при отправке файла.")
        print(f"[{log_time()}] [ERROR] send_file: {e}")
    await call.message.answer("Главное меню:", reply_markup=main_keyboard())

@dp.callback_query(F.data == "send_video")
async def ask_for_video(call: CallbackQuery, state: FSMContext):
    await call.message.answer(f"🎬 Отправьте видео (до {MAX_VIDEO_SECONDS} секунд):")
    await state.set_state(CaptchaState.waiting_for_video)

@dp.message(CaptchaState.waiting_for_video)
async def make_video_circle(message: Message, state: FSMContext):
    if not message.video:
        await message.answer("❌ Пожалуйста, отправьте именно видео-файл.")
        return
    user_dir = USER_VIDEOS_DIR / str(message.from_user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    input_path = user_dir / "input.mp4"
    output_path = user_dir / "circle.mp4"
    file = await bot.get_file(message.video.file_id)
    await bot.download_file(file.file_path, str(input_path))
    cmd = [
        FFMPEG_CMD, "-y", "-i", str(input_path),
        "-vf", "scale=480:480:force_original_aspect_ratio=increase,crop=480:480",
        "-c:v", "libx264", "-preset", "fast",
        "-t", str(MAX_VIDEO_SECONDS), str(output_path)
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        await bot.send_video_note(message.chat.id, FSInputFile(str(output_path)))
        await message.answer("✅ Готово!")
    except subprocess.CalledProcessError as e:
        await message.answer("❌ Ошибка обработки видео (ffmpeg).")
        print(f"[{log_time()}] [ERROR] ffmpeg circle: {e}")
    await message.answer("Главное меню:", reply_markup=main_keyboard())
    await state.clear()

@dp.callback_query(F.data == "download_menu")
async def download_menu(call: CallbackQuery, state: FSMContext):
    await call.message.answer("📥 Введите ссылку на TikTok или YouTube (или другую ссылку поддерживаемую yt-dlp):")
    await state.set_state(CaptchaState.waiting_for_url)

@dp.message(CaptchaState.waiting_for_url)
async def download_from_url(message: Message, state: FSMContext):
    url = message.text.strip()
    user_dir = USER_VIDEOS_DIR / str(message.from_user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    save_path = str(user_dir / "download.%(ext)s")
    print(f"[{log_time()}] User {get_username(message.from_user)} requested: {url}")
    await message.answer("⏳ Скачиваю...")

    try:
        subprocess.run([YTDLP_CMD, "-o", save_path, "-f", "bestvideo+bestaudio/best", url],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError as e:
        await message.answer("❌ yt-dlp не удалось скачать по этой ссылке.")
        print(f"[{log_time()}] [ERROR] yt-dlp: {e}")
        return

    files = sorted(user_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        await message.answer("❌ Ничего не найдено после скачивания.")
        return
    downloaded = files[0]
    if not safe_file_allowed(downloaded):
        await message.answer("❌ Скачанный файл не подходит (тип файла запрещён к отправке).")
        return

    if downloaded.suffix.lower() not in {".mp4", ".m4v"}:
        fixed = user_dir / "video_fixed.mp4"
        try:
            subprocess.run([FFMPEG_CMD, "-y", "-i", str(downloaded), "-c:v", "copy", "-c:a", "copy", str(fixed)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            to_send = fixed
        except subprocess.CalledProcessError:
            to_send = downloaded
    else:
        to_send = downloaded

    try:
        if to_send.suffix.lower() in {".mp4", ".mkv", ".webm"}:
            await bot.send_video(message.chat.id, FSInputFile(str(to_send)))
        else:
            await bot.send_document(message.chat.id, FSInputFile(str(to_send)))
        await message.answer("✅ Готово!")
    except Exception as e:
        await message.answer("❌ Ошибка при отправке скачанного файла.")
        print(f"[{log_time()}] [ERROR] send downloaded: {e}")

    await message.answer("Главное меню:", reply_markup=main_keyboard())
    await state.clear()

async def run_bot():
    try:
        print(f"[{log_time()}] Bot starting...")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(run_bot())
