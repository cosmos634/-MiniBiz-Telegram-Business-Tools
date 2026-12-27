from aiogram.fsm.state import State, StatesGroup


class OrderForm(StatesGroup):
    quantity = State()
    customer_name = State()
    phone = State()
