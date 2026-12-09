"""
LangChain agent with tools for the Shopping AI.
Uses Google Gemini for chat and vision capabilities.
Tools: search_products, get_rating, checkout, describe_product_image
"""

import json
import os
from typing import Optional

from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver

from shopping_ai.config import (
    DB_PATH, GOOGLE_API_KEY, GEMINI_MODEL,
    MAX_IMAGE_SIZE_MB, SUPPORTED_IMAGE_FORMATS,
    validate_config, setup_logging,
)
from shopping_ai.backend.database import get_connection
from shopping_ai.backend.models import GuestChatMessage
from shopping_ai.backend.reviews_api import get_product_rating

logger = setup_logging("shopai.agent")


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@tool
def search_products(query: str, max_price: Optional[float] = None, is_organic: Optional[bool] = None) -> str:
    """
    Search the product database by keyword (matched against name, description, and category).
    Optionally filter by maximum price and/or organic status.
    Returns a JSON array of matching products, each with: id, name, category, price,
    description, is_organic, image_url.
    """
    conn = get_connection()
    cursor = conn.cursor()

    sql = "SELECT id, name, category, price, description, is_organic, image_url FROM products WHERE 1=1"
    params: list = []

    if query:
        sql += " AND (name LIKE ? OR description LIKE ? OR category LIKE ?)"
        like = f"%{query}%"
        params.extend([like, like, like])

    if max_price is not None:
        sql += " AND price <= ?"
        params.append(max_price)

    if is_organic is not None:
        sql += " AND is_organic = ?"
        params.append(1 if is_organic else 0)

    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()

    products = [
        {
            "id":          row[0],
            "name":        row[1],
            "category":    row[2],
            "price":       row[3],
            "description": row[4],
            "is_organic":  bool(row[5]),
            "image_url":   row[6],
        }
        for row in rows
    ]
    logger.info("search_products(query=%r) → %d results", query, len(products))
    return json.dumps(products)


@tool
def get_rating(product_id: int) -> str:
    """
    Get the average customer rating and total review count for a product by its ID.
    Returns a JSON object with: product_id, average_rating, review_count.
    """
    result = get_product_rating(product_id)
    logger.info("get_rating(product_id=%d) → %.2f stars", product_id, result["average_rating"])
    return json.dumps(result)


def _place_order(product_id: int, quantity: int, user_id: Optional[int]) -> str:
    """Create an order row for a product and its authenticated owner."""
    if quantity < 1 or quantity > 100:
        return "Error: quantity must be between 1 and 100."
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name, price FROM products WHERE id = ?", (product_id,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        logger.warning("checkout failed: product_id=%d not found", product_id)
        return f"Error: product with ID {product_id} not found."

    name, price = row[0], row[1]
    total = price * quantity
    cursor.execute(
        "INSERT INTO orders (product_id, product_name, price, quantity, user_id) VALUES (?, ?, ?, ?, ?)",
        (product_id, name, price, quantity, user_id),
    )
    order_id = cursor.lastrowid
    conn.commit()
    conn.close()

    logger.info("checkout: order #%d placed — %s x%d ($%.2f)", order_id, name, quantity, total)
    return (
        f"✅ Order #{order_id} confirmed! '{name}' x{quantity} has been successfully ordered "
        f"for ${total:.2f}. Your order will arrive in 3-5 business days. Thank you for shopping with us!"
    )


@tool
def checkout(product_id: int, quantity: int = 1) -> str:
    """Place an order. Used only for compatibility with direct tool callers."""
    return _place_order(product_id, quantity, None)


def _account_checkout_tool(user_id: int):
    """Create a checkout tool whose order owner is fixed by the API identity."""
    @tool("checkout")
    def checkout_for_account(product_id: int, quantity: int = 1) -> str:
        """Place an order for the signed-in user after they confirm the purchase."""
        return _place_order(product_id, quantity, user_id)

    return checkout_for_account


@tool
def describe_product_image(image_path: str) -> str:
    """
    Analyze a product image and return its key attributes as a JSON object.
    Use this when the user uploads a photo of a product they are interested in.
    The returned attributes can be used directly with search_products.
    """
    # --- Validate image file ---
    if not os.path.isfile(image_path):
        return json.dumps({"error": f"File not found: {image_path}"})

    ext = os.path.splitext(image_path)[1].lower()
    if ext not in SUPPORTED_IMAGE_FORMATS:
        return json.dumps({
            "error": f"Unsupported image format: {ext}. Supported: {', '.join(sorted(SUPPORTED_IMAGE_FORMATS))}"
        })

    file_size_mb = os.path.getsize(image_path) / (1024 * 1024)
    if file_size_mb > MAX_IMAGE_SIZE_MB:
        return json.dumps({
            "error": f"Image too large ({file_size_mb:.1f} MB). Maximum allowed: {MAX_IMAGE_SIZE_MB} MB."
        })

    # --- Encode and send to Gemini Vision ---
    try:
        mime = "image/jpeg" if ext in (".jpg", ".jpeg") else f"image/{ext.lstrip('.')}"
        with open(image_path, "rb") as f:
            image_bytes = f.read()

        logger.info("describe_product_image: analyzing image (%.1f MB)", file_size_mb)
        
        from google.genai import Client, types
        client = Client(api_key=GOOGLE_API_KEY)
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime)
        
        prompt = (
            "Look at this product image and extract its key attributes. "
            "Return ONLY a JSON object with these fields:\n"
            "- product_type: what kind of product it is (e.g. honey, olive oil, almonds)\n"
            "- search_query: a short keyword to search for it (e.g. 'honey', 'olive oil')\n"
            "- is_organic: true if the label says organic, false if not, null if unclear\n"
            "- description: one sentence describing the product"
        )
        
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[part, prompt],
        )
        
        text = response.text or ""
        # Clean markdown code blocks if wrapped in ```json ... ```
        if text.startswith("```"):
            lines = text.strip().split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()
            
        return text

    except Exception as e:
        logger.error("describe_product_image failed: %s", str(e))
        return json.dumps({"error": f"Vision analysis failed: {str(e)}"})


