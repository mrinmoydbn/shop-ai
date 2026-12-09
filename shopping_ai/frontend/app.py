"""
Streamlit Chat UI for the Agentic Shopping AI.
Premium dark-themed interface with product catalog sidebar, order history, and AI chat.
"""

import os
import sys
import secrets
import time
import tempfile
import html
import threading
from pathlib import Path
from urllib.parse import urlsplit

# Add project root to path so shopping_ai package is importable
PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st
import requests

# Streamlit exports top-level secrets to the process when it loads them.
try:
    len(st.secrets)
except FileNotFoundError:
    pass

from shopping_ai.config import API_PORT, DB_PATH, GOOGLE_API_KEY, SHOPAI_API_URL, setup_logging
from shopping_ai.frontend.demo import show_demo_queries, show_guest_chat

logger = setup_logging("shopai.frontend")

# ---------------------------------------------------------------------------
# Page Config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="ShopAI — Intelligent Shopping Assistant",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

def is_local_api(api_url: str) -> bool:
    url = urlsplit(api_url)
    return (
        url.scheme == "http"
        and url.netloc in {f"127.0.0.1:{API_PORT}", f"localhost:{API_PORT}"}
        and not (url.path.rstrip("/") or url.query or url.fragment)
    )


def backend_is_healthy(api_url: str) -> bool:
    try:
        response = requests.get(f"{api_url}/health", timeout=1.0, allow_redirects=False)
        if response.status_code == 404:
            # Support existing separately deployed ShopAI backends.
            response = requests.get(f"{api_url}/api/health", timeout=1.0, allow_redirects=False)
        return response.status_code == 200 and response.json().get("status") == "healthy"
    except (requests.RequestException, ValueError, AttributeError):
        return False


@st.cache_resource(show_spinner="Starting Shopping Assistant backend...")
def _ensure_embedded_backend(api_url: str) -> bool:
    api_url = api_url.rstrip("/")
    if backend_is_healthy(api_url):
        return True
    if not is_local_api(api_url):
        raise RuntimeError("Could not reach the configured ShopAI backend.")

    import uvicorn

    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    config = uvicorn.Config(
        "shopping_ai.backend.server:app",
        host="127.0.0.1", port=API_PORT, log_level="warning", log_config=None,
    )
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    worker = threading.Thread(target=server.run, name="shopai-backend", daemon=True)
    worker.start()
    deadline = time.monotonic() + 30
    while worker.is_alive() and time.monotonic() < deadline:
        if backend_is_healthy(api_url):
            return True
        time.sleep(0.25)
    raise RuntimeError("The ShopAI backend could not start. Check the application logs.")


