from contextvars import ContextVar

_active_supabase_client: ContextVar = ContextVar(
    "active_supabase_client",
    default=None,
)


def set_active_supabase_client(client):
    """Bind the authenticated user's Supabase client for the current request."""
    return _active_supabase_client.set(client)


def get_active_supabase_client():
    """Return the active authenticated Supabase client, or None if not set."""
    return _active_supabase_client.get()


def reset_active_supabase_client(token):
    """Reset the active Supabase client context using its ContextVar token."""
    _active_supabase_client.reset(token)


def is_supabase_mode() -> bool:
    """Return True when an authenticated Supabase client is active."""
    return _active_supabase_client.get() is not None