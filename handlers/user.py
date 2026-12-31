import logging
from html import escape

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, InputMediaPhoto, Message, ReplyKeyboardRemove
from aiogram.exceptions import TelegramBadRequest

from config import ADMIN_IDS
from database import (
    add_cart_item,
    change_cart_quantity,
    clear_cart,
    create_order,
    delete_cart_item,
    get_cart,
    get_order_items,
    get_user_orders,
)
from keyboards import (
    BTN_CART,
    BTN_CATALOG,
    BTN_CONTACT,
    BTN_MY_ORDERS,
    admin_order_keyboard,
    cart_keyboard,
    categories_keyboard,
    contact_keyboard,
    product_keyboard,
    user_main_keyboard,
)
from products import get_category, get_category_products, get_product, get_product_image
from database import get_customer_categories
from states import ContactAdminForm, OrderForm

router = Router()
logger = logging.getLogger(__name__)

STATUS_LABELS = {
    "pending": "Ожидает подтверждения",
    "accepted": "Принят",
    "rejected": "Отклонён",
    "completed": "Завершён",
}


def money(value: int) -> str:
    return f"{value:,} TJS"


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def show_categories(target, edit: bool = False):
    # Customers only see categories that currently contain at least one product.
    categories = get_customer_categories()
    text = (
        "<b>КАТЕГОРИИ КАТАЛОГА</b>\nВыберите раздел, чтобы посмотреть ассортимент."
        if categories else
        "<b>КАТАЛОГ ПОКА ПУСТ</b>\nСейчас доступных блюд нет."
    )
    markup = categories_keyboard(categories)
    if isinstance(target, CallbackQuery):
        message = target.message
        try:
            if message.photo:
                await message.edit_caption(caption=text, reply_markup=markup)
            else:
                await message.edit_text(text, reply_markup=markup)
        except TelegramBadRequest:
            # If Telegram refuses to edit the current product message, still show categories.
            await message.answer(text, reply_markup=markup)
    else:
        await target.answer(text, reply_markup=markup)


async def show_product(target, category_id: str, index: int, edit: bool = False):
    category = get_category(category_id)
    products = get_category_products(category_id)
    if not category or not products:
        await target.answer("В этой категории пока нет товаров.")
        return

    index = max(0, min(index, len(products) - 1))
    product = products[index]
    caption = (
        f"<b>{escape(product['name'])}</b>\n"
        f"<i>{escape(product['description'])}</i>\n\n"
        f"<b>{money(product['price'])}</b>\n"
        f"<code>{escape(category['name'])}</code>"
    )
    markup = product_keyboard(category_id, index, len(products), product["id"])
    image_path = get_product_image(product)

    if isinstance(target, CallbackQuery):
        message = target.message
        if edit and message.photo and image_path:
            await message.edit_media(
                media=InputMediaPhoto(media=image_path, caption=caption),
                reply_markup=markup,
            )
        elif edit and not image_path and not message.photo:
            await message.edit_text(caption, reply_markup=markup)
        elif edit and message.photo and not image_path:
            await message.edit_caption(caption=caption, reply_markup=markup)
        elif image_path:
            await message.answer_photo(image_path, caption=caption, reply_markup=markup)
        else:
            await message.answer(caption, reply_markup=markup)
    elif image_path:
        await target.answer_photo(image_path, caption=caption, reply_markup=markup)
    else:
        await target.answer(caption, reply_markup=markup)


async def render_cart(message: Message, telegram_id: int | None = None, edit: bool = False):
    telegram_id = telegram_id or message.from_user.id
    rows = get_cart(telegram_id)
    if not rows:
        text = "<b>ВАША КОРЗИНА</b>\nПока здесь пусто. Загляните в каталог и добавьте товары."
        if edit and message.photo:
            await message.edit_caption(caption=text, reply_markup=None)
        elif edit:
            await message.edit_text(text, reply_markup=None)
        else:
            await message.answer(text)
        return

    lines = ["<b>ВАША КОРЗИНА</b>", ""]
    items = []
    total = 0
    for row in rows:
        product = get_product(row["product_id"])
        if not product:
            continue
        quantity = row["quantity"]
        subtotal = product["price"] * quantity
        total += subtotal
        lines.append(
            f"• {escape(product['name'])} × {quantity} — <b>{money(subtotal)}</b>"
        )
        items.append({
            "product_id": product["id"],
            "name": product["name"],
            "quantity": quantity,
            "price": product["price"],
        })
    lines.extend(["", f"<b>ИТОГО: {money(total)}</b>"])
    if edit and message.photo:
        await message.edit_caption(caption="\n".join(lines), reply_markup=cart_keyboard(items))
    elif edit:
        await message.edit_text("\n".join(lines), reply_markup=cart_keyboard(items))
    else:
        await message.answer("\n".join(lines), reply_markup=cart_keyboard(items))


