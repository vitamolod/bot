import json
import os
import random
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)


# .env и users.json хранятся рядом с этим файлом.
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
TOKEN = os.getenv("TOKEN")
DATA_FILE = BASE_DIR / "users.json"

MOVIE, BOOK, ARTIST, GUESS = range(4)
MENU_TEXTS = (
    "👤 Мой профиль",
    "📝 Заполнить профиль",
    "🎮 Угадай число",
    "ℹ️ Помощь",
)
MENU_PATTERN = "^(" + "|".join(map(re.escape, MENU_TEXTS)) + ")$"
PROFILE_KEYS = ("movie", "book", "artist")

users: dict[str, dict[str, str]] = {}


def create_profile() -> dict[str, str]:
    return {"movie": "", "book": "", "artist": ""}


def load_data() -> None:
    """Загрузить и привести сохранённые профили к нужному формату."""
    global users
    try:
        with DATA_FILE.open("r", encoding="utf-8") as file:
            data: Any = json.load(file)
    except FileNotFoundError:
        users = {}
        return
    except (json.JSONDecodeError, OSError):
        users = {}
        return

    if not isinstance(data, dict):
        users = {}
        return

    users = {}
    for user_id, saved_profile in data.items():
        profile = create_profile()
        if isinstance(saved_profile, dict):
            for key in PROFILE_KEYS:
                value = saved_profile.get(key, "")
                profile[key] = value if isinstance(value, str) else ""
        users[str(user_id)] = profile


def save_data() -> None:
    with DATA_FILE.open("w", encoding="utf-8") as file:
        json.dump(users, file, ensure_ascii=False, indent=4)


def get_profile(user_id: int) -> dict[str, str]:
    key = str(user_id)
    if key not in users:
        users[key] = create_profile()
        save_data()
    return users[key]


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            ["👤 Мой профиль"],
            ["📝 Заполнить профиль", "🎮 Угадай число"],
            ["ℹ️ Помощь"],
        ],
        resize_keyboard=True,
    )


def inline_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("👤 Мой профиль", callback_data="profile")],
            [InlineKeyboardButton("📝 Заполнить профиль", callback_data="fill")],
            [InlineKeyboardButton("🎮 Угадай число", callback_data="game")],
            [InlineKeyboardButton("ℹ️ Помощь", callback_data="help")],
        ]
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    if user is None or update.effective_message is None:
        return ConversationHandler.END

    get_profile(user.id)
    await update.effective_message.reply_text(
        f"Привет, {user.first_name or 'друг'}! 👋\n\n"
        "Я твой личный Telegram-бот. Здесь ты можешь:\n"
        "👤 Посмотреть свой профиль\n"
        "🎬 Сохранить любимый фильм\n"
        "📚 Сохранить любимую книгу\n"
        "🎤 Указать любимого исполнителя\n"
        "🎮 Играть в «Угадай число»\n\nВыбирай действие!",
        reply_markup=inline_menu(),
    )
    await update.effective_message.reply_text(
        "Также можешь использовать кнопки снизу 👇",
        reply_markup=main_menu(),
    )
    return ConversationHandler.END


