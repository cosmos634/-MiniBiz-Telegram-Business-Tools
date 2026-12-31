from html import escape
import sqlite3

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import ADMIN_IDS
from database import (
    add_category, add_product, delete_category, delete_product, get_categories,
    get_products, rename_category, update_product, update_product_photo,
)
from keyboards import (
    BTN_MANAGE_CATALOG, catalog_admin_keyboard,
    catalog_category_select_keyboard, catalog_product_select_keyboard,
)
from states import CatalogAdminForm

router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def show_catalog_admin(message: Message):
    categories = get_categories()
    products = get_products()
    lines = ["КАТЕГОРИЯ                    ТОВАРОВ", "—" * 38]
    for category in categories:
        count = sum(1 for product in products if product["category_id"] == category["id"])
        name = category["name"][:26]
        lines.append(f"{name:<28} {count:>5}")
    if not categories:
        lines.append("Категорий пока нет.")
    summary = (
        f"<b>КАТАЛОГ · ОБЗОР</b>\n"
        f"Категорий: <b>{len(categories)}</b> · Товаров: <b>{len(products)}</b>\n\n"
        f"<pre>{escape(chr(10).join(lines))}</pre>\n"
        "Выберите действие ниже."
    )
    await message.answer(summary, reply_markup=catalog_admin_keyboard())


