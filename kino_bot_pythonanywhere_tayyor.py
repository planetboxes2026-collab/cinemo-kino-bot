import telebot
import sqlite3
import time
import os
from urllib.parse import quote, urlparse
from telebot.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove
)

# ==================================================
# 1. BOT SOZLAMALARI
# ==================================================

TOKEN = "9093883519:AAFQ5Y_IH7FP5ejhzQayW0p9DhkKNbm_-Ew"
if not TOKEN or TOKEN == "YANGI_BOTFATHER_TOKENINI_SHU_YERGA_QOYING":
    raise RuntimeError("TOKEN qatoriga BotFather bergan YANGI tokenni kiriting.")

ADMIN_IDS = {7497950561}
MOVIE_CHANNEL = "@MAHFIYBOTUCHUNKANAL_3700"
SEARCH_CHANNEL = "https://t.me/cinemo_kino"
DEFAULT_CHANNELS = ["@yozilmish", "@yorituvchi"]

bot = telebot.TeleBot(TOKEN)

# ==================================================
# 2. BOT BUYRUQLARI
# ==================================================

bot.set_my_commands([
    telebot.types.BotCommand("start", "🚀 Botni ishga tushirish")
])

for admin_id in ADMIN_IDS:
    try:
        bot.set_my_commands(
            [
                telebot.types.BotCommand("start", "🚀 Botni ishga tushirish"),
                telebot.types.BotCommand("panel", "⚙️ Admin panel")
            ],
            scope=telebot.types.BotCommandScopeChat(
                chat_id=admin_id
            )
        )
    except Exception as e:
        print("Buyruqlarni sozlash xatosi:", e)


# ==================================================
# 3. ESKI KINOLAR
# ==================================================

OLD_MOVIES = {
    "101": 9, "102": 10, "103": 11, "105": 15,
    "106": 16, "107": 17, "108": 18, "109": 19,
    "110": 20, "111": 21, "112": 22, "113": 23,
    "114": 24, "115": 28, "116": 29, "117": 30,
    "118": 31, "119": 32, "120": 33, "121": 34,
    "122": 35, "123": 36, "124": 37, "125": 38,
    "126": 39, "127": 40, "128": 41, "129": 42,
    "130": 43, "131": 44, "132": 45, "133": 46,
    "134": 47, "135": 48, "136": 49, "137": 50,
    "138": 51, "139": 52, "140": 53, "141": 54,
    "142": 55, "143": 56, "144": 57, "145": 58,
    "146": 59, "147": 60, "148": 61, "149": 62,
    "150": 63, "151": 67
}

OLD_TITLES = {
    "101": "Megan 2022",
    "102": "Sotqin",
    "103": "Sovuq ombor",
    "105": "Piranyalar",
    "106": "Zlug",
    "107": "Javobsiz sevdi",
    "108": "Karatechi bola 2",
    "109": "Brams 2",
    "110": "Chol va nabira",
    "111": "Astral 1",
    "112": "Orzu tomon",
    "113": "So‘nggi oq 2026",
    "114": "Qichqiriq 6"
}

USTASI_FARANGLAR = {
    "uf1": 12,
    "uf2": 13,
    "uf3": 14
}


# ==================================================
# 4. MA'LUMOTLAR BAZASI
# ==================================================

