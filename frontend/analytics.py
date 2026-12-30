
import streamlit as st
import pandas as pd
import plotly.express as px

from tools.expense_analyzer import (
    get_monthly_summary,
    get_category_spending,
    get_top_expense_categories,
    get_monthly_trends,
    get_average_monthly_expenses,
    get_financial_insights,
)


def money(value):
    return f"Rs. {value:,.2f}"


def render_analytics_page():

    st.title("📊 Financial Analytics")
    st.caption(
        "Understand your income, expenses, spending patterns, "
        "and financial performance."
    )

    # -----------------------------------------
    # MONTH SELECTION
    # -----------------------------------------

    current_month = pd.Timestamp.today().strftime("%Y-%m")

    selected_month = st.text_input(
        "Analysis Month (YYYY-MM)",
        value=current_month,
        key="analytics_month"
    )

    try:
        summary = get_monthly_summary(selected_month)
        category_data = get_category_spending(selected_month)
        top_categories = get_top_expense_categories(
            selected_month,
            limit=5
        )
        insights_data = get_financial_insights(selected_month)

    except ValueError as error:
        st.error(str(error))
        return

    st.divider()

    # -----------------------------------------
    # FINANCIAL SUMMARY CARDS
    # -----------------------------------------

    st.subheader("Monthly Financial Summary")

    col1, col2 = st.columns(2)

    col1.metric(
        "Total Income",
        money(summary["total_income"])
    )

    col2.metric(
        "Total Expenses",
        money(summary["total_expenses"])
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Remaining Balance",
        money(summary["balance"])
    )

    col2.metric(
        "Savings Rate",
        f"{summary['savings_rate']:.2f}%"
    )

    st.caption(
        f"Total transactions: {summary['total_transactions']} | "
        f"Income records: {summary['income_count']} | "
        f"Expense records: {summary['expense_count']}"
    )

    st.divider()

    # -----------------------------------------
    # CATEGORY ANALYSIS
    # -----------------------------------------

    st.subheader("Expense Breakdown by Category")

    if category_data:

        category_df = pd.DataFrame(category_data)

        col1, col2 = st.columns(2)

        with col1:
            fig_pie = px.pie(
                category_df,
                names="category",
                values="total_spending",
                hole=0.45,
                title="Spending Distribution"
            )

            fig_pie.update_traces(
                textposition="inside",
                textinfo="percent+label"
            )

            st.plotly_chart(
                fig_pie,
                use_container_width=True
            )

        with col2:
            fig_bar = px.bar(
                category_df,
                x="category",
                y="total_spending",
                title="Spending by Category",
                labels={
                    "category": "Category",
                    "total_spending": "Amount (PKR)"
                },
                text_auto=".2s"
            )

            fig_bar.update_layout(
                xaxis_title="Category",
                yaxis_title="Amount (PKR)"
            )

            st.plotly_chart(
                fig_bar,
                use_container_width=True
            )

        st.dataframe(
            category_df[
                [
                    "category",
                    "total_spending",
                    "transaction_count"
                ]
            ].rename(
                columns={
                    "category": "Category",
                    "total_spending": "Total Spending (PKR)",
                    "transaction_count": "Transactions"
                }
            ),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info(
            "No expense records found for this month. "
            "Add transactions to see category analysis."
        )

    st.divider()

    # -----------------------------------------
    # TOP SPENDING CATEGORIES
    # -----------------------------------------

    st.subheader("Top Spending Categories")

    if top_categories:

        for index, category in enumerate(top_categories, start=1):

            col1, col2 = st.columns([3, 1])

            col1.write(
                f"**{index}. {category['category']}**"
            )

            col2.write(
                money(category["total_spending"])
            )

    else:
        st.info("No spending categories available.")

    st.divider()

    # -----------------------------------------
    # MONTHLY TRENDS
    # -----------------------------------------

    st.subheader("Monthly Financial Trends")

    trend_months = st.selectbox(
        "Select Analysis Period",
        options=[3, 6, 12],
        index=1,
        format_func=lambda x: f"Last {x} months"
    )

    trends = get_monthly_trends(trend_months)

    if trends:

        trend_df = pd.DataFrame(trends)

        fig_trend = px.bar(
            trend_df,
            x="month",
            y=["income", "expenses"],
            barmode="group",
            title="Monthly Income vs Expenses",
            labels={
                "month": "Month",
                "value": "Amount (PKR)",
                "variable": "Financial Type"
            },
            color_discrete_sequence=["#16A34A", "#DC2626"]
        )

        st.plotly_chart(
            fig_trend,
            use_container_width=True
        )

        fig_balance = px.line(
            trend_df,
            x="month",
            y="balance",
            markers=True,
            title="Monthly Remaining Balance",
            labels={
                "month": "Month",
                "balance": "Balance (PKR)"
            }
        )

        st.plotly_chart(
            fig_balance,
            use_container_width=True
        )

    # -----------------------------------------
    # AVERAGE MONTHLY EXPENSES
    # -----------------------------------------

    average_data = get_average_monthly_expenses(
        trend_months
    )

    st.subheader("Average Monthly Expenses")

    col1, col2 = st.columns(2)

    col1.metric(
        "Total Expenses",
        money(average_data["total_expenses"])
    )

    col2.metric(
        "Monthly Average",
        money(average_data["average_monthly_expenses"])
    )

    # -----------------------------------------
    # FINANCIAL INSIGHTS
    # -----------------------------------------

    st.divider()

    st.subheader("💡 Financial Insights")

    insights = insights_data["insights"]

    if insights:

        for insight in insights:
            st.info(insight)

    else:
        st.write("No financial insights available.")