@router.message(Command("catalog_admin"))
async def catalog_admin_command(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await show_catalog_admin(message)


@router.message(F.text == BTN_MANAGE_CATALOG)
async def catalog_admin_button(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await show_catalog_admin(message)


@router.callback_query(F.data == "admcat:add_category")
async def add_category_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await state.clear()
    await state.set_state(CatalogAdminForm.category_name)
    await callback.message.answer("Отправьте название новой категории:")
    await callback.answer()


@router.message(CatalogAdminForm.category_name)
async def add_category_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    name = (message.text or "").strip()
    if len(name) < 2 or len(name) > 50:
        await message.answer("Название должно содержать от 2 до 50 символов.")
        return
    try:
        category_id = add_category(name)
    except sqlite3.IntegrityError:
        await message.answer("Категория с таким названием уже существует.")
        return
    await state.clear()
    await message.answer(f"Категория «{escape(name)}» создана. ID: <code>{category_id}</code>")
    await show_catalog_admin(message)


@router.callback_query(F.data == "admcat:add_product")
async def add_product_choose_category(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    categories = get_categories()
    if not categories:
        await callback.answer("Сначала создайте категорию.", show_alert=True)
        return
    await state.clear()
    await callback.message.answer(
        "Выберите категорию для нового товара:",
        reply_markup=catalog_category_select_keyboard(categories, "newcat"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admcat:newcat:"))
async def add_product_category_selected(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    category_id = int(callback.data.rsplit(":", 1)[1])
    await state.clear()
    await state.update_data(category_id=category_id)
    await state.set_state(CatalogAdminForm.product_name)
    await callback.message.answer("Введите название блюда:")
    await callback.answer()


@router.message(CatalogAdminForm.product_name)
async def add_product_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    name = (message.text or "").strip()
    if len(name) < 2 or len(name) > 80:
        await message.answer("Название должно содержать от 2 до 80 символов.")
        return
    await state.update_data(product_name=name)
    await state.set_state(CatalogAdminForm.product_description)
    await message.answer("Введите описание блюда:")


@router.message(CatalogAdminForm.product_description)
async def add_product_description(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    description = (message.text or "").strip()
    if len(description) > 500:
        await message.answer("Описание слишком длинное. Максимум 500 символов.")
        return
    await state.update_data(product_description=description)
    await state.set_state(CatalogAdminForm.product_price)
    await message.answer("Введите цену целым числом в TJS:")


@router.message(CatalogAdminForm.product_price)
async def add_product_price(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    try:
        price = int((message.text or "").strip())
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("Цена должна быть целым положительным числом.")
        return
    await state.update_data(product_price=price)
    await state.set_state(CatalogAdminForm.product_photo)
    await message.answer("Отправьте фотографию блюда. Если фото пока нет — отправьте /skip.")


@router.message(CatalogAdminForm.product_photo, F.photo)
async def add_product_photo(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    file_id = message.photo[-1].file_id
    product_id = add_product(
        data["category_id"], data["product_name"], data["product_description"],
        data["product_price"], file_id,
    )
    await state.clear()
    await message.answer(f"Товар «{escape(data['product_name'])}» добавлен. ID: <code>{product_id}</code>")


@router.message(CatalogAdminForm.product_photo, Command("skip"))
async def add_product_without_photo(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    product_id = add_product(
        data["category_id"], data["product_name"], data["product_description"],
        data["product_price"], None,
    )
    await state.clear()
    await message.answer(f"Товар «{escape(data['product_name'])}» добавлен без фотографии. ID: <code>{product_id}</code>")


@router.callback_query(F.data == "admcat:edit_product")
async def edit_product_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    products = get_products()
    if not products:
        await callback.answer("Товаров пока нет.", show_alert=True)
        return
    await state.clear()
    await callback.message.answer(
        "Выберите товар для изменения:",
        reply_markup=catalog_product_select_keyboard(products, "edit"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admcat:edit:"))
async def edit_product_selected(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    product_id = int(callback.data.rsplit(":", 1)[1])
    product = next((row for row in get_products() if row["id"] == product_id), None)
    if not product:
        await callback.answer("Товар не найден.", show_alert=True)
        return
    await state.clear()
    await state.update_data(
        product_id=product_id,
        category_id=product["category_id"],
        old_image_file_id=product["image_file_id"],
    )
    await state.set_state(CatalogAdminForm.edit_product_name)
    await callback.message.answer(
        f"Текущее название: <b>{escape(product['name'])}</b>\nВведите новое название:"
    )
    await callback.answer()


@router.message(CatalogAdminForm.edit_product_name)
async def edit_product_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    name = (message.text or "").strip()
    if len(name) < 2 or len(name) > 80:
        await message.answer("Название должно содержать от 2 до 80 символов.")
        return
    await state.update_data(product_name=name)
    await state.set_state(CatalogAdminForm.edit_product_description)
    await message.answer("Введите новое описание:")


@router.message(CatalogAdminForm.edit_product_description)
async def edit_product_description(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    description = (message.text or "").strip()
    if len(description) > 500:
        await message.answer("Описание слишком длинное. Максимум 500 символов.")
        return
    await state.update_data(product_description=description)
    await state.set_state(CatalogAdminForm.edit_product_price)
    await message.answer("Введите новую цену в TJS:")


@router.message(CatalogAdminForm.edit_product_price)
async def edit_product_price(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    try:
        price = int((message.text or "").strip())
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("Цена должна быть целым положительным числом.")
        return
    await state.update_data(product_price=price)
    await state.set_state(CatalogAdminForm.edit_product_photo)
    await message.answer("Отправьте новую фотографию или /skip, чтобы оставить старую.")


@router.message(CatalogAdminForm.edit_product_photo, F.photo)
async def edit_product_photo(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    update_product(
        data["product_id"], data["product_name"], data["product_description"],
        data["product_price"], data["category_id"],
    )
    update_product_photo(data["product_id"], message.photo[-1].file_id)
    await state.clear()
    await message.answer("Товар и фотография успешно обновлены.")


@router.message(CatalogAdminForm.edit_product_photo, Command("skip"))
async def edit_product_keep_photo(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    update_product(
        data["product_id"], data["product_name"], data["product_description"],
        data["product_price"], data["category_id"],
    )
    await state.clear()
    await message.answer("Данные товара обновлены. Старая фотография сохранена.")


@router.callback_query(F.data == "admcat:delete_product")
async def delete_product_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    products = get_products()
    if not products:
        await callback.answer("Товаров пока нет.", show_alert=True)
        return
    await state.clear()
    await callback.message.answer(
        "Выберите товар для удаления:",
        reply_markup=catalog_product_select_keyboard(products, "delete"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admcat:delete:"))
async def delete_product_confirmed(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    product_id = int(callback.data.rsplit(":", 1)[1])
    delete_product(product_id)
    await callback.message.edit_text("Товар удалён из каталога.")
    await callback.answer("Удалено.")


@router.callback_query(F.data == "admcat:delete_category")
async def delete_category_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    categories = get_categories()
    if not categories:
        await callback.answer("Категорий пока нет.", show_alert=True)
        return
    await state.clear()
    await callback.message.answer(
        "Выберите категорию. Все товары внутри неё тоже будут удалены:",
        reply_markup=catalog_category_select_keyboard(categories, "deletecat"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admcat:deletecat:"))
async def delete_category_selected(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    category_id = int(callback.data.rsplit(":", 1)[1])
    category = next((row for row in get_categories() if row["id"] == category_id), None)
    if not category:
        await callback.answer("Категория не найдена.", show_alert=True)
        return
    await callback.message.edit_text(
        f"<b>Удалить категорию «{escape(category['name'])}»?</b>\n"
        "Все товары этой категории также будут удалены. Действие нельзя отменить.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🗑 Да, удалить", callback_data=f"admcat:deletecat_confirm:{category_id}")],
            [InlineKeyboardButton(text="↩️ Отмена", callback_data="admcat:deletecat_cancel")],
        ]),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admcat:deletecat_confirm:"))
async def delete_category_confirmed(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    category_id = int(callback.data.rsplit(":", 1)[1])
    category = next((row for row in get_categories() if row["id"] == category_id), None)
    if not category:
        await callback.answer("Категория уже удалена.", show_alert=True)
        return
    delete_category(category_id)
    await callback.message.edit_text(f"Категория «{escape(category['name'])}» и её товары удалены.")
    await callback.answer("Категория удалена.")


@router.callback_query(F.data == "admcat:deletecat_cancel")
async def delete_category_cancel(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    await callback.message.edit_text("Удаление отменено.")
    await callback.answer()


@router.callback_query(F.data == "admcat:rename_category")
async def rename_category_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    categories = get_categories()
    if not categories:
        await callback.answer("Категорий пока нет.", show_alert=True)
        return
    await state.clear()
    await callback.message.answer(
        "Выберите категорию для переименования:",
        reply_markup=catalog_category_select_keyboard(categories, "rename"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admcat:rename:"))
async def rename_category_selected(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    category_id = int(callback.data.rsplit(":", 1)[1])
    await state.clear()
    await state.update_data(category_id=category_id)
    await state.set_state(CatalogAdminForm.rename_category)
    await callback.message.answer("Введите новое название категории:")
    await callback.answer()


@router.message(CatalogAdminForm.rename_category)
async def rename_category_save(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    name = (message.text or "").strip()
    if len(name) < 2 or len(name) > 50:
        await message.answer("Название должно содержать от 2 до 50 символов.")
        return
    data = await state.get_data()
    try:
        rename_category(data["category_id"], name)
    except sqlite3.IntegrityError:
        await message.answer("Категория с таким названием уже существует.")
        return
    await state.clear()
    await message.answer("Название категории обновлено.")
