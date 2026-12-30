# supabase_client.py

import os

from dotenv import load_dotenv
from supabase import Client, create_client
from supabase.lib.client_options import SyncClientOptions

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

APP_REDIRECT_URL = os.getenv(
    "APP_REDIRECT_URL",
    "http://localhost:8501",
)


def validate_supabase_config():
    """Validate required Supabase configuration."""

    if not SUPABASE_URL:
        raise ValueError("SUPABASE_URL is missing from the .env file.")

    if not SUPABASE_KEY:
        raise ValueError("SUPABASE_KEY is missing from the .env file.")

    if not SUPABASE_URL.startswith("https://"):
        raise ValueError("SUPABASE_URL must start with https://")


def get_supabase_client(storage=None) -> Client:
    """Create a Supabase client with optional custom storage."""

    validate_supabase_config()

    options = SyncClientOptions()

    if storage is not None:
        options.storage = storage

    return create_client(
        SUPABASE_URL,
        SUPABASE_KEY,
        options=options,
    )


def test_supabase_connection() -> bool:
    """Verify that the Supabase client can be initialized."""

    try:
        client = get_supabase_client()

        if client:
            print("Supabase client initialized successfully!")
            return True

    except Exception as error:
        print(f"Supabase connection error: {error}")

    return False
