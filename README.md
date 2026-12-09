# 🛍️ ShopAI — Autonomous Multi-Modal Shopping Assistant

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Streamlit-1.56.0-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit">
  <img src="https://img.shields.io/badge/LangChain-0.3+-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white" alt="LangChain">
  <img src="https://img.shields.io/badge/LangGraph-0.4+-FF6F00?style=for-the-badge" alt="LangGraph">
  <img src="https://img.shields.io/badge/Gemini_3.6_Flash-4285F4?style=for-the-badge&logo=google&logoColor=white" alt="Gemini 3.6 Flash">
  <img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License">
</p>

An intelligent, full-stack shopping assistant powered by **Google Gemini 3.6 Flash**, **LangGraph ReAct Agent**, and **Streamlit**. Users can search products, compare ratings, get recommendations, upload product images for visual search, and place orders — all through natural conversation.

---

## 📋 Table of Contents

- [Project Overview](#-project-overview)
- [Why This Project](#-why-this-project)
- [Key Features](#-key-features)
- [Architecture](#-architecture)
- [Agent Workflow](#-agent-workflow)
- [Multimodal Vision Workflow](#-multimodal-vision-workflow)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Installation](#-installation)
- [Environment Variables](#-environment-variables)
- [Database Setup](#-database-setup)
- [Running the Backend](#-running-the-backend)
- [Running the Frontend](#-running-the-frontend)
- [API Documentation](#-api-documentation)
- [Agent Tools](#-agent-tools)
- [Example Conversations](#-example-conversations)
- [Testing](#-testing)
- [Experiments](#-experiments)
- [Memory & Sessions](#-memory--sessions)
- [Limitations](#-limitations)
- [Future Improvements](#-future-improvements)
- [Author](#-author)

---

## 🎯 Project Overview

ShopAI is an **agentic AI application** that demonstrates how LLM-powered agents can autonomously orchestrate multi-step workflows. The agent doesn't just answer questions — it **reasons about user intent**, **calls database tools**, **compares products**, and **executes transactions**, all while maintaining conversational context.

This project was built as a portfolio piece to demonstrate proficiency in:
- Agentic AI architecture (ReAct pattern, tool calling)
- Multimodal AI (text + vision)
- Full-stack development (FastAPI + Streamlit)
- Database design and SQL
- Software engineering best practices (testing, configuration, error handling)

---

## 💡 Why This Project

Traditional chatbots generate text. **Agentic AI systems take action.**

ShopAI demonstrates the difference: the agent autonomously decides _which tools to call_, _in what order_, and _how to interpret the results_ — all based on natural language input. This is the same architectural pattern used in production AI systems at scale.

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| 🤖 **AI-Powered Chat** | Natural language shopping with Google Gemini 3.6 Flash |
| 🔍 **Product Search** | Keyword search with filters (price, organic, category) |
| ⭐ **Smart Ratings** | Automatic rating lookup and comparison across products |
| 📷 **Image Search** | Upload a product photo → Gemini Vision → find similar items |
| 🛒 **One-Click Ordering** | Confirm purchases through the chat with order tracking |
| 🎨 **Premium UI** | Dark-themed glassmorphism design with micro-animations |
| 📦 **Product Catalog** | Sidebar with filterable product browsing |
| 📋 **Order History** | Track all placed orders |
| 🧠 **Session Memory** | Maintains conversational context across turns |

---

## 🏗️ Architecture

```
                         ┌──────────────────────┐
                         │     Streamlit UI      │
                         │                       │
                         │  Catalog │ Chat       │
                         │  Image Search         │
                         │  Orders               │
                         └──────────┬────────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │      FastAPI          │
                         │      REST API         │
                         └──────────┬────────────┘
                                    │
                                    ▼
                   ┌─────────────────────────────────┐
                   │       LangGraph / ReAct          │
                   │                                  │
                   │       Gemini 3.6 Flash           │
                   │       MemorySaver                │
                   └──────────────┬───────────────────┘
                                  │
             ┌────────────────────┼────────────────────┐
             ▼                    ▼                     ▼
       search_products       get_rating            checkout
             │                    │                     │
             └────────────────────┼─────────────────────┘
                                  ▼
                         ┌──────────────────────┐
                         │       SQLite          │
                         │  products │ reviews   │
                         │  orders               │
                         └──────────────────────┘
```

**Multimodal Vision Flow:**

```
  📷 Uploaded Image
        │
        ▼
  Image Validation (format, size)
        │
        ▼
  Base64 Encoding
        │
        ▼
  Gemini Vision Analysis
        │
        ▼
  Product Attributes (JSON)
        │
        ▼
  search_products(query, is_organic)
        │
        ▼
  Product Results → User
```

---

## 🔄 Agent Workflow

The agent follows a structured **ReAct (Reason + Act)** pattern:

1. **User Input** → Agent receives natural language query
2. **Reasoning** → Agent determines which tools to call and with what parameters
3. **Tool Execution** → Agent calls `search_products`, `get_rating`, etc.
4. **Observation** → Agent processes tool results
5. **Response** → Agent formats results for the user
6. **Loop** → If more information is needed, agent reasons again (steps 2-5)

The agent maintains conversation history via `MemorySaver`, enabling multi-turn interactions like:

> **User:** "Show me organic honey under $20"  
> **Agent:** _(calls search_products → get_rating for each)_ "Here are 3 options..."  
> **User:** "Order the first one"  
> **Agent:** _(looks up product ID from previous response → calls checkout)_ "Order confirmed!"

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **LLM** | Google Gemini 3.6 Flash | Chat reasoning + Vision analysis |
| **Agent Framework** | LangGraph + LangChain | ReAct agent with tool calling |
| **Memory** | MemorySaver (LangGraph) | Session-based conversation state |
| **Backend API** | FastAPI + Uvicorn | REST API with auto-generated docs |
| **Validation** | Pydantic V2 | Request/response type safety |
| **Database** | SQLite | Products, reviews, orders |
| **Frontend** | Streamlit | Interactive chat UI |
| **Config** | python-dotenv | Environment variable management |

---

## 📁 Project Structure

```
ShopAI/
├── README.md                          # This file
├── requirements.txt                   # Python dependencies
├── pyproject.toml                     # Project metadata
├── .env.example                       # Environment variable template
├── .gitignore                         # Git ignore rules
├── LICENSE                            # MIT License
│
├── shopping_ai/                       # Main application package
│   ├── __init__.py
│   ├── config.py                      # Central configuration
│   │
│   ├── backend/
│   │   ├── __init__.py
│   │   ├── agent.py                   # LangGraph ReAct agent + 4 tools
│   │   ├── database.py                # SQLite setup, connection, seed data
│   │   ├── models.py                  # Pydantic V2 schemas
│   │   ├── reviews_api.py             # Review aggregation helpers
│   │   └── server.py                  # FastAPI REST API
│   │
│   └── frontend/
│       └── app.py                     # Streamlit chat UI
│
├── tests/                             # Test suite
│   ├── __init__.py
│   ├── conftest.py                    # Pytest fixtures
│   ├── test_api.py                    # API endpoint tests
│   ├── test_database.py               # Database tests
│   └── test_tools.py                  # Agent tool tests
│
├── experiments/                       # R&D notebooks (not production)
│   ├── README.md
│   ├── setup_db.ipynb                 # DB schema prototyping
│   ├── shopping_agent.ipynb           # Early agent prototype (Groq)
│   └── reviews_api.py                # Reviews API prototype
│
├── docs/                              # Documentation assets
│   └── sample_images/                 # Test images for visual search
│       ├── elephant.png
│       ├── honey.png
│       └── oats.png
│
└── data/                              # Runtime data (gitignored)
    └── .gitkeep
```

---

## 🚀 Installation

### Prerequisites
- Python 3.11 or higher
- A [Google AI API key](https://aistudio.google.com/app/apikey) (for Gemini)

### Setup

```bash
# 1. Clone the repository
git clone https://github.com/mrinmoydbn/ShopAI.git
cd ShopAI

# 2. Create a virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install test dependencies (optional)
pip install pytest httpx
```

---

## 🔑 Environment Variables

For signed-in chat and visual search, copy the example environment file and add your API key:

```bash
cp .env.example .env
```

Edit `.env`:

```
GOOGLE_API_KEY=your_actual_google_api_key_here
GEMINI_MODEL=gemini-3.6-flash
AUTH_SECRET=your_random_secret_at_least_32_characters
```

Generate `AUTH_SECRET` with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep it private and stable between restarts; changing it signs out all users.

| Variable | Required | Description |
|----------|----------|-------------|
| `GOOGLE_API_KEY` | For signed-in AI chat and vision | Google AI API key for Gemini |
| `AUTH_SECRET` | For sign-in and account creation | Random secret used to sign 12-hour access tokens |
| `GEMINI_MODEL` | No | LLM model name (default: `gemini-3.6-flash`) |
| `API_PORT` | No | FastAPI port (default: `8000`) |
| `SHOPAI_API_URL` | No | Backend URL (default: `http://127.0.0.1:8000`, using `API_PORT`) |
| `SHOPAI_DB_PATH` | No | SQLite path (default: `shopping_ai/store.db`) |
| `LOG_LEVEL` | No | Logging level (default: `INFO`) |

---

## 🗄️ Database Setup

Initialize the SQLite database with 32 curated products and 90+ reviews:

```bash
python -m shopping_ai.backend.database
```

This creates `shopping_ai/store.db` with:
- **32 products** across 9 categories (Honey, Oil, Nuts, Seeds, Grains, Tea, Coffee, Snacks, Dairy Alternatives)
- **90+ realistic reviews** with ratings
- **Empty orders table** (populated through the chat)

> **Note:** The database is automatically created when you start the backend or frontend if it doesn't exist.

---

## ▶️ Running the Backend

```bash
# Start FastAPI with auto-reload
uvicorn shopping_ai.backend.server:app --reload

# Or specify host/port
uvicorn shopping_ai.backend.server:app --host 0.0.0.0 --port 8000 --reload
```

Visit `http://localhost:8000/docs` for interactive API documentation (Swagger UI).

---

## 🖥️ Running the Frontend

```bash
# From the project root
streamlit run shopping_ai/frontend/app.py
```

The Streamlit UI opens at `http://localhost:8501` with:
- Product catalog sidebar with filters
- AI chat interface
- Image upload for visual search
- Order history

Streamlit reuses a running ShopAI API at the configured URL. With the default loopback URL, it starts the API and seeds a fresh SQLite catalog automatically. To use a separately hosted API, set `SHOPAI_API_URL` to its URL.

### Streamlit Community Cloud

1. Select your GitHub repository and branch `main`.
2. Set **Main file path** to `shopping_ai/frontend/app.py`.
3. Select Python **3.12** in **Advanced settings** and deploy.

The public demo works with empty app secrets. It offers a ranked search, a product comparison, and alternatives for an out-of-budget request. Visitors can enter their own Gemini key for read-only chat. Each submission clears the password field, and ShopAI uses the key only for that request.

The PNGs in `docs/sample_images/` are original synthetic illustrations created with Pillow for trying image search.

---

## 📡 API Documentation

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check |
| `POST` | `/api/auth/register` | Create an account and receive a bearer token |
| `POST` | `/api/auth/login` | Sign in and receive a bearer token |
| `GET` | `/api/auth/me` | Get the authenticated account |
| `GET` | `/api/products` | Search/filter products (`q`, `category`, `max_price`, `is_organic`) |
| `GET` | `/api/products/{id}` | Product details with rating |
| `GET` | `/api/products/{id}/rating` | Product average rating & review count |
| `GET` | `/api/products/{id}/reviews` | Product reviews |
| `GET` | `/api/categories` | Product categories with counts |
| `POST` | `/api/chat` | Send message to AI agent (body: `{"message": "...", "session_id": "..."}`) |
| `POST` | `/api/chat/guest` | Catalog-only chat with a request-scoped `X-Gemini-Key` header and a `messages` list |
| `POST` | `/api/chat/reset?session_id=...` | Revoke the current chat session and start a new one |
| `GET` | `/api/orders` | Authenticated user's order history |
Private chat and order endpoints require an `Authorization: Bearer <access_token>` header. The account that first uses a chat session owns the session, and the agent places orders under that authenticated account. Orders from before account ownership was introduced remain outside private order histories.

Full interactive documentation available at `/docs` when the backend is running.

---

## 🧰 Agent Tools

The ReAct agent has 4 tools at its disposal:

| Tool | Input | Output | Description |
|------|-------|--------|-------------|
| `search_products` | `query`, `max_price?`, `is_organic?` | JSON array of products | Database keyword search with optional filters |
| `get_rating` | `product_id` | JSON with `average_rating`, `review_count` | Aggregated review rating from the database |
| `checkout` | `product_id`, `quantity?` | Confirmation message | Places an order and stores it in the database |
| `describe_product_image` | `image_path` | JSON with product attributes | Gemini Vision analysis → search attributes |

---

## 💬 Example Conversations

```
User: "Show me organic honey under $20"
AI:   → calls search_products(query="honey", max_price=20, is_organic=true)
      → calls get_rating for each result
      → "Here are 3 organic honeys under $20: ..."

User: "Which one has the best rating?"
AI:   → uses conversation context
      → "Organic Acacia Honey has the highest rating at 4.75 stars!"

User: "Order that one"
AI:   → calls checkout(product_id=7, quantity=1)
      → "✅ Order #1 confirmed! 'Organic Acacia Honey' x1 for $17.99"

User: "Find a product similar to this image"
AI:   → calls describe_product_image(image_path=...)
      → calls search_products(query="oats")
      → "Based on your image, here are similar products: ..."
```

---

## 🧪 Testing

Run the test suite (no API key required):

```bash
# Install test dependencies
pip install pytest httpx

# Run all tests
pytest tests/ -v
```

Tests cover:
- ✅ Database initialization and seed data
- ✅ All REST API endpoints
- ✅ Agent tools (search, rating, checkout)
- ✅ Error handling (invalid IDs, missing products)

> **Note:** Tests for `describe_product_image` and agent chat responses are not included because they require a live Gemini API key.

---

## 🧪 Experiments

The `experiments/` directory contains R&D notebooks from the prototyping phase:

| Notebook | Description |
|----------|-------------|
| `setup_db.ipynb` | SQLite schema design and seed data |
| `shopping_agent.ipynb` | Early agent prototype using Groq (Qwen3-32B, Llama-4-Scout) |

These notebooks are **not part of the production application**. See [experiments/README.md](experiments/README.md) for details.

---

## 🧠 Memory & Sessions

- **MemorySaver** (LangGraph) provides **session-based in-memory** conversational state.
- Each browser session gets a unique `session_id` (UUID), ensuring separate users don't share conversation history.
- Memory is **not persistent** — if the application restarts, conversation history is lost.
- This is appropriate for a portfolio/demo application. For production, a persistent checkpointer (e.g., database-backed) would be used.

---

## ⚠️ Limitations

- **In-memory sessions**: Conversation history is lost on application restart. Session ownership records remain in SQLite, so old session IDs cannot be claimed by another account.
- **Single-process**: The agent runs in a single Python process; not designed for concurrent multi-user production loads.
- **Local database**: SQLite is used for simplicity; not suitable for concurrent write-heavy production workloads.
- **API key required**: Gemini API key is required for chat and vision features.
- **Basic authentication**: Accounts use password hashes and signed bearer tokens, but the app does not include email verification, password recovery, token refresh, or account deletion.

---

## 🔮 Future Improvements

- [ ] Persistent conversation memory (database-backed checkpointer)
- [ ] User authentication and personal order history
- [ ] Product image gallery with actual product photos
- [ ] Streaming agent responses for better UX
- [ ] Cart system with multi-product checkout
- [ ] Recommendation engine based on order history
- [ ] Deployment to cloud (e.g., Google Cloud Run)

---

## 👤 Author

**Mrinmoy Debnath** — [GitHub](https://github.com/mrinmoydbn)

Built with ❤️ using Google Gemini, LangGraph, LangChain, FastAPI & Streamlit.

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
