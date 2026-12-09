"""Catalog demos and optional, read-only live chat for public visitors."""

import requests
import streamlit as st


DEMO_QUERIES = (
    "Find organic honey under $20",
    "Compare raw, acacia, and buckwheat honey",
    "Can I get organic honey for $5?",
)


def show_products(products, *, side_by_side=False):
    if not products:
        st.info("No matching products are available in the catalog.")
        return
    if side_by_side and len(products) > 1:
        containers = st.columns(len(products))
    else:
        containers = [st.container() for _ in products]
    for container, product in zip(containers, products):
        with container:
            st.text(product["name"])
            st.caption(
                f'${product["price"]:.2f} · {product["average_rating"]:.2f}/5 '
                f'({product["review_count"]} reviews) · '
                f'{"Organic" if product["is_organic"] else "Non-organic"}'
            )
            st.write(product["description"])


def show_demo_queries(api_get):
    st.subheader("Demo Shopping Queries")
    st.caption("Try the catalog instantly. No API key is needed.")
    for index, (column, query) in enumerate(zip(st.columns(3), DEMO_QUERIES)):
        if column.button(query, width="stretch"):
            st.session_state.demo_query = index

    selected = st.session_state.get("demo_query")
    if selected is None:
        return

    st.markdown(f"**{DEMO_QUERIES[selected]}**")
    filters = {"category": "honey", "is_organic": True}
    try:
        if selected == 0:
            products = api_get("/api/products", params={**filters, "max_price": 20}, authenticated=False)
            products.sort(key=lambda p: (-p["average_rating"], p["price"], p["id"]))
            st.caption("Ranked by customer rating, then by price.")
            show_products(products)
        elif selected == 1:
            products = api_get("/api/products", params=filters, authenticated=False)
            names = {"Organic Raw Honey", "Organic Acacia Honey", "Organic Buckwheat Honey"}
            products = sorted((p for p in products if p["name"] in names), key=lambda p: p["price"])
            if products:
                st.caption(f'Lowest listed price · {products[0]["name"]} at ${products[0]["price"]:.2f}')
            show_products(products, side_by_side=True)
        else:
            products = api_get("/api/products", params={**filters, "max_price": 5}, authenticated=False)
            if not products:
                st.info("No organic honey is available for $5. Here are the lowest-priced organic alternatives.")
                products = api_get("/api/products", params=filters, authenticated=False)
            show_products(sorted(products, key=lambda p: (p["price"], -p["average_rating"]))[:2])
    except requests.RequestException:
        st.error("Could not load catalog results. Please try again.")


def show_guest_chat(api_url):
    with st.sidebar:
        with st.form("guest_chat", clear_on_submit=True):
            key = st.text_input(
                "Bring Your Own API Key (optional, for live AI chat)",
                type="password", max_chars=256, key="guest_gemini_key",
            )
            prompt = st.text_area("Shopping question", max_chars=8000)
            submitted = st.form_submit_button("Send live question", width="stretch")
        st.caption("Use a Gemini key for each message, or pick an instant demo query.")

    messages = st.session_state.setdefault("guest_messages", [])
    if submitted:
        st.session_state.pop("guest_gemini_key", None)
        if not key.strip() or not prompt.strip():
            st.warning("Enter a Gemini API key and a shopping question, or choose a demo above.")
        else:
            turn = {"role": "user", "content": prompt.strip()}
            with st.spinner("Checking the catalog with Gemini..."), requests.Session() as client:
                client.trust_env = False
                try:
                    response = client.post(
                        f"{api_url.rstrip('/')}/api/chat/guest",
                        json={"messages": [*messages[-8:], turn]},
                        headers={"X-Gemini-Key": key.strip()}, timeout=60, allow_redirects=False,
                    )
                    response.raise_for_status()
                    answer = response.json()["response"]
                    messages.extend([turn, {"role": "assistant", "content": answer[:8000]}])
                    del messages[:-8]
                except (requests.RequestException, ValueError, KeyError):
                    st.error("Gemini could not respond. Check your key and quota, then try again.")

    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
