from pathlib import Path

IMAGES_DIR = Path(__file__).resolve().parent / "images"

# Add or edit products here. Image files are optional:
# images/coffee.jpg, images/cake.jpg, etc.
PRODUCTS = [
    {
        "id": 1,
        "name": "Classic Coffee",
        "description": "Freshly brewed classic coffee.",
        "price": 18000,
        "image": "coffee.jpg",
    },
    {
        "id": 2,
        "name": "Cappuccino",
        "description": "Espresso with steamed milk foam.",
        "price": 22000,
        "image": "cappuccino.jpg",
    },
    {
        "id": 3,
        "name": "Chocolate Cake",
        "description": "Soft chocolate cake.",
        "price": 25000,
        "image": "cake.jpg",
    },
]


def get_product(product_id: int):
    return next((item for item in PRODUCTS if item["id"] == product_id), None)


def get_product_image(product: dict):
    image_name = product.get("image")
    if not image_name:
        return None

    image_path = IMAGES_DIR / image_name
    return image_path if image_path.is_file() else None
