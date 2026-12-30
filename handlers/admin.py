import logging
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import ADMIN_IDS
from database import (
    get_order,
    get_order_counts,
    get_order_items,
    update_order_status,
)
from order_queries import PAGE_SIZE, count_orders, find_orders, get_order_page
from keyboards import (
    BTN_ACCEPTED,
    BTN_ADMIN,
    BTN_ALL_ORDERS,
    BTN_COMPLETED,
    BTN_PENDING,
    BTN_REJECTED,
    admin_main_keyboard,
    admin_orders_page_keyboard,
    admin_order_detail_keyboard,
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


def order_caption(order, items) -> str:
    lines = [f"<b>ЗАКАЗ №{order['id']}</b>", ""]
    for item in items:
        lines.append(
            f"• {escape(item['name'])} × {item['quantity']} — "
            f"{money(item['price'] * item['quantity'])}"
        )
    username = (
        f'<a href="https://t.me/{escape(order["username"])}">@{escape(order["username"])}</a>'
        if order["username"] else "не указан"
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
    ])
    return "\n".join(lines)


async def show_orders_page(target, status_filter: str, page: int = 0, edit: bool = False):
    total = count_orders(status_filter)
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    orders = get_order_page(status_filter, page)
    title = {
        "pending": "🆕 НОВЫЕ ЗАКАЗЫ",
        "accepted": "✅ ПРИНЯТЫЕ ЗАКАЗЫ",
        "rejected": "❌ ОТКЛОНЁННЫЕ ЗАКАЗЫ",
        "completed": "📦 ЗАВЕРШЁННЫЕ ЗАКАЗЫ",
        "all": "📋 ВСЕ ЗАКАЗЫ",
    }.get(status_filter, "ЗАКАЗЫ")
    if not orders:
        text = f"<b>{title}</b>\n\nВ этом разделе пока нет заказов."
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="orders_admin:home")]
        ])
    else:
        text = f"<b>{title}</b>\nНайдено заказов: {total}\nВыберите заказ:"
        markup = admin_orders_page_keyboard(orders, status_filter, page, total)
    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


async def show_order_detail(target, order_id: int, status_filter: str = "all", page: int = 0, edit: bool = False):
    order = get_order(order_id)
    if order is None:
        if isinstance(target, CallbackQuery):
            await target.answer("Заказ не найден.", show_alert=True)
        else:
            await target.answer("Заказ не найден.")
        return
    text = order_caption(order, get_order_items(order_id))
    markup = admin_order_detail_keyboard(order_id, order["status"], status_filter, page)
    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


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
        "Для поиска используйте: <code>/find запрос</code>",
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
    if is_admin(message.from_user.id):
        await open_admin_panel(message)


@router.message(F.text.in_(list(FILTER_BUTTONS.keys())))
async def admin_filter_button(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    await show_orders_page(message, FILTER_BUTTONS[message.text], 0)


@router.message(Command("orders"))
async def orders_command(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    await show_orders_page(message, "pending", 0)


@router.message(Command("find"))
async def find_order_command(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    query = (message.text or "").partition(" ")[2].strip()
    if not query:
        await message.answer("Использование: <code>/find номер, имя, телефон, username или Telegram ID</code>")
        return
    results = find_orders(query)
    if not results:
        await message.answer("По вашему запросу ничего не найдено.")
        return
    rows = []
    for order in results:
        rows.append([InlineKeyboardButton(
            text=f"№{order['id']} · {order['customer_name'][:22]} · {order['status']}",
            callback_data=f"order_open:{order['id']}:all:0",
        )])
    await message.answer(
        f"<b>РЕЗУЛЬТАТЫ ПОИСКА</b>\nЗапрос: {escape(query)}\nНайдено: {len(results)}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("orders_page:"))
async def orders_page_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    _, status_filter, page = callback.data.split(":")
    await show_orders_page(callback.message, status_filter, int(page), edit=True)
    await callback.answer()


@router.callback_query(F.data.startswith("order_open:"))
async def order_open_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    _, order_id, status_filter, page = callback.data.split(":")
    await show_order_detail(callback.message, int(order_id), status_filter, int(page), edit=True)
    await callback.answer()


@router.callback_query(F.data == "orders_admin:home")
async def admin_home_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    counts = get_order_counts()
    text = (
        "<b>MINIBIZ · АДМИН-ПАНЕЛЬ</b>\n\n"
        f"🆕 Новые: {counts.get('pending', 0)}\n"
        f"✅ Принятые: {counts.get('accepted', 0)}\n"
        f"❌ Отклонённые: {counts.get('rejected', 0)}\n"
        f"📦 Завершённые: {counts.get('completed', 0)}\n\n"
        "Поиск: <code>/find запрос</code>"
    )
    await callback.message.edit_text(text)
    await callback.answer()


@router.callback_query(F.data == "orders_search:help")
async def search_help_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.answer("Поиск: отправьте /find имя, телефон, ID или username", show_alert=True)


@router.callback_query(F.data.startswith("order_status:"))
async def order_status_handler(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    try:
        parts = callback.data.split(":")
        order_id, status = int(parts[1]), parts[2]
        status_filter = parts[3] if len(parts) > 3 else "all"
        page = int(parts[4]) if len(parts) > 4 else 0
    except (ValueError, IndexError):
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
    await callback.answer("Статус обновлён.")
    await show_orders_page(callback.message, status_filter, page, edit=True)
    try:
        await callback.bot.send_message(
            order["telegram_id"],
            f"Статус вашего заказа №{order_id}: <b>{STATUS_LABELS[updated['status']]}</b>",
        )
    except Exception:
        logger.exception("Could not notify customer about order status change: order_id=%s", order_id)
