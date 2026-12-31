import logging
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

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
    BTN_FIND_ORDERS,
    BTN_PENDING,
    BTN_REJECTED,
    admin_main_keyboard,
    admin_order_keyboard,
)

from order_queries import PAGE_SIZE, count_orders, get_order_page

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


async def show_find_results(target, query: str, page: int = 0, edit: bool = False):
    query = query.strip()
    total = count_orders("all", query)
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(int(page), pages - 1))
    orders = get_order_page("all", page, query)
    if not orders:
        text = (
            "<b>ПОИСК ЗАКАЗОВ</b>\n"
            f"Запрос: <code>{escape(query)}</code>\n\n"
            "Ничего не найдено."
        )
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="find_home")]
        ])
    else:
        text = (
            "<b>РЕЗУЛЬТАТЫ ПОИСКА</b>\n"
            f"Запрос: <code>{escape(query)}</code>\n"
            f"Найдено: <b>{total}</b>\n\n"
            "Выберите заказ:"
        )
        rows = [
            [InlineKeyboardButton(
                text=f"№{order['id']} · {(order['customer_name'] or 'Клиент')[:20]} · {order['price']:,} TJS",
                callback_data=f"find_open:{order['id']}:{page}",
            )]
            for order in orders
        ]
        navigation = []
        if page > 0:
            navigation.append(InlineKeyboardButton(
                text="◀️ Назад", callback_data=f"find_page:{page - 1}"
            ))
        navigation.append(InlineKeyboardButton(
            text=f"{page + 1}/{pages}", callback_data="catalog:noop"
        ))
        if page + 1 < pages:
            navigation.append(InlineKeyboardButton(
                text="Вперёд ▶️", callback_data=f"find_page:{page + 1}"
            ))
        rows.append(navigation)
        rows.append([InlineKeyboardButton(
            text="⚙️ Админ-панель", callback_data="find_home"
        )])
        markup = InlineKeyboardMarkup(inline_keyboard=rows)

    if edit:
        await target.edit_text(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


@router.message(Command("find"))
async def find_orders_command(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    query = (message.text or "").partition(" ")[2].strip()
    if len(query) < 2 or len(query) > 80:
        await message.answer(
            "Укажите поисковый запрос длиной от 2 до 80 символов.\n"
            "Пример: /find +992900000000 или /find username"
        )
        return
    await state.update_data(order_search=query)
    await show_find_results(message, query)


@router.callback_query(F.data.startswith("find_page:"))
async def find_orders_page(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    try:
        page = max(0, int(callback.data.split(":", 1)[1]))
    except ValueError:
        await callback.answer("Некорректная страница.", show_alert=True)
        return
    data = await state.get_data()
    query = data.get("order_search", "")
    if not query:
        await callback.answer("Поиск устарел. Выполните /find заново.", show_alert=True)
        return
    await show_find_results(callback.message, query, page, edit=True)
    await callback.answer()


@router.callback_query(F.data.startswith("find_open:"))
async def find_order_open(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    try:
        _, order_id_raw, page_raw = callback.data.split(":")
        order_id, page = int(order_id_raw), max(0, int(page_raw))
    except ValueError:
        await callback.answer("Некорректный заказ.", show_alert=True)
        return
    order = get_order(order_id)
    if order is None:
        await callback.answer("Заказ не найден.", show_alert=True)
        return
    items = get_order_items(order_id)
    text = order_caption(order, items, 0, 1, "search")
    rows = []
    if order["status"] == "pending":
        rows.append([
            InlineKeyboardButton(text="✅ Принять", callback_data=f"find_status:{order_id}:accepted:{page}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"find_status:{order_id}:rejected:{page}"),
        ])
    elif order["status"] == "accepted":
        rows.append([
            InlineKeyboardButton(text="📦 Завершить", callback_data=f"find_status:{order_id}:completed:{page}")
        ])
    rows.append([InlineKeyboardButton(text="↩️ К результатам", callback_data=f"find_page:{page}")])
    await callback.message.edit_text(
        text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("find_status:"))
async def find_order_status(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    try:
        _, order_id_raw, status, page_raw = callback.data.split(":")
        order_id, page = int(order_id_raw), max(0, int(page_raw))
    except ValueError:
        await callback.answer("Некорректная команда.", show_alert=True)
        return
    order = get_order(order_id)
    if order is None or not update_order_status(order_id, status):
        await callback.answer("Заказ уже изменён или не найден.", show_alert=True)
        return
    updated = get_order(order_id)
    try:
        await callback.bot.send_message(
            order["telegram_id"],
            f"Статус вашего заказа №{order_id}: <b>{STATUS_LABELS[updated['status']]}</b>",
        )
    except Exception:
        logger.exception("Could not notify customer about order %s", order_id)
    data = await state.get_data()
    query = data.get("order_search", "")
    if query:
        await show_find_results(callback.message, query, page, edit=True)
    else:
        await callback.message.edit_text(
            f"Статус заказа №{order_id} обновлён: {STATUS_LABELS[updated['status']]}"
        )
    await callback.answer("Статус обновлён.")


@router.message(F.text == BTN_FIND_ORDERS)
async def find_orders_help(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    await message.answer(
        "Для поиска отправьте команду:\n"
        "<code>/find запрос</code>\n\n"
        "Можно искать по номеру заказа, Telegram ID, username, имени или телефону."
    )


@router.callback_query(F.data == "find_home")
async def find_home_callback(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await open_admin_panel(callback.message)
    await callback.answer()
