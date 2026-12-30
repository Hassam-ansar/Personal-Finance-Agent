# # app.py

import streamlit as st
import pandas as pd
import plotly.express as px

from datetime import date

from frontend.transactions import render_transactions_page
from frontend.budget import render_budget_page
from frontend.savings import render_savings_page
from frontend.analytics import render_analytics_page
from frontend.assistant import render_assistant_page
from frontend.reports import render_reports_page
from frontend.knowledge_base import render_knowledge_base_page

# Authentication
# from frontend.auth_page import render_auth_page
from frontend.auth_page import render_auth_page
from config.auth import sign_out, update_password

from database.supabase_context import set_active_supabase_client

from config.settings import (
    APP_NAME,
    APP_ENV,
    GROQ_MODEL,
    validate_groq_config,
)

from tools.expense_analyzer import (
    get_monthly_summary,
    get_category_spending,
    get_monthly_trends,
)

from tools.transaction_manager import get_transactions
from tools.budget_optimizer import get_budgets

from tools.savings_calculator import (
    get_savings_goals,
    calculate_goal_progress,
)


# ============================================
# PAGE CONFIGURATION
# ============================================

st.set_page_config(
    page_title=APP_NAME,
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================
# USER AUTHENTICATION
# ============================================

authenticated_user = render_auth_page()

if authenticated_user is None:
    st.stop()



active_supabase = st.session_state.get("financeai_supabase")
if active_supabase is None:
    st.error("Your authenticated session is unavailable. Please sign in again.")
    st.stop()

set_active_supabase_client(active_supabase)


# ============================================
# CUSTOM STYLING
# ============================================

st.markdown(
    """
    <style>
        .main {
            background-color: #0e1117;
        }

        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
        }

        [data-testid="stMetric"] {
            background-color: #161b26;
            padding: 18px 16px;
            border-radius: 14px;
            border: 1px solid #263044;
        }

        [data-testid="stMetricLabel"] {
            color: #94a3b8 !important;
            font-size: 0.88rem !important;
        }

        [data-testid="stMetricValue"],
        [data-testid="stMetricValue"] div {
            color: #f8fafc !important;
            font-size: 1.55rem !important;
            font-weight: 700 !important;
        }

        [data-testid="InputInstructions"] {
            display: none !important;
        }

        [data-testid="stSidebar"] div[role="radiogroup"] label {
            padding: 6px 10px;
            border-radius: 8px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================
# SAVINGS GOAL HELPER FUNCTIONS
# ============================================

def get_goal_display_status(goal):
    """
    Determine a readable savings-goal status.

    Completed:
        Goal target has been achieved.

    Cancelled:
        Goal was cancelled by the user.

    Overdue:
        Target date has passed and target is not achieved.

    In Progress:
        Goal is still active and not overdue.
    """

    if goal.get("status") == "cancelled":
        return "Cancelled"

    current_amount = float(goal.get("current_amount") or 0)
    target_amount = float(goal.get("target_amount") or 0)

    if (
        goal.get("status") == "completed"
        or current_amount >= target_amount
    ):
        return "Completed"

    target_date = goal.get("target_date")

    if target_date:

        try:
            deadline = date.fromisoformat(str(target_date))

            if deadline < date.today():
                return "Overdue"

        except (ValueError, TypeError):
            pass

    return "In Progress"


def render_savings_goal_card(goal, historical=False):
    """Render one savings goal with progress and status."""

    progress_data = calculate_goal_progress(goal["id"])

    goal_name = progress_data["goal_name"]

    current_amount = float(
        progress_data["current_amount"]
    )

    target_amount = float(
        progress_data["target_amount"]
    )

    remaining_amount = float(
        progress_data["remaining_amount"]
    )

    percentage = float(
        progress_data["progress_percentage"]
    )

    progress_value = max(
        0.0,
        min(percentage / 100, 1.0)
    )

    display_status = get_goal_display_status(goal)

    status_icons = {
        "Completed": "✅",
        "In Progress": "🔵",
        "Overdue": "⚠️",
        "Cancelled": "🚫",
    }

    with st.container(border=True):

        st.markdown(f"**{goal_name}**")

        st.caption(
            f"{status_icons.get(display_status, '')} "
            f"Status: {display_status}"
        )

        st.progress(progress_value)

        if historical:

            st.write(
                f"Rs. {current_amount:,.0f} saved "
                f"out of Rs. {target_amount:,.0f} "
                f"({percentage:.1f}%)"
            )

        else:

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Amount Saved",
                f"Rs. {current_amount:,.0f}",
            )

            col2.metric(
                "Target Amount",
                f"Rs. {target_amount:,.0f}",
            )

            col3.metric(
                "Progress",
                f"{percentage:.1f}%",
            )

            st.caption(
                f"Remaining: Rs. {remaining_amount:,.0f}"
            )

            monthly_required = progress_data.get(
                "monthly_required"
            )

            if (
                monthly_required is not None
                and display_status == "In Progress"
            ):
                st.info(
                    f"Required monthly savings: "
                    f"Rs. {float(monthly_required):,.0f}"
                )

        target_date = progress_data.get("target_date")

        if target_date:
            st.caption(f"Target date: {target_date}")

        created_at = goal.get("created_at")

        if historical and created_at:
            st.caption(
                f"Created: {str(created_at)[:10]}"
            )


# ============================================
# SIDEBAR NAVIGATION
# ============================================


with st.sidebar:

    st.title("💰 FinanceAI")

    st.caption("Personal Finance Management")

    st.divider()

    # ========================================
    # USER ACCOUNT
    # ========================================

    with st.container(border=True):

        st.caption("MY ACCOUNT")

        # st.write(f"👤 {authenticated_user.email}")
        st.markdown(
            f'<div style="font-size:13px;color:#e2e8f0;'
            f'word-break:break-all;margin-bottom:8px;">'
            f'👤 {authenticated_user.email}</div>',
            unsafe_allow_html=True,
        )

        if st.button(
            "🚪 Logout",
            key="sidebar_logout",
            use_container_width=True,
        ):

            client = st.session_state.financeai_supabase

            result = sign_out(client)

            if result["success"]:

                st.session_state.financeai_supabase = None
                st.session_state.financeai_user = None

                set_active_supabase_client(None)

                st.rerun()

            else:
                st.error(result["message"])

    st.divider()

    # ========================================
    # NAVIGATION
    # ========================================

    st.caption("NAVIGATION")

    page = st.radio(
        "Select Page",
        [
            "Dashboard",
            "Transactions",
            "Budget Planner",
            "Analytics",
            "AI Assistant",
            "Savings Goals",
            "Reports",
            "Knowledge Base",
            "Memory Management",
            "Settings",
        ],
        label_visibility="collapsed",
    )

    st.divider()

    # ========================================
    # PROJECT INFORMATION
    # ========================================

    st.caption("FinanceAI v1.0.0")


# ============================================
# FINANCIAL DASHBOARD
# ============================================

if page == "Dashboard":

    # ----------------------------------------
    # HEADER AND MONTH SELECTOR
    # ----------------------------------------

    st.title("Financial Dashboard")

    st.caption(
        "Monitor your real income, expenses, budgets and savings."
    )

    today = date.today()

    month_options = []

    for offset in range(12):

        total_months = (
            today.year * 12
            + today.month - 1
            - offset
        )

        year, month_index = divmod(total_months, 12)

        month_options.append(
            f"{year:04d}-{month_index + 1:02d}"
        )

    selected_month = st.selectbox(
        "Select Month",
        options=month_options,
        format_func=lambda value: date.fromisoformat(
            value + "-01"
        ).strftime("%B %Y"),
        key="dashboard_selected_month",
    )

    selected_month_label = date.fromisoformat(
        selected_month + "-01"
    ).strftime("%B %Y")

    # ----------------------------------------
    # FETCH DATABASE DATA
    # ----------------------------------------

    try:

        summary = get_monthly_summary(selected_month)

        categories = get_category_spending(selected_month)

        trends = get_monthly_trends(months=6)

        budgets = get_budgets(selected_month)

        transactions = get_transactions()

        # Retrieve all savings goals.
        # We separate them below using their creation month.
        all_savings_goals = [
            dict(goal)
            for goal in get_savings_goals()
        ]

    except Exception as error:

        st.error("Unable to load dashboard data.")

        st.exception(error)

        st.stop()

    # ----------------------------------------
    # FINANCIAL SUMMARY CARDS
    # ----------------------------------------

    income = summary["total_income"]

    expenses = summary["total_expenses"]

    balance = summary["balance"]

    savings_rate = summary["savings_rate"]

    st.subheader("Monthly Financial Summary")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Monthly Income",
        f"Rs. {income:,.0f}",
    )

    col2.metric(
        "Total Expenses",
        f"Rs. {expenses:,.0f}",
    )

    col3.metric(
        "Net Savings",
        f"Rs. {balance:,.0f}",
    )

    col4.metric(
        "Savings Rate",
        f"{savings_rate:.1f}%",
    )

    st.caption(
        f"Transactions recorded: {summary['total_transactions']} "
        f"| Income records: {summary['income_count']} "
        f"| Expense records: {summary['expense_count']}"
    )

    st.divider()

    # ----------------------------------------
    # FINANCIAL TRENDS
    # ----------------------------------------

    st.subheader("Income vs Expenses")

    if trends:

        trends_df = pd.DataFrame(trends)

        trends_df["month_label"] = pd.to_datetime(
            trends_df["month"] + "-01"
        ).dt.strftime("%b %Y")

        trends_chart = px.bar(
            trends_df,
            x="month_label",
            y=["income", "expenses"],
            barmode="group",
            labels={
                "month_label": "Month",
                "value": "Amount (PKR)",
                "variable": "Financial Type",
            },
            title="Last 6 Months",
            color_discrete_sequence=[
                "#2585D8",
                "#E58A49",
            ],
        )

        trends_chart.update_layout(
            legend_title_text="",
            xaxis_title="Month",
            yaxis_title="Amount (PKR)",
        )

        st.plotly_chart(
            trends_chart,
            use_container_width=True,
        )

    else:

        st.info("No monthly trend data is available.")

    st.divider()

    # ----------------------------------------
    # EXPENSE CATEGORY BREAKDOWN
    # ----------------------------------------

    st.subheader("Expense Breakdown")

    if categories:

        category_df = pd.DataFrame(
            [dict(item) for item in categories]
        )

        left, right = st.columns(2)

        with left:

            pie_chart = px.pie(
                category_df,
                names="category",
                values="total_spending",
                hole=0.45,
                title="Expense Distribution",
            )

            st.plotly_chart(
                pie_chart,
                use_container_width=True,
            )

        with right:

            bar_chart = px.bar(
                category_df,
                x="category",
                y="total_spending",
                color="category",
                title="Category-wise Spending",
                labels={
                    "category": "Expense Category",
                    "total_spending": "Amount (PKR)",
                },
            )

            bar_chart.update_layout(
                showlegend=False,
                xaxis_title="Expense Category",
                yaxis_title="Amount (PKR)",
            )

            st.plotly_chart(
                bar_chart,
                use_container_width=True,
            )

        st.dataframe(
            category_df[
                [
                    "category",
                    "total_spending",
                    "transaction_count",
                ]
            ].rename(
                columns={
                    "category": "Category",
                    "total_spending": "Total Spending (PKR)",
                    "transaction_count": "Transactions",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info(
            "No expenses recorded for this month. "
            "Add an expense from the Transactions page "
            "to see your expense breakdown."
        )

    st.divider()

    # ----------------------------------------
    # BUDGET OVERVIEW
    # ----------------------------------------

    st.subheader("Budget Overview")

    if budgets:

        total_budget = sum(
            float(item["budget_amount"])
            for item in budgets
        )

        total_budget_spending = sum(
            float(item["actual_spending"])
            for item in budgets
        )

        total_remaining = (
            total_budget - total_budget_spending
        )

        budget_col1, budget_col2, budget_col3 = st.columns(3)

        budget_col1.metric(
            "Total Budget",
            f"Rs. {total_budget:,.0f}",
        )

        budget_col2.metric(
            "Budget Spending",
            f"Rs. {total_budget_spending:,.0f}",
        )

        budget_col3.metric(
            "Budget Remaining",
            f"Rs. {total_remaining:,.0f}",
        )

        for budget in budgets:

            category = budget["category"]

            limit = float(budget["budget_amount"])

            spent = float(budget["actual_spending"])

            remaining = float(budget["remaining_amount"])

            progress = (
                min(spent / limit, 1.0)
                if limit > 0 else 0
            )

            st.write(
                f"**{category}** — "
                f"Rs. {spent:,.0f} / Rs. {limit:,.0f}"
            )

            st.progress(progress)

            if remaining < 0:

                st.warning(
                    f"{category}: Budget exceeded by "
                    f"Rs. {abs(remaining):,.0f}."
                )

            else:

                st.caption(
                    f"Remaining: Rs. {remaining:,.0f}"
                )

    else:

        st.info(
            "No budgets have been created for this month. "
            "Create one from the Budget Planner page."
        )

    st.divider()

    # ----------------------------------------
    # RECENT TRANSACTIONS
    # ----------------------------------------

    st.subheader("Recent Transactions")

    selected_transactions = [
        dict(item)
        for item in transactions
        if str(item["transaction_date"]).startswith(
            selected_month
        )
    ][:5]

    if selected_transactions:

        recent_df = pd.DataFrame(
            selected_transactions
        )

        recent_df = recent_df[
            [
                "transaction_date",
                "transaction_type",
                "category",
                "amount",
                "description",
                "payment_method",
            ]
        ]

        recent_df = recent_df.rename(
            columns={
                "transaction_date": "Date",
                "transaction_type": "Type",
                "category": "Category",
                "amount": "Amount (PKR)",
                "description": "Description",
                "payment_method": "Payment Method",
            }
        )

        st.dataframe(
            recent_df,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info(
            "No transactions recorded for this month."
        )

    st.divider()

    # ========================================
    # SAVINGS GOALS
    # ========================================

    st.subheader("Savings Goals")

    st.caption(
        "Savings goals are organized by the month they were created."
    )

    # ----------------------------------------
    # SEPARATE CURRENT AND PREVIOUS GOALS
    # ----------------------------------------

    current_month_goals = []

    previous_goals = []

    for goal in all_savings_goals:

        created_at = str(
            goal.get("created_at") or ""
        )

        created_month = created_at[:7]

        if created_month == selected_month:

            current_month_goals.append(goal)

        elif created_month and created_month < selected_month:

            previous_goals.append(goal)

    # ----------------------------------------
    # CURRENT MONTH GOALS
    # ----------------------------------------

    st.markdown(
        f"### Goals Created in {selected_month_label}"
    )

    if current_month_goals:

        completed_count = sum(
            1
            for goal in current_month_goals
            if get_goal_display_status(goal) == "Completed"
        )

        st.caption(
            f"Total goals: {len(current_month_goals)} "
            f"| Completed: {completed_count}"
        )

        for goal in current_month_goals:

            render_savings_goal_card(
                goal,
                historical=False,
            )

    else:

        st.info(
            f"No savings goals were created in {selected_month_label}. "
            "Create a new goal from the Savings Goals page."
        )

    # ----------------------------------------
    # PREVIOUS SAVINGS GOALS
    # ----------------------------------------

    st.markdown("### Previous Savings Goals")

    if previous_goals:

        st.caption(
            "These goals were created before the selected month. "
            "Their progress and status are displayed separately."
        )

        with st.expander(
            f"View previous goals ({len(previous_goals)})",
            expanded=True,
        ):

            for goal in previous_goals:

                render_savings_goal_card(
                    goal,
                    historical=True,
                )

    else:

        st.caption(
            "There are no earlier savings goals to display."
        )

    # ----------------------------------------
    # FUTURE-DATED GOALS
    # ----------------------------------------

    future_goals = [
        goal
        for goal in all_savings_goals
        if (
            str(goal.get("created_at") or "")[:7]
            > selected_month
        )
    ]

    if future_goals:

        with st.expander(
            f"Goals created after {selected_month_label} "
            f"({len(future_goals)})",
            expanded=False,
        ):

            st.caption(
                "These goals were created after the selected month."
            )

            for goal in future_goals:

                render_savings_goal_card(
                    goal,
                    historical=True,
                )

    # ----------------------------------------
    # DASHBOARD FOOTER
    # ----------------------------------------

    st.divider()

    st.caption(
        "FinanceAI | Dashboard figures are retrieved "
        "from your secure Supabase PostgreSQL database."
    )


# ============================================
# TRANSACTIONS
# ============================================

elif page == "Transactions":

    render_transactions_page()


# ============================================
# BUDGET PLANNER
# ============================================

elif page == "Budget Planner":

    render_budget_page()


# ============================================
# AI ASSISTANT
# ============================================

elif page == "AI Assistant":

    render_assistant_page()


# ============================================
# ANALYTICS
# ============================================

elif page == "Analytics":

    render_analytics_page()


# ============================================
# SAVINGS GOALS
# ============================================

elif page == "Savings Goals":

    render_savings_page()


# ============================================
# REPORTS
# ============================================

elif page == "Reports":

    render_reports_page()


# ============================================
# KNOWLEDGE BASE
# ============================================

elif page == "Knowledge Base":

    render_knowledge_base_page()


# ============================================
# MEMORY MANAGEMENT
# ============================================

elif page == "Memory Management":

    from frontend.memory_page import render_memory_page

    render_memory_page()


# ============================================
# SETTINGS
# ============================================

elif page == "Settings":

    st.title("Account & Settings")
    st.caption("Manage your profile, password, and data privacy.")

    # ---------------- ACCOUNT DETAILS ----------------
    with st.container(border=True):
        st.subheader("My Account")

        app_meta = getattr(authenticated_user, "app_metadata", None) or {}
        provider = str(app_meta.get("provider", "email")).title()
        created_at = getattr(authenticated_user, "created_at", None)
        created_label = str(created_at)[:10] if created_at else "—"

        acc_col1, acc_col2, acc_col3 = st.columns(3)
        acc_col1.metric("Signed In As", provider)
        acc_col2.metric("Account Created", created_label)
        acc_col3.metric("Status", "Active")

        st.markdown(f"**Email:** `{authenticated_user.email}`")

    # ---------------- CHANGE PASSWORD ----------------
    with st.container(border=True):
        st.subheader("Change Password")
        st.caption(
            "Update your password (minimum 8 characters). "
            "If you signed in with Google only, you can also set a password here."
        )

        with st.form("settings_change_password_form", border=False):
            new_pw = st.text_input(
                "New password",
                type="password",
                placeholder="Enter new password",
                key="settings_new_pw",
            )
            confirm_pw = st.text_input(
                "Confirm new password",
                type="password",
                placeholder="Re-enter new password",
                key="settings_confirm_pw",
            )
            pw_submitted = st.form_submit_button(
                "Update Password",
                type="primary",
            )

        if pw_submitted:
            if not new_pw or not confirm_pw:
                st.warning("Please fill in both password fields.")
            elif len(new_pw) < 8:
                st.warning("Password must be at least 8 characters.")
            elif new_pw != confirm_pw:
                st.error("Passwords do not match.")
            else:
                with st.spinner("Updating password..."):
                    pw_result = update_password(
                        st.session_state.financeai_supabase,
                        new_pw,
                    )
                if pw_result["success"]:
                    st.success("Your password has been updated successfully.")
                else:
                    st.error(f"Could not update password: {pw_result['message']}")

    # ---------------- DATA & PRIVACY ----------------
    with st.container(border=True):
        st.subheader("Data & Privacy")
        st.caption(
            "Your records are stored in Supabase PostgreSQL and isolated "
            "per account with Row Level Security (RLS)—other users cannot "
            "view, edit, or delete your data."
        )

        try:
            from memory.short_term import get_conversations

            tx_count = len(get_transactions())
            goal_count = len(get_savings_goals())
            chat_count = len(get_conversations(limit=200))

            d1, d2, d3 = st.columns(3)
            d1.metric("Transactions", tx_count)
            d2.metric("Savings Goals", goal_count)
            d3.metric("Saved Chats", chat_count)
        except Exception:
            st.caption("Account counts are temporarily unavailable.")

    # ---------------- USE ON MOBILE ----------------
    with st.container(border=True):
        st.subheader("📱 Use FinanceAI on Mobile")
        st.caption(
            "No app store download needed—add FinanceAI to your phone's "
            "home screen for quick one-tap access."
        )

        m_col1, m_col2 = st.columns(2)
        with m_col1:
            st.markdown("**Android (Chrome)**")
            st.caption("1. Open FinanceAI in Chrome\n2. Tap **⋮** → **Add to Home screen**\n3. Tap **Add**")
        with m_col2:
            st.markdown("**iPhone (Safari)**")
            st.caption("1. Open FinanceAI in Safari\n2. Tap **Share** → **Add to Home Screen**\n3. Tap **Add**")

    # ---------------- ABOUT ----------------
    with st.container(border=True):
        st.subheader("About FinanceAI")
        st.write(
            f"**{APP_NAME}** v1.0.0 — Personal Finance Management and "
            "Budget Optimization Using Agentic AI."
        )
        st.caption(
            "AI recommendations use real calculations from your financial "
            "records and are for educational/planning purposes."
        )


# ============================================
# APPLICATION FOOTER
# ============================================

st.divider()

st.caption(
    "FinanceAI | Personal Finance Management "
    "and Budget Optimization Using Agentic AI"
)
