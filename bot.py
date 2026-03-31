import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
ADMINS = list(map(int, os.getenv("ADMINS").split(",")))
import asyncio
import aiosqlite
from aiogram import Bot, Dispatcher
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext

bot = Bot(token=TOKEN)
dp = Dispatcher()

db = None

# ================= DATABASE =================
async def init_db():
    global db
    db = await aiosqlite.connect("kino.db")

    await db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY)")
    await db.execute("CREATE TABLE IF NOT EXISTS movies (code TEXT PRIMARY KEY, file_id TEXT)")
    await db.execute("CREATE TABLE IF NOT EXISTS channels (id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT)")
    await db.commit()

# ================= KEYBOARDS =================
admin_main = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🎬 Kinolar")],
        [KeyboardButton(text="🔐 Kanallar")],
        [KeyboardButton(text="📊 Statistika")],
    ],
    resize_keyboard=True
)

kino_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📥 Kino yuklash")],
        [KeyboardButton(text="🗑 Kino o‘chirish")],
        [KeyboardButton(text="🔙 Orqaga")]
    ],
    resize_keyboard=True
)

channel_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="➕ Kanal qo‘shish")],
        [KeyboardButton(text="❌ Kanal o‘chirish")],
        [KeyboardButton(text="📋 Kanal ro‘yxati")],
        [KeyboardButton(text="🔙 Orqaga")]
    ],
    resize_keyboard=True
)

# ================= STATES =================
class AddMovie(StatesGroup):
    code = State()
    video = State()

class DeleteMovie(StatesGroup):
    code = State()

class ChannelState(StatesGroup):
    add = State()
    delete = State()

# ================= ADMIN =================
def is_admin(user_id):
    return user_id in ADMINS

# ================= CHANNEL CHECK =================
async def check_subs(user_id):
    cursor = await db.execute("SELECT channel FROM channels")
    channels = await cursor.fetchall()

    for ch in channels:
        try:
            member = await bot.get_chat_member(ch[0], user_id)
            if member.status not in ["member", "administrator", "creator"]:
                return False
        except:
            return False

    return True

async def get_check_buttons():
    cursor = await db.execute("SELECT channel FROM channels")
    channels = await cursor.fetchall()

    buttons = []

    for ch in channels:
        link = f"https://t.me/{ch[0].replace('@','')}"
        buttons.append([InlineKeyboardButton(text=ch[0], url=link)])

    buttons.append([InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)

# ================= START =================
@dp.message(lambda msg: msg.text == "/start")
async def start(message: Message):
    if not await check_subs(message.from_user.id):
        await message.answer("❗ Kanalga obuna bo‘ling", reply_markup=await get_check_buttons())
        return

    await db.execute("INSERT OR IGNORE INTO users (id) VALUES (?)", (message.from_user.id,))
    await db.commit()

    await message.answer("🎬 Kino kodini yuboring...")

# ================= CHECK =================
@dp.callback_query(lambda c: c.data == "check_sub")
async def check(callback: CallbackQuery):
    if await check_subs(callback.from_user.id):
        await callback.message.delete()
        await callback.message.answer("✅ OK, endi kod yuboring")
    else:
        await callback.answer("❌ Obuna bo‘ling", show_alert=True)

# ================= ADMIN PANEL =================
@dp.message(lambda msg: msg.text == "📂 Boshqaruv")
async def admin_panel(message: Message):
    if is_admin(message.from_user.id):
        await message.answer("Admin panel", reply_markup=admin_main)

@dp.message(lambda msg: msg.text == "🎬 Kinolar")
async def kinolar(message: Message):
    if is_admin(message.from_user.id):
        await message.answer("Kinolar", reply_markup=kino_menu)

@dp.message(lambda msg: msg.text == "🔐 Kanallar")
async def kanallar(message: Message):
    if is_admin(message.from_user.id):
        await message.answer("Kanallar", reply_markup=channel_menu)

@dp.message(lambda msg: msg.text == "🔙 Orqaga")
async def back(message: Message):
    if is_admin(message.from_user.id):
        await message.answer("Menu", reply_markup=admin_main)

# ================= ADD MOVIE =================
@dp.message(lambda msg: msg.text == "📥 Kino yuklash")
async def add_movie(message: Message, state: FSMContext):
    await message.answer("Kino kodi:")
    await state.set_state(AddMovie.code)

@dp.message(AddMovie.code)
async def get_code(message: Message, state: FSMContext):
    await state.update_data(code=message.text)
    await message.answer("Video yuboring")
    await state.set_state(AddMovie.video)

@dp.message(AddMovie.video)
async def save_movie(message: Message, state: FSMContext):
    data = await state.get_data()

    await db.execute("INSERT OR REPLACE INTO movies (code, file_id) VALUES (?, ?)",
                     (data["code"], message.video.file_id))
    await db.commit()

    await message.answer("✅ Saqlandi")
    await state.clear()

# ================= DELETE MOVIE =================
@dp.message(lambda msg: msg.text == "🗑 Kino o‘chirish")
async def delete_start(message: Message, state: FSMContext):
    await message.answer("Kod yuboring:")
    await state.set_state(DeleteMovie.code)

@dp.message(DeleteMovie.code)
async def delete_movie(message: Message, state: FSMContext):
    await db.execute("DELETE FROM movies WHERE code=?", (message.text,))
    await db.commit()

    await message.answer("🗑 O‘chirildi")
    await state.clear()

# ================= CHANNEL =================
@dp.message(lambda msg: msg.text == "➕ Kanal qo‘shish")
async def add_channel(message: Message, state: FSMContext):
    await message.answer("Kanal @username:")
    await state.set_state(ChannelState.add)

@dp.message(ChannelState.add)
async def save_channel(message: Message, state: FSMContext):
    await db.execute("INSERT INTO channels (channel) VALUES (?)", (message.text,))
    await db.commit()

    await message.answer("✅ Qo‘shildi")
    await state.clear()

@dp.message(lambda msg: msg.text == "❌ Kanal o‘chirish")
async def del_channel(message: Message, state: FSMContext):
    await message.answer("Kanal yuboring:")
    await state.set_state(ChannelState.delete)

@dp.message(ChannelState.delete)
async def remove_channel(message: Message, state: FSMContext):
    await db.execute("DELETE FROM channels WHERE channel=?", (message.text,))
    await db.commit()

    await message.answer("🗑 O‘chirildi")
    await state.clear()

# ================= MAIN =================
@dp.message()
async def main_handler(message: Message):
    if not await check_subs(message.from_user.id):
        await message.answer("❗ Obuna bo‘ling", reply_markup=await get_check_buttons())
        return

    cursor = await db.execute("SELECT file_id FROM movies WHERE code=?", (message.text,))
    movie = await cursor.fetchone()

    if movie:
        await message.answer_video(movie[0])
    else:
        await message.answer("❌ Bunday kino yo‘q")

# ================= RUN =================
async def main():
    await init_db()
    print("BOT ISHLADI 🚀")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())