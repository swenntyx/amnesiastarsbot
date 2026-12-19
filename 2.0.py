import asyncio
import math
import random
from urllib.parse import quote
from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

# --- НАСТРОЙКИ ---
BOT_TOKEN = ""
ADMIN_ID =   # Твой числовой Telegram ID
ADMIN_USERNAME = ""  # Без @
TON_WALLET = ""  # UQ... или EQ...
PRICE_PER_STAR = 1.55

PRICES = [
    (50, 78),
    (100, 155),
    (150, 233),
    (200, 310),
    (250, 388),
    (500, 775),
    (750, 1163),
]

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


class OrderState(StatesGroup):
    waiting_for_amount = State()


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⭐ Купить звёзды", callback_data="open_prices")]
        ]
    )


def prices_kb() -> InlineKeyboardMarkup:
    rows = []
    for i in range(0, len(PRICES), 2):
        row = []
        for stars, price in PRICES[i : i + 2]:
            row.append(
                InlineKeyboardButton(
                    text=f"⭐ {stars} шт — {price} ₽",
                    callback_data=f"buy:{stars}:{price}",
                )
            )
        rows.append(row)
    rows.append(
        [InlineKeyboardButton(text="✍️ Указать самому", callback_data="custom_amount")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_other_pay_url(stars: int, price: int, order_code: str, username: str | None) -> str:
    buyer_tag = f"@{username}" if username else "без юза"
    msg = (
        f"Привет! Хочу оплатить звёзды другим способом.\n"
        f"Заказ: stars_{order_code}\n"
        f"Количество: {stars} ⭐\n"
        f"Сумма: {price} ₽\n"
        f"Мой акк: {buyer_tag}"
    )
    return f"https://t.me/{ADMIN_USERNAME}?text={quote(msg)}"


def method_select_kb(
    stars: int, price: int, order_code: str, username: str | None
) -> InlineKeyboardMarkup:
    other_url = build_other_pay_url(stars, price, order_code, username)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💎 Tonkeeper",
                    callback_data=f"pay_ton:{stars}:{price}:{order_code}",
                )
            ],
            [InlineKeyboardButton(text="💬 Другое (написать @nornuk)", url=other_url)],
            [InlineKeyboardButton(text="⬅️ Назад к прайсу", callback_data="open_prices")],
        ]
    )


def ton_payment_kb(stars: int, price: int, order_code: str) -> InlineKeyboardMarkup:
    ton_link = f"ton://transfer/{TON_WALLET}?text=stars_{order_code}"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💎 Открыть Tonkeeper", url=ton_link)],
            [
                InlineKeyboardButton(
                    text="✅ Я оплатил",
                    callback_data=f"paid:{stars}:{price}:{order_code}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Другой способ",
                    callback_data=f"back_method:{stars}:{price}:{order_code}",
                )
            ],
        ]
    )


def build_method_text(stars: int, price: int, order_code: str) -> str:
    return (
        f"🧾 <b>Заказ #{order_code}</b>\n"
        f"⭐ Количество: <b>{stars} шт.</b>\n"
        f"💰 Сумма: <b>{price} ₽</b>\n\n"
        "Выбери способ оплаты:\n"
        "• <b>Tonkeeper</b> — быстрый перевод в TON/USDT с автокомментарием\n"
        f"• <b>Другое</b> — откроется чат с @{ADMIN_USERNAME} с готовым текстом заказа"
    )


def build_ton_text(stars: int, price: int, order_code: str) -> str:
    return (
        f"💎 <b>Оплата через Tonkeeper</b>\n\n"
        f"Переведи эквивалент <b>{price} ₽</b> на адрес:\n"
        f"<code>{TON_WALLET}</code>\n\n"
        f"Комментарий к переводу:\n"
        f"<code>stars_{order_code}</code>\n\n"
        "После перевода нажми <b>«✅ Я оплатил»</b>."
    )


async def send_order_to_admin(
    bot_instance: Bot, user_obj, stars: int, price: int, order_code: str
) -> None:
    username = f"@{user_obj.username}" if user_obj.username else "без username"
    text = (
        "🔔 <b>Новая оплата звёзд (Tonkeeper)!</b>\n\n"
        f"🧾 Код: <code>stars_{order_code}</code>\n"
        f"👤 Покупатель: {user_obj.full_name} ({username})\n"
        f"🆔 ID: <code>{user_obj.id}</code>\n"
        f"⭐ Количество: <b>{stars} шт.</b>\n"
        f"💰 Сумма: <b>{price} ₽</b>"
    )
    admin_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Выдано", callback_data=f"done:{user_obj.id}:{stars}"
                ),
                InlineKeyboardButton(
                    text="❌ Не найдено", callback_data=f"fail:{user_obj.id}:{order_code}"
                ),
            ]
        ]
    )
    try:
        await bot_instance.send_message(
            chat_id=ADMIN_ID, text=text, parse_mode="HTML", reply_markup=admin_kb
        )
    except TelegramBadRequest as e:
        print(f"Не удалось отправить заявку админу ({ADMIN_ID}): {e}")


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Привет! Здесь можно быстро купить Telegram Stars.\n"
        "Нажми кнопку ниже, чтобы посмотреть прайс 👇",
        reply_markup=main_menu_kb(),
    )


