"""
Tests for the agent tools (search_products, get_rating, checkout).
Tests the tool functions directly, without calling the LLM.
Does NOT test describe_product_image as that requires a live Gemini API key.
"""

import json

from shopping_ai.backend.agent import search_products, get_rating, checkout
from shopping_ai.backend.database import get_connection


class TestSearchProductsTool:
    """Test the search_products tool function."""

    def test_search_returns_json(self, test_database):
        result = search_products.invoke({"query": "honey"})
        products = json.loads(result)
        assert isinstance(products, list)

    def test_search_finds_honey(self, test_database):
        result = search_products.invoke({"query": "honey"})
        products = json.loads(result)
        assert len(products) > 0
        for p in products:
            text = f"{p['name']} {p['description']} {p['category']}".lower()
            assert "honey" in text

    def test_search_max_price_filter(self, test_database):
        result = search_products.invoke({"query": "honey", "max_price": 15.0})
        products = json.loads(result)
        for p in products:
            assert p["price"] <= 15.0

    def test_search_organic_filter(self, test_database):
        result = search_products.invoke({"query": "", "is_organic": True})
        products = json.loads(result)
        assert len(products) > 0
        for p in products:
            assert p["is_organic"] is True

    def test_search_no_results(self, test_database):
        result = search_products.invoke({"query": "nonexistent_product_xyz"})
        products = json.loads(result)
        assert len(products) == 0

    def test_search_product_structure(self, test_database):
        result = search_products.invoke({"query": "honey"})
        products = json.loads(result)
        assert len(products) > 0
        product = products[0]
        required_keys = {"id", "name", "category", "price", "description", "is_organic", "image_url"}
        assert required_keys == set(product.keys())


class TestGetRatingTool:
    """Test the get_rating tool function."""

    def test_rating_returns_json(self, test_database):
        result = get_rating.invoke({"product_id": 1})
        rating = json.loads(result)
        assert isinstance(rating, dict)

    def test_rating_structure(self, test_database):
        result = get_rating.invoke({"product_id": 1})
        rating = json.loads(result)
        assert "product_id" in rating
        assert "average_rating" in rating
        assert "review_count" in rating

    def test_rating_values(self, test_database):
        result = get_rating.invoke({"product_id": 1})
        rating = json.loads(result)
        assert rating["product_id"] == 1
        assert 0 <= rating["average_rating"] <= 5.0
        assert rating["review_count"] > 0

    def test_rating_nonexistent_product(self, test_database):
        result = get_rating.invoke({"product_id": 9999})
        rating = json.loads(result)
        assert rating["average_rating"] == 0.0
        assert rating["review_count"] == 0


class TestCheckoutTool:
    """Test the checkout tool function."""

    def test_checkout_success(self, test_database):
        result = checkout.invoke({"product_id": 1, "quantity": 1})
        assert "confirmed" in result.lower() or "order" in result.lower()

    def test_checkout_creates_order(self, test_database):
        checkout.invoke({"product_id": 1, "quantity": 2})

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT product_id, quantity FROM orders ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
        conn.close()

        assert row is not None
        assert row[0] == 1
        assert row[1] == 2

    def test_checkout_invalid_product(self, test_database):
        result = checkout.invoke({"product_id": 9999, "quantity": 1})
        assert "error" in result.lower() or "not found" in result.lower()

    def test_checkout_records_correct_price(self, test_database):
        checkout.invoke({"product_id": 1, "quantity": 1})

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT price FROM orders ORDER BY id DESC LIMIT 1")
        order_price = cursor.fetchone()[0]
        cursor.execute("SELECT price FROM products WHERE id = 1")
        product_price = cursor.fetchone()[0]
        conn.close()

        assert order_price == product_price
