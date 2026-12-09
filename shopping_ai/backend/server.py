"""
FastAPI server for the Shopping AI backend.
Provides REST endpoints for products, reviews, orders, and the AI chat agent.
"""

import os
import secrets
import sqlite3

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional

from shopping_ai.config import DB_PATH, API_HOST, API_PORT, setup_logging
from shopping_ai.backend.database import create_tables, get_connection, init_db, seed_data
from shopping_ai.backend.models import (
    AuthResponse, ChatRequest, ChatResponse, Credentials, GuestChatRequest, RegistrationRequest,
)
from shopping_ai.backend.auth import (
    create_access_token, get_current_user, hash_password, normalize_email,
    validate_auth_secret, validate_password, verify_password,
)
from shopping_ai.backend.reviews_api import (
    get_product_rating, get_ratings_for_products, get_product_reviews,
)

logger = setup_logging("shopai.api")

# ---------------------------------------------------------------------------
# Initialize DB if it doesn't exist
# ---------------------------------------------------------------------------
if not os.path.exists(DB_PATH):
    logger.info("Database not found at %s — initializing...", DB_PATH)
    init_db()
else:
    # Apply additive schema changes to existing local databases at startup.
    create_tables()
    conn = get_connection()
    try:
        has_products = conn.execute("SELECT EXISTS(SELECT 1 FROM products)").fetchone()[0]
    finally:
        conn.close()
    if not has_products:
        seed_data()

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
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _auth_response(user_id: int, email: str) -> AuthResponse:
    return AuthResponse(
        access_token=create_access_token(user_id),
        user={"id": user_id, "email": email},
    )


@app.post("/api/auth/register", response_model=AuthResponse, summary="Create an account")
def register(request: RegistrationRequest):
    validate_auth_secret()
    email = normalize_email(request.email)
    validate_password(request.password)
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            (email, hash_password(request.password)),
        )
        conn.commit()
        user_id = cursor.lastrowid
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="An account with that email already exists") from exc
    finally:
        conn.close()
    return _auth_response(user_id, email)


@app.post("/api/auth/login", response_model=AuthResponse, summary="Sign in")
def login(request: Credentials):
    validate_auth_secret()
    email = normalize_email(request.email)
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, email, password_hash FROM users WHERE email = ? COLLATE NOCASE",
            (email,),
        ).fetchone()
    finally:
        conn.close()
    if row is None or not verify_password(request.password, row[2]):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    return _auth_response(row[0], row[1])


@app.get("/api/auth/me", summary="Get the signed-in account")
def get_me(user: dict = Depends(get_current_user)):
    return user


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
    product_ids = [r[0] for r in rows]
    ratings = {
        rating["product_id"]: rating
        for rating in get_ratings_for_products(product_ids)
    }

    return [
        {
            "id": r[0], "name": r[1], "category": r[2], "price": r[3],
            "description": r[4], "is_organic": bool(r[5]), "image_url": r[6],
            "average_rating": ratings.get(r[0], {}).get("average_rating", 0.0),
            "review_count": ratings.get(r[0], {}).get("review_count", 0),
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

@app.get("/api/orders", summary="List the signed-in user's orders")
def list_orders(user: dict = Depends(get_current_user)):
    """List orders belonging to the signed-in account only."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, product_id, product_name, price, quantity, ordered_at FROM orders "
        "WHERE user_id = ? ORDER BY ordered_at DESC",
        (user["id"],),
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

def _start_or_check_session(session_id: str, user_id: int) -> None:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT user_id, is_active FROM chat_sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if row is None:
            try:
                conn.execute(
                    "INSERT INTO chat_sessions (session_id, user_id) VALUES (?, ?)",
                    (session_id, user_id),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                # Two requests may try to initialize the same session together.
                conn.rollback()
                row = conn.execute(
                    "SELECT user_id, is_active FROM chat_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if row is None or row[0] != user_id or not row[1]:
                    raise HTTPException(status_code=404, detail="Chat session not found")
        elif row[0] != user_id or not row[1]:
            raise HTTPException(status_code=404, detail="Chat session not found")
    finally:
        conn.close()


@app.post("/api/chat", response_model=ChatResponse, summary="Chat with AI agent")
def chat(request: ChatRequest, user: dict = Depends(get_current_user)):
    """Send a message using a session owned by the signed-in account."""
    from shopping_ai.backend.agent import chat_with_agent

    session_id = request.session_id or secrets.token_urlsafe(32)
    if len(session_id) > 128:
        raise HTTPException(status_code=422, detail="Invalid session ID")
    _start_or_check_session(session_id, user["id"])
    try:
        response = chat_with_agent(request.message, session_id, user["id"])
        return ChatResponse(response=response, session_id=session_id)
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


@app.post("/api/chat/guest", summary="Browse with a request-scoped Gemini key")
def guest_chat(request: GuestChatRequest, x_gemini_key: str = Header()):
    """Allow catalog-only live chat with a visitor's own credential."""
    if not x_gemini_key.strip() or len(x_gemini_key) > 256:
        raise HTTPException(status_code=400, detail="Enter a valid Gemini API key.")
    from shopping_ai.backend.agent import chat_with_guest_agent

    try:
        return {"response": chat_with_guest_agent(request.messages, x_gemini_key)}
    except Exception:
        # Provider errors can contain credential-bearing request details.
        raise HTTPException(
            status_code=502, detail="Gemini could not respond. Check your key and quota, then try again."
        ) from None


@app.post("/api/chat/reset", summary="Start a new private chat session")
def reset_chat(session_id: str, user: dict = Depends(get_current_user)):
    """Revoke the caller's current session and create a new private one."""
    conn = get_connection()
    replacement = secrets.token_urlsafe(32)
    try:
        cursor = conn.execute(
            "UPDATE chat_sessions SET is_active = 0, revoked_at = datetime('now') "
            "WHERE session_id = ? AND user_id = ? AND is_active = 1",
            (session_id, user["id"]),
        )
        if cursor.rowcount != 1:
            raise HTTPException(status_code=404, detail="Chat session not found")
        conn.execute(
            "INSERT INTO chat_sessions (session_id, user_id) VALUES (?, ?)",
            (replacement, user["id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return {"session_id": replacement}


# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------

@app.get("/health", include_in_schema=False)
@app.get("/api/health", summary="Health check")
def health():
    """Check if the API and database are healthy."""
    return {"status": "healthy", "database": os.path.exists(DB_PATH)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=API_HOST, port=API_PORT, reload=True)
