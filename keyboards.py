from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


def catalog_keyboard(products: list[dict]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{product['name']} — {product['price']:,}",
                callback_data=f"product:{product['id']}",
            )
        ]
        for product in products
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def contact_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def admin_order_keyboard(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Qabul qilish",
                    callback_data=f"order_status:{order_id}:accepted",
                ),
                InlineKeyboardButton(
                    text="❌ Rad etish",
                    callback_data=f"order_status:{order_id}:rejected",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="📦 Yakunlash",
                    callback_data=f"order_status:{order_id}:completed",
                )
            ],
        ]
    )
