"""
Tests for the SQLite database initialization and seed data.
"""

import sqlite3

from shopping_ai.backend.database import get_connection, init_db, create_tables, seed_data


class TestDatabaseInit:
    """Test database table creation and seeding."""

    def test_tables_exist(self, test_database):
        """Verify all required tables are created."""
        conn = sqlite3.connect(test_database)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()

        assert "products" in tables
        assert "reviews" in tables
        assert "orders" in tables

    def test_product_count(self, test_database):
        """Verify seed data creates exactly 32 products."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM products")
        count = cursor.fetchone()[0]
        conn.close()

        assert count == 32

    def test_review_count(self, test_database):
        """Verify seed data creates 90+ reviews."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM reviews")
        count = cursor.fetchone()[0]
        conn.close()

        assert count >= 90

    def test_orders_table_starts_empty(self, test_database):
        """Orders table should start empty after seeding."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM orders")
        count = cursor.fetchone()[0]
        conn.close()

        assert count == 0

    def test_product_schema(self, test_database):
        """Verify product rows have expected columns."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, category, price, description, is_organic, image_url FROM products LIMIT 1")
        row = cursor.fetchone()
        conn.close()

        assert row is not None
        assert len(row) == 7

    def test_categories_exist(self, test_database):
        """Verify expected categories are seeded."""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT category FROM products ORDER BY category")
        categories = {row[0] for row in cursor.fetchall()}
        conn.close()

        expected = {"honey", "oil", "nuts", "seeds", "grains", "tea", "coffee", "snacks", "dairy-alt"}
        assert categories == expected

    def test_idempotent_seed(self, test_database):
        """Running seed_data twice should not create duplicate products."""
        seed_data()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM products")
        count = cursor.fetchone()[0]
        conn.close()

        assert count == 32

    def test_get_connection_returns_valid(self, test_database):
        """get_connection should return a usable SQLite connection."""
        conn = get_connection()
        assert conn is not None
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        result = cursor.fetchone()[0]
        conn.close()

        assert result == 1
