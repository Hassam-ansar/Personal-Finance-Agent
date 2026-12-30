
import streamlit as st
import pandas as pd

from datetime import date

from database.db import fetch_all

from tools.transaction_manager import (
    add_transaction,
    get_transactions,
    get_transaction,
    update_transaction,
    delete_transaction,
    get_financial_summary,
)

from database.db import fetch_all
from database.supabase_context import (
    get_active_supabase_client,
    is_supabase_mode,
)
from database.supabase_helpers import get_user_categories



# ============================================
# HELPER: LOAD CATEGORIES
# ============================================

def get_categories(transaction_type=None):
    if is_supabase_mode():
        client = get_active_supabase_client()
        rows = get_user_categories(client, category_type=transaction_type)
        return [
            {
                "id": row["id"],
                "name": row["name"],
                "category_type": row["category_type"],
            }
            for row in rows
        ]

    query = """
        SELECT id, name, category_type
        FROM categories
    """

    parameters = ()

    if transaction_type:
        query += " WHERE category_type = ?"
        parameters = (transaction_type,)

    query += " ORDER BY name"

    return fetch_all(query, parameters)


# ============================================
# MAIN TRANSACTIONS PAGE
# ============================================

def render_transactions_page():

    st.title("💳 Transaction Management")

    st.caption(
        "Record, view, update and manage your income and expenses."
    )

    # ----------------------------------------
    # FINANCIAL SUMMARY
    # ----------------------------------------

    summary = get_financial_summary()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Income",
        f"Rs. {summary['total_income']:,.2f}"
    )

    col2.metric(
        "Total Expenses",
        f"Rs. {summary['total_expenses']:,.2f}"
    )

    col3.metric(
        "Balance",
        f"Rs. {summary['balance']:,.2f}"
    )

    col4.metric(
        "Transactions",
        summary["total_transactions"]
    )

    st.divider()

    # ----------------------------------------
    # PAGE TABS
    # ----------------------------------------

    add_tab, history_tab, manage_tab = st.tabs(
        [
            "➕ Add Transaction",
            "📋 Transaction History",
            "✏️ Edit / Delete",
        ]
    )

    # ========================================
    # TAB 1: ADD TRANSACTION
    # ========================================

    with add_tab:

        st.subheader("Add a New Transaction")

        transaction_type = st.selectbox(
            "Transaction Type",
            ["expense", "income"],
            format_func=lambda value: value.title(),
            key="new_transaction_type",
        )

        categories = get_categories(
            transaction_type
        )

        if not categories:

            st.warning(
                "No categories available for this transaction type."
            )

        else:

            category_options = {
                category["name"]: category["id"]
                for category in categories
            }

            with st.form("add_transaction_form"):

                category_name = st.selectbox(
                    "Category",
                    list(category_options.keys()),
                )

                amount = st.number_input(
                    "Amount (PKR)",
                    min_value=0.0,
                    value=0.0,
                    step=100.0,
                    format="%.2f",
                )

                transaction_date = st.date_input(
                    "Transaction Date",
                    value=date.today(),
                )

                description = st.text_input(
                    "Description",
                    placeholder="Example: Monthly salary or grocery shopping",
                )

                payment_method = st.selectbox(
                    "Payment Method",
                    [
                        "Cash",
                        "Bank Transfer",
                        "Debit Card",
                        "Credit Card",
                        "Mobile Wallet",
                        "Other",
                    ],
                )

                submitted = st.form_submit_button(
                    "Save Transaction",
                    type="primary",
                    use_container_width=True,
                )

                if submitted:

                    try:

                        transaction_id = add_transaction(
                            transaction_type=transaction_type,
                            category_id=category_options[
                                category_name
                            ],
                            amount=amount,
                            transaction_date=str(
                                transaction_date
                            ),
                            description=description,
                            payment_method=payment_method,
                        )

                        st.success(
                            f"Transaction saved successfully! "
                            f"Transaction ID: {transaction_id}"
                        )

                        st.rerun()

                    except (ValueError, TypeError) as error:

                        st.error(str(error))

                    except Exception as error:

                        st.error(
                            f"Could not save transaction: {error}"
                        )

    # ========================================
    # TAB 2: TRANSACTION HISTORY
    # ========================================

    with history_tab:

        st.subheader("Transaction History")

        filter_type = st.selectbox(
            "Filter by Transaction Type",
            ["all", "income", "expense"],
            format_func=lambda value: value.title(),
            key="history_filter",
        )

        if filter_type == "all":

            transactions = get_transactions()

        else:

            transactions = get_transactions(
                transaction_type=filter_type
            )

        if transactions:

            dataframe = pd.DataFrame(transactions)

            display_columns = [
                "id",
                "transaction_date",
                "transaction_type",
                "category",
                "amount",
                "description",
                "payment_method",
            ]

            display_dataframe = dataframe[
                display_columns
            ].copy()

            display_dataframe.columns = [
                "ID",
                "Date",
                "Type",
                "Category",
                "Amount (PKR)",
                "Description",
                "Payment Method",
            ]

            st.dataframe(
                display_dataframe,
                use_container_width=True,
                hide_index=True,
            )

            st.caption(
                f"Showing {len(transactions)} transaction(s)."
            )

        else:

            st.info(
                "No transactions found. Add your first transaction!"
            )

    # ========================================
    # TAB 3: EDIT / DELETE
    # ========================================

    with manage_tab:

        st.subheader("Manage Existing Transactions")

        transactions = get_transactions()

        if not transactions:

            st.info(
                "There are no transactions to edit or delete."
            )

        else:

            transaction_options = {
                transaction["id"]: (
                    f"#{transaction['id']} | "
                    f"{transaction['transaction_date']} | "
                    f"{transaction['category']} | "
                    f"Rs. {transaction['amount']:,.2f}"
                )
                for transaction in transactions
            }

            selected_id = st.selectbox(
                "Select a Transaction",
                list(transaction_options.keys()),
                format_func=lambda value: (
                    transaction_options[value]
                ),
                key="manage_transaction_id",
            )

            selected = get_transaction(selected_id)

            if selected:

                st.write(
                    f"**Type:** {selected['transaction_type'].title()}"
                )

                # --------------------------------
                # EDIT FORM
                # --------------------------------

                st.markdown("### Edit Transaction")

                categories = get_categories(
                    selected["transaction_type"]
                )

                category_options = {
                    category["name"]: category["id"]
                    for category in categories
                }

                category_names = list(
                    category_options.keys()
                )

                current_category = selected["category"]

                default_index = category_names.index(
                    current_category
                )

                with st.form("edit_transaction_form"):

                    new_category = st.selectbox(
                        "Category",
                        category_names,
                        index=default_index,
                    )

                    new_amount = st.number_input(
                        "Amount (PKR)",
                        min_value=0.0,
                        value=float(selected["amount"]),
                        step=100.0,
                        format="%.2f",
                    )

                    new_date = st.date_input(
                        "Transaction Date",
                        value=date.fromisoformat(
                            selected["transaction_date"]
                        ),
                    )

                    new_description = st.text_input(
                        "Description",
                        value=selected["description"] or "",
                    )

                    new_payment_method = st.selectbox(
                        "Payment Method",
                        [
                            "Cash",
                            "Bank Transfer",
                            "Debit Card",
                            "Credit Card",
                            "Mobile Wallet",
                            "Other",
                        ],
                        index=(
                            [
                                "Cash",
                                "Bank Transfer",
                                "Debit Card",
                                "Credit Card",
                                "Mobile Wallet",
                                "Other",
                            ].index(selected["payment_method"])
                            if selected["payment_method"] in [
                                "Cash",
                                "Bank Transfer",
                                "Debit Card",
                                "Credit Card",
                                "Mobile Wallet",
                                "Other",
                            ]
                            else 0
                        ),
                    )

                    update_submitted = st.form_submit_button(
                        "Update Transaction",
                        type="primary",
                        use_container_width=True,
                    )

                    if update_submitted:

                        try:

                            update_transaction(
                                transaction_id=selected_id,
                                amount=new_amount,
                                category_id=category_options[
                                    new_category
                                ],
                                transaction_date=str(new_date),
                                description=new_description,
                                payment_method=new_payment_method,
                            )

                            st.success(
                                "Transaction updated successfully!"
                            )

                            st.rerun()

                        except (ValueError, TypeError) as error:

                            st.error(str(error))

                        except Exception as error:

                            st.error(
                                f"Could not update transaction: {error}"
                            )

                # --------------------------------
                # DELETE FORM
                # --------------------------------

                st.divider()

                st.markdown("### Delete Transaction")

                st.warning(
                    "Deleting a transaction permanently removes it "
                    "from the database."
                )

                with st.form("delete_transaction_form"):

                    confirm_delete = st.checkbox(
                        "I confirm that I want to delete this transaction."
                    )

                    delete_submitted = st.form_submit_button(
                        "Delete Transaction",
                        type="primary",
                        use_container_width=True,
                    )

                    if delete_submitted:

                        if not confirm_delete:

                            st.warning(
                                "Please confirm deletion first."
                            )

                        else:

                            try:

                                delete_transaction(
                                    selected_id
                                )

                                st.success(
                                    "Transaction deleted successfully!"
                                )

                                st.rerun()

                            except ValueError as error:

                                st.error(str(error))

                            except Exception as error:

                                st.error(
                                    f"Could not delete transaction: {error}"
                                )
