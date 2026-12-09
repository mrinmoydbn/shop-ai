"""
Central configuration for the ShopAI application.
Loads environment variables and provides project-wide settings.
"""

import os
import logging
from pathlib import Path

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SHOPPING_AI_ROOT = Path(__file__).resolve().parent

# Load .env from project root first, then shopping_ai/ as fallback
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(SHOPPING_AI_ROOT / ".env")

# Database path — stored alongside shopping_ai/ package
DB_PATH = os.getenv("SHOPAI_DB_PATH", str(SHOPPING_AI_ROOT / "store.db"))

# ---------------------------------------------------------------------------
# API Keys
# ---------------------------------------------------------------------------
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
AUTH_SECRET = os.getenv("AUTH_SECRET", "")

# ---------------------------------------------------------------------------
# Application Settings
# ---------------------------------------------------------------------------
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
SHOPAI_API_URL = os.getenv("SHOPAI_API_URL", os.getenv("API_BASE_URL", f"http://127.0.0.1:{API_PORT}"))
API_BASE_URL = SHOPAI_API_URL

# Gemini model configuration
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

# Image upload limits
MAX_IMAGE_SIZE_MB = 10
SUPPORTED_IMAGE_FORMATS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()


def setup_logging(name: str = "shopai") -> logging.Logger:
    """Create and return a configured logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(name)-12s | %(levelname)-7s | %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))
    return logger


def validate_config():
    """
    Validate that required configuration is present.
    Raises a clear error if critical settings are missing.
    """
    if not GOOGLE_API_KEY:
        raise EnvironmentError(
            "GOOGLE_API_KEY is not set. "
            "Please copy .env.example to .env and add your Google API key.\n"
            "  cp .env.example .env\n"
            "  # Then edit .env and set GOOGLE_API_KEY=your_key_here"
        )
