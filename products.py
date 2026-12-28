from database import get_categories, get_product_by_id, get_products


def get_category(category_id: str | int):
    try:
        row = next((item for item in get_categories() if str(item["id"]) == str(category_id)), None)
        return dict(row) if row else None
    except (TypeError, ValueError):
        return None


def get_product(product_id: int):
    row = get_product_by_id(product_id)
    return dict(row) if row else None


def get_category_products(category_id: str | int) -> list[dict]:
    try:
        return [dict(row) for row in get_products(int(category_id))]
    except (TypeError, ValueError):
        return []


def get_product_image(product: dict):
    # Telegram file_id is preferred; local image paths are no longer required.
    return product.get("image_file_id")