db = sqlite3.connect(
    "kino_bot.db",
    check_same_thread=False
)
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER,
    movie_code TEXT,
    UNIQUE(user_id, movie_code)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    first_name TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS blocked_users (
    user_id INTEGER PRIMARY KEY,
    reason TEXT,
    blocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS movies (
    code TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    post_id INTEGER NOT NULL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS movie_parts (
    code TEXT NOT NULL,
    part_no INTEGER NOT NULL,
    post_id INTEGER NOT NULL,
    PRIMARY KEY(code, part_no)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS movie_stats (
    code TEXT PRIMARY KEY,
    sends INTEGER DEFAULT 0,
    shares INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS movie_views (
    code TEXT,
    user_id INTEGER,
    PRIMARY KEY(code, user_id)
)
""")

db.commit()

# Eski kinolarni faqat movies jadvali bo'sh bo'lsa import qilish
cursor.execute("SELECT COUNT(*) FROM movies")

if cursor.fetchone()[0] == 0:
    for code, post_id in OLD_MOVIES.items():
        title = OLD_TITLES.get(code, "Kino " + code)

        cursor.execute("""
            INSERT OR IGNORE INTO movies(code, title, post_id)
            VALUES (?, ?, ?)
        """, (code, title, post_id))

    db.commit()


# ==================================================
# 5. UMUMIY YORDAMCHI FUNKSIYALAR
# ==================================================

def is_admin(user_id):
    return user_id in ADMIN_IDS


def get_setting(key, default=""):
    cursor.execute(
        "SELECT value FROM settings WHERE key=?",
        (key,)
    )
    row = cursor.fetchone()
    return row[0] if row else default


def set_setting(key, value):
    cursor.execute("""
        INSERT OR REPLACE INTO settings(key, value)
        VALUES (?, ?)
    """, (key, str(value)))
    db.commit()


if not get_setting("channels"):
    set_setting("channels", ",".join(DEFAULT_CHANNELS))


def get_channels():
    return [
        item.strip()
        for item in get_setting(
            "channels",
            ",".join(DEFAULT_CHANNELS)
        ).split(",")
        if item.strip()
    ]


def get_movies():
    cursor.execute(
        "SELECT code, title, post_id FROM movies"
    )

    return {
        row[0]: {
            "title": row[1],
            "post_id": row[2]
        }
        for row in cursor.fetchall()
    }


def register_user(user):
    cursor.execute("""
        INSERT OR REPLACE INTO users(user_id, first_name)
        VALUES (?, ?)
    """, (
        user.id,
        user.first_name or "Foydalanuvchi"
    ))
    db.commit()


def is_block_error(error):
    error_text = str(error).lower()

    markers = (
        "bot was blocked by the user",
        "bot is blocked by the user",
        "user is deactivated",
        "bot can't initiate conversation",
        "bot cannot initiate conversation"
    )

    return any(marker in error_text for marker in markers)


def mark_blocked_user(user_id, error):
    if is_block_error(error):
        cursor.execute("""
            INSERT OR REPLACE INTO blocked_users(
                user_id, reason, blocked_at
            )
            VALUES (?, ?, CURRENT_TIMESTAMP)
        """, (user_id, str(error)[:500]))

        db.commit()
        return True

    return False


def remove_old_keyboard(chat_id):
    # Doimiy pastki menyu ishlatiladi.
    # Alohida "Menyu yangilandi" xabari yuborilmaydi.
    return


def parse_movie_post_link(link):
    try:
        parsed = urlparse(link.strip())

        if parsed.scheme not in ("http", "https"):
            return None

        host = (parsed.netloc or "").lower()

        if host not in (
            "t.me",
            "www.t.me",
            "telegram.me",
            "www.telegram.me"
        ):
            return None

        parts = [
            part for part in parsed.path.split("/")
            if part
        ]

        # Ommaviy kanal havolasi
        if len(parts) >= 2 and parts[0] != "c":
            channel_username = parts[0].lstrip("@")
            configured_username = MOVIE_CHANNEL.lstrip("@")

            if channel_username.lower() != configured_username.lower():
                return None

            if not parts[-1].isdigit():
                return None

            return int(parts[-1])

        # Yopiq kanal havolasi
        if len(parts) == 3 and parts[0] == "c":
            internal_id = parts[1]
            message_id = parts[2]

            if not internal_id.isdigit() or not message_id.isdigit():
                return None

            channel = bot.get_chat(MOVIE_CHANNEL)
            expected_id = str(channel.id).replace("-100", "", 1)

            if internal_id != expected_id:
                return None

            return int(message_id)

        return None

    except Exception as e:
        print("Post havolasini tekshirish xatosi:", e)
        return None


# ==================================================
# 6. SAQLANGAN KINOLAR
# ==================================================

def is_favorite(user_id, code):
    cursor.execute(
        "SELECT 1 FROM favorites WHERE user_id=? AND movie_code=?",
        (user_id, code)
    )
    return cursor.fetchone() is not None


def toggle_favorite(user_id, code):
    if is_favorite(user_id, code):
        cursor.execute(
            "DELETE FROM favorites WHERE user_id=? AND movie_code=?",
            (user_id, code)
        )
        db.commit()
        return False

    cursor.execute(
        "INSERT OR IGNORE INTO favorites(user_id, movie_code) VALUES (?, ?)",
        (user_id, code)
    )
    db.commit()
    return True


def show_saved_movies(chat_id, user_id):
    cursor.execute("""
        SELECT movie_code
        FROM favorites
        WHERE user_id=?
        ORDER BY rowid DESC
    """, (user_id,))

    saved_movies = cursor.fetchall()

    if not saved_movies:
        bot.send_message(
            chat_id,
            "📁 Hozircha saqlangan kinolaringiz yo'q.",
            reply_markup=main_menu(user_id)
        )
        return

    all_movies = get_movies()
    keyboard = InlineKeyboardMarkup()

    for (code,) in saved_movies:
        title = all_movies.get(
            code, {}
        ).get("title", "Kino " + code)

        keyboard.add(
            InlineKeyboardButton(
                "🎬 " + title,
                callback_data=f"favmovie:{code}",
                style="primary"
            )
        )

    bot.send_message(
        chat_id,
        "📁 Saqlangan kinolaringiz:",
        reply_markup=keyboard
    )


# ==================================================
# 7. KINO STATISTIKASI
# ==================================================

def record_movie_send(code, user_id):
    cursor.execute("""
        INSERT OR IGNORE INTO movie_stats(code, sends, shares)
        VALUES (?, 0, 0)
    """, (code,))

    cursor.execute("""
        UPDATE movie_stats
        SET sends = sends + 1
        WHERE code=?
    """, (code,))

    cursor.execute("""
        INSERT OR IGNORE INTO movie_views(code, user_id)
        VALUES (?, ?)
    """, (code, user_id))

    db.commit()


def get_movie_statistics(code):
    cursor.execute("""
        SELECT sends, shares
        FROM movie_stats
        WHERE code=?
    """, (code,))

    row = cursor.fetchone()
    sends, shares = row if row else (0, 0)

    cursor.execute("""
        SELECT COUNT(*)
        FROM movie_views
        WHERE code=?
    """, (code,))

    unique_users = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM favorites
        WHERE movie_code=?
    """, (code,))

    favorites = cursor.fetchone()[0]

    return {
        "sends": sends,
        "unique_users": unique_users,
        "favorites": favorites,
        "shares": shares
    }


def send_movie_statistics(chat_id, code):
    all_movies = get_movies()

    if code not in all_movies:
        bot.send_message(
            chat_id,
            "❌ Bunday kino kodi topilmadi."
        )
        return

    stats = get_movie_statistics(code)

    bot.send_message(
        chat_id,
        f"🎬 KINO STATISTIKASI\n\n"
        f"🎞 Kino: {all_movies[code]['title']}\n"
        f"🔢 Kodi: {code}\n\n"
        f"📤 Jami yuborilgan: {stats['sends']} ta\n"
        f"👥 Alohida foydalanuvchilar: {stats['unique_users']} ta\n"
        f"📁 Saqlanganlar soni: {stats['favorites']} ta\n"
        f"📩 Ulashish hisoblagichi: {stats['shares']} marta\n\n"
        "ℹ️ Yuborilganlar soni videoni oxirigacha ko'rganlar soni emas."
    )


# ==================================================
# 8. MAJBURIY OBUNA
# ==================================================

def subscription_enabled():
    return get_setting("subscription", "0") == "1"


def check_subscription(user_id):
    if not subscription_enabled() or is_admin(user_id):
        return True

    for channel in get_channels():
        try:
            member = bot.get_chat_member(channel, user_id)

            if member.status in ("left", "kicked"):
                return False

        except Exception as e:
            print("Obuna tekshirish xatosi:", e)
            return False

    return True


def subscription_keyboard():
    keyboard = InlineKeyboardMarkup()

    for i, channel in enumerate(get_channels(), 1):
        username = channel.lstrip("@")

        keyboard.add(
            InlineKeyboardButton(
                f"📢 {i}-kanalga obuna bo'lish",
                url=f"https://t.me/{username}",
                style="primary"
            )
        )

    keyboard.add(
        InlineKeyboardButton(
            "✅ Obunani tekshirish",
            callback_data="check_sub",
            style="primary"
        )
    )

    return keyboard


def ask_subscription(chat_id):
    bot.send_message(
        chat_id,
        "🔒 Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:",
        reply_markup=subscription_keyboard()
    )


# ==================================================
# 9. ASOSIY MENYU — PASTKI DOIMIY TUGMALAR
# ==================================================

def main_menu(user_id=None):
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)

    keyboard.row(
        KeyboardButton("🔎 Kino qidirish")
    )

    keyboard.row(
        KeyboardButton("📁 Saqlanganlar"),
        KeyboardButton("ℹ️ Yordam")
    )

    if user_id and is_admin(user_id):
        keyboard.row(
            KeyboardButton("⚙️ ADMIN PANEL")
        )

    return keyboard


def show_main_menu(chat_id, user_id):
    bot.send_message(
        chat_id,
        "🏠 ASOSIY MENYU",
        reply_markup=main_menu(user_id)
    )


# ==================================================
# 10. ADMIN MENYUSI
# ==================================================

def admin_menu():
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)

    keyboard.row(
        KeyboardButton("➕ Kino qo'shish"),
        KeyboardButton("✏️ Kino nomini tahrirlash")
    )

    keyboard.row(
        KeyboardButton("🎞 Qismlik kinolar")
    )

    keyboard.row(
        KeyboardButton("🗑 Kino o'chirish")
    )

    keyboard.row(
        KeyboardButton("📊 Statistika"),
        KeyboardButton("🎬 Kino statistikasi")
    )

    keyboard.row(
        KeyboardButton("📢 Xabar yuborish")
    )

    keyboard.row(
        KeyboardButton("⚙️ Sozlamalar")
    )

    keyboard.row(
        KeyboardButton("⬅️ Asosiy menyu")
    )

    return keyboard


def settings_menu():
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True)

    keyboard.row(
        KeyboardButton("🔐 Obunani yoqish/o'chirish")
    )

    keyboard.row(
        KeyboardButton("📢 Kanallarni o'zgartirish")
    )

    keyboard.row(
        KeyboardButton("⬅️ Admin panel")
    )

    return keyboard


