
import os
from pathlib import Path

from dotenv import load_dotenv


# ============================================
# PROJECT CONFIGURATION
# ============================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

APP_NAME = os.getenv("APP_NAME", "FinanceAI")
APP_ENV = os.getenv("APP_ENV", "development")


# ============================================
# GROQ AI CONFIGURATION
# ============================================

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-120b",
).strip()


def validate_groq_config():
    """Validate the Groq API configuration."""

    if not GROQ_API_KEY:
        return False, "Please configure GROQ_API_KEY in your .env file."

    if GROQ_API_KEY.lower() in {
        "your_groq_api_key",
        "your_groq_api_key_here",
        "placeholder",
    }:
        return False, "Please replace the placeholder with your actual Groq API key."

    if not GROQ_MODEL:
        return False, "Please configure GROQ_MODEL in your .env file."

    return True, "Groq configuration is ready."




# ============================================
# PROJECT DIRECTORIES
# ============================================

DATABASE_DIR = BASE_DIR / "database"
ASSETS_DIR = BASE_DIR / "assets"
KNOWLEDGE_BASE_DIR = BASE_DIR / "rag" / "knowledge_base"

DATABASE_PATH = DATABASE_DIR / "finance.db"


# ============================================
# APPLICATION INFORMATION
# ============================================

def get_app_info():
    """Return basic application information."""

    return {
        "name": APP_NAME,
        "environment": APP_ENV,
        "provider": "Groq",
        "model": GROQ_MODEL,
        "database": str(DATABASE_PATH),
    }
