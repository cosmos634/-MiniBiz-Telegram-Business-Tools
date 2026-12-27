from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from config import ADMIN_IDS
from database import get_order, get_recent_orders, update_order_status
from keyboards import admin_order_keyboard

router = Router()

STATUS_LABELS = {
    "pending": "⏳ Kutilmoqda",
    "accepted": "✅ Qabul qilindi",
    "rejected": "❌ Rad etildi",
    "completed": "📦 Yakunlandi",
}


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


@router.message(Command("orders"))
async def orders_handler(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Bu buyruq faqat adminlar uchun.")
        return

    orders = get_recent_orders()
    if not orders:
        await message.answer("Hozircha buyurtmalar yo'q.")
        return

    for order in orders:
        total = order["price"] * order["quantity"]
        text = (
            f"🧾 <b>Buyurtma №{order['id']}</b>\n"
            f"Mahsulot: {escape(order['product_name'])}\n"
            f"Miqdor: {order['quantity']}\n"
            f"Jami: {total:,} so'm\n"
            f"Mijoz: {escape(order['customer_name'])}\n"
            f"Telefon: {escape(order['phone'])}\n"
            f"Holat: {STATUS_LABELS.get(order['status'], order['status'])}\n"
            f"Sana: {order['created_at']}"
        )
        markup = (
            admin_order_keyboard(order["id"])
            if order["status"] == "pending"
            else None
        )
        await message.answer(text, reply_markup=markup)


@router.callback_query(F.data.startswith("order_status:"))
async def order_status_handler(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Ruxsat yo'q.", show_alert=True)
        return

    try:
        _, order_id_raw, status = callback.data.split(":")
        order_id = int(order_id_raw)
    except (ValueError, AttributeError):
        await callback.answer("Noto'g'ri buyruq.", show_alert=True)
        return

    order = get_order(order_id)
    if order is None:
        await callback.answer("Buyurtma topilmadi.", show_alert=True)
        return

    if order["status"] != "pending":
        await callback.answer("Bu buyurtma avval boshqarilgan.", show_alert=True)
        return

    if not update_order_status(order_id, status):
        await callback.answer("Holatni yangilab bo'lmadi.", show_alert=True)
        return

    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Buyurtma holati yangilandi.")
    await callback.message.answer(
        f"Buyurtma №{order_id}: {STATUS_LABELS[status]}"
    )

    try:
        await callback.bot.send_message(
            order["telegram_id"],
            f"Buyurtma №{order_id} holati: {STATUS_LABELS[status]}",
        )
    except Exception:
        pass
