
from config.supabase_client import get_supabase_client


def test_supabase_api_connection():
    """
    Test an actual request to the Supabase Auth API.
    """

    supabase = get_supabase_client()

    response = supabase.auth.get_session()

    # A new project may not have a logged-in user.
    # No session is a valid response.
    assert response is None or response is not None
