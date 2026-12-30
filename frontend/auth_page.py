import html

import streamlit as st

from config.auth import (
    sign_up,
    sign_in,
    sign_out,
    get_current_user,
    start_google_sign_in,
    exchange_google_code,
    request_password_reset,
    exchange_password_reset_code,
    update_password,
)
from config.supabase_client import get_supabase_client


# --------------------------------------------------
# AUTH STYLING
# --------------------------------------------------

AUTH_CSS = """
<style>
[data-testid="stSidebar"] {
    display: none;
}

.block-container {
    max-width: 1080px;
    padding-top: 1.2rem;
    padding-bottom: 2.5rem;
}

.auth-brand-panel {
    padding: 32px 32px;
    border-radius: 20px;
    background: linear-gradient(
        145deg,
        #0f172a 0%,
        #1e3a8a 55%,
        #2563eb 100%
    );
    border: 1px solid rgba(147, 197, 253, 0.22);
    color: #ffffff;
    min-height: 430px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}

.auth-badge {
    display: inline-block;
    padding: 6px 14px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.14);
    color: #dbeafe;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.03em;
    margin-bottom: 20px;
    width: fit-content;
}

.auth-brand-panel h1 {
    color: #ffffff !important;
    font-size: 38px;
    font-weight: 750;
    line-height: 1.15;
    margin: 0 0 14px 0;
}

.auth-brand-subtitle {
    color: #dbeafe;
    font-size: 15px;
    line-height: 1.6;
    margin: 0 0 28px 0;
}

.auth-feature {
    padding: 13px 16px;
    border-radius: 12px;
    background: rgba(15, 23, 42, 0.28);
    border: 1px solid rgba(255, 255, 255, 0.12);
    margin-bottom: 12px;
}

.auth-feature-title {
    color: #ffffff;
    font-size: 14px;
    font-weight: 650;
    margin-bottom: 3px;
}

.auth-feature-desc {
    color: #bfdbfe;
    font-size: 12.5px;
}

.auth-brand-footer {
    color: #93c5fd;
    font-size: 12px;
    margin-top: 18px;
}

.auth-or-divider {
    display: flex;
    align-items: center;
    text-align: center;
    color: #94a3b8;
    font-size: 12px;
    margin: 14px 0 10px 0;
}

.auth-or-divider::before,
.auth-or-divider::after {
    content: "";
    flex: 1;
    border-bottom: 1px solid rgba(148, 163, 184, 0.25);
}

.auth-or-divider:not(:empty)::before {
    margin-right: 10px;
}

.auth-or-divider:not(:empty)::after {
    margin-left: 10px;
}

.auth-google-link {
    display: block;
    width: 100%;
    text-align: center;
    text-decoration: none !important;
    background: #2563eb;
    color: #ffffff !important;
    padding: 0.65rem 1rem;
    border-radius: 10px;
    font-weight: 600;
    font-size: 14px;
    margin-top: 8px;
    border: 1px solid rgba(147, 197, 253, 0.35);
}

.auth-google-link:hover {
    background: #1d4ed8;
}

div.stButton > button,
div.stFormSubmitButton > button {
    border-radius: 10px;
    min-height: 44px;
    font-weight: 600;
}

@media (max-width: 768px) {
    .block-container {
        padding-top: 1.2rem;
        padding-left: 1rem;
        padding-right: 1rem;
    }
    .auth-brand-panel {
        min-height: auto;
        padding: 22px 20px;
    }
    .auth-brand-panel h1 {
        font-size: 28px;
    }
}

[data-testid="InputInstructions"] {
    display: none !important;
}

</style>
"""


# --------------------------------------------------
# INITIALIZE AUTHENTICATION STATE
# --------------------------------------------------

