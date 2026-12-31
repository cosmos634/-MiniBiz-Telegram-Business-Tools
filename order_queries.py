import sqlite3
from contextlib import closing

from config import DB_PATH


PAGE_SIZE = 5


def _connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def count_orders(status: str = "all", search: str | None = None) -> int:
    query = "SELECT COUNT(*) FROM orders WHERE 1=1"
    params = []
    if status != "all":
        query += " AND status=?"
        params.append(status)
    if search:
        term = f"%{search.strip()}%"
        query += """ AND (
            CAST(id AS TEXT) LIKE ? OR
            CAST(telegram_id AS TEXT) LIKE ? OR
            COALESCE(username, '') LIKE ? OR
            customer_name LIKE ? OR phone LIKE ?
        )"""
        params.extend([term] * 5)
    with closing(_connect()) as connection:
        return int(connection.execute(query, params).fetchone()[0])


def get_order_page(status: str = "all", page: int = 0, search: str | None = None):
    page = max(0, page)
    query = "SELECT * FROM orders WHERE 1=1"
    params = []
    if status != "all":
        query += " AND status=?"
        params.append(status)
    if search:
        term = f"%{search.strip()}%"
        query += """ AND (
            CAST(id AS TEXT) LIKE ? OR
            CAST(telegram_id AS TEXT) LIKE ? OR
            COALESCE(username, '') LIKE ? OR
            customer_name LIKE ? OR phone LIKE ?
        )"""
        params.extend([term] * 5)
    query += " ORDER BY id DESC LIMIT ? OFFSET ?"
    params.extend([PAGE_SIZE, page * PAGE_SIZE])
    with closing(_connect()) as connection:
        return connection.execute(query, params).fetchall()


def find_orders(search: str, limit: int = 50):
    term = f"%{search.strip()}%"
    with closing(_connect()) as connection:
        return connection.execute(
            """SELECT * FROM orders
               WHERE CAST(id AS TEXT) LIKE ?
                  OR CAST(telegram_id AS TEXT) LIKE ?
                  OR COALESCE(username, '') LIKE ?
                  OR customer_name LIKE ?
                  OR phone LIKE ?
               ORDER BY id DESC LIMIT ?""",
            (term, term, term, term, term, limit),
        ).fetchall()
