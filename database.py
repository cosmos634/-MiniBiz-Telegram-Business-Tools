import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from config import DB_PATH


def _connect() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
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
                product_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                price INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def create_order(
    telegram_id: int,
    username: str | None,
    product_id: int,
    product_name: str,
    price: int,
    quantity: int,
    customer_name: str,
    phone: str,
) -> int:
    with _db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO orders (
                telegram_id, username, product_id, product_name, price,
                quantity, customer_name, phone
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                telegram_id,
                username,
                product_id,
                product_name,
                price,
                quantity,
                customer_name,
                phone,
            ),
        )
        return int(cursor.lastrowid)


def get_order(order_id: int):
    with _db() as connection:
        return connection.execute(
            "SELECT * FROM orders WHERE id = ?", (order_id,)
        ).fetchone()


def update_order_status(order_id: int, status: str) -> bool:
    allowed_statuses = {"accepted", "rejected", "completed"}
    if status not in allowed_statuses:
        return False

    with _db() as connection:
        cursor = connection.execute(
            "UPDATE orders SET status = ? WHERE id = ? AND status = 'pending'",
            (status, order_id),
        )
        return cursor.rowcount > 0


def get_recent_orders(limit: int = 10):
    with _db() as connection:
        return connection.execute(
            "SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