@dp.callback_query(F.data == "open_prices")
async def show_prices(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "<b>Выбери количество звёзд:</b>\n\n"
        "Нажми на нужный пакет или введи своё количество вручную.",
        parse_mode="HTML",
        reply_markup=prices_kb(),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("buy:"))
async def process_fixed_order(callback: CallbackQuery):
    _, stars_str, price_str = callback.data.split(":")
    stars, price = int(stars_str), int(price_str)
    order_code = str(random.randint(10000, 99999))

    await callback.message.edit_text(
        build_method_text(stars, price, order_code),
        parse_mode="HTML",
        reply_markup=method_select_kb(
            stars, price, order_code, callback.from_user.username
        ),
    )
    await callback.answer()


@dp.callback_query(F.data == "custom_amount")
async def ask_custom_amount(callback: CallbackQuery, state: FSMContext):
    await state.set_state(OrderState.waiting_for_amount)
    await callback.message.answer(
        "✍️ Напиши числом, сколько звёзд ты хочешь купить (например: <code>300</code>):",
        parse_mode="HTML",
    )
    await callback.answer()


@dp.message(OrderState.waiting_for_amount)
async def process_custom_amount(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text.isdigit():
        await message.answer("Пожалуйста, введи только целое число (например: 120).")
        return

    stars = int(text)
    if stars < 50:
        await message.answer("Минимальный заказ — 50 звёзд. Введи число от 50:")
        return

    price = math.ceil(stars * PRICE_PER_STAR)
    order_code = str(random.randint(10000, 99999))
    await state.clear()

    await message.answer(
        build_method_text(stars, price, order_code),
        parse_mode="HTML",
        reply_markup=method_select_kb(
            stars, price, order_code, message.from_user.username
        ),
    )


@dp.callback_query(F.data.startswith("pay_ton:"))
async def open_ton_payment(callback: CallbackQuery):
    _, stars_str, price_str, order_code = callback.data.split(":")
    stars, price = int(stars_str), int(price_str)
    await callback.message.edit_text(
        build_ton_text(stars, price, order_code),
        parse_mode="HTML",
        reply_markup=ton_payment_kb(stars, price, order_code),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("back_method:"))
async def back_to_method(callback: CallbackQuery):
    _, stars_str, price_str, order_code = callback.data.split(":")
    stars, price = int(stars_str), int(price_str)
    await callback.message.edit_text(
        build_method_text(stars, price, order_code),
        parse_mode="HTML",
        reply_markup=method_select_kb(
            stars, price, order_code, callback.from_user.username
        ),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("paid:"))
async def confirm_paid(callback: CallbackQuery):
    _, stars_str, price_str, order_code = callback.data.split(":")
    stars, price = int(stars_str), int(price_str)

    await send_order_to_admin(bot, callback.from_user, stars, price, order_code)

    await callback.message.edit_text(
        f"✅ <b>Заявка отправлена!</b>\n\n"
        f"Код заказа: <code>stars_{order_code}</code>\n"
        f"Сумма: <b>{price} ₽</b> за <b>{stars} ⭐</b>.\n\n"
        f"@{ADMIN_USERNAME} проверит перевод и начислит звёзды.",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )
    await callback.answer("Заявка отправлена админу!")


@dp.callback_query(F.data.startswith("done:"))
async def admin_mark_done(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Только для админа", show_alert=True)
        return
    _, user_id_str, stars_str = callback.data.split(":")
    try:
        await bot.send_message(
            chat_id=int(user_id_str),
            text=f"🎉 <b>Твои {stars_str} ⭐ успешно выданы!</b>\nСпасибо за покупку!",
            parse_mode="HTML",
        )
    except TelegramBadRequest:
        pass
    await callback.message.edit_text(
        callback.message.html_text + "\n\n<b>Статус: ✅ Выдано</b>",
        parse_mode="HTML",
    )
    await callback.answer("Покупатель уведомлён!")


@dp.callback_query(F.data.startswith("fail:"))
async def admin_mark_fail(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Только для админа", show_alert=True)
        return
    _, user_id_str, order_code = callback.data.split(":")
    try:
        await bot.send_message(
            chat_id=int(user_id_str),
            text=(
                f"⚠️ Перевод по заказу <code>stars_{order_code}</code> пока не найден.\n"
                f"Напиши @{ADMIN_USERNAME} и прикрепи скрин перевода."
            ),
            parse_mode="HTML",
        )
    except TelegramBadRequest:
        pass
    await callback.message.edit_text(
        callback.message.html_text + "\n\n<b>Статус: ❌ Перевод не найден</b>",
        parse_mode="HTML",
    )
    await callback.answer("Покупатель уведомлён!")


async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())