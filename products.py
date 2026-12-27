from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
IMAGES_DIR = BASE_DIR / "images"
PRODUCT_IMAGES_DIR = IMAGES_DIR / "products"

# Категории и демонстрационные позиции.
# Для фотографии укажите имя файла из images/products/.
# Если файла пока нет, карточка автоматически покажется без фотографии.
CATEGORIES = [
    {"id": "drinks", "name": "Напитки", "description": "Кофе и другие напитки"},
    {"id": "desserts", "name": "Десерты", "description": "Сладости и десерты"},
]

PRODUCTS = [
    {
        "id": 1,
        "category_id": "drinks",
        "name": "Классический кофе",
        "description": "Свежесваренный классический кофе.",
        "price": 18000,
        "image": None,
    },
    {
        "id": 2,
        "category_id": "drinks",
        "name": "Капучино",
        "description": "Эспрессо с нежной молочной пеной.",
        "price": 22000,
        "image": None,
    },
    {
        "id": 3,
        "category_id": "desserts",
        "name": "Шоколадный торт",
        "description": "Нежный десерт с насыщенным шоколадным вкусом.",
        "price": 25000,
        "image": None,
    },
]


def get_product(product_id: int):
    return next((item for item in PRODUCTS if item["id"] == product_id), None)


def get_category(category_id: str):
    return next((item for item in CATEGORIES if item["id"] == category_id), None)


def get_category_products(category_id: str) -> list[dict]:
    return [item for item in PRODUCTS if item["category_id"] == category_id]


def get_product_image(product: dict):
    image_name = product.get("image")
    if not image_name:
        return None

    image_path = PRODUCT_IMAGES_DIR / image_name
    return image_path if image_path.is_file() else None
