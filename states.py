from aiogram.fsm.state import State, StatesGroup


class OrderForm(StatesGroup):
    customer_name = State()
    phone = State()


class ContactAdminForm(StatesGroup):
    message = State()


class CatalogAdminForm(StatesGroup):
    category_name = State()
    rename_category = State()
    product_name = State()
    product_description = State()
    product_price = State()
    product_photo = State()
    edit_product_name = State()
    edit_product_description = State()
    edit_product_price = State()
    edit_product_photo = State()
