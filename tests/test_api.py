"""
Tests for the FastAPI REST API endpoints.
All tests use the test_client fixture which operates on an isolated test database.
"""


class TestHealthEndpoint:
    """Test the /api/health endpoint."""

    def test_health_returns_200(self, test_client):
        response = test_client.get("/api/health")
        assert response.status_code == 200

    def test_health_response_structure(self, test_client):
        response = test_client.get("/api/health")
        data = response.json()
        assert "status" in data
        assert data["status"] == "healthy"


class TestProductEndpoints:
    """Test product-related API endpoints."""

    def test_list_products(self, test_client):
        response = test_client.get("/api/products")
        assert response.status_code == 200
        products = response.json()
        assert isinstance(products, list)
        assert len(products) == 32

    def test_list_products_search(self, test_client):
        response = test_client.get("/api/products", params={"q": "honey"})
        assert response.status_code == 200
        products = response.json()
        assert len(products) > 0
        # Every result should mention honey in name, desc, or category
        for p in products:
            text = f"{p['name']} {p['description']} {p['category']}".lower()
            assert "honey" in text

    def test_list_products_max_price(self, test_client):
        response = test_client.get("/api/products", params={"max_price": 10.0})
        assert response.status_code == 200
        products = response.json()
        for p in products:
            assert p["price"] <= 10.0

    def test_list_products_organic_filter(self, test_client):
        response = test_client.get("/api/products", params={"is_organic": True})
        assert response.status_code == 200
        products = response.json()
        for p in products:
            assert p["is_organic"] is True

    def test_list_products_category_filter(self, test_client):
        response = test_client.get("/api/products", params={"category": "honey"})
        assert response.status_code == 200
        products = response.json()
        assert len(products) == 8
        for p in products:
            assert p["category"] == "honey"

    def test_get_product_by_id(self, test_client):
        response = test_client.get("/api/products/1")
        assert response.status_code == 200
        product = response.json()
        assert product["id"] == 1
        assert product["name"] == "Organic Raw Honey"
        assert "average_rating" in product
        assert "review_count" in product

    def test_get_product_not_found(self, test_client):
        response = test_client.get("/api/products/9999")
        assert response.status_code == 404

    def test_product_response_has_required_fields(self, test_client):
        response = test_client.get("/api/products/1")
        product = response.json()
        required = {"id", "name", "category", "price", "description", "is_organic", "image_url"}
        assert required.issubset(set(product.keys()))


class TestRatingEndpoints:
    """Test product rating endpoints."""

    def test_get_rating(self, test_client):
        response = test_client.get("/api/products/1/rating")
        assert response.status_code == 200
        rating = response.json()
        assert "product_id" in rating
        assert "average_rating" in rating
        assert "review_count" in rating
        assert rating["product_id"] == 1
        assert rating["review_count"] > 0

    def test_get_rating_nonexistent_product(self, test_client):
        """Rating for a nonexistent product should return 0 rating, 0 reviews."""
        response = test_client.get("/api/products/9999/rating")
        assert response.status_code == 200
        rating = response.json()
        assert rating["average_rating"] == 0.0
        assert rating["review_count"] == 0


class TestReviewEndpoints:
    """Test product review endpoints."""

    def test_get_reviews(self, test_client):
        response = test_client.get("/api/products/1/reviews")
        assert response.status_code == 200
        reviews = response.json()
        assert isinstance(reviews, list)
        assert len(reviews) > 0

    def test_review_structure(self, test_client):
        response = test_client.get("/api/products/1/reviews")
        review = response.json()[0]
        required = {"id", "product_id", "rating", "reviewer_name", "review_text"}
        assert required.issubset(set(review.keys()))


class TestCategoryEndpoints:
    """Test category endpoint."""

    def test_list_categories(self, test_client):
        response = test_client.get("/api/categories")
        assert response.status_code == 200
        categories = response.json()
        assert isinstance(categories, list)
        assert len(categories) == 9  # 9 distinct categories
        for cat in categories:
            assert "name" in cat
            assert "count" in cat


class TestOrderEndpoints:
    """Test order endpoints."""

    def test_list_orders_initially_empty(self, test_client, monkeypatch):
        from shopping_ai.backend import auth

        monkeypatch.setattr(auth, "AUTH_SECRET", "test-secret-for-isolated-order-tests")
        assert test_client.get("/api/orders").status_code == 401
        registration = test_client.post(
            "/api/auth/register",
            json={"email": "orders@example.com", "password": "order-test-password"},
        )
        assert registration.status_code == 200
        token = registration.json()["access_token"]
        response = test_client.get("/api/orders", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        orders = response.json()
        assert isinstance(orders, list)
        assert len(orders) == 0