async def show_profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message = update.effective_message
    if user is None or message is None:
        return

    profile = get_profile(user.id)
    await message.reply_text(
        "👤 ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ\n\n"
        f"🆔 ID: {user.id}\n"
        f"👤 Имя: {user.first_name or 'Не указано'}\n\n"
        f"🎬 Любимый фильм:\n{profile['movie'] or 'Не указан'}\n\n"
        f"📚 Любимая книга:\n{profile['book'] or 'Не указана'}\n\n"
        f"🎤 Любимый исполнитель:\n{profile['artist'] or 'Не указан'}"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is not None:
        await message.reply_text(
            "ℹ️ СПИСОК КОМАНД\n\n"
            "/start — главное меню\n"
            "/profile — мой профиль\n"
            "/edit — заполнить или изменить профиль\n"
            "/game — начать игру\n"
            "/help — помощь\n"
            "/cancel — отменить действие\n\n"
            "🎮 В игре нужно угадать число от 1 до 100."
        )


async def profile_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if query is not None:
        await query.answer()

    user = update.effective_user
    message = update.effective_message
    if user is None or message is None:
        return ConversationHandler.END

    get_profile(user.id)
    await message.reply_text("🎬 Напиши название своего любимого фильма:")
    return MOVIE


async def _save_profile_answer(
    update: Update,
    field: str,
    prompt: str,
    next_state: int,
) -> int:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return ConversationHandler.END

    answer = (message.text or "").strip()
    if not answer:
        await message.reply_text("Ответ не должен быть пустым. Попробуй ещё раз:")
        return next_state

    get_profile(user.id)[field] = answer
    save_data()
    await message.reply_text(prompt)
    return next_state


async def movie_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await _save_profile_answer(
        update, "movie", "📚 Отлично! Теперь напиши свою любимую книгу:", BOOK
    )


async def book_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await _save_profile_answer(
        update, "book", "🎤 Хорошо! Теперь напиши своего любимого исполнителя:", ARTIST
    )


async def artist_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    message = update.effective_message
    user = update.effective_user
    if message is None or user is None:
        return ConversationHandler.END

    answer = (message.text or "").strip()
    if not answer:
        await message.reply_text("Ответ не должен быть пустым. Напиши исполнителя:")
        return ARTIST

    get_profile(user.id)["artist"] = answer
    save_data()
    await message.reply_text(
        "✅ ТВОЙ ПРОФИЛЬ СОХРАНЁН!\n\n"
        "Теперь ты можешь посмотреть его через кнопку «Мой профиль».",
        reply_markup=main_menu(),
    )
    return ConversationHandler.END


async def game_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if query is not None:
        await query.answer()

    message = update.effective_message
    if message is None:
        return ConversationHandler.END

    context.user_data["number"] = random.randint(1, 100)
    context.user_data["attempts"] = 0
    await message.reply_text(
        "🎮 ИГРА «УГАДАЙ ЧИСЛО»\n\n"
        "Я загадал число от 1 до 100. Попробуй его угадать!\n"
        "Напиши свой вариант:"
    )
    return GUESS


async def guess_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    message = update.effective_message
    if message is None:
        return GUESS

    value = (message.text or "").strip()
    try:
        guess = int(value)
    except ValueError:
        await message.reply_text("❌ Напиши целое число от 1 до 100:")
        return GUESS

    if not 1 <= guess <= 100:
        await message.reply_text("Число должно быть от 1 до 100. Попробуй ещё раз:")
        return GUESS

    number = context.user_data.get("number")
    if not isinstance(number, int):
        return await game_start(update, context)

    context.user_data["attempts"] = context.user_data.get("attempts", 0) + 1
    attempts = context.user_data["attempts"]

    if guess < number:
        await message.reply_text("📈 Моё число больше! Попробуй ещё раз:")
        return GUESS
    if guess > number:
        await message.reply_text("📉 Моё число меньше! Попробуй ещё раз:")
        return GUESS

    await message.reply_text(
        f"🎉 ПОЗДРАВЛЯЮ! Ты угадал число: {number}\n"
        f"Количество попыток: {attempts}\n\n"
        "Чтобы сыграть снова, нажми 🎮 Угадай число.",
        reply_markup=main_menu(),
    )
    context.user_data.pop("number", None)
    context.user_data.pop("attempts", None)
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.pop("number", None)
    context.user_data.pop("attempts", None)
    message = update.effective_message
    if message is not None:
        await message.reply_text("❌ Действие отменено.", reply_markup=main_menu())
    return ConversationHandler.END


async def inline_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if query is None:
        return ConversationHandler.END

    if query.data == "profile":
        await query.answer()
        await show_profile(update, context)
        return ConversationHandler.END
    if query.data == "help":
        await query.answer()
        await help_command(update, context)
        return ConversationHandler.END
    if query.data == "fill":
        return await profile_start(update, context)
    if query.data == "game":
        return await game_start(update, context)
    await query.answer()
    return ConversationHandler.END


async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    message = update.effective_message
    if message is None:
        return ConversationHandler.END

    if message.text == "👤 Мой профиль":
        await show_profile(update, context)
        return ConversationHandler.END
    if message.text == "📝 Заполнить профиль":
        return await profile_start(update, context)
    if message.text == "🎮 Угадай число":
        return await game_start(update, context)
    if message.text == "ℹ️ Помощь":
        await help_command(update, context)
    return ConversationHandler.END


async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await show_profile(update, context)
    return ConversationHandler.END


async def help_command_end(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await help_command(update, context)
    return ConversationHandler.END


def main() -> None:
    if not TOKEN:
        raise RuntimeError(
            "Не задан токен Telegram-бота. Добавь TOKEN=твой_токен в файл .env рядом с bot2.py."
        )

    load_data()
    app = Application.builder().token(TOKEN).build()

    menu_message = MessageHandler(filters.Regex(MENU_PATTERN), menu_handler)
    menu_callback = CallbackQueryHandler(
        inline_handler, pattern="^(profile|fill|game|help)$"
    )
    conversation = ConversationHandler(
        entry_points=[
            CommandHandler("edit", profile_start),
            CommandHandler("game", game_start),
            MessageHandler(filters.Regex("^📝 Заполнить профиль$"), profile_start),
            MessageHandler(filters.Regex("^🎮 Угадай число$"), game_start),
            CallbackQueryHandler(profile_start, pattern="^fill$"),
            CallbackQueryHandler(game_start, pattern="^game$"),
        ],
        states={
            MOVIE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND & ~filters.Regex(MENU_PATTERN),
                    movie_answer,
                )
            ],
            BOOK: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND & ~filters.Regex(MENU_PATTERN),
                    book_answer,
                )
            ],
            ARTIST: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND & ~filters.Regex(MENU_PATTERN),
                    artist_answer,
                )
            ],
            GUESS: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND & ~filters.Regex(MENU_PATTERN),
                    guess_number,
                )
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("start", start),
            CommandHandler("profile", profile_command),
            CommandHandler("help", help_command_end),
            menu_message,
            menu_callback,
        ],
        allow_reentry=True,
    )

    app.add_handler(conversation)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("profile", show_profile))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(menu_message)
    app.add_handler(menu_callback)

    print("Бот успешно запущен!")
    app.run_polling()


if __name__ == "__main__":
    main()
bot2(1).py