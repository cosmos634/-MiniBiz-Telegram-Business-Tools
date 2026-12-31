import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import order_queries


class MiniBizDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test.db")
        self.db_patch = patch.object(database, "DB_PATH", self.db_path)
        self.query_patch = patch.object(order_queries, "DB_PATH", self.db_path)
        self.db_patch.start()
        self.query_patch.start()
        database.init_db()

    def tearDown(self):
        self.query_patch.stop()
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def make_order(self, name="Test Customer", phone="+992900000001", telegram_id=123456):
        return database.create_order(
            telegram_id=telegram_id,
            username="test_user",
            customer_name=name,
            phone=phone,
            items=[{
                "product_id": 1,
                "name": "Coffee",
                "price": 20,
                "quantity": 2,
            }],
        )

    def test_order_creation_and_items_are_atomic_and_readable(self):
        order_id = self.make_order()
        order = database.get_order(order_id)
        items = database.get_order_items(order_id)
        self.assertEqual(order["price"], 40)
        self.assertEqual(order["status"], "pending")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "Coffee")
        self.assertEqual(items[0]["quantity"], 2)

    def test_only_allowed_status_transitions_succeed(self):
        order_id = self.make_order()
        self.assertTrue(database.update_order_status(order_id, "accepted"))
        self.assertFalse(database.update_order_status(order_id, "rejected"))
        self.assertTrue(database.update_order_status(order_id, "completed"))
        self.assertFalse(database.update_order_status(order_id, "pending"))
        self.assertEqual(database.get_order(order_id)["status"], "completed")

    def test_pagination_returns_five_orders_in_descending_order(self):
        ids = [self.make_order(name=f"Customer {i}") for i in range(12)]
        first_page = order_queries.get_order_page("all", 0)
        second_page = order_queries.get_order_page("all", 1)
        third_page = order_queries.get_order_page("all", 2)
        self.assertEqual(len(first_page), 5)
        self.assertEqual(len(second_page), 5)
        self.assertEqual(len(third_page), 2)
        self.assertEqual(first_page[0]["id"], ids[-1])
        self.assertEqual(first_page[-1]["id"], ids[-5])

    def test_status_filter_and_search(self):
        pending_id = self.make_order(name="Alice Example", phone="+992900001111")
        accepted_id = self.make_order(name="Bob Example", phone="+992900002222", telegram_id=654321)
        database.update_order_status(accepted_id, "accepted")

        self.assertEqual(order_queries.count_orders("pending"), 1)
        self.assertEqual(order_queries.count_orders("accepted"), 1)
        self.assertEqual(order_queries.find_orders("Alice")[0]["id"], pending_id)
        self.assertEqual(order_queries.find_orders("+992900002222")[0]["id"], accepted_id)
        self.assertEqual(order_queries.find_orders(str(accepted_id))[0]["id"], accepted_id)
        self.assertEqual(order_queries.find_orders("123456")[0]["id"], pending_id)

    def test_search_input_is_parameterized(self):
        self.make_order(name="Safe Customer")
        self.assertEqual(order_queries.find_orders("' OR 1=1 --"), [])

    def test_backup_is_a_readable_consistent_database_copy(self):
        order_id = self.make_order()
        backup_path = database.backup_database()
        self.assertIsNotNone(backup_path)
        self.assertTrue(Path(backup_path).is_file())

        backup_connection = database.sqlite3.connect(backup_path)
        try:
            row = backup_connection.execute(
                "SELECT id, status FROM orders WHERE id=?", (order_id,)
            ).fetchone()
            self.assertEqual(row, (order_id, "pending"))
            migration = backup_connection.execute(
                "SELECT version FROM schema_migrations"
            ).fetchone()
            self.assertEqual(migration, (1,))
        finally:
            backup_connection.close()


if __name__ == "__main__":
    unittest.main()