def show_admin_panel(chat_id):
    bot.send_message(
        chat_id,
        "⚙️ ADMIN PANEL\n\nKerakli bo'limni tanlang:",
        reply_markup=admin_menu()
    )


def show_settings(chat_id):
    status = (
        "🟢 YOQILGAN"
        if subscription_enabled()
        else "🔴 O'CHIRILGAN"
    )

    channels = "\n".join(get_channels())

    bot.send_message(
        chat_id,
        f"⚙️ SOZLAMALAR\n\n"
        f"Majburiy obuna: {status}\n\n"
        f"Kanallar:\n{channels}",
        reply_markup=settings_menu()
    )


# ==================================================
# 11. KINO OSTIDAGI TUGMALAR
# ==================================================

def get_movie_parts(code):
    cursor.execute(
        "SELECT part_no, post_id FROM movie_parts WHERE code=? ORDER BY part_no",
        (code,)
    )
    return [{"part_no": row[0], "post_id": row[1]} for row in cursor.fetchall()]


def movie_keyboard(code, user_id, part_index=0):
    keyboard = InlineKeyboardMarkup(row_width=2)
    saved = is_favorite(user_id, code)

    share_url = (
        "https://t.me/share/url?url="
        + quote(
            f"https://t.me/{bot.get_me().username}?start=movie_{code}",
            safe=""
        )
    )

    keyboard.row(
        InlineKeyboardButton("📤 Filmni ulashish", url=share_url)
    )
    keyboard.row(
        InlineKeyboardButton("🎞 Ko'proq filmlar", url=SEARCH_CHANNEL),
        InlineKeyboardButton(
            "♡ Saqlangan" if saved else "♡ Saqlab qo'yish",
            callback_data=f"fav:{code}:{part_index}",
            style="danger"
        )
    )

    parts = get_movie_parts(code)
    if parts and part_index + 1 < len(parts):
        next_part = part_index + 2
        keyboard.row(
            InlineKeyboardButton(
                f"▶️ {next_part}-qism",
                callback_data=f"part:{code}:{next_part}"
            )
        )

    return keyboard


def send_movie(chat_id, user_id, code):
    all_movies = get_movies()

    if code not in all_movies:
        bot.send_message(chat_id, "❌ Bunday kino kodi topilmadi.")
        return

    try:
        parts = get_movie_parts(code)
        first_post_id = parts[0]["post_id"] if parts else all_movies[code]["post_id"]
        bot.copy_message(
            chat_id=chat_id,
            from_chat_id=MOVIE_CHANNEL,
            message_id=first_post_id,
            reply_markup=movie_keyboard(code, user_id, 0)
        )
        record_movie_send(code, user_id)
    except Exception as e:
        print("Kino yuborish xatosi:", e)
        if mark_blocked_user(user_id, e):
            return
        bot.send_message(
            chat_id,
            "❌ Kino yuborilmadi. Kanal va post ID raqamlarini tekshiring."
        )