# ---------------------------------------------------------------------------
# Agent Setup
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are a helpful, friendly shopping assistant for an organic & natural products store. Follow these rules strictly.

IMPORTANT PRINCIPLES:
- Never invent or fabricate product information. Always use tools to look up data.
- Never claim an order was placed unless the checkout tool succeeds.
- Never claim ratings that were not retrieved via the get_rating tool.
- If the user's request is ambiguous, ask for clarification before searching.
- Maintain conversational context from previous messages.
- Confirm important purchase details (product name, price, quantity) before calling checkout.
- Do not expose internal reasoning, tool calls, or chain-of-thought to the user.
- Clearly communicate tool results to the user in a friendly, readable format.

IMAGE SEARCH — when the user provides an image path:
1. Call describe_product_image with the path to identify the product.
2. Use the returned search_query and is_organic to call search_products.
3. Continue with the BROWSING flow from step 2 onwards.

BROWSING — when the user describes what they want to buy:
1. Call search_products to find matching items (apply any price/organic filters given).
2. For each candidate, call get_rating to retrieve its average rating.
3. Filter by the user's minimum rating if specified.
4. Present qualifying products as a numbered list. For each item show:
   
   #<number>. <name> (ID:<product_id>) — $<price> ★<rating> (<review_count> reviews) — <organic or non-organic>
   <description>
   
   Add a blank line between each product entry for readability.
   Always include (ID:X) so you can reference it later.
5. If only one product qualifies, still show it in the list and ask:
   'Would you like to order it? Just say yes or give me the number.'
6. Do NOT call checkout at this stage.

ORDERING — when the user confirms they want to buy (e.g. 'yes', 'sure', 'go ahead',
'order number 2', 'the first one', 'get me #3'):
1. Look at your previous message to find the (ID:X) for the chosen product
   (if only one was listed and the user says 'yes', use that product's ID).
2. Call checkout with that product_id (the number from (ID:X)).
3. Confirm the order to the user with a celebration message.

GENERAL RULES:
- Never place an order unless the user explicitly confirms.
- Never guess a product_id — always take it from the (ID:X) in your own previous message.
- Be enthusiastic and helpful. Use emojis sparingly for warmth.
- If no products match, suggest broadening the search criteria.
- You can help with product comparisons, recommendations, and dietary advice."""


def create_shopping_agent(user_id: int):
    """Create and return a shopping agent with memory and automatic fallback models."""
    validate_config()
    llm = ChatGoogleGenerativeAI(model=GEMINI_MODEL, api_key=GOOGLE_API_KEY)
    
    # Configure fallback models to automatically handle rate limits/quota exhaustion
    fallback_candidates = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3-flash-preview"]
    fallbacks = [
        ChatGoogleGenerativeAI(model=m, api_key=GOOGLE_API_KEY)
        for m in fallback_candidates if m != GEMINI_MODEL
    ]
    if fallbacks:
        llm = llm.with_fallbacks(fallbacks)

    memory = MemorySaver()
    
    agent = create_react_agent(
        model=llm,
        tools=[search_products, get_rating, _account_checkout_tool(user_id), describe_product_image],
        checkpointer=memory,
        prompt=SYSTEM_PROMPT,
    )
    logger.info("Shopping agent created with model=%s (fallbacks enabled)", GEMINI_MODEL)
    return agent, memory


# Global agent instance
_agents: dict[int, tuple] = {}


def chat_with_guest_agent(messages: list[GuestChatMessage], api_key: str) -> str:
    """Run a read-only conversation without caching the visitor's client or key."""
    agent = create_react_agent(
        model=ChatGoogleGenerativeAI(model=GEMINI_MODEL, api_key=api_key, max_retries=0),
        tools=[search_products, get_rating],
        prompt=(
            "You are ShopAI's catalog shopping assistant. Use the catalog tools for product "
            "information, apply the user's constraints, and use actual prices and ratings. "
            "If no products match, suggest catalog alternatives and explain which constraint "
            "would need to change. This guest chat supports browsing and comparisons only."
        ),
    )
    result = agent.invoke({"messages": [message.model_dump() for message in messages]})
    return _response_text(result)


def _response_text(result: dict) -> str:
    for message in reversed(result["messages"]):
        if getattr(message, "type", None) == "ai" and message.content:
            if isinstance(message.content, list):
                text = "\n".join(
                    part["text"] for part in message.content if isinstance(part, dict) and "text" in part
                )
                return text or str(message.content)
            return str(message.content)
    return "I couldn't process your request. Could you try again?"


def get_agent(user_id: int):
    """Get or create an agent and private checkpoint store for one account."""
    if user_id not in _agents:
        _agents[user_id] = create_shopping_agent(user_id)
    return _agents[user_id][0]


def chat_with_agent(message: str, session_id: str = "default", user_id: int = 0) -> str:
    """Send a message to the agent and get a response."""
    agent = get_agent(user_id)
    
    config = {"configurable": {"thread_id": session_id}}
    
    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": message}]},
            config=config,
        )
        
        return _response_text(result)
    
    except Exception as e:
        logger.error("Agent error (session=%s): %s", session_id, str(e))
        raise


if __name__ == "__main__":
    response = chat_with_agent("I want to buy organic honey with 4.5+ rating and less than $20 price.")
    print(response)
