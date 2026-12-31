import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import order_queries


class MiniBizDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "minibiz.sqlite3")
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

    def test_order_and_items_are_created_atomically(self):
        order_id = self.make_order()
        order = database.get_order(order_id)
        items = database.get_order_items(order_id)
        self.assertEqual(order["price"], 40)
        self.assertEqual(order["status"], "pending")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "Coffee")
        self.assertEqual(items[0]["quantity"], 2)

    def test_empty_or_invalid_order_is_rejected(self):
        with self.assertRaises(ValueError):
            database.create_order(123, "user", "Customer", "+992900000001", [])
        with self.assertRaises(ValueError):
            database.create_order(123, "user", "Customer", "+992900000001", [{
                "product_id": 1, "name": "Coffee", "price": 20, "quantity": 0
            }])
        self.assertEqual(database.get_order_counts(), {})

    def test_order_status_transitions_are_restricted(self):
        order_id = self.make_order()
        self.assertTrue(database.update_order_status(order_id, "accepted"))
        self.assertFalse(database.update_order_status(order_id, "rejected"))
        self.assertTrue(database.update_order_status(order_id, "completed"))
        self.assertFalse(database.update_order_status(order_id, "pending"))
        self.assertEqual(database.get_order(order_id)["status"], "completed")

    def test_cart_is_user_scoped_and_quantity_is_bounded(self):
        database.add_cart_item(100, 1, 90)
        database.add_cart_item(100, 1, 20)
        database.add_cart_item(200, 1, 2)
        self.assertEqual(database.get_cart(100)[0]["quantity"], 99)
        self.assertEqual(database.get_cart(200)[0]["quantity"], 2)
        database.change_cart_quantity(100, 1, -98)
        self.assertEqual(database.get_cart(100)[0]["quantity"], 1)
        database.delete_cart_item(100, 1)
        self.assertEqual(database.get_cart(100), [])
        self.assertEqual(database.get_cart(200)[0]["quantity"], 2)

    def test_checkout_clears_only_the_buyers_cart(self):
        database.add_cart_item(100, 1, 2)
        database.add_cart_item(200, 1, 3)
        order_id = self.make_order(telegram_id=100)
        self.assertEqual(database.get_cart(100), [])
        self.assertEqual(database.get_cart(200)[0]["quantity"], 3)
        self.assertEqual(database.get_order(order_id)["price"], 40)

    def test_customer_categories_hide_empty_categories(self):
        self.assertEqual(len(database.get_categories()), 2)
        self.assertEqual(len(database.get_customer_categories()), 2)
        empty_id = database.add_category("Empty category")
        self.assertEqual(len(database.get_categories()), 3)
        self.assertEqual(len(database.get_customer_categories()), 2)
        database.delete_category(empty_id)
        self.assertEqual(len(database.get_categories()), 2)

    def test_order_search_and_pagination(self):
        created_ids = []
        for index in range(12):
            created_ids.append(database.create_order(
                telegram_id=100000 + index,
                username=f"customer_{index}",
                customer_name=f"Customer {index}",
                phone=f"+99290000{index:04d}",
                items=[{
                    "product_id": 1, "name": "Coffee",
                    "price": 25, "quantity": 1,
                }],
            ))
        self.assertEqual(order_queries.count_orders("all"), 12)
        first_page = order_queries.get_order_page("all", 0)
        second_page = order_queries.get_order_page("all", 1)
        third_page = order_queries.get_order_page("all", 2)
        self.assertEqual([len(first_page), len(second_page), len(third_page)], [5, 5, 2])
        self.assertEqual(first_page[0]["id"], created_ids[-1])
        self.assertEqual(order_queries.count_orders("all", "Customer 1"), 3)
        self.assertEqual(order_queries.count_orders("all", "+992900000005"), 1)
        self.assertEqual(order_queries.get_order_page("all", 0, "customer_9")[0]["id"], created_ids[9])

    def test_backup_is_valid_and_restorable(self):
        self.make_order()
        backup_path = database.backup_database()
        self.assertIsNotNone(backup_path)
        connection = sqlite3.connect(backup_path)
        try:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 1)
        finally:
            connection.close()

    def test_empty_catalog_stays_empty_after_restart(self):
        for category in database.get_categories():
            database.delete_category(category["id"])
        database.init_db()
        self.assertEqual(database.get_categories(), [])
        self.assertEqual(database.get_products(), [])

    def test_deleting_category_cleans_its_cart_items(self):
        category = database.get_categories()[0]
        product = database.get_products(category["id"])[0]
        database.add_cart_item(777, product["id"])
        database.delete_category(category["id"])
        self.assertEqual(database.get_cart(777), [])
        self.assertIsNone(database.get_product_by_id(product["id"]))


if __name__ == "__main__":
    unittest.main()
