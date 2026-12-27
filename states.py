from aiogram.fsm.state import State, StatesGroup


class OrderForm(StatesGroup):
    customer_name = State()
    phone = State()


class ContactAdminForm(StatesGroup):
    message = State()