# 13. ADMIN HOLATLARI
# ==================================================

admin_states = {}


def admin_prompt(message, state, prompt_text):
    admin_states[message.from_user.id] = {
        "state": state
    }

    bot.send_message(
        message.chat.id,
        prompt_text
    )


# ==================================================
# 14. /START
# ==================================================

@bot.message_handler(commands=["start"])
def start(message):
    user_id = message.from_user.id
    register_user(message.from_user)
    admin_states.pop(user_id, None)

    if not check_subscription(user_id):
        ask_subscription(message.chat.id)
        return

    parts = message.text.split(maxsplit=1)

    if len(parts) > 1 and parts[1].startswith("movie_"):
        code = parts[1].replace("movie_", "", 1)
        send_movie(message.chat.id, user_id, code)
        return

    user = message.from_user.first_name or "foydalanuvchi"

    bot.send_message(
        message.chat.id,
        f"👋🏻 Assalomu alaykum! {user}\n\n"
        "🎬 Kino topish uchun «Kino qidirish» tugmasini bosing.\n\n"
        "📁 Kinolarni Saqlanganlar bo'limiga qo'shib, istalgan vaqtda ko'rishingiz mumkin.",
        reply_markup=main_menu(user_id)
    )


# ==================================================
# 15. /PANEL - FAQAT ADMIN
# ==================================================

@bot.message_handler(commands=["panel"])
def admin_panel_command(message):
    user_id = message.from_user.id

    if not is_admin(user_id):
        bot.reply_to(
            message,
            "⛔ Sizda admin panelga kirish huquqi yo'q."
        )
        return

    admin_states.pop(user_id, None)

    show_admin_panel(message.chat.id)


# ==================================================
# 16. /CANCEL
# ==================================================

@bot.message_handler(commands=["cancel"])
def cancel(message):
    admin_states.pop(message.from_user.id, None)

    bot.send_message(
        message.chat.id,
        "❌ Amal bekor qilindi."
    )

    show_main_menu(
        message.chat.id,
        message.from_user.id
    )


# ==================================================
# 17. ASOSIY MENYU CALLBACKLARI
# ==================================================

@bot.callback_query_handler(
    func=lambda call: call.data.startswith("menu:")
)
def menu_callback(call):
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    action = call.data.split(":", 1)[1]

    bot.answer_callback_query(call.id)

    if not check_subscription(user_id):
        ask_subscription(chat_id)
        return

    if action == "search":
        keyboard = InlineKeyboardMarkup()

        keyboard.add(
            InlineKeyboardButton(
                "🎬 Kinolar kodlarini ko'rish",
                url=SEARCH_CHANNEL,
                style="primary"
            )
        )

        bot.send_message(
            chat_id,
            "🎬 Kino kodlarini ko'rish uchun tugmani bosing:",
            reply_markup=keyboard
        )

    elif action == "saved":
        show_saved_movies(chat_id, user_id)

    elif action == "help":
        bot.send_message(
            chat_id,
            "👋🏻 YORDAM\n\n"
            "🔎 Kino qidirish tugmasi orqali kino kodlarini toping.\n"
            "🎬 Kino kodini botga yuboring.\n"
            "📁 Saqlanganlar bo'limida saqlagan kinolaringizni ko'ring.\n\n"
            "📢 Kanal: @cinemo_kino\n"
            "👨🏻‍💻 Murojaat: @azbkvc",
            reply_markup=main_menu(user_id)
        )

    elif action == "admin":
        if not is_admin(user_id):
            bot.send_message(
                chat_id,
                "⛔ Sizda admin panelga kirish huquqi yo'q."
            )
            return

        admin_states.pop(user_id, None)
        show_admin_panel(chat_id)


# ==================================================
# 18. OBUNA TEKSHIRISH CALLBACK
# ==================================================

@bot.callback_query_handler(
    func=lambda call: call.data == "check_sub"
)
def check_sub_callback(call):
    if check_subscription(call.from_user.id):
        bot.answer_callback_query(
            call.id,
            "✅ Obuna tasdiqlandi!"
        )

        show_main_menu(
            call.message.chat.id,
            call.from_user.id
        )
    else:
        bot.answer_callback_query(
            call.id,
            "❌ Hali barcha kanallarga obuna bo'lmagansiz.",
            show_alert=True
        )


# ==================================================
# QISMLI KINO — KEYINGI QISM CALLBACK
# ==================================================

@bot.callback_query_handler(
    func=lambda call: call.data.startswith("part:")
)
def movie_part_callback(call):
    try:
        _, code, part_text = call.data.split(":", 2)
        part_no = int(part_text)
    except (ValueError, TypeError):
        bot.answer_callback_query(call.id, "Qism ma'lumoti noto'g'ri.", show_alert=True)
        return

    if not check_subscription(call.from_user.id):
        bot.answer_callback_query(call.id)
        ask_subscription(call.message.chat.id)
        return

    cursor.execute(
        "SELECT post_id FROM movie_parts WHERE code=? AND part_no=?",
        (code, part_no)
    )
    row = cursor.fetchone()
    if not row:
        bot.answer_callback_query(call.id, "Bu qism topilmadi.", show_alert=True)
        return

    try:
        bot.copy_message(
            chat_id=call.message.chat.id,
            from_chat_id=MOVIE_CHANNEL,
            message_id=row[0],
            reply_markup=movie_keyboard(code, call.from_user.id, part_no - 1)
        )
        record_movie_send(code, call.from_user.id)
        bot.answer_callback_query(call.id, f"{part_no}-qism yuborildi.")
    except Exception as e:
        print("Qism yuborish xatosi:", e)
        bot.answer_callback_query(call.id, "Qism yuborilmadi.", show_alert=True)


# ==================================================
# 19. SAQLASH CALLBACK
# ==================================================