@router.message(CommandStart())
async def start_handler(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "<b>MINIBIZ</b>\n"
        "<i>Простые покупки. Продуманный сервис.</i>\n\n"
        "Добро пожаловать! Выберите нужный раздел в меню.",
        reply_markup=user_main_keyboard(is_admin(message.from_user.id)),
    )
    await show_categories(message)


@router.message(F.text == BTN_CATALOG)
async def catalog_button(message: Message, state: FSMContext):
    await state.clear()
    await show_categories(message)


@router.callback_query(F.data == "catalog:categories")
async def catalog_categories(callback: CallbackQuery):
    # Acknowledge immediately so the Telegram button does not keep spinning.
    await callback.answer()
    await show_categories(callback, edit=True)


@router.callback_query(F.data.startswith("category:"))
async def category_handler(callback: CallbackQuery):
    category_id = callback.data.split(":", 1)[1]
    if not get_category(category_id):
        await callback.answer("Категория не найдена.", show_alert=True)
        return
    await show_product(callback, category_id, 0, edit=True)
    await callback.answer()


@router.callback_query(F.data.startswith("product_nav:"))
async def product_navigation(callback: CallbackQuery):
    _, category_id, index = callback.data.split(":")
    await show_product(callback, category_id, int(index), edit=True)
    await callback.answer()


@router.callback_query(F.data == "catalog:noop")
async def noop_callback(callback: CallbackQuery):
    await callback.answer()


@router.callback_query(F.data.startswith("cart_add:"))
async def cart_add_handler(callback: CallbackQuery):
    product_id = int(callback.data.split(":", 1)[1])
    product = get_product(product_id)
    if not product:
        await callback.answer("Товар не найден.", show_alert=True)
        return
    add_cart_item(callback.from_user.id, product_id)
    await callback.answer(f"«{product['name']}» добавлен в корзину.", show_alert=True)


@router.message(F.text == BTN_CART)
async def cart_button(message: Message):
    await render_cart(message)


@router.callback_query(F.data == "cart:show")
async def cart_show_callback(callback: CallbackQuery):
    await render_cart(callback.message, callback.from_user.id, edit=True)
    await callback.answer()


@router.callback_query(F.data.startswith("cart_inc:"))
async def cart_inc_handler(callback: CallbackQuery):
    product_id = int(callback.data.split(":", 1)[1])
    change_cart_quantity(callback.from_user.id, product_id, 1)
    await render_cart(callback.message, callback.from_user.id, edit=True)
    await callback.answer("Количество обновлено.")


@router.callback_query(F.data.startswith("cart_dec:"))
async def cart_dec_handler(callback: CallbackQuery):
    product_id = int(callback.data.split(":", 1)[1])
    change_cart_quantity(callback.from_user.id, product_id, -1)
    await render_cart(callback.message, callback.from_user.id, edit=True)
    await callback.answer()


@router.callback_query(F.data.startswith("cart_del:"))
async def cart_del_handler(callback: CallbackQuery):
    product_id = int(callback.data.split(":", 1)[1])
    delete_cart_item(callback.from_user.id, product_id)
    await render_cart(callback.message, callback.from_user.id, edit=True)
    await callback.answer("Товар удалён.")


@router.callback_query(F.data == "cart:clear")
async def cart_clear_handler(callback: CallbackQuery):
    clear_cart(callback.from_user.id)
    if callback.message.photo:
        await callback.message.edit_caption(caption="<b>ВАША КОРЗИНА</b>\nКорзина очищена.")
    else:
        await callback.message.edit_text("<b>ВАША КОРЗИНА</b>\nКорзина очищена.")
    await callback.answer()


@router.callback_query(F.data == "cart:checkout")
async def checkout_handler(callback: CallbackQuery, state: FSMContext):
    if not get_cart(callback.from_user.id):
        await callback.answer("Сначала добавьте товары в корзину.", show_alert=True)
        return
    await state.clear()
    await state.set_state(OrderForm.customer_name)
    await callback.message.answer("Как к вам обращаться? Укажите имя:")
    await callback.answer()


@router.message(OrderForm.customer_name)
async def customer_name_handler(message: Message, state: FSMContext):
    customer_name = (message.text or "").strip()
    if len(customer_name) < 2 or len(customer_name) > 80:
        await message.answer("Введите имя длиной от 2 до 80 символов.")
        return
    await state.update_data(customer_name=customer_name)
    await state.set_state(OrderForm.phone)
    await message.answer(
        "Укажите номер телефона или отправьте контакт кнопкой ниже.",
        reply_markup=contact_keyboard(),
    )


