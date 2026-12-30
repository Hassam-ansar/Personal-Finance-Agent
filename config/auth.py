
import secrets

from config.supabase_client import get_supabase_client, APP_REDIRECT_URL
from config.oauth_state import store_oauth_state, consume_oauth_state


def sign_up(email: str, password: str, supabase=None):
    """Register a new FinanceAI user."""

    try:
        client = supabase or get_supabase_client()

        response = client.auth.sign_up({
            "email": email.strip(),
            "password": password,
        })

        return {
            "success": True,
            "message": (
                "Registration request submitted. "
                "Check your inbox for the email confirmation link."
            ),
            "user": response.user,
            "session": response.session,
            "client": client,
        }

    except Exception as error:
        return {
            "success": False,
            "message": str(error),
            "user": None,
            "session": None,
            "client": supabase,
        }


def sign_in(email: str, password: str, supabase=None):
    """Authenticate an existing FinanceAI user."""

    try:
        client = supabase or get_supabase_client()

        response = client.auth.sign_in_with_password({
            "email": email.strip(),
            "password": password,
        })

        return {
            "success": True,
            "message": "Login successful!",
            "user": response.user,
            "session": response.session,
            "client": client,
        }

    except Exception as error:
        return {
            "success": False,
            "message": str(error),
            "user": None,
            "session": None,
            "client": supabase,
        }


# --------------------------------------------------
# PASSWORD RECOVERY: REQUEST RESET EMAIL
# --------------------------------------------------


def request_password_reset(email: str):
    try:
        if not email or not email.strip():
            raise ValueError("Please enter your email address.")

        client = get_supabase_client()

        recovery_state = secrets.token_urlsafe(32)
        redirect_url = (
            f"{APP_REDIRECT_URL.rstrip('/')}/"
            f"?recovery_state={recovery_state}"
        )

        # Remove any stale verifier before starting a new recovery flow.
        auth_client = client.auth
        storage_key = f"{auth_client._storage_key}-code-verifier"
        auth_client._storage.remove_item(storage_key)

        # Supabase creates a recovery-specific PKCE verifier.
        client.auth.reset_password_for_email(
            email.strip(),
            options={"redirect_to": redirect_url}
        )

        stored_verifier = auth_client._storage.get_item(storage_key)

        if not stored_verifier:
            raise RuntimeError(
                "Supabase did not generate a password recovery verifier."
            )

        # Preserve the full stored value, including /PASSWORD_RECOVERY.
        store_oauth_state(recovery_state, stored_verifier)

        # Remove the temporary in-memory copy.
        auth_client._storage.remove_item(storage_key)

        return {
            "success": True,
            "message": (
                "If an account exists for this email, a password-reset "
                "email will be sent. Check your inbox and spam folder."
            ),
            "client": client
        }

    except Exception as error:
        return {
            "success": False,
            "message": str(error),
            "client": None
        }


def exchange_password_reset_code(auth_code: str, recovery_state: str):
    try:
        if not auth_code or not recovery_state:
            raise ValueError(
                "Password recovery code or state is missing."
            )

        stored_verifier = consume_oauth_state(recovery_state)

        if not stored_verifier:
            raise ValueError(
                "Recovery link expired or is invalid. "
                "Please request a new password-reset email."
            )

        # Extract the original verifier while preserving the recovery marker
        # separately for event handling.
        code_verifier, separator, marker = stored_verifier.partition("/")

        if not code_verifier:
            raise ValueError("The stored PKCE verifier is invalid.")

        if separator and marker != "PASSWORD_RECOVERY":
            raise ValueError("Unexpected PKCE verifier marker.")

        if not separator:
            raise ValueError(
                "The stored verifier is not marked as a password recovery flow."
            )

        client = get_supabase_client()

        # The SDK expects the original verifier, not the stored suffix.
        response = client.auth.exchange_code_for_session({
            "auth_code": auth_code,
            "code_verifier": code_verifier
        })

        if not response.session or not response.user:
            raise RuntimeError(
                "Could not establish a password recovery session."
            )

        return {
            "success": True,
            "client": client,
            "user": response.user,
            "session": response.session,
            "message": "Password recovery verified successfully."
        }

    except Exception as error:
        return {
            "success": False,
            "client": None,
            "user": None,
            "session": None,
            "message": str(error)
        }