@bot.callback_query_handler(
    func=lambda call: call.data.startswith("fav:")
)
def favorite_callback(call):
    callback_parts = call.data.split(":")
    code = callback_parts[1]
    try:
        part_index = int(callback_parts[2]) if len(callback_parts) > 2 else 0
    except ValueError:
        part_index = 0

    if code not in get_movies():
        bot.answer_callback_query(
            call.id,
            "Kino topilmadi.",
            show_alert=True
        )
        return

    saved = toggle_favorite(
        call.from_user.id,
        code
    )

    try:
        bot.edit_message_reply_markup(
            call.message.chat.id,
            call.message.message_id,
            reply_markup=movie_keyboard(
                code,
                call.from_user.id,
                part_index
            )
        )
    except Exception as e:
        print("Tugmani yangilash xatosi:", e)

    bot.answer_callback_query(
        call.id,
        "📁 Saqlanganlarga qo'shildi!"
        if saved
        else "Saqlanganlardan olib tashlandi!"
    )


# ==================================================
# 20. SAQLANGAN KINONI OCHISH
# ==================================================

@bot.callback_query_handler(
    func=lambda call: call.data.startswith("favmovie:")
)
def favorite_movie_open(call):
    code = call.data.split(":", 1)[1]

    bot.answer_callback_query(call.id)

    if not check_subscription(call.from_user.id):
        ask_subscription(call.message.chat.id)
        return

    send_movie(
        call.message.chat.id,
        call.from_user.id,
        code
    )


# ==================================================
# 21. USTASI FARANGLAR QISMLARI
# ==================================================

@bot.callback_query_handler(
    func=lambda call: call.data in USTASI_FARANGLAR
)
def ustasi_faranglar(call):
    try:
        bot.copy_message(
            chat_id=call.message.chat.id,
            from_chat_id=MOVIE_CHANNEL,
            message_id=USTASI_FARANGLAR[call.data]
        )

        bot.answer_callback_query(call.id)

    except Exception as e:
        print("Qism yuborish xatosi:", e)

        bot.answer_callback_query(
            call.id,
            "❌ Qism yuborilmadi.",
            show_alert=True
        )


# ==================================================
# 22. ASOSIY XABARLAR
# ==================================================

