from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message, ReplyKeyboardRemove

from database import create_order
from keyboards import catalog_keyboard, contact_keyboard
from products import PRODUCTS, get_product, get_product_image
from states import OrderForm

router = Router()


def money(value: int) -> str:
    return f"{value:,} so'm"


@router.message(CommandStart())
async def start_handler(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Assalomu alaykum! MiniBiz do'koniga xush kelibsiz.\n"
        "Mahsulot tanlash uchun katalogdan foydalaning."
    )
    await message.answer(
        "🛍 Mahsulotlar katalogi:",
        reply_markup=catalog_keyboard(PRODUCTS),
    )


@router.callback_query(F.data.startswith("product:"))
async def product_handler(callback: CallbackQuery, state: FSMContext):
    product_id = int(callback.data.split(":", 1)[1])
    product = get_product(product_id)

    if product is None:
        await callback.answer("Mahsulot topilmadi.", show_alert=True)
        return

    await state.clear()
    await state.update_data(product_id=product_id)
    image_path = get_product_image(product)
    caption = (
        f"<b>{product['name']}</b>\n"
        f"{product['description']}\n"
        f"Narxi: <b>{money(product['price'])}</b>\n\n"
        "Nechta buyurtma qilmoqchisiz? Miqdorni raqam bilan yuboring."
    )

    if image_path:
        await callback.message.answer_photo(
            FSInputFile(image_path),
            caption=caption,
        )
    else:
        await callback.message.answer(caption)

    await state.set_state(OrderForm.quantity)
    await callback.answer()


@router.message(OrderForm.quantity)
async def quantity_handler(message: Message, state: FSMContext):
    try:
        quantity = int(message.text.strip())
        if not 1 <= quantity <= 100:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("Miqdorni 1 dan 100 gacha butun son bilan kiriting.")
        return

    data = await state.get_data()
    product = get_product(data["product_id"])
    if product is None:
        await state.clear()
        await message.answer("Mahsulot topilmadi. /start orqali qayta boshlang.")
        return

    await state.update_data(quantity=quantity)
    await state.set_state(OrderForm.customer_name)
    await message.answer("Ism-familiyangizni kiriting:")


@router.message(OrderForm.customer_name)
async def customer_name_handler(message: Message, state: FSMContext):
    customer_name = (message.text or "").strip()
    if len(customer_name) < 2 or len(customer_name) > 80:
        await message.answer("Iltimos, ismingizni to'g'ri kiriting (2–80 belgi).")
        return

    await state.update_data(customer_name=customer_name)
    await state.set_state(OrderForm.phone)
    await message.answer(
        "Telefon raqamingizni yuboring yoki pastdagi tugmani bosing:",
        reply_markup=contact_keyboard(),
    )


@router.message(OrderForm.phone)
async def phone_handler(message: Message, state: FSMContext):
    if message.contact:
        if message.contact.user_id and message.contact.user_id != message.from_user.id:
            await message.answer("Iltimos, o'zingizning telefon raqamingizni yuboring.")
            return
        phone = message.contact.phone_number
    else:
        phone = (message.text or "").strip()

    if len(phone) < 7 or len(phone) > 25:
        await message.answer("Telefon raqamni to'g'ri kiriting yoki kontakt tugmasidan foydalaning.")
        return

    data = await state.get_data()
    product = get_product(data["product_id"])
    if product is None:
        await state.clear()
        await message.answer("Mahsulot topilmadi. /start orqali qayta boshlang.")
        return

    order_id = create_order(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        product_id=product["id"],
        product_name=product["name"],
        price=product["price"],
        quantity=data["quantity"],
        customer_name=data["customer_name"],
        phone=phone,
    )

    total = product["price"] * data["quantity"]
    await state.clear()
    await message.answer(
        f"✅ Buyurtmangiz qabul qilindi!\n"
        f"Buyurtma №{order_id}\n"
        f"Mahsulot: {product['name']}\n"
        f"Miqdor: {data['quantity']}\n"
        f"Jami: {money(total)}\n\n"
        "Tez orada siz bilan bog'lanamiz.",
        reply_markup=ReplyKeyboardRemove(),
    )

    from config import ADMIN_IDS
    from keyboards import admin_order_keyboard

    admin_text = (
        f"🆕 <b>Yangi buyurtma №{order_id}</b>\n\n"
        f"Mahsulot: {product['name']}\n"
        f"Miqdor: {data['quantity']}\n"
        f"Narx: {money(product['price'])}\n"
        f"Jami: <b>{money(total)}</b>\n\n"
        f"Mijoz: {data['customer_name']}\n"
        f"Telefon: {phone}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>"
    )
    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_message(
                admin_id,
                admin_text,
                reply_markup=admin_order_keyboard(order_id),
            )
        except Exception:
            # The order is already saved; a blocked/unreachable admin must not
            # make the customer's checkout fail.
            pass


@router.message()
async def fallback_handler(message: Message):
    await message.answer("Katalogni ochish uchun /start buyrug'ini yuboring.")
