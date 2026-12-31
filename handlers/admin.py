import logging
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from config import ADMIN_IDS
from database import (
    get_order,
    get_order_counts,
    get_order_items,
    get_orders_by_status,
    update_order_status,
)
from keyboards import (
    BTN_ACCEPTED,
    BTN_ADMIN,
    BTN_ALL_ORDERS,
    BTN_COMPLETED,
    BTN_PENDING,
    BTN_REJECTED,
    admin_main_keyboard,
    admin_order_keyboard,
)

router = Router()
logger = logging.getLogger(__name__)

STATUS_LABELS = {
    "pending": "🆕 Ожидает подтверждения",
    "accepted": "✅ Принят",
    "rejected": "❌ Отклонён",
    "completed": "📦 Завершён",
}
FILTER_BUTTONS = {
    BTN_PENDING: "pending",
    BTN_ACCEPTED: "accepted",
    BTN_REJECTED: "rejected",
    BTN_COMPLETED: "completed",
    BTN_ALL_ORDERS: "all",
}


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def money(value: int) -> str:
    return f"{value:,} TJS"


def order_caption(order, items, index: int, total: int, status_filter: str) -> str:
    lines = [f"<b>ЗАКАЗ №{order['id']}</b>", ""]
    for item in items:
        lines.append(
            f"• {escape(item['name'])} × {item['quantity']} "
            f"— {money(item['price'] * item['quantity'])}"
        )
    username = (
        f'<a href="https://t.me/{escape(order["username"])}">@{escape(order["username"])}</a>'
        if order["username"]
        else "не указан"
    )
    lines.extend([
        "",
        f"<b>Итого:</b> {money(order['price'])}",
        f"<b>Статус:</b> {STATUS_LABELS.get(order['status'], order['status'])}",
        "",
        f"<b>Клиент:</b> {escape(order['customer_name'])}",
        f"<b>Телефон:</b> {escape(order['phone'])}",
        f"<b>Username:</b> {username}",
        f"<b>Telegram ID:</b> <code>{order['telegram_id']}</code>",
        f"<b>Дата:</b> {order['created_at']}",
        "",
        f"<i>Заказ {index + 1} из {total}</i>",
    ])
    return "\n".join(lines)


async def show_order(target, status_filter: str, index: int, edit_message: bool = False):
    orders = get_orders_by_status(status_filter)
    if not orders:
        await target.answer("В этом разделе пока нет заказов.")
        return

    index = max(0, min(index, len(orders) - 1))
    order = orders[index]
    items = get_order_items(order["id"])
    caption = order_caption(order, items, index, len(orders), status_filter)
    markup = admin_order_keyboard(
        order["id"], order["status"], index, len(orders), status_filter
    )
    if edit_message:
        await target.edit_text(caption, reply_markup=markup)
    else:
        await target.answer(caption, reply_markup=markup)


async def open_admin_panel(message: Message):
    counts = get_order_counts()
    table = (
        "СТАТУС          КОЛИЧЕСТВО\n"
        "────────────────────\n"
        f"Новые           {counts.get('pending', 0):>5}\n"
        f"Принятые        {counts.get('accepted', 0):>5}\n"
        f"Отклонённые     {counts.get('rejected', 0):>5}\n"
        f"Завершённые     {counts.get('completed', 0):>5}"
    )
    await message.answer(
        "<b>MINIBIZ · АДМИН-ПАНЕЛЬ</b>\n"
        "<i>Управление заказами и каталогом</i>\n\n"
        f"<pre>{table}</pre>\n"
        "1. Откройте нужный раздел заказов.\n"
        "2. Для товаров и категорий нажмите «Управление каталогом».",
        reply_markup=admin_main_keyboard(),
    )


@router.message(Command("admin"))
async def admin_command(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    await open_admin_panel(message)


@router.message(F.text == BTN_ADMIN)
async def admin_panel_button(message: Message):
    if not is_admin(message.from_user.id):
        return
    await open_admin_panel(message)


@router.message(F.text.in_(list(FILTER_BUTTONS.keys())))
async def admin_filter_button(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    await show_order(message, FILTER_BUTTONS[message.text], 0)


@router.message(Command("orders"))
async def orders_command(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    await show_order(message, "pending", 0)


@router.callback_query(F.data.startswith("admin_order:"))
async def admin_order_navigation(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    _, status_filter, index = callback.data.split(":")
    await show_order(callback.message, status_filter, int(index), edit_message=True)
    await callback.answer()


@router.callback_query(F.data.startswith("order_status:"))
async def order_status_handler(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return

    try:
        _, order_id_raw, status = callback.data.split(":")
        order_id = int(order_id_raw)
    except (ValueError, AttributeError):
        await callback.answer("Некорректная команда.", show_alert=True)
        return

    order = get_order(order_id)
    if order is None:
        await callback.answer("Заказ не найден.", show_alert=True)
        return

    if not update_order_status(order_id, status):
        await callback.answer("Статус уже изменён или переход недоступен.", show_alert=True)
        return

    updated = get_order(order_id)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Статус обновлён.")
    await callback.message.answer(
        f"Заказ №{order_id}: {STATUS_LABELS[updated['status']]}"
    )

    try:
        await callback.bot.send_message(
            order["telegram_id"],
            f"Статус вашего заказа №{order_id}: <b>{STATUS_LABELS[updated['status']]}</b>",
        )
    except Exception:
        logger.exception("Could not notify customer about order %s", order_id)
