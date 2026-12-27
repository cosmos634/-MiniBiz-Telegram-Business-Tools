import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config import DB_PATH


def _connect() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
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
