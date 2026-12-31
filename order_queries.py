import sqlite3
from contextlib import closing

from config import DB_PATH

PAGE_SIZE = 5


def _connect():
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def _filters(status: str, search: str | None):
    where = []
    params = []
    if status != "all":
        where.append("status = ?")
        params.append(status)
    term = (search or "").strip()
    if term:
        where.append(
            """(
                CAST(id AS TEXT) LIKE ? OR
                CAST(telegram_id AS TEXT) LIKE ? OR
                COALESCE(username, '') LIKE ? OR
                COALESCE(customer_name, '') LIKE ? OR
                COALESCE(phone, '') LIKE ?
            )"""
        )
        pattern = f"%{term}%"
        params.extend([pattern] * 5)
    return (" WHERE " + " AND ".join(where) if where else ""), params


def count_orders(status: str = "all", search: str | None = None) -> int:
    where, params = _filters(status, search)
    with closing(_connect()) as connection:
        row = connection.execute("SELECT COUNT(*) FROM orders" + where, params).fetchone()
        return int(row[0])


def get_order_page(status: str = "all", page: int = 0, search: str | None = None):
    page = max(0, int(page))
    where, params = _filters(status, search)
    params.extend([PAGE_SIZE, page * PAGE_SIZE])
    with closing(_connect()) as connection:
        return connection.execute(
            "SELECT * FROM orders" + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
            params,
        ).fetchall()
