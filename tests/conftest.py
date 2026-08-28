"""
Pytest fixtures for ShopAI tests.
Creates an isolated test database so tests never modify the real store.db.
"""

import os
import sys
import pytest
import tempfile

# Ensure the project root is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture(autouse=True)
def test_database(monkeypatch, tmp_path):
    """
    Create a temporary SQLite database for each test.
    Patches DB_PATH in all modules so no test touches the real database.
    """
    test_db = str(tmp_path / "test_store.db")

    # Patch config first
    import shopping_ai.config as config
    monkeypatch.setattr(config, "DB_PATH", test_db)

    # Patch database module (it imports DB_PATH at module load time)
    import shopping_ai.backend.database as db_mod
    monkeypatch.setattr(db_mod, "DB_PATH", test_db)

    # Initialize the test database with tables and seed data
    db_mod.init_db()

    yield test_db


@pytest.fixture
def test_client(test_database):
    """Create a FastAPI test client."""
    from fastapi.testclient import TestClient
    from shopping_ai.backend.server import app
    return TestClient(app)