@router.message(OrderForm.phone)
async def phone_handler(message: Message, state: FSMContext):
    if message.contact:
        if message.contact.user_id and message.contact.user_id != message.from_user.id:
            await message.answer("Пожалуйста, отправьте именно свой контакт.")
            return
        phone = message.contact.phone_number
    else:
        phone = (message.text or "").strip()

    if len(phone) < 7 or len(phone) > 25:
        await message.answer("Проверьте номер телефона и отправьте его ещё раз.")
        return

    cart_rows = get_cart(message.from_user.id)
    items = []
    for row in cart_rows:
        product = get_product(row["product_id"])
        if product:
            items.append({
                "product_id": product["id"],
                "name": product["name"],
                "price": product["price"],
                "quantity": row["quantity"],
            })

    if not items:
        await state.clear()
        await message.answer("Корзина пуста. Откройте каталог и добавьте товары.")
        return

    data = await state.get_data()
    order_id = create_order(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        customer_name=data["customer_name"],
        phone=phone,
        items=items,
    )
    total = sum(item["price"] * item["quantity"] for item in items)
    await state.clear()
    await message.answer(
        f"<b>ЗАКАЗ №{order_id} ОФОРМЛЕН</b>\n"
        "Спасибо за выбор MiniBiz. Мы скоро свяжемся с вами.\n\n"
        f"<b>Сумма: {money(total)}</b>",
        reply_markup=user_main_keyboard(is_admin(message.from_user.id)),
    )

    username = f"@{escape(message.from_user.username)}" if message.from_user.username else "не указан"
    item_lines = [
        f"• {escape(item['name'])} × {item['quantity']} — {money(item['price'] * item['quantity'])}"
        for item in items
    ]
    admin_text = (
        f"<b>НОВЫЙ ЗАКАЗ №{order_id}</b>\n\n"
        + "\n".join(item_lines)
        + f"\n\n<b>ИТОГО: {money(total)}</b>\n\n"
        f"<b>Клиент:</b> {escape(data['customer_name'])}\n"
        f"<b>Телефон:</b> {escape(phone)}\n"
        f"<b>Username:</b> {username}\n"
        f"<b>Telegram ID:</b> <code>{message.from_user.id}</code>"
    )
    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_message(
                admin_id,
                admin_text,
                reply_markup=admin_order_keyboard(order_id, "pending", 0, 1, "pending"),
            )
        except Exception:
            logger.exception("Could not deliver Telegram notification to admin %s", admin_id)


@router.message(F.text == BTN_MY_ORDERS)
async def my_orders_handler(message: Message):
    orders = get_user_orders(message.from_user.id)
    if not orders:
        await message.answer("У вас пока нет оформленных заказов.")
        return
    for order in orders:
        items = get_order_items(order["id"])
        item_text = "\n".join(
            f"• {escape(item['name'])} × {item['quantity']}"
            for item in items
        )
        await message.answer(
            f"<b>ЗАКАЗ №{order['id']}</b>\n{item_text}\n\n"
            f"Сумма: <b>{money(order['price'])}</b>\n"
            f"Статус: <b>{STATUS_LABELS.get(order['status'], order['status'])}</b>\n"
            f"Дата: {order['created_at']}"
        )


@router.message(F.text == BTN_CONTACT)
async def contact_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(ContactAdminForm.message)
    await message.answer("Напишите сообщение. Мы передадим его администратору.")


@router.message(ContactAdminForm.message)
async def contact_message_handler(message: Message, state: FSMContext):
    body = (message.text or message.caption or "").strip()
    if not body:
        await message.answer("Отправьте текстовое сообщение.")
        return
    username = f"@{escape(message.from_user.username)}" if message.from_user.username else "не указан"
    text = (
        "<b>СООБЩЕНИЕ ОТ КЛИЕНТА</b>\n"
        f"Имя: {escape(message.from_user.full_name)}\n"
        f"Username: {username}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>\n\n"
        f"{escape(body)}"
    )
    delivered = 0
    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_message(admin_id, text)
            delivered += 1
        except Exception:
            pass
    await state.clear()
    await message.answer(
        "Сообщение передано администратору." if delivered
        else "Не удалось доставить сообщение. Попробуйте позже.",
        reply_markup=user_main_keyboard(is_admin(message.from_user.id)),
    )


@router.message()
async def fallback_handler(message: Message):
    await message.answer(
        "Выберите раздел в меню ниже или отправьте команду /start.",
        reply_markup=user_main_keyboard(is_admin(message.from_user.id)),
    )
