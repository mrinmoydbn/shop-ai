"""
Reviews API — reads from the `reviews` table in store.db and returns
aggregated rating information for products.
"""

from shopping_ai.backend.database import get_connection


def get_product_rating(product_id: int) -> dict:
    """Return average rating and review count for a single product."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT AVG(rating), COUNT(*) FROM reviews WHERE product_id = ?",
        (product_id,),
    )
    row = cursor.fetchone()
    conn.close()

    avg = round(row[0], 2) if row and row[0] is not None else 0.0
    count = row[1] if row else 0
    return {"product_id": product_id, "average_rating": avg, "review_count": count}


def get_ratings_for_products(product_ids: list[int]) -> list[dict]:
    """Return ratings for a list of product IDs."""
    if not product_ids:
        return []
    conn = get_connection()
    cursor = conn.cursor()
    placeholders = ",".join("?" * len(product_ids))
    cursor.execute(
        f"""
        SELECT product_id, AVG(rating), COUNT(*)
        FROM reviews
        WHERE product_id IN ({placeholders})
        GROUP BY product_id
        """,
        product_ids,
    )
    rows = cursor.fetchall()
    conn.close()

    ratings_map = {r[0]: {"average_rating": round(r[1], 2), "review_count": r[2]} for r in rows}
    return [
        {
            "product_id": pid,
            "average_rating": ratings_map.get(pid, {}).get("average_rating", 0.0),
            "review_count":   ratings_map.get(pid, {}).get("review_count", 0),
        }
        for pid in product_ids
    ]


def get_product_reviews(product_id: int) -> list[dict]:
    """Return all reviews for a single product."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, product_id, rating, reviewer_name, review_text FROM reviews WHERE product_id = ?",
        (product_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "product_id": r[1],
            "rating": r[2],
            "reviewer_name": r[3],
            "review_text": r[4],
        }
        for r in rows
    ]
