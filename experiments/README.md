# 🧪 Experiments

This directory contains **research and prototyping notebooks** created during the development of ShopAI. They document the exploration process and are **not** part of the production application.

## Notebooks

| Notebook | Description |
|----------|-------------|
| `setup_db.ipynb` | Early SQLite database schema design and seed data experimentation |
| `shopping_agent.ipynb` | Initial agent prototype using Groq (Qwen3-32B, Llama-4-Scout) with LangChain tool calling |
| `reviews_api.py` | Standalone reviews API prototype (later refactored into `shopping_ai/backend/`) |

## Technologies Explored

- **Groq** — Fast inference with `qwen/qwen3-32b` and `meta-llama/llama-4-scout-17b-16e-instruct`
- **LangChain** — Tool definitions, agent creation, `HumanMessage` schema
- **SQLite** — Schema design, seed data generation, parameterized queries

## Notes

- These notebooks may contain **deprecated imports** (e.g., `langchain.agents.create_agent`) that were valid during prototyping but were replaced with `langgraph.prebuilt.create_react_agent` in the final application.
- The final production code lives in `shopping_ai/`.
- No API keys are stored in these notebooks. Set up your `.env` file as described in the root README.
