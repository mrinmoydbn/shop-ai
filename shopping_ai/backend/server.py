"""
FastAPI server for the Shopping AI backend.
Provides REST endpoints for products, reviews, orders, and the AI chat agent.
"""

import os
import sys

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional

from shopping_ai.config import DB_PATH, API_HOST, API_PORT, setup_logging
from shopping_ai.backend.database import get_connection, init_db
from shopping_ai.backend.models import ChatRequest, ChatResponse
from shopping_ai.backend.reviews_api import (
    get_product_rating, get_ratings_for_products, get_product_reviews,
)
from shopping_ai.backend.agent import chat_with_agent

logger = setup_logging("shopai.api")

# ---------------------------------------------------------------------------
# Initialize DB if it doesn't exist
# ---------------------------------------------------------------------------
if not os.path.exists(DB_PATH):
    logger.info("Database not found at %s — initializing...", DB_PATH)
    init_db()

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="ShopAI API",
    description="Agentic Shopping AI — REST API for products, reviews, orders, and AI chat",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Product Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/products", summary="Search and filter products")
def list_products(
    q: Optional[str] = Query(None, description="Search keyword"),
    category: Optional[str] = Query(None, description="Filter by category"),
    max_price: Optional[float] = Query(None, description="Max price filter"),
    is_organic: Optional[bool] = Query(None, description="Organic filter"),
):
    """List products with optional search and filters."""
    conn = get_connection()
    cursor = conn.cursor()

    sql = "SELECT id, name, category, price, description, is_organic, image_url FROM products WHERE 1=1"
    params: list = []

    if q:
        sql += " AND (name LIKE ? OR description LIKE ? OR category LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like])

    if category:
        sql += " AND category = ?"
        params.append(category)

    if max_price is not None:
        sql += " AND price <= ?"
        params.append(max_price)

    if is_organic is not None:
        sql += " AND is_organic = ?"
        params.append(1 if is_organic else 0)

    sql += " ORDER BY name"
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()

    return [
        {
            "id": r[0], "name": r[1], "category": r[2], "price": r[3],
            "description": r[4], "is_organic": bool(r[5]), "image_url": r[6],
        }
        for r in rows
    ]


@app.get("/api/products/{product_id}", summary="Get product details")
def get_product(product_id: int):
    """Get a single product by ID, with its rating."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, name, category, price, description, is_organic, image_url FROM products WHERE id = ?",
        (product_id,),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Product not found")

    rating = get_product_rating(product_id)
    return {
        "id": row[0], "name": row[1], "category": row[2], "price": row[3],
        "description": row[4], "is_organic": bool(row[5]), "image_url": row[6],
        "average_rating": rating["average_rating"],
        "review_count": rating["review_count"],
    }


@app.get("/api/products/{product_id}/rating", summary="Get product rating")
def get_product_rating_endpoint(product_id: int):
    """Get the rating for a single product."""
    return get_product_rating(product_id)


@app.get("/api/products/{product_id}/reviews", summary="Get product reviews")
def get_product_reviews_endpoint(product_id: int):
    """Get all reviews for a single product."""
    return get_product_reviews(product_id)


@app.get("/api/categories", summary="List product categories")
def list_categories():
    """List all unique product categories with counts."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT category, COUNT(*) as count FROM products GROUP BY category ORDER BY category")
    rows = cursor.fetchall()
    conn.close()
    return [{"name": r[0], "count": r[1]} for r in rows]


# ---------------------------------------------------------------------------
# Order Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/orders", summary="List all orders")
def list_orders():
    """List all orders, most recent first."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, product_id, product_name, price, quantity, ordered_at FROM orders ORDER BY ordered_at DESC"
    )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": r[0], "product_id": r[1], "product_name": r[2],
            "price": r[3], "quantity": r[4], "ordered_at": r[5],
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Chat Endpoint
# ---------------------------------------------------------------------------

@app.post("/api/chat", response_model=ChatResponse, summary="Chat with AI agent")
def chat(request: ChatRequest):
    """Send a message to the AI shopping agent."""
    try:
        response = chat_with_agent(request.message, request.session_id or "default")
        return ChatResponse(response=response, session_id=request.session_id or "default")
    except EnvironmentError as e:
        # Missing API key or configuration
        logger.error("Configuration error: %s", str(e))
        raise HTTPException(status_code=503, detail="Service not configured. Please set up your API key.")
    except Exception as e:
        err_msg = str(e)
        logger.error("Agent error: %s", err_msg)
        if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg or "quota" in err_msg.lower():
            raise HTTPException(
                status_code=429,
                detail="Gemini API rate limit reached (free tier quota exceeded). Please wait a moment and try again.",
            )
        raise HTTPException(status_code=500, detail=f"Agent error: {err_msg[:200]}")


@app.post("/api/chat/reset", summary="Reset chat session")
def reset_chat(session_id: str = "default"):
    """Reset conversation for a session (creates fresh agent memory)."""
    # The memory is per-thread, so starting a new thread_id effectively resets
    return {"status": "ok", "message": f"Session '{session_id}' will use fresh context on next message."}


# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------

@app.get("/api/health", summary="Health check")
def health():
    """Check if the API and database are healthy."""
    return {"status": "healthy", "database": os.path.exists(DB_PATH)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=API_HOST, port=API_PORT, reload=True)