@bot.message_handler(
    content_types=["text", "video", "photo"]
)
def messages(message):

    user_id = message.from_user.id
    chat_id = message.chat.id

    register_user(message.from_user)

    if message.content_type == "text":
        text = message.text.strip()
    else:
        text = ""

    # ----------------------------------------------
    # ASOSIY MENYU TUGMALARI
    # ----------------------------------------------

    old_search_buttons = {
        "🔎 Kino qidirish",
        "🔎 𝗞𝗶𝗻𝗼 𝗾𝗶𝗱𝗶𝗿𝗶𝘀𝗵"
    }

    old_help_buttons = {
        "ℹ️ Yordam",
        "ℹ️ 𝗬𝗼𝗿𝗱𝗮𝗺"
    }

    old_saved_buttons = {
        "⭐ Sevimlilar",
        "Sevimlilar",
        "📁 Saqlanganlar",
        "Saqlanganlar"
    }

    if text in old_search_buttons:
        keyboard = InlineKeyboardMarkup()

        keyboard.add(
            InlineKeyboardButton(
                "🎬 Kinolar kodlarini ko'rish",
                url=SEARCH_CHANNEL,
                style="primary"
            )
        )

        bot.send_message(
            chat_id,
            "🎬 Kino kodlarini ko'rish uchun tugmani bosing:",
            reply_markup=keyboard
        )
        return

    if text in old_help_buttons:
        bot.send_message(
            chat_id,
            "👋🏻 YORDAM\n\n"
            "Kino kodini botga yuboring — bot kinoni topib beradi.",
            reply_markup=main_menu(user_id)
        )
        return

    if text in old_saved_buttons:
        if not check_subscription(user_id):
            ask_subscription(chat_id)
            return

        show_saved_movies(chat_id, user_id)
        return

    if text == "⚙️ ADMIN PANEL":
        if is_admin(user_id):
            admin_states.pop(user_id, None)
            show_admin_panel(chat_id)
        else:
            bot.send_message(
                chat_id,
                "⛔ Sizda admin panelga kirish huquqi yo'q."
            )
        return

    # Buyruqlar kino kodi deb tekshirilmaydi.
    if text.startswith("/"):
        return

    # ----------------------------------------------
    # ADMIN TUGMALARI
    # ----------------------------------------------

    admin_buttons = {
        "➕ Kino qo'shish",
        "🎞 Qismlik kinolar",
        "✏️ Kino nomini tahrirlash",
        "🗑 Kino o'chirish",
        "📊 Statistika",
        "🎬 Kino statistikasi",
        "📢 Xabar yuborish",
        "⚙️ Sozlamalar",
        "⬅️ Admin panel",
        "⬅️ Asosiy menyu",
        "🔐 Obunani yoqish/o'chirish",
        "📢 Kanallarni o'zgartirish"
    }

    if is_admin(user_id) and text in admin_buttons:
        admin_states.pop(user_id, None)

    state_data = admin_states.get(user_id)
    state = state_data["state"] if state_data else None

    # ==============================================
    # QISMLI KINO QO'SHISH — NOM, QISM SONI, KOD, LINKLAR
    # ==============================================

    if is_admin(user_id) and state == "add_parts_title":
        if message.content_type != "text" or not text:
            bot.send_message(chat_id, "Kino nomini matn bilan kiriting.")
            return
        admin_states[user_id] = {"state": "add_parts_count", "title": text}
        bot.send_message(chat_id, "🎞 Kino nechta qismdan iborat? (2–30)")
        return

    if is_admin(user_id) and state == "add_parts_count":
        if message.content_type != "text" or not text.isdigit():
            bot.send_message(chat_id, "Qismlar sonini raqam bilan kiriting (2–30).")
            return
        count = int(text)
        if not 2 <= count <= 30:
            bot.send_message(chat_id, "Qismlar soni 2 dan 30 gacha bo'lishi kerak.")
            return
        admin_states[user_id] = {
            "state": "add_parts_code",
            "title": state_data["title"],
            "count": count
        }
        bot.send_message(chat_id, "🔢 Kino kodini kiriting:")
        return

    if is_admin(user_id) and state == "add_parts_code":
        if message.content_type != "text" or not text.isdigit():
            bot.send_message(chat_id, "Kino kodi faqat raqamlardan iborat bo'lsin.")
            return
        if text == "104" or text in get_movies():
            bot.send_message(chat_id, "❌ Bu kino kodi band. Boshqa kod kiriting.")
            return
        admin_states[user_id] = {
            "state": "add_parts_link",
            "title": state_data["title"],
            "count": state_data["count"],
            "code": text,
            "current_part": 1,
            "post_ids": []
        }
        bot.send_message(
            chat_id,
            f"🔗 {state_data['title']} — 1/{state_data['count']}-qism kanal post havolasini yuboring.\n"
            "/cancel — bekor qilish"
        )
        return

    if is_admin(user_id) and state == "add_parts_link":
        if message.content_type != "text":
            bot.send_message(chat_id, "Kanal postining havolasini yuboring.")
            return
        post_id = parse_movie_post_link(text)
        if post_id is None:
            bot.send_message(chat_id, "❌ Havola noto'g'ri. Kino kanalidagi post havolasini qayta yuboring.")
            return

        try:
            test_copy = bot.copy_message(
                chat_id=chat_id,
                from_chat_id=MOVIE_CHANNEL,
                message_id=post_id
            )
            try:
                bot.delete_message(chat_id, test_copy.message_id)
            except Exception:
                pass
        except Exception as e:
            print("Qism postini tekshirish xatosi:", e)
            bot.send_message(
                chat_id,
                "❌ Bu postni kanalдан olishning iloji bo'lmadi. Havolani va botning kanal adminligini tekshiring."
            )
            return

        post_ids = state_data["post_ids"] + [post_id]
        current_part = state_data["current_part"]
        total_parts = state_data["count"]

        if current_part < total_parts:
            next_part = current_part + 1
            admin_states[user_id] = {
                **state_data,
                "current_part": next_part,
                "post_ids": post_ids
            }
            bot.send_message(
                chat_id,
                f"✅ {current_part}-qism qabul qilindi.\n"
                f"🔗 Endi {next_part}/{total_parts}-qism havolasini yuboring."
            )
            return

        code = state_data["code"]
        title = state_data["title"]
        try:
            cursor.execute(
                "INSERT INTO movies(code, title, post_id) VALUES (?, ?, ?)",
                (code, title, post_ids[0])
            )
            for part_no, part_post_id in enumerate(post_ids, start=1):
                cursor.execute(
                    "INSERT INTO movie_parts(code, part_no, post_id) VALUES (?, ?, ?)",
                    (code, part_no, part_post_id)
                )
            db.commit()
            admin_states.pop(user_id, None)
            bot.send_message(
                chat_id,
                f"✅ QISMLI KINO QO'SHILDI!\n\n"
                f"🎬 Nomi: {title}\n"
                f"🔢 Kodi: {code}\n"
                f"🎞 Qismlar: {total_parts}\n\n"
                "Endi foydalanuvchilar kino kodini yuborib, qismlarni ketma-ket olishi mumkin.",
                reply_markup=admin_menu()
            )
        except Exception as e:
            db.rollback()
            print("Qismli kino bazaga yozish xatosi:", e)
            bot.send_message(chat_id, "❌ Kino bazaga saqlanmadi. Qayta urinib ko'ring.")
        return


    # ==============================================
    # YANGI KINO KODI
    # ==============================================

    if is_admin(user_id) and state == "add_code":

        if message.content_type != "text":
            bot.send_message(
                chat_id,
                "Yangi kino kodini yozing."
            )
            return

        code = text

        if not code.isdigit():
            bot.send_message(
                chat_id,
                "❌ Kod faqat raqamlardan iborat bo'lishi kerak."
            )
            return

        if code == "104":
            bot.send_message(
                chat_id,
                "❌ 104-kod band. Boshqa kod yozing."
            )
            return

        if code in get_movies():
            bot.send_message(
                chat_id,
                "❌ Bu kino kodi band. Boshqa kod yozing."
            )
            return

        admin_states[user_id] = {
            "state": "add_title",
            "code": code
        }

        bot.send_message(
            chat_id,
            "🎬 Kinoga nom bering:"
        )
        return

    # ==============================================
    # YANGI KINO NOMI
    # ==============================================

    if is_admin(user_id) and state == "add_title":

        if message.content_type != "text":
            bot.send_message(
                chat_id,
                "Kino nomini matn ko'rinishida yuboring."
            )
            return

        title = text

        if not title:
            bot.send_message(
                chat_id,
                "Kino nomini kiriting."
            )
            return

        admin_states[user_id] = {
            "state": "add_post_link",
            "code": state_data["code"],
            "title": title
        }

        bot.send_message(
            chat_id,
            "🔗 Kino joylangan postning havolasini yuboring:"
        )
        return

    # ==============================================
    # KINO POST HAVOLASI
    # ==============================================

    if is_admin(user_id) and state == "add_post_link":

        if message.content_type != "text":
            bot.send_message(
                chat_id,
                "Post havolasini yuboring."
            )
            return

        code = state_data["code"]
        title = state_data["title"]
        post_id = parse_movie_post_link(text)

        if post_id is None:
            bot.send_message(
                chat_id,
                "❌ Havola noto'g'ri yoki kino kanaliga tegishli emas. Qayta yuboring."
            )
            return

        try:
            # Post mavjudligini tekshirish
            test_copy = bot.copy_message(
                chat_id=chat_id,
                from_chat_id=MOVIE_CHANNEL,
                message_id=post_id
            )

            # Tekshiruv uchun yuborilgan nusxani o'chirish
            try:
                bot.delete_message(
                    chat_id,
                    test_copy.message_id
                )
            except Exception:
                pass

            cursor.execute("""
                INSERT INTO movies(code, title, post_id)
                VALUES (?, ?, ?)
            """, (code, title, post_id))

            db.commit()
            admin_states.pop(user_id, None)

            bot.send_message(
                chat_id,
                f"✅ KINO MUVAFFAQIYATLI QO'SHILDI!\n\n"
                f"🎬 Nomi: {title}\n"
                f"🔢 Kodi: {code}\n"
                f"🆔 Post ID: {post_id}\n\n"
                "Endi foydalanuvchilar kino kodini yuborib, kinoni olishlari mumkin.",
                reply_markup=admin_menu()
            )

        except Exception as e:
            print("Kino qo'shish xatosi:", e)

            bot.send_message(
                chat_id,
                "❌ Postni tekshirish yoki bazaga saqlashda xatolik. "
                "Havolani va botning kanal adminligini tekshiring."
            )

        return

    # ==============================================
    # KINO NOMINI TAHRIRLASH
    # ==============================================

    if is_admin(user_id) and state == "edit_movie_title_code":

        if message.content_type != "text":
            bot.send_message(
                chat_id,
                "Kino kodini yozing."
            )
            return

        code = text
        all_movies = get_movies()

        if code not in all_movies:
            bot.send_message(
                chat_id,
                "❌ Bunday kino kodi topilmadi. Qayta yuboring."
            )
            return

        admin_states[user_id] = {
            "state": "edit_movie_title_new",
            "code": code
        }

        bot.send_message(
            chat_id,
            f"🎬 Kino topildi!\n\n"
            f"🔢 Kodi: {code}\n"
            f"📛 Hozirgi nomi: {all_movies[code]['title']}\n\n"
            "✏️ Yangi kino nomini yozing:"
        )
        return

    if is_admin(user_id) and state == "edit_movie_title_new":

        if message.content_type != "text":
            bot.send_message(
                chat_id,
                "Yangi kino nomini yozing."
            )
            return

        code = state_data["code"]
        new_title = text

        if not new_title:
            bot.send_message(
                chat_id,
                "❌ Kino nomi bo'sh bo'lmasligi kerak."
            )
            return

        cursor.execute(
            "UPDATE movies SET title=? WHERE code=?",
            (new_title, code)
        )

        db.commit()
        admin_states.pop(user_id, None)

        bot.send_message(
            chat_id,
            f"✅ KINO NOMI YANGILANDI!\n\n"
            f"🔢 Kino kodi: {code}\n"
            f"🎬 Yangi nomi: {new_title}",
            reply_markup=admin_menu()
        )
        return

    # ==============================================
    # KINO O'CHIRISH
    # ==============================================

    if is_admin(user_id) and state == "delete_movie":

        if message.content_type != "text":
            bot.send_message(
                chat_id,
                "Kino kodini yuboring."
            )
            return

        code = text

        if code not in get_movies():
            bot.send_message(
                chat_id,
                "❌ Bunday kino kodi topilmadi."
            )
            return

        cursor.execute(
            "DELETE FROM movie_parts WHERE code=?",
            (code,)
        )
        cursor.execute(
            "DELETE FROM movies WHERE code=?",
            (code,)
        )
        cursor.execute(
            "DELETE FROM favorites WHERE movie_code=?",
            (code,)
        )
        cursor.execute(
            "DELETE FROM movie_stats WHERE code=?",
            (code,)
        )
        cursor.execute(
            "DELETE FROM movie_views WHERE code=?",
            (code,)
        )

        db.commit()
        admin_states.pop(user_id, None)

        bot.send_message(
            chat_id,
            f"🗑 {code}-kodli kino bazadan o'chirildi.",
            reply_markup=admin_menu()
        )
        return

    # ==============================================
    # KANALLARNI O'ZGARTIRISH
    # ==============================================

    if is_admin(user_id) and state == "edit_channels":

        if message.content_type != "text":
            bot.send_message(
                chat_id,
                "Kanal username'larini yuboring."
            )
            return

        channels = [
            item.strip()
            for item in text.split(",")
            if item.strip()
        ]

        if not channels:
            bot.send_message(
                chat_id,
                "Kamida bitta kanal kiriting."
            )
            return

        set_setting("channels", ",".join(channels))
        admin_states.pop(user_id, None)

        bot.send_message(
            chat_id,
            "✅ Kanallar yangilandi.",
            reply_markup=settings_menu()
        )
        return

    # ==============================================
    # XABAR TARQATISH
    # ==============================================

    if is_admin(user_id) and state == "broadcast":

        admin_states.pop(user_id, None)

        cursor.execute("SELECT user_id FROM users")
        user_rows = cursor.fetchall()

        sent = 0
        failed = 0

        bot.send_message(
            chat_id,
            "📢 Xabar yuborish boshlandi..."
        )

        for row in user_rows:
            target_id = row[0]

            try:
                bot.copy_message(
                    chat_id=target_id,
                    from_chat_id=chat_id,
                    message_id=message.message_id
                )

                sent += 1

            except Exception as e:
                failed += 1
                mark_blocked_user(target_id, e)

            time.sleep(0.05)

        bot.send_message(
            chat_id,
            f"✅ Tarqatish tugadi.\n\n"
            f"📨 Yuborildi: {sent}\n"
            f"❌ Yuborilmadi: {failed}",
            reply_markup=admin_menu()
        )
        return

    # ==============================================
    # KINO STATISTIKASI
    # ==============================================

    if is_admin(user_id) and state == "movie_statistics":

        if message.content_type != "text":
            bot.send_message(
                chat_id,
                "Kino kodini yuboring."
            )
            return

        code = text
        admin_states.pop(user_id, None)

        send_movie_statistics(chat_id, code)
        return

    # ==============================================
    # OBUNA TEKSHIRISH
    # ==============================================

    if not check_subscription(user_id):
        ask_subscription(chat_id)
        return

    if message.content_type != "text":
        return

    # ==============================================
    # ADMIN PANEL NAVIGATSIYASI
    # ==============================================

    if text == "⬅️ Asosiy menyu":
        show_main_menu(chat_id, user_id)
        return

    if text == "⬅️ Admin panel" and is_admin(user_id):
        show_admin_panel(chat_id)
        return

    # ==============================================
    # SOZLAMALAR
    # ==============================================

    if text == "⚙️ Sozlamalar" and is_admin(user_id):
        show_settings(chat_id)
        return

    if text == "🔐 Obunani yoqish/o'chirish" and is_admin(user_id):

        new_value = "0" if subscription_enabled() else "1"
        set_setting("subscription", new_value)

        status = "YOQILDI" if new_value == "1" else "O'CHIRILDI"

        bot.send_message(
            chat_id,
            f"✅ Majburiy obuna {status}.",
            reply_markup=settings_menu()
        )
        return

    if text == "📢 Kanallarni o'zgartirish" and is_admin(user_id):

        admin_prompt(
            message,
            "edit_channels",
            "Kanal username'larini vergul bilan ajratib yuboring.\n\n"
            "Masalan: @yozilmish,@yorituvchi\n\n"
            "/cancel — bekor qilish"
        )
        return

    # ==============================================
    # ADMIN PANEL AMALLARI
    # ==============================================

    if is_admin(user_id):

        if text == "🎞 Qismlik kinolar":
            admin_prompt(
                message,
                "add_parts_title",
                "🎬 Qismlik kino nomini kiriting:\n/cancel — bekor qilish"
            )
            return

        if text == "➕ Kino qo'shish":
            admin_prompt(
                message,
                "add_code",
                "🔢 Yangi kino kodini yozing:\n/cancel — bekor qilish"
            )
            return

        if text == "✏️ Kino nomini tahrirlash":
            admin_prompt(
                message,
                "edit_movie_title_code",
                "🔢 Nomini tahrirlamoqchi bo'lgan kino kodini yozing:\n/cancel — bekor qilish"
            )
            return

        if text == "🗑 Kino o'chirish":
            admin_prompt(
                message,
                "delete_movie",
                "O'chirmoqchi bo'lgan kino kodini yuboring.\n/cancel — bekor qilish"
            )
            return

        if text == "📊 Statistika":
            cursor.execute("SELECT COUNT(*) FROM users")
            users_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM movies")
            movies_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM favorites")
            saved_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM blocked_users")
            blocked_count = cursor.fetchone()[0]

            active_count = max(
                users_count - blocked_count,
                0
            )

            bot.send_message(
                chat_id,
                "📊 BOT STATISTIKASI\n\n"
                f"👥 Jami foydalanuvchilar: {users_count}\n"
                f"🟢 Faol foydalanuvchilar: {active_count}\n"
                f"🚫 Botni bloklaganlar: {blocked_count}\n"
                f"🎬 Kinolar: {movies_count}\n"
                f"📁 Saqlanganlar soni: {saved_count}\n\n"
                "ℹ️ Bloklanganlar soni Telegram qaytargan blok xatolari asosida aniqlanadi."
            )
            return

        if text == "🎬 Kino statistikasi":
            admin_prompt(
                message,
                "movie_statistics",
                "🎬 Statistikasini ko'rmoqchi bo'lgan kino kodini yuboring:\n"
                "/cancel — bekor qilish"
            )
            return

        if text == "📢 Xabar yuborish":
            admin_prompt(
                message,
                "broadcast",
                "📢 Barcha foydalanuvchilarga yuboriladigan xabarni yuboring.\n"
                "Matn, rasm yoki video yuborishingiz mumkin.\n"
                "/cancel — bekor qilish"
            )
            return

    # ==============================================
    # MAXSUS 104-KOD
    # ==============================================

    if text == "104":

        keyboard = InlineKeyboardMarkup(row_width=3)

        keyboard.add(
            InlineKeyboardButton(
                "1-qism",
                callback_data="uf1",
                style="primary"
            ),
            InlineKeyboardButton(
                "2-qism",
                callback_data="uf2",
                style="primary"
            ),
            InlineKeyboardButton(
                "3-qism",
                callback_data="uf3",
                style="primary"
            )
        )

        bot.send_message(
            chat_id,
            "🎬 Ustasi Faranglar\n\nQismni tanlang:",
            reply_markup=keyboard
        )
        return

    # ==============================================
    # KINO KODI YOKI NOMI
    # ==============================================

    all_movies = get_movies()
    code = None

    if text.isdigit():

        # Raqam yuborilganda faqat kod bo'yicha qidiriladi.
        if text in all_movies:
            code = text
        else:
            bot.send_message(
                chat_id,
                "❌ Bunday kino kodi topilmadi."
            )
            return

    else:

        search_text = text.casefold()

        for movie_code, info in all_movies.items():
            if search_text in info["title"].casefold():
                code = movie_code
                break

    if code:
        send_movie(
            chat_id,
            user_id,
            code
        )
    else:
        bot.send_message(
            chat_id,
            "❌ Bunday kino topilmadi."
        )


# ==================================================
# 23. BOTNI ISHGA TUSHIRISH
# ==================================================

if __name__ == "__main__":

    print("🎬 Kino bot ishga tushdi...")

    while True:
        try:
            bot.remove_webhook()
            print("✅ Webhook o'chirildi.")
            break

        except Exception as e:
            print("Telegram bilan aloqa uzildi:", e)
            print("10 soniyadan keyin qayta uriniladi...")
            time.sleep(10)

    bot.infinity_polling(
        skip_pending=True,
        timeout=60,
        long_polling_timeout=30
    )