def initialize_auth_state():
    """Initialize FinanceAI authentication state."""

    defaults = {
        "financeai_supabase": None,
        "financeai_user": None,
        "financeai_google_url": None,
        "financeai_recovery_supabase": None,
        "financeai_recovery_user": None,
        "financeai_recovery_active": False,
        "financeai_auth_notice": None,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


# --------------------------------------------------
# PASSWORD RECOVERY CALLBACK
# --------------------------------------------------

def process_password_recovery_callback():
    """Process the password recovery email callback."""

    params = st.query_params

    recovery_state = params.get("recovery_state")
    auth_code = params.get("code")
    error = params.get("error_description") or params.get("error")

    if not recovery_state:
        return False

    if error:
        st.error(f"Password recovery failed: {error}")
        st.query_params.clear()
        return False

    if not auth_code:
        st.error(
            "Password recovery callback is incomplete. "
            "Please request a new reset email."
        )
        st.query_params.clear()
        return False

    with st.spinner("Verifying password recovery link..."):
        result = exchange_password_reset_code(
            auth_code,
            recovery_state,
        )

    st.query_params.clear()

    if result["success"] and result["session"] is not None:
        st.session_state.financeai_recovery_supabase = result["client"]
        st.session_state.financeai_recovery_user = result["user"]
        st.session_state.financeai_recovery_active = True

        st.rerun()
        return True

    st.error(
        f"Password recovery verification failed: {result['message']}"
    )

    return False


# --------------------------------------------------
# GOOGLE OAUTH CALLBACK
# --------------------------------------------------

def process_google_callback():
    """Process the Google OAuth callback."""

    params = st.query_params

    error = params.get("error_description") or params.get("error")

    if error:
        st.error(f"Google sign-in failed: {error}")
        st.query_params.clear()
        st.session_state.financeai_google_url = None
        return False

    auth_code = params.get("code")
    oauth_state = params.get("oauth_state")

    if not auth_code and not oauth_state:
        return False

    if not auth_code or not oauth_state:
        st.error(
            "Google OAuth callback is incomplete. "
            "Please try signing in again."
        )
        st.query_params.clear()
        st.session_state.financeai_google_url = None
        return False

    with st.spinner("Completing Google sign-in..."):
        result = exchange_google_code(auth_code, oauth_state)

    st.query_params.clear()
    st.session_state.financeai_google_url = None

    if result["success"] and result["session"] is not None:
        st.session_state.financeai_supabase = result["client"]
        st.session_state.financeai_user = result["user"]

        st.success("Google login successful!")
        st.rerun()
        return True

    st.error(f"Google login failed: {result['message']}")
    return False


# --------------------------------------------------
# PASSWORD RESET PAGE
# --------------------------------------------------

def render_password_reset_page():
    """Display the new password form after recovery verification."""

    st.markdown(AUTH_CSS, unsafe_allow_html=True)

    _, center_col, _ = st.columns([1, 1.4, 1])

    with center_col:
        with st.container(border=True):
            st.markdown("### 🔐 Reset Your Password")
            st.caption(
                "Your recovery link has been verified. "
                "Enter a new password for your FinanceAI account."
            )

            with st.form("financeai_new_password_form", border=False):
                new_password = st.text_input(
                    "New password",
                    type="password",
                    placeholder="Minimum 8 characters",
                    key="recovery_new_password",
                )

                confirm_password = st.text_input(
                    "Confirm new password",
                    type="password",
                    placeholder="Re-enter your new password",
                    key="recovery_confirm_password",
                )

                update_clicked = st.form_submit_button(
                    "Update Password",
                    type="primary",
                    use_container_width=True,
                )

            if update_clicked:
                if not new_password or not confirm_password:
                    st.warning("Please complete both password fields.")
                elif len(new_password) < 8:
                    st.warning(
                        "Your password must contain at least 8 characters."
                    )
                elif new_password != confirm_password:
                    st.error("Passwords do not match.")
                else:
                    client = st.session_state.financeai_recovery_supabase

                    if client is None:
                        st.error(
                            "Your recovery session is missing. "
                            "Please request a new password-reset email."
                        )
                        return

                    with st.spinner("Updating your password..."):
                        result = update_password(client, new_password)

                    if result["success"]:
                        try:
                            sign_out(client)
                        except Exception:
                            pass

                        st.session_state.financeai_recovery_supabase = None
                        st.session_state.financeai_recovery_user = None
                        st.session_state.financeai_recovery_active = False

                        st.session_state.financeai_supabase = None
                        st.session_state.financeai_user = None

                        st.session_state.financeai_auth_notice = (
                            "Your password has been updated successfully. "
                            "Please log in using your new password."
                        )

                        st.rerun()
                    else:
                        st.error(
                            f"Password update failed: {result['message']}"
                        )


# --------------------------------------------------
# MAIN AUTHENTICATION PAGE
# --------------------------------------------------

def render_auth_page():
    """Render FinanceAI authentication and password recovery."""

    initialize_auth_state()

    # Process recovery callback before Google callback.
    if process_password_recovery_callback():
        return None

    # Show password reset page when recovery is verified.
    if st.session_state.financeai_recovery_active:
        render_password_reset_page()
        return None

    # Process Google callback.
    if process_google_callback():
        return st.session_state.financeai_user

    # Check existing authenticated session.
    client = st.session_state.financeai_supabase

    if client is not None and st.session_state.financeai_user is not None:
        user = get_current_user(client)

        if user is not None:
            st.session_state.financeai_user = user
            return user

        st.session_state.financeai_supabase = None
        st.session_state.financeai_user = None

    # ---------------- STYLING ----------------

    st.markdown(AUTH_CSS, unsafe_allow_html=True)

    # ---------------- SPLIT LAYOUT ----------------

    brand_col, form_col = st.columns(
        [1.15, 1],
        gap="large",
        vertical_alignment="center",
    )

    with brand_col:
        st.markdown(
            """
            <div class="auth-brand-panel">
                <div>
                    <div class="auth-badge">● Personal Finance & Agentic AI</div>
                    <h1>FinanceAI</h1>
                    <p class="auth-brand-subtitle">
                        Track your income and expenses, optimize monthly budgets,
                        and get grounded financial recommendations powered by an
                        AI agent working directly with your real records.
                    </p>
                    <div class="auth-feature">
                        <div class="auth-feature-title">📊 Smart Expense & Budget Tracking</div>
                        <div class="auth-feature-desc">
                            Monitor spending by category, catch overspending early,
                            and manage savings goals in one place.
                        </div>
                    </div>
                    <div class="auth-feature">
                        <div class="auth-feature-title">🤖 Agentic AI Financial Assistant</div>
                        <div class="auth-feature-desc">
                            Ask natural questions—calculations come from real Python
                            tools, never invented numbers.
                        </div>
                    </div>
                    <div class="auth-feature">
                        <div class="auth-feature-title">🔒 Private Multi-User Security</div>
                        <div class="auth-feature-desc">
                            Protected by Supabase Auth, Google OAuth, and PostgreSQL
                            Row Level Security so only you see your data.
                        </div>
                    </div>
                </div>
                <div class="auth-brand-footer">
                    FinanceAI v1.0.0 · Secure Cloud Database
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with form_col:
        with st.container(border=True):
            st.markdown("### Sign in to your account")
            st.caption("Access your private dashboard, budgets, and AI assistant.")

            notice = st.session_state.financeai_auth_notice
            if notice:
                st.success(notice)
                st.session_state.financeai_auth_notice = None

            # ---------------- GOOGLE SIGN IN ----------------

            google_url = st.session_state.financeai_google_url
            if not google_url:
                if st.button(
                    "Continue with Google",
                    use_container_width=True,
                    key="google_signin_button",
                ):
                    try:
                        client = get_supabase_client()
                        result = start_google_sign_in(client)

                        if result["success"]:
                            st.session_state.financeai_google_url = result["url"]
                            st.rerun()
                        else:
                            st.error(
                                f"Could not start Google login: {result['message']}"
                            )
                    except Exception as error:
                        st.error(f"Google login error: {error}")
            else:
                safe_url = html.escape(google_url, quote=True)
                st.markdown(
                    f'<a class="auth-google-link" href="{safe_url}" target="_self">'
                    'Open Google Sign-In →</a>',
                    unsafe_allow_html=True,
                )

            st.markdown(
                '<div class="auth-or-divider">or continue with email</div>',
                unsafe_allow_html=True,
            )

            login_tab, signup_tab = st.tabs(["Login", "Create Account"])

            # --------------------------------------------------
            # LOGIN
            # --------------------------------------------------

            with login_tab:
                with st.form("financeai_login_form", border=False):
                    email = st.text_input(
                        "Email address",
                        placeholder="you@example.com",
                        key="login_email",
                    )

                    password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Enter your password",
                        key="login_password",
                    )

                    login_clicked = st.form_submit_button(
                        "Login",
                        type="primary",
                        use_container_width=True,
                    )

                if login_clicked:
                    if not email.strip() or not password:
                        st.warning("Please enter your email and password.")
                    else:
                        with st.spinner("Signing in..."):
                            result = sign_in(email, password)

                        if result["success"] and result["session"] is not None:
                            st.session_state.financeai_supabase = result["client"]
                            st.session_state.financeai_user = result["user"]
                            st.success("Login successful!")
                            st.rerun()
                        elif result["success"]:
                            st.info(
                                "Check your inbox for email confirmation "
                                "before trying to log in."
                            )
                        else:
                            st.error(f"Login failed: {result['message']}")

                with st.expander("Forgot Password?", expanded=False):
                    st.caption(
                        "Enter your registered email address and we'll send "
                        "you a password-reset link."
                    )

                    with st.form("financeai_forgot_password_form", border=False):
                        reset_email = st.text_input(
                            "Registered email address",
                            placeholder="you@example.com",
                            key="forgot_password_email",
                        )

                        reset_clicked = st.form_submit_button(
                            "Send Reset Link",
                            use_container_width=True,
                        )

                    if reset_clicked:
                        if not reset_email.strip():
                            st.warning(
                                "Please enter your registered email address."
                            )
                        else:
                            with st.spinner(
                                "Requesting password-reset email..."
                            ):
                                result = request_password_reset(reset_email)

                            if result["success"]:
                                st.success(result["message"])
                            else:
                                st.error(
                                    f"Password reset request failed: "
                                    f"{result['message']}"
                                )

            # --------------------------------------------------
            # SIGN UP
            # --------------------------------------------------

            with signup_tab:
                with st.form("financeai_signup_form", border=False):
                    new_email = st.text_input(
                        "Email address",
                        placeholder="you@example.com",
                        key="signup_email",
                    )

                    new_password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Minimum 8 characters",
                        key="signup_password",
                    )

                    confirm_password = st.text_input(
                        "Confirm password",
                        type="password",
                        placeholder="Re-enter your password",
                        key="signup_confirm_password",
                    )

                    signup_clicked = st.form_submit_button(
                        "Create Account",
                        type="primary",
                        use_container_width=True,
                    )

                if signup_clicked:
                    if (
                        not new_email.strip()
                        or not new_password
                        or not confirm_password
                    ):
                        st.warning("Please complete all fields.")
                    elif new_password != confirm_password:
                        st.error("Passwords do not match.")
                    elif len(new_password) < 8:
                        st.warning(
                            "Please use a password with at least 8 characters."
                        )
                    else:
                        with st.spinner("Creating your account..."):
                            result = sign_up(new_email, new_password)

                        if result["success"]:
                            st.session_state.financeai_supabase = result["client"]

                            if result["session"] is not None:
                                st.session_state.financeai_user = result["user"]

                            st.success(result["message"])

                            if result["session"] is None:
                                st.info(
                                    "Open the confirmation email sent by Supabase. "
                                    "Confirm your email before logging in."
                                )
                        else:
                            st.error(
                                f"Registration failed: {result['message']}"
                            )

    return None