# --------------------------------------------------
# PASSWORD RECOVERY: UPDATE PASSWORD
# --------------------------------------------------

def update_password(supabase, new_password: str):
    """Update password for the authenticated recovery session."""

    try:
        if not new_password:
            raise ValueError("Please enter a new password.")

        if len(new_password) < 8:
            raise ValueError(
                "Password must contain at least 8 characters."
            )

        response = supabase.auth.update_user({
            "password": new_password,
        })

        if not response.user:
            raise RuntimeError(
                "Supabase did not confirm the password update."
            )

        return {
            "success": True,
            "user": response.user,
            "message": "Your password has been updated successfully.",
        }

    except Exception as error:
        return {
            "success": False,
            "user": None,
            "message": str(error),
        }


# --------------------------------------------------
# GOOGLE OAUTH
# --------------------------------------------------

def start_google_sign_in(supabase):
    """Start Google OAuth and persist its PKCE verifier."""

    try:
        oauth_state = secrets.token_urlsafe(32)

        redirect_url = (
            f"{APP_REDIRECT_URL.rstrip('/')}/"
            f"?oauth_state={oauth_state}"
        )

        response = supabase.auth.sign_in_with_oauth({
            "provider": "google",
            "options": {
                "redirect_to": redirect_url,
            },
        })

        # Retrieve PKCE verifier from Supabase storage.
        auth_client = supabase.auth
        storage_key = f"{auth_client._storage_key}-code-verifier"

        code_verifier = auth_client._storage.get_item(storage_key)

        if not code_verifier:
            raise RuntimeError(
                "Could not retrieve the PKCE verifier from Supabase."
            )

        # Persist verifier across browser redirect.
        store_oauth_state(oauth_state, code_verifier)

        # Remove temporary in-memory copy.
        auth_client._storage.remove_item(storage_key)

        return {
            "success": True,
            "url": response.url,
            "state": oauth_state,
            "message": "Google sign-in started.",
        }

    except Exception as error:
        return {
            "success": False,
            "url": None,
            "state": None,
            "message": str(error),
        }


def exchange_google_code(auth_code: str, oauth_state: str):
    """Exchange Google authorization code using saved PKCE verifier."""

    try:
        if not auth_code or not oauth_state:
            raise ValueError(
                "Google authorization code or OAuth state is missing."
            )

        code_verifier = consume_oauth_state(oauth_state)

        if not code_verifier:
            raise ValueError(
                "OAuth state expired or is invalid. Please try again."
            )

        client = get_supabase_client()

        response = client.auth.exchange_code_for_session({
            "auth_code": auth_code,
            "code_verifier": code_verifier,
        })

        if not response.session or not response.user:
            raise RuntimeError(
                "Supabase did not return a valid authenticated session."
            )

        return {
            "success": True,
            "user": response.user,
            "session": response.session,
            "client": client,
            "message": "Google login successful!",
        }

    except Exception as error:
        return {
            "success": False,
            "user": None,
            "session": None,
            "client": None,
            "message": str(error),
        }


# --------------------------------------------------
# SIGN OUT
# --------------------------------------------------

def sign_out(supabase):
    """Sign out the current FinanceAI user."""

    try:
        supabase.auth.sign_out()

        return {
            "success": True,
            "message": "Logged out successfully.",
        }

    except Exception as error:
        return {
            "success": False,
            "message": str(error),
        }


# --------------------------------------------------
# CURRENT USER
# --------------------------------------------------

def get_current_user(supabase):
    """Get the currently authenticated user."""

    try:
        response = supabase.auth.get_user()
        return response.user

    except Exception:
        return None