def api_headers():
    token = st.session_state.get("access_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def api_get(path: str, *, params=None, authenticated=True):
    headers = api_headers() if authenticated else {}
    response = requests.get(f"{SHOPAI_API_URL.rstrip('/')}{path}", params=params, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()


def api_post(path: str, *, payload=None, params=None, authenticated=True):
    headers = api_headers() if authenticated else {}
    response = requests.post(
        f"{SHOPAI_API_URL.rstrip('/')}{path}", json=payload, params=params, headers=headers, timeout=30
    )
    response.raise_for_status()
    return response.json()


# ---------------------------------------------------------------------------
# Account access
# ---------------------------------------------------------------------------
try:
    _ensure_embedded_backend(SHOPAI_API_URL)
except RuntimeError as exc:
    st.error(str(exc))
    st.stop()

offer_guest_chat = not GOOGLE_API_KEY and is_local_api(SHOPAI_API_URL)

if "access_token" not in st.session_state:
    st.title("🛍️ ShopAI")
    show_demo_queries(api_get)
    if offer_guest_chat:
        show_guest_chat(SHOPAI_API_URL)
    st.caption("Sign in or create an account to access your private chats and orders.")
    sign_in_tab, register_tab = st.tabs(["Sign in", "Create account"])

    with sign_in_tab:
        with st.form("sign_in_form"):
            login_email = st.text_input("Email", key="login_email")
            login_password = st.text_input("Password", type="password", key="login_password")
            login_submitted = st.form_submit_button("Sign in", use_container_width=True)
        if login_submitted:
            try:
                auth = api_post(
                    "/api/auth/login", payload={"email": login_email, "password": login_password},
                    authenticated=False,
                )
                st.session_state.access_token = auth["access_token"]
                st.session_state.user = auth["user"]
                st.session_state.messages = []
                st.session_state.session_id = secrets.token_urlsafe(32)
                st.rerun()
            except requests.HTTPError as exc:
                st.error(exc.response.json().get("detail", "Sign in failed"))
            except requests.RequestException:
                st.error("Could not reach the ShopAI backend.")

    with register_tab:
        with st.form("register_form"):
            register_email = st.text_input("Email", key="register_email")
            register_password = st.text_input(
                "Password (at least 12 characters)", type="password", key="register_password"
            )
            register_submitted = st.form_submit_button("Create account", use_container_width=True)
        if register_submitted:
            try:
                auth = api_post(
                    "/api/auth/register", payload={"email": register_email, "password": register_password},
                    authenticated=False,
                )
                st.session_state.access_token = auth["access_token"]
                st.session_state.user = auth["user"]
                st.session_state.messages = []
                st.session_state.session_id = secrets.token_urlsafe(32)
                st.rerun()
            except requests.HTTPError as exc:
                st.error(exc.response.json().get("detail", "Account creation failed"))
            except requests.RequestException:
                st.error("Could not reach the ShopAI backend.")
    st.stop()

try:
    st.session_state.user = api_get("/api/auth/me")
except requests.HTTPError as exc:
    if exc.response.status_code == 401:
        for key in ("access_token", "user", "messages", "session_id"):
            st.session_state.pop(key, None)
        st.rerun()
    st.error("Could not validate your account with the backend.")
    st.stop()
except requests.RequestException:
    st.error("Could not reach the ShopAI backend.")
    st.stop()

# ---------------------------------------------------------------------------
# Premium Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
    
    /* === ROOT VARIABLES === */
    :root {
        --bg-primary: #0a0a0f;
        --bg-secondary: #12121a;
        --bg-tertiary: #1a1a2e;
        --bg-card: #16162a;
        --bg-glass: rgba(22, 22, 42, 0.7);
        --text-primary: #e8e8f0;
        --text-secondary: #9898b0;
        --text-muted: #6868a0;
        --accent-primary: #7c3aed;
        --accent-secondary: #a855f7;
        --accent-gradient: linear-gradient(135deg, #7c3aed, #a855f7, #c084fc);
        --accent-glow: rgba(124, 58, 237, 0.3);
        --success: #10b981;
        --warning: #f59e0b;
        --danger: #ef4444;
        --border-subtle: rgba(148, 148, 200, 0.1);
        --border-accent: rgba(124, 58, 237, 0.3);
        --shadow-lg: 0 10px 40px rgba(0, 0, 0, 0.4);
        --shadow-glow: 0 0 30px rgba(124, 58, 237, 0.15);
        --radius-sm: 8px;
        --radius-md: 12px;
        --radius-lg: 16px;
        --radius-xl: 20px;
    }

    /* === GLOBAL === */
    .stApp {
        background: var(--bg-primary) !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
        color: var(--text-primary) !important;
    }
    
    .stApp > header {
        background: transparent !important;
    }
    
    .block-container {
        padding-top: 1rem !important;
        max-width: 1200px !important;
    }

    /* === SCROLLBAR === */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: var(--bg-primary); }
    ::-webkit-scrollbar-thumb { background: var(--accent-primary); border-radius: 3px; }

    /* === SIDEBAR === */
    [data-testid="stSidebar"] {
        background: var(--bg-secondary) !important;
        border-right: 1px solid var(--border-subtle) !important;
    }
    
    [data-testid="stSidebar"] .stMarkdown p,
    [data-testid="stSidebar"] .stMarkdown li,
    [data-testid="stSidebar"] .stMarkdown span {
        color: var(--text-secondary) !important;
        font-size: 0.88rem !important;
    }
    
    [data-testid="stSidebar"] .stSelectbox label,
    [data-testid="stSidebar"] .stNumberInput label {
        color: var(--text-secondary) !important;
        font-weight: 500 !important;
    }

    /* === HERO HEADER === */
    .hero-header {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
        border: 1px solid var(--border-accent);
        border-radius: var(--radius-xl);
        padding: 2rem 2.5rem;
        margin-bottom: 1.5rem;
        text-align: center;
        position: relative;
        overflow: hidden;
        box-shadow: var(--shadow-glow);
    }
    
    .hero-header::before {
        content: '';
        position: absolute;
        top: -50%;
        left: -50%;
        width: 200%;
        height: 200%;
        background: radial-gradient(circle at 30% 50%, rgba(124, 58, 237, 0.1), transparent 60%),
                    radial-gradient(circle at 70% 50%, rgba(168, 85, 247, 0.08), transparent 60%);
        animation: pulse-bg 8s ease-in-out infinite;
    }
    
    @keyframes pulse-bg {
        0%, 100% { transform: scale(1); opacity: 0.5; }
        50% { transform: scale(1.05); opacity: 1; }
    }
    
    .hero-title {
        font-size: 2rem;
        font-weight: 800;
        background: var(--accent-gradient);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin: 0;
        position: relative;
        z-index: 1;
        letter-spacing: -0.02em;
    }
    
    .hero-subtitle {
        color: var(--text-secondary);
        font-size: 0.95rem;
        margin-top: 0.5rem;
        position: relative;
        z-index: 1;
        font-weight: 400;
    }

    /* === CHAT MESSAGES === */
    [data-testid="stChatMessage"] {
        background: var(--bg-card) !important;
        border: 1px solid var(--border-subtle) !important;
        border-radius: var(--radius-lg) !important;
        padding: 1.2rem !important;
        margin-bottom: 0.8rem !important;
        box-shadow: 0 2px 12px rgba(0,0,0,0.2) !important;
        animation: fadeInUp 0.3s ease-out;
    }
    
    @keyframes fadeInUp {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    [data-testid="stChatMessage"] p {
        color: var(--text-primary) !important;
        line-height: 1.65 !important;
        font-size: 0.93rem !important;
    }

    /* === CHAT INPUT === */
    [data-testid="stChatInput"] {
        background: var(--bg-secondary) !important;
        border: 1px solid var(--border-accent) !important;
        border-radius: var(--radius-lg) !important;
    }
    
    [data-testid="stChatInput"] textarea {
        color: var(--text-primary) !important;
        background: transparent !important;
        font-family: 'Inter', sans-serif !important;
    }

    /* === PRODUCT CARD === */
    .product-card {
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: var(--radius-md);
        padding: 1rem 1.2rem;
        margin-bottom: 0.8rem;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
        cursor: default;
    }
    
    .product-card:hover {
        border-color: var(--accent-primary);
        box-shadow: var(--shadow-glow);
        transform: translateY(-1px);
    }
    
    .product-name {
        font-size: 0.9rem;
        font-weight: 600;
        color: var(--text-primary);
        margin-bottom: 0.3rem;
    }
    
    .product-meta {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-top: 0.4rem;
    }
    
    .product-price {
        font-size: 1rem;
        font-weight: 700;
        background: var(--accent-gradient);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    
    .product-rating {
        color: #fbbf24;
        font-size: 0.82rem;
        font-weight: 500;
    }
    
    .product-desc {
        color: var(--text-muted);
        font-size: 0.78rem;
        margin-top: 0.3rem;
        line-height: 1.4;
    }
    
    .badge-organic {
        display: inline-block;
        background: linear-gradient(135deg, #059669, #10b981);
        color: #ffffff;
        padding: 2px 8px;
        border-radius: 20px;
        font-size: 0.68rem;
        font-weight: 600;
        letter-spacing: 0.03em;
        text-transform: uppercase;
    }
    
    .badge-category {
        display: inline-block;
        background: rgba(124, 58, 237, 0.15);
        color: var(--accent-secondary);
        padding: 2px 8px;
        border-radius: 20px;
        font-size: 0.68rem;
        font-weight: 500;
    }

    /* === ORDER CARD === */
    .order-card {
        background: var(--bg-tertiary);
        border: 1px solid var(--border-subtle);
        border-radius: var(--radius-sm);
        padding: 0.8rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.82rem;
    }
    
    .order-card .order-id {
        font-weight: 600;
        color: var(--accent-secondary);
    }
    
    .order-card .order-product {
        color: var(--text-primary);
        font-weight: 500;
    }
    
    .order-card .order-details {
        color: var(--text-muted);
        font-size: 0.75rem;
    }

    /* === SECTION HEADER === */
    .section-header {
        font-size: 0.85rem;
        font-weight: 700;
        color: var(--text-secondary);
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin: 1.2rem 0 0.6rem 0;
        padding-bottom: 0.4rem;
        border-bottom: 1px solid var(--border-subtle);
    }

    /* === STATS ROW === */
    .stats-container {
        display: flex;
        gap: 0.6rem;
        margin-bottom: 1.2rem;
    }
    
    .stat-card {
        flex: 1;
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: var(--radius-md);
        padding: 0.8rem;
        text-align: center;
    }
    
    .stat-value {
        font-size: 1.3rem;
        font-weight: 800;
        background: var(--accent-gradient);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    
    .stat-label {
        font-size: 0.7rem;
        color: var(--text-muted);
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-top: 0.2rem;
    }
    
    /* === SUGGESTION CHIPS === */
    .chip-container {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin: 0.8rem 0;
    }
    
    /* === BUTTONS === */
    .stButton > button {
        background: var(--accent-gradient) !important;
        color: white !important;
        border: none !important;
        border-radius: var(--radius-sm) !important;
        font-weight: 600 !important;
        font-size: 0.82rem !important;
        padding: 0.4rem 1rem !important;
        transition: all 0.2s ease !important;
        font-family: 'Inter', sans-serif !important;
    }
    
    .stButton > button:hover {
        box-shadow: var(--shadow-glow) !important;
        transform: translateY(-1px) !important;
    }

    /* === EXPANDERS === */
    [data-testid="stExpander"] {
        background: var(--bg-card) !important;
        border: 1px solid var(--border-subtle) !important;
        border-radius: var(--radius-md) !important;
    }
    
    [data-testid="stExpander"] summary {
        color: var(--text-primary) !important;
        font-weight: 500 !important;
    }

    /* === SELECTBOX / INPUTS === */
    .stSelectbox > div > div,
    .stNumberInput > div > div > input {
        background: var(--bg-tertiary) !important;
        color: var(--text-primary) !important;
        border: 1px solid var(--border-subtle) !important;
        border-radius: var(--radius-sm) !important;
    }

    /* === HIDE STREAMLIT BRANDING === */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent !important; }
    
    /* === TYPING INDICATOR === */
    .typing-indicator {
        display: flex;
        align-items: center;
        gap: 4px;
        padding: 0.5rem 0;
    }
    
    .typing-dot {
        width: 8px;
        height: 8px;
        background: var(--accent-primary);
        border-radius: 50%;
        animation: typing-bounce 1.4s infinite ease-in-out;
    }
    
    .typing-dot:nth-child(1) { animation-delay: 0s; }
    .typing-dot:nth-child(2) { animation-delay: 0.2s; }
    .typing-dot:nth-child(3) { animation-delay: 0.4s; }
    
    @keyframes typing-bounce {
        0%, 60%, 100% { transform: translateY(0); opacity: 0.4; }
        30% { transform: translateY(-6px); opacity: 1; }
    }
    
    /* === DIVIDER === */
    hr {
        border: none;
        border-top: 1px solid var(--border-subtle);
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Session State
# ---------------------------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

if "session_id" not in st.session_state:
    st.session_state.session_id = secrets.token_urlsafe(32)


# ---------------------------------------------------------------------------
# Sidebar — Product Catalog & Orders
# ---------------------------------------------------------------------------
with st.sidebar:
    # Sidebar Logo
    st.markdown("""
    <div style="text-align: center; padding: 1rem 0 0.5rem 0;">
        <div style="font-size: 2.5rem;">🛍️</div>
        <div style="font-size: 1.1rem; font-weight: 700; background: linear-gradient(135deg, #7c3aed, #a855f7);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text;
            letter-spacing: -0.02em;">ShopAI</div>
        <div style="font-size: 0.72rem; color: #6868a0; margin-top: 2px;">Intelligent Shopping</div>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("---")
    st.caption(f"Signed in as {st.session_state.user['email']}")
    if st.button("Sign out", use_container_width=True):
        for key in ("access_token", "user", "messages", "session_id"):
            st.session_state.pop(key, None)
        st.rerun()
    
    # User-scoped data and public product catalog
    try:
        categories_data = api_get("/api/categories", authenticated=False)
        order_data = api_get("/api/orders")
        total_products = len(api_get("/api/products", authenticated=False))
        total_orders = len(order_data)
        total_categories = len(categories_data)
    except Exception:
        total_products = total_orders = total_categories = 0
    
    st.markdown(f"""
    <div class="stats-container">
        <div class="stat-card">
            <div class="stat-value">{total_products}</div>
            <div class="stat-label">Products</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{total_categories}</div>
            <div class="stat-label">Categories</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{total_orders}</div>
            <div class="stat-label">Orders</div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Product Catalog
    st.markdown('<div class="section-header">📦 Product Catalog</div>', unsafe_allow_html=True)
    
    # Category filter
    try:
        categories = ["All"] + [r["name"] for r in categories_data]
    except Exception:
        categories = ["All"]
    
    selected_category = st.selectbox("Category", categories, label_visibility="collapsed")
    
    col1, col2 = st.columns(2)
    with col1:
        organic_filter = st.selectbox("Organic", ["All", "Organic", "Non-Organic"], label_visibility="collapsed")
    with col2:
        max_price = st.number_input("Max $", min_value=0.0, max_value=100.0, value=50.0, step=5.0, label_visibility="collapsed")
    
    # Fetch filtered products from the API
    try:
        params = {"max_price": max_price}
        if selected_category != "All":
            params["category"] = selected_category
        if organic_filter == "Organic":
            params["is_organic"] = True
        elif organic_filter == "Non-Organic":
            params["is_organic"] = False
        products = api_get("/api/products", params=params, authenticated=False)
    except Exception:
        products = []
    
    st.markdown(f"<p style='font-size: 0.75rem; color: #6868a0;'>Showing {len(products)} products</p>", unsafe_allow_html=True)
    
    for p in products:
        try:
            average_rating = float(p.get("average_rating", 0.0))
            review_count = int(p.get("review_count", 0))
            average_rating = max(0.0, min(5.0, average_rating))
            full_stars = int(average_rating)
            empty_stars = 5 - full_stars
            stars = "★" * full_stars + "☆" * empty_stars
        except Exception:
            average_rating = 0.0
            review_count = 0
            stars = "☆☆☆☆☆"

        # -----------------------------------------------------------
        # Safely escape database content
        # -----------------------------------------------------------
        safe_name = html.escape(str(p["name"]))
        safe_description = html.escape(str(p["description"]))
        safe_category = html.escape(str(p["category"]))
        safe_icon = html.escape(str(p["image_url"])) if p.get("image_url") else "🛍️"

        # -----------------------------------------------------------
        # Product card
        # -----------------------------------------------------------
        with st.container():
            st.markdown('<div class="product-card">', unsafe_allow_html=True)

            # Name + organic badge
            col_name, col_badge = st.columns([3, 1])
            with col_name:
                st.markdown(
                    f'<div class="product-name">{safe_icon} {safe_name}</div>',
                    unsafe_allow_html=True,
                )

            with col_badge:
                if p["is_organic"]:
                    st.markdown(
                        '<div style="text-align:right; padding-top:2px;">'
                        '<span class="badge-organic">🌿 Organic</span>'
                        '</div>',
                        unsafe_allow_html=True,
                    )

            # Description
            st.markdown(
                f'<div class="product-desc">{safe_description}</div>',
                unsafe_allow_html=True,
            )

            # Price + rating
            col_price, col_rating = st.columns([1, 1])
            with col_price:
                st.markdown(
                    f'<div class="product-price">${float(p["price"]):.2f}</div>',
                    unsafe_allow_html=True,
                )

            with col_rating:
                st.markdown(
                    f'<div class="product-rating">{stars} {average_rating:.1f} ({review_count})</div>',
                    unsafe_allow_html=True,
                )

            # Category + ID
            st.markdown(
                f'<div style="margin-top:0.5rem; margin-bottom:0.2rem;">'
                f'<span class="badge-category">{safe_category}</span>'
                f'<span style="color:#6868a0; font-size:0.7rem; margin-left:0.3rem;">ID: {p["id"]}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

            st.markdown('</div>', unsafe_allow_html=True)
    
    # Orders Section
    st.markdown("---")
    st.markdown('<div class="section-header">📋 Recent Orders</div>', unsafe_allow_html=True)
    
    try:
        orders = api_get("/api/orders")[:10]
    except Exception:
        orders = []
    
    if orders:
        for o in orders:
            total = o["price"] * o["quantity"]
            st.markdown(f"""
            <div class="order-card">
                <div style="display: flex; justify-content: space-between;">
                    <span class="order-id">Order #{o['id']}</span>
                    <span style="color: #10b981; font-weight: 600;">${total:.2f}</span>
                </div>
                <div class="order-product">{html.escape(str(o['product_name']))} x{o['quantity']}</div>
                <div class="order-details">{o['ordered_at'] or 'Just now'}</div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.markdown(
            '<p style="color: #6868a0; font-size: 0.82rem; text-align: center; padding: 1rem 0;">'
            'No orders yet. Chat with the AI to place your first order! 🎉</p>',
            unsafe_allow_html=True
        )
    
    # Image Upload Section
    st.markdown("---")
    st.markdown('<div class="section-header">📷 Visual Search</div>', unsafe_allow_html=True)
    uploaded_file = st.file_uploader(
        "Upload a product image",
        type=["jpg", "jpeg", "png", "gif", "webp"],
        label_visibility="collapsed",
    )
    
    if uploaded_file is not None:
        st.image(uploaded_file, caption="Uploaded Image", use_container_width=True)
        if st.button("🔍 Search by Image", use_container_width=True):
            # Save to a temporary file and send the path to the agent
            with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp:
                tmp.write(uploaded_file.getvalue())
                tmp_path = tmp.name
            
            search_msg = f"I uploaded a product image. Please analyze it and find similar products. Image path: {tmp_path}"
            st.session_state.messages.append({"role": "user", "content": "🖼️ [Uploaded a product image for visual search]"})
            st.session_state._pending_image_search = search_msg
            st.rerun()
    
def call_chat_api(message: str, session_id: str) -> str:
    """
    Send chat message to FastAPI backend (/api/chat) and return assistant response.
    
    Includes robust error handling for connection errors, timeouts, and HTTP errors.
    Never exposes API keys or internal stack traces to the UI.
    """
    url = f"{SHOPAI_API_URL.rstrip('/')}/api/chat"
    payload = {
        "message": message,
        "session_id": session_id,
    }
    
    try:
        response = requests.post(url, json=payload, headers=api_headers(), timeout=60)
    except requests.exceptions.ConnectionError:
        logger.error("Connection failed to backend at %s", url)
        raise ConnectionError(
            f"Could not connect to ShopAI backend at {SHOPAI_API_URL}. "
            "Please ensure the FastAPI server is running (python -m uvicorn shopping_ai.backend.server:app --reload)."
        )
    except requests.exceptions.Timeout:
        logger.error("Timeout waiting for backend at %s", url)
        raise TimeoutError(
            "The backend request timed out. The model might be processing a complex query, please try again."
        )
    except Exception as e:
        logger.error("Network error communicating with backend: %s", str(e))
        raise RuntimeError(f"Network error communicating with backend: {str(e)}")
    
    if response.status_code == 200:
        try:
            data = response.json()
            return data.get("response", "I'm sorry, I received an empty response. Could you try again?")
        except Exception:
            return response.text
    elif response.status_code == 429:
        detail = "Gemini API rate limit reached (free tier quota exceeded). Please wait a moment before trying again."
        try:
            detail = response.json().get("detail", detail)
        except Exception:
            pass
        raise ValueError(detail)
    elif response.status_code == 503:
        detail = "Service not configured. Please check your Google API key in .env."
        try:
            detail = response.json().get("detail", detail)
        except Exception:
            pass
        raise ValueError(detail)
    else:
        try:
            detail = response.json().get("detail", f"Server returned error code {response.status_code}")
        except Exception:
            detail = f"Server returned error code {response.status_code}"
        raise RuntimeError(f"Backend error: {detail}")


# ---------------------------------------------------------------------------
# Main Chat Area
# ---------------------------------------------------------------------------

# Reset Chat Button
with st.sidebar:
    st.markdown("---")
    if st.button("🔄 New Conversation", use_container_width=True):
        old_session_id = st.session_state.get("session_id", "default")
        st.session_state.messages = []
        try:
            response = requests.post(
                f"{SHOPAI_API_URL.rstrip('/')}/api/chat/reset",
                params={"session_id": old_session_id}, headers=api_headers(), timeout=5,
            )
            response.raise_for_status()
            st.session_state.session_id = response.json()["session_id"]
        except Exception:
            st.session_state.session_id = secrets.token_urlsafe(32)
        st.rerun()

# Hero Header
st.markdown("""
<div class="hero-header">
    <h1 class="hero-title">🛍️ ShopAI — Your Intelligent Shopping Assistant</h1>
    <p class="hero-subtitle">Search products, compare ratings, get recommendations, and place orders — all through natural conversation.</p>
</div>
""", unsafe_allow_html=True)

show_demo_queries(api_get)
if offer_guest_chat:
    show_guest_chat(SHOPAI_API_URL)

# Display Chat History
for message in st.session_state.messages:
    with st.chat_message(message["role"], avatar="🧑" if message["role"] == "user" else "🤖"):
        st.markdown(message["content"])

# Handle pending image search
if hasattr(st.session_state, '_pending_image_search') and st.session_state._pending_image_search:
    pending_msg = st.session_state._pending_image_search
    st.session_state._pending_image_search = None
    
    with st.chat_message("assistant", avatar="🤖"):
        typing_placeholder = st.empty()
        typing_placeholder.markdown("""
        <div class="typing-indicator">
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
            <span style="color: #9898b0; font-size: 0.82rem; margin-left: 8px;">Analyzing your image...</span>
        </div>
        """, unsafe_allow_html=True)
        
        try:
            response = call_chat_api(pending_msg, st.session_state.session_id)
            typing_placeholder.empty()
            st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})
        except ConnectionError as e:
            typing_placeholder.empty()
            error_msg = f"⚠️ {str(e)}"
            st.markdown(error_msg)
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
        except Exception as e:
            typing_placeholder.empty()
            error_msg = f"⚠️ {str(e)}"
            st.markdown(error_msg)
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
            logger.error("Image search error: %s", str(e))

active_prompt = st.chat_input("Ask me anything about our products...")

if active_prompt:
    # Add user message
    st.session_state.messages.append({"role": "user", "content": active_prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(active_prompt)
    
    # Get AI response via FastAPI backend
    with st.chat_message("assistant", avatar="🤖"):
        typing_placeholder = st.empty()
        typing_placeholder.markdown("""
        <div class="typing-indicator">
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
            <span style="color: #9898b0; font-size: 0.82rem; margin-left: 8px;">ShopAI is thinking...</span>
        </div>
        """, unsafe_allow_html=True)
        
        try:
            response = call_chat_api(active_prompt, st.session_state.session_id)
            typing_placeholder.empty()
            st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})
        except ConnectionError as e:
            typing_placeholder.empty()
            error_msg = f"⚠️ {str(e)}"
            st.markdown(error_msg)
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
        except ValueError as e:
            typing_placeholder.empty()
            error_msg = f"⚠️ {str(e)}"
            st.markdown(error_msg)
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
        except Exception as e:
            typing_placeholder.empty()
            error_msg = f"⚠️ {str(e)}"
            st.markdown(error_msg)
            st.session_state.messages.append({"role": "assistant", "content": error_msg})
            logger.error("Chat error: %s", str(e))
    
    st.rerun()
