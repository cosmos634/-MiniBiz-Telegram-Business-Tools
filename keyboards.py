from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

BTN_CATALOG = "🛍 Каталог"
BTN_CART = "🧺 Корзина"
BTN_MY_ORDERS = "📦 Мои заказы"
BTN_CONTACT = "✉️ Связаться с нами"

BTN_ADMIN = "⚙️ Панель администратора"
BTN_PENDING = "🆕 Новые"
BTN_ACCEPTED = "✅ Принятые"
BTN_REJECTED = "❌ Отклонённые"
BTN_COMPLETED = "📦 Завершённые"
BTN_ALL_ORDERS = "📋 Все заказы"
BTN_MANAGE_CATALOG = "🗂 Управление каталогом"


def user_main_keyboard(is_admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text=BTN_CATALOG), KeyboardButton(text=BTN_CART)],
        [KeyboardButton(text=BTN_MY_ORDERS), KeyboardButton(text=BTN_CONTACT)],
    ]
    if is_admin:
        rows.append([KeyboardButton(text=BTN_ADMIN)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def admin_main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_PENDING), KeyboardButton(text=BTN_ACCEPTED)],
            [KeyboardButton(text=BTN_REJECTED), KeyboardButton(text=BTN_COMPLETED)],
            [KeyboardButton(text=BTN_ALL_ORDERS)],
            [KeyboardButton(text=BTN_MANAGE_CATALOG)],
            [KeyboardButton(text=BTN_CATALOG), KeyboardButton(text=BTN_CART)],
        ],
        resize_keyboard=True,
    )


def categories_keyboard(categories: list[dict]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(
            text=category["name"],
            callback_data=f"category:{category['id']}",
        )]
        for category in categories
    ]
    if not rows:
        return None
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_keyboard(category_id: str, index: int, total: int, product_id: int):
    navigation = []
    if total > 1:
        navigation.append(InlineKeyboardButton(
            text="◀️ Назад",
            callback_data=f"product_nav:{category_id}:{max(0, index - 1)}",
        ))
        navigation.append(InlineKeyboardButton(
            text=f"{index + 1}/{total}",
            callback_data="catalog:noop",
        ))
        navigation.append(InlineKeyboardButton(
            text="Вперёд ▶️",
            callback_data=f"product_nav:{category_id}:{min(total - 1, index + 1)}",
        ))

    rows = []
    if navigation:
        rows.append(navigation)
    rows.append([
        InlineKeyboardButton(
            text="➕ В корзину",
            callback_data=f"cart_add:{product_id}",
        )
    ])
    rows.append([
        InlineKeyboardButton(text="📂 Категории", callback_data="catalog:categories"),
        InlineKeyboardButton(text="🧺 Корзина", callback_data="cart:show"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cart_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        product_id = item["product_id"]
        rows.append([
            InlineKeyboardButton(text=f"➖ {item['name']}", callback_data=f"cart_dec:{product_id}"),
            InlineKeyboardButton(text=str(item["quantity"]), callback_data="catalog:noop"),
            InlineKeyboardButton(text="➕", callback_data=f"cart_inc:{product_id}"),
            InlineKeyboardButton(text="🗑", callback_data=f"cart_del:{product_id}"),
        ])
    if items:
        rows.append([InlineKeyboardButton(text="Оформить заказ", callback_data="cart:checkout")])
        rows.append([InlineKeyboardButton(text="Очистить корзину", callback_data="cart:clear")])
    rows.append([InlineKeyboardButton(text="🛍 Продолжить покупки", callback_data="catalog:categories")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def contact_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Отправить мой номер", request_contact=True)]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def admin_order_keyboard(order_id: int, status: str, index: int, total: int, status_filter: str):
    rows = []
    if total > 1:
        rows.append([
            InlineKeyboardButton(
                text="◀️ Предыдущий",
                callback_data=f"admin_order:{status_filter}:{max(0, index - 1)}",
            ),
            InlineKeyboardButton(
                text=f"{index + 1}/{total}",
                callback_data="catalog:noop",
            ),
            InlineKeyboardButton(
                text="Следующий ▶️",
                callback_data=f"admin_order:{status_filter}:{min(total - 1, index + 1)}",
            ),
        ])

    if status == "pending":
        rows.append([
            InlineKeyboardButton(text="✅ Принять", callback_data=f"order_status:{order_id}:accepted"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"order_status:{order_id}:rejected"),
        ])
    elif status == "accepted":
        rows.append([
            InlineKeyboardButton(text="📦 Завершить", callback_data=f"order_status:{order_id}:completed")
        ])

    return InlineKeyboardMarkup(inline_keyboard=rows)



def catalog_admin_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить категорию", callback_data="admcat:add_category")],
        [InlineKeyboardButton(text="✏️ Переименовать категорию", callback_data="admcat:rename_category")],
        [InlineKeyboardButton(text="🗑 Удалить категорию", callback_data="admcat:delete_category")],
        [InlineKeyboardButton(text="🍽 Добавить товар", callback_data="admcat:add_product")],
        [InlineKeyboardButton(text="✏️ Изменить товар / фото", callback_data="admcat:edit_product")],
        [InlineKeyboardButton(text="🗑 Удалить товар", callback_data="admcat:delete_product")],
    ])


def catalog_category_select_keyboard(categories, action: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=row["name"], callback_data=f"admcat:{action}:{row['id']}")]
        for row in categories
    ])


def catalog_product_select_keyboard(products, action: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{row['name']} · {row['category_name']}", callback_data=f"admcat:{action}:{row['id']}")]
        for row in products
    ])


def admin_orders_page_keyboard(orders, status_filter: str, page: int, total: int, search: str | None = None):
    rows = []
    for order in orders:
        customer = order["customer_name"] or "Клиент"
        rows.append([
            InlineKeyboardButton(
                text=f"№{order['id']} · {customer[:22]} · {order['price']:,} TJS",
                callback_data=f"order_open:{order['id']}:{status_filter}:{page}",
            )
        ])

    pages = max(1, (total + 4) // 5)
    navigation = []
    if page > 0:
        navigation.append(InlineKeyboardButton(
            text="◀️ Назад",
            callback_data=f"orders_page:{status_filter}:{page - 1}",
        ))
    navigation.append(InlineKeyboardButton(
        text=f"{page + 1}/{pages}",
        callback_data="catalog:noop",
    ))
    if page + 1 < pages:
        navigation.append(InlineKeyboardButton(
            text="Вперёд ▶️",
            callback_data=f"orders_page:{status_filter}:{page + 1}",
        ))
    if navigation:
        rows.append(navigation)

    rows.append([InlineKeyboardButton(text="🔎 Новый поиск", callback_data="orders_search:help")])
    rows.append([InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="orders_admin:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_order_detail_keyboard(order_id: int, status: str, status_filter: str, page: int):
    rows = []
    if status == "pending":
        rows.append([
            InlineKeyboardButton(text="✅ Принять", callback_data=f"order_status:{order_id}:accepted:{status_filter}:{page}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"order_status:{order_id}:rejected:{status_filter}:{page}"),
        ])
    elif status == "accepted":
        rows.append([
            InlineKeyboardButton(text="📦 Завершить", callback_data=f"order_status:{order_id}:completed:{status_filter}:{page}")
        ])
    rows.append([InlineKeyboardButton(text="↩️ К списку", callback_data=f"orders_page:{status_filter}:{page}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
