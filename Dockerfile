FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SHOPAI_API_URL=http://127.0.0.1:8000 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY shopping_ai ./shopping_ai
COPY deploy_start.py ./
RUN useradd --create-home --uid 10001 shopai && chown -R shopai:shopai /app
USER shopai
EXPOSE 10000
CMD ["python", "deploy_start.py"]
