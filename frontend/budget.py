
import streamlit as st
import pandas as pd

from datetime import date

from database.db import fetch_all


from tools.budget_optimizer import (
    set_budget,
    get_budgets,
    get_budget_summary,
    delete_budget,
)

from database.db import fetch_all
from database.supabase_context import (
    get_active_supabase_client,
    is_supabase_mode,
)
from database.supabase_helpers import get_user_categories


# ============================================
# LOAD EXPENSE CATEGORIES
# ============================================

def get_expense_categories():
    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = get_user_categories(client, category_type="expense")
        return [{"id": row["id"], "name": row["name"]} for row in rows]

    return fetch_all(
        """
        SELECT id, name
        FROM categories
        WHERE category_type = 'expense'
        ORDER BY name
        """
    )

# ============================================
# MAIN BUDGET PLANNER PAGE
# ============================================

def render_budget_page():

    st.title("📊 Budget Planner")

    st.caption(
        "Plan monthly spending, monitor expenses "
        "and manage your financial limits."
    )

    # ========================================
    # MONTH SELECTION
    # ========================================

    selected_date = st.date_input(
        "Select Budget Month",
        value=date.today(),
        key="budget_selected_date",
    )

    selected_month = selected_date.strftime("%Y-%m")

    st.write(f"Budget period: **{selected_month}**")

    # ========================================
    # GET BUDGET DATA
    # ========================================

    summary = get_budget_summary(selected_month)

    budgets = get_budgets(selected_month)

    # ========================================
    # FINANCIAL SUMMARY CARDS
    # ========================================

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Budget",
        f"Rs. {summary['total_budget']:,.0f}",
    )

    col2.metric(
        "Actual Spending",
        f"Rs. {summary['total_spending']:,.0f}",
    )

    col3.metric(
        "Remaining Budget",
        f"Rs. {summary['remaining_budget']:,.0f}",
    )

    col4.metric(
        "Budget Categories",
        summary["total_categories"],
    )

    # ========================================
    # OVERSPENDING WARNING
    # ========================================

    if summary["exceeded_categories"]:

        st.error(
            "Budget exceeded in: "
            + ", ".join(summary["exceeded_categories"])
        )

    elif budgets:

        st.success(
            "You are within your allocated category budgets."
        )

    else:

        st.info(
            "No budgets created for this month yet."
        )

    st.divider()

    # ========================================
    # PAGE TABS
    # ========================================

    create_tab, overview_tab, manage_tab = st.tabs(
        [
            "➕ Create Budget",
            "📈 Budget Overview",
            "✏️ Edit / Delete",
        ]
    )

    # ========================================
    # TAB 1: CREATE BUDGET
    # ========================================

    with create_tab:

        st.subheader("Create Monthly Budget")

        categories = get_expense_categories()

        if categories:

            category_options = {
                item["name"]: item["id"]
                for item in categories
            }

            with st.form("create_budget_form"):

                category_name = st.selectbox(
                    "Expense Category",
                    list(category_options.keys()),
                )

                budget_amount = st.number_input(
                    "Monthly Budget (PKR)",
                    min_value=0.0,
                    value=0.0,
                    step=500.0,
                    format="%.2f",
                )

                submitted = st.form_submit_button(
                    "Save Budget",
                    type="primary",
                    use_container_width=True,
                )

                if submitted:

                    try:

                        budget_id = set_budget(
                            category_id=category_options[
                                category_name
                            ],
                            month=selected_month,
                            budget_amount=budget_amount,
                        )

                        st.success(
                            f"Budget saved successfully! "
                            f"Budget ID: {budget_id}"
                        )

                        st.rerun()

                    except (ValueError, TypeError) as error:

                        st.error(str(error))

                    except Exception as error:

                        st.error(
                            f"Could not save budget: {error}"
                        )

        else:

            st.warning(
                "No expense categories are available."
            )

    # ========================================
    # TAB 2: BUDGET OVERVIEW
    # ========================================

    with overview_tab:

        st.subheader(
            f"Budget Overview — {selected_month}"
        )

        if budgets:

            for item in budgets:

                budget_amount = item["budget_amount"]

                actual_spending = item["actual_spending"]

                remaining_amount = item["remaining_amount"]

                progress = (
                    actual_spending / budget_amount
                    if budget_amount > 0
                    else 0
                )

                progress = max(0.0, progress)

                with st.container(border=True):

                    st.markdown(
                        f"### {item['category']}"
                    )

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Budget",
                        f"Rs. {budget_amount:,.0f}",
                    )

                    col2.metric(
                        "Spent",
                        f"Rs. {actual_spending:,.0f}",
                    )

                    col3.metric(
                        "Remaining",
                        f"Rs. {remaining_amount:,.0f}",
                    )

                    st.progress(
                        min(progress, 1.0)
                    )

                    if actual_spending > budget_amount:

                        exceeded = (
                            actual_spending - budget_amount
                        )

                        st.error(
                            f"Over budget by Rs. {exceeded:,.0f}"
                        )

                    elif actual_spending == budget_amount:

                        st.warning(
                            "You have reached your entire budget."
                        )

                    else:

                        st.success(
                            f"{(1 - progress) * 100:.1f}% "
                            "of your budget remains."
                        )

        else:

            st.info(
                "No budgets found for this month. "
                "Create your first budget using the Create Budget tab."
            )

    # ========================================
    # TAB 3: EDIT / DELETE
    # ========================================

    with manage_tab:

        st.subheader("Manage Existing Budgets")

        if not budgets:

            st.info(
                "No budgets are available to edit or delete."
            )

        else:

            budget_options = {
                item["id"]: (
                    f"#{item['id']} | {item['category']} | "
                    f"Rs. {item['budget_amount']:,.0f}"
                )
                for item in budgets
            }

            selected_id = st.selectbox(
                "Select Budget",
                list(budget_options.keys()),
                format_func=lambda value: budget_options[value],
            )

            selected_budget = next(
                item
                for item in budgets
                if item["id"] == selected_id
            )

            st.markdown("### Update Budget")

            with st.form("update_budget_form"):

                new_amount = st.number_input(
                    "New Monthly Budget (PKR)",
                    min_value=0.0,
                    value=float(
                        selected_budget["budget_amount"]
                    ),
                    step=500.0,
                )

                update_submitted = st.form_submit_button(
                    "Update Budget",
                    type="primary",
                    use_container_width=True,
                )

                if update_submitted:

                    try:

                        set_budget(
                            category_id=selected_budget[
                                "category_id"
                            ],
                            month=selected_month,
                            budget_amount=new_amount,
                        )

                        st.success(
                            "Budget updated successfully!"
                        )

                        st.rerun()

                    except (ValueError, TypeError) as error:

                        st.error(str(error))

                    except Exception as error:

                        st.error(
                            f"Could not update budget: {error}"
                        )

            st.divider()

            st.markdown("### Delete Budget")

            with st.form("delete_budget_form"):

                confirm_delete = st.checkbox(
                    "I confirm that I want to delete this budget."
                )

                delete_submitted = st.form_submit_button(
                    "Delete Budget",
                    use_container_width=True,
                )

                if delete_submitted:

                    if not confirm_delete:

                        st.warning(
                            "Please confirm deletion first."
                        )

                    else:

                        try:

                            delete_budget(selected_id)

                            st.success(
                                "Budget deleted successfully!"
                            )

                            st.rerun()

                        except ValueError as error:

                            st.error(str(error))

                        except Exception as error:

                            st.error(
                                f"Could not delete budget: {error}"
                            )

    # ========================================
    # BUDGET DATA TABLE
    # ========================================

    st.divider()

    st.subheader("Monthly Budget Records")

    if budgets:

        dataframe = pd.DataFrame(budgets)

        display_columns = [
            "category",
            "budget_amount",
            "actual_spending",
            "remaining_amount",
        ]

        display_dataframe = dataframe[
            display_columns
        ].copy()

        display_dataframe.columns = [
            "Category",
            "Budget (PKR)",
            "Spent (PKR)",
            "Remaining (PKR)",
        ]

        st.dataframe(
            display_dataframe,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info("No budget records to display.")
