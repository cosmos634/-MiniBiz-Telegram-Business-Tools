import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from config import DB_PATH

logger = logging.getLogger(__name__)


def _connect() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    connection = _connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    with _db() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                username TEXT,
                product_id INTEGER NOT NULL DEFAULT 0,
                product_name TEXT NOT NULL DEFAULT 'Корзина',
                price INTEGER NOT NULL DEFAULT 0,
                quantity INTEGER NOT NULL DEFAULT 1,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                price INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS cart_items (
                telegram_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                PRIMARY KEY (telegram_id, product_id)
            )
            """
        )
        connection.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                price INTEGER NOT NULL DEFAULT 0,
                image_file_id TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE CASCADE
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_orders_status_id ON orders(status, id DESC)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_orders_telegram_id ON orders(telegram_id)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id)")
        connection.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (1)")

        # Initial demo catalog is inserted only for a new database.
        if connection.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO categories(name) VALUES (?)",
                [("Напитки",), ("Десерты",)],
            )
            category_ids = {
                row["name"]: row["id"]
                for row in connection.execute("SELECT id, name FROM categories")
            }
            connection.executemany(
                """INSERT INTO products(category_id, name, description, price)
                   VALUES (?, ?, ?, ?)""",
                [
                    (category_ids["Напитки"], "Классический кофе", "Свежесваренный классический кофе.", 18000),
                    (category_ids["Напитки"], "Капучино", "Эспрессо с нежной молочной пеной.", 22000),
                    (category_ids["Десерты"], "Шоколадный торт", "Нежный десерт с насыщенным шоколадным вкусом.", 25000),
                ],
            )


def add_cart_item(telegram_id: int, product_id: int, quantity: int = 1):
    with _db() as connection:
        connection.execute(
            """
            INSERT INTO cart_items (telegram_id, product_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(telegram_id, product_id)
            DO UPDATE SET quantity = quantity + excluded.quantity
            """,
            (telegram_id, product_id, quantity),
        )


def change_cart_quantity(telegram_id: int, product_id: int, delta: int):
    with _db() as connection:
        row = connection.execute(
            "SELECT quantity FROM cart_items WHERE telegram_id=? AND product_id=?",
            (telegram_id, product_id),
        ).fetchone()
        if row is None:
            return
        new_quantity = row["quantity"] + delta
        if new_quantity <= 0:
            connection.execute(
                "DELETE FROM cart_items WHERE telegram_id=? AND product_id=?",
                (telegram_id, product_id),
            )
        else:
            connection.execute(
                "UPDATE cart_items SET quantity=? WHERE telegram_id=? AND product_id=?",
                (new_quantity, telegram_id, product_id),
            )


def delete_cart_item(telegram_id: int, product_id: int):
    with _db() as connection:
        connection.execute(
            "DELETE FROM cart_items WHERE telegram_id=? AND product_id=?",
            (telegram_id, product_id),
        )


def clear_cart(telegram_id: int):
    with _db() as connection:
        connection.execute("DELETE FROM cart_items WHERE telegram_id=?", (telegram_id,))


def get_cart(telegram_id: int):
    with _db() as connection:
        return connection.execute(
            "SELECT product_id, quantity FROM cart_items WHERE telegram_id=? ORDER BY product_id",
            (telegram_id,),
        ).fetchall()


def create_order(
    telegram_id: int,
    username: str | None,
    customer_name: str,
    phone: str,
    items: list[dict],
) -> int:
    total = sum(item["price"] * item["quantity"] for item in items)
    with _db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO orders (
                telegram_id, username, product_id, product_name, price,
                quantity, customer_name, phone
            )
            VALUES (?, ?, 0, 'Корзина', ?, 1, ?, ?)
            """,
            (telegram_id, username, total, customer_name, phone),
        )
        order_id = int(cursor.lastrowid)
        connection.executemany(
            """
            INSERT INTO order_items (
                order_id, product_id, product_name, price, quantity
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (order_id, item["product_id"], item["name"], item["price"], item["quantity"])
                for item in items
            ],
        )
        connection.execute("DELETE FROM cart_items WHERE telegram_id=?", (telegram_id,))
        return order_id


def get_order(order_id: int):
    with _db() as connection:
        return connection.execute(
            "SELECT * FROM orders WHERE id=?", (order_id,)
        ).fetchone()


def get_order_items(order_id: int):
    with _db() as connection:
        items = connection.execute(
            "SELECT product_id, product_name AS name, price, quantity "
            "FROM order_items WHERE order_id=? ORDER BY id",
            (order_id,),
        ).fetchall()
        if items:
            return items

        # Совместимость со старыми заказами из первой версии MiniBiz.
        legacy = connection.execute(
            "SELECT product_id, product_name AS name, price, quantity "
            "FROM orders WHERE id=?",
            (order_id,),
        ).fetchone()
        return [legacy] if legacy and legacy["product_id"] else []


def update_order_status(order_id: int, status: str) -> bool:
    transitions = {
        "accepted": ("pending",),
        "rejected": ("pending",),
        "completed": ("accepted",),
    }
    allowed_from = transitions.get(status)
    if not allowed_from:
        return False

    placeholders = ",".join("?" for _ in allowed_from)
    with _db() as connection:
        cursor = connection.execute(
            f"UPDATE orders SET status=? WHERE id=? AND status IN ({placeholders})",
            (status, order_id, *allowed_from),
        )
        return cursor.rowcount > 0


def get_orders_by_status(status: str, limit: int = 100):
    with _db() as connection:
        if status == "all":
            return connection.execute(
                "SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return connection.execute(
            "SELECT * FROM orders WHERE status=? ORDER BY id DESC LIMIT ?",
            (status, limit),
        ).fetchall()


def get_user_orders(telegram_id: int, limit: int = 10):
    with _db() as connection:
        return connection.execute(
            "SELECT * FROM orders WHERE telegram_id=? ORDER BY id DESC LIMIT ?",
            (telegram_id, limit),
        ).fetchall()


def get_order_counts():
    with _db() as connection:
        rows = connection.execute(
            "SELECT status, COUNT(*) AS amount FROM orders GROUP BY status"
        ).fetchall()
        return {row["status"]: row["amount"] for row in rows}


# Dynamic catalog CRUD. Product photos are stored as Telegram file_id values.
def get_categories():
    with _db() as connection:
        return connection.execute("SELECT id, name FROM categories ORDER BY id").fetchall()


def add_category(name: str) -> int:
    with _db() as connection:
        cursor = connection.execute("INSERT INTO categories(name) VALUES (?)", (name.strip(),))
        return int(cursor.lastrowid)


def rename_category(category_id: int, name: str):
    with _db() as connection:
        connection.execute("UPDATE categories SET name=? WHERE id=?", (name.strip(), category_id))


def delete_category(category_id: int):
    with _db() as connection:
        # Products in the category are removed by ON DELETE CASCADE.
        # Remove their cart references first because cart_items is intentionally independent.
        connection.execute(
            """DELETE FROM cart_items WHERE product_id IN
               (SELECT id FROM products WHERE category_id=?)""",
            (category_id,),
        )
        connection.execute("DELETE FROM categories WHERE id=?", (category_id,))


def get_products(category_id: int | None = None):
    with _db() as connection:
        if category_id is None:
            return connection.execute(
                """SELECT p.*, c.name AS category_name FROM products p
                   JOIN categories c ON c.id=p.category_id ORDER BY p.id"""
            ).fetchall()
        return connection.execute(
            """SELECT p.*, c.name AS category_name FROM products p
               JOIN categories c ON c.id=p.category_id
               WHERE p.category_id=? ORDER BY p.id""",
            (category_id,),
        ).fetchall()


def get_product_by_id(product_id: int):
    with _db() as connection:
        return connection.execute(
            """SELECT p.*, c.name AS category_name FROM products p
               JOIN categories c ON c.id=p.category_id WHERE p.id=?""",
            (product_id,),
        ).fetchone()


def add_product(category_id: int, name: str, description: str, price: int, image_file_id: str | None = None) -> int:
    with _db() as connection:
        cursor = connection.execute(
            """INSERT INTO products(category_id, name, description, price, image_file_id)
               VALUES (?, ?, ?, ?, ?)""",
            (category_id, name.strip(), description.strip(), price, image_file_id),
        )
        return int(cursor.lastrowid)


def update_product(product_id: int, name: str, description: str, price: int, category_id: int):
    with _db() as connection:
        connection.execute(
            """UPDATE products SET name=?, description=?, price=?, category_id=?
               WHERE id=?""",
            (name.strip(), description.strip(), price, category_id, product_id),
        )


def update_product_photo(product_id: int, image_file_id: str | None):
    with _db() as connection:
        connection.execute(
            "UPDATE products SET image_file_id=? WHERE id=?",
            (image_file_id, product_id),
        )


def delete_product(product_id: int):
    with _db() as connection:
        connection.execute("DELETE FROM cart_items WHERE product_id=?", (product_id,))
        connection.execute("DELETE FROM products WHERE id=?", (product_id,))


def backup_database(keep: int = 10) -> str | None:
    """Create a consistent SQLite backup using SQLite's online backup API."""
    source_path = Path(DB_PATH)
    if not source_path.exists() or source_path.stat().st_size == 0:
        return None

    backup_dir = source_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = backup_dir / f"{source_path.stem}-{stamp}.sqlite3"

    source = sqlite3.connect(str(source_path), timeout=5)
    target = sqlite3.connect(str(destination), timeout=5)
    try:
        source.backup(target)
        target.commit()
    except Exception:
        logger.exception("SQLite backup failed")
        destination.unlink(missing_ok=True)
        raise
    finally:
        target.close()
        source.close()

    backups = sorted(
        backup_dir.glob(f"{source_path.stem}-*.sqlite3"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for stale in backups[max(1, keep):]:
        stale.unlink(missing_ok=True)
    logger.info("SQLite backup created: %s", destination)
    return str(destination)
