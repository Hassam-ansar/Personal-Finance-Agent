
import streamlit as st
import pandas as pd
import calendar
from datetime import datetime

from tools.report_generator import (
    generate_monthly_report,
    generate_yearly_report,
    generate_savings_report,
    generate_full_financial_report,
)


def format_currency(value):
    return f"Rs. {value:,.2f}"


def render_summary_metrics(summary):
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "Total Income",
            format_currency(summary.get("total_income", 0))
        )

    with col2:
        st.metric(
            "Total Expenses",
            format_currency(summary.get("total_expenses", 0))
        )

    with col3:
        st.metric(
            "Net Balance",
            format_currency(summary.get("balance", 0))
        )

    with col4:
        st.metric(
            "Savings Rate",
            f"{summary.get('savings_rate', 0):.1f}%"
        )


def render_monthly_report():
    st.subheader("Monthly Financial Report")

    current_month = datetime.now().month
    current_year = datetime.now().year

    col1, col2 = st.columns(2)

    with col1:
        year = st.selectbox(
            "Select year",
            list(range(current_year, current_year - 6, -1)),
            key="report_month_year",
        )

    with col2:
        month_number = st.selectbox(
            "Select month",
            list(range(1, 13)),
            index=current_month - 1,
            format_func=lambda value: calendar.month_name[value],
            key="report_month_number",
        )

    month = f"{year}-{month_number:02d}"

    if st.button("Generate Monthly Report", type="primary"):
        try:
            report = generate_monthly_report(month)
            st.session_state["monthly_report"] = report
        except Exception as error:
            st.error(f"Could not generate report: {error}")

    report = st.session_state.get("monthly_report")

    if report and report.get("period") == month:
        summary = report["summary"]

        st.divider()
        st.markdown(f"### Report: {calendar.month_name[month_number]} {year}")

        render_summary_metrics(summary)

        st.markdown("#### Expense Category Breakdown")

        categories = report.get("category_breakdown", [])

        if categories:
            category_df = pd.DataFrame(categories)

            st.dataframe(
                category_df,
                use_container_width=True,
                hide_index=True,
            )

            st.bar_chart(
                category_df.set_index("category")
            )
        else:
            st.info("No expense category data found for this month.")

        st.markdown("#### Budget Performance")

        budget = report.get("budget_performance", {})
        st.json(budget)

        csv_data = pd.DataFrame([summary]).to_csv(index=False)

        st.download_button(
            "Download Monthly Summary CSV",
            data=csv_data,
            file_name=f"finance_report_{month}.csv",
            mime="text/csv",
        )


def render_yearly_report():
    st.subheader("Yearly Financial Report")

    current_year = datetime.now().year

    year = st.selectbox(
        "Select report year",
        list(range(current_year, current_year - 6, -1)),
        key="report_year",
    )

    if st.button("Generate Yearly Report", type="primary"):
        try:
            report = generate_yearly_report(year)
            st.session_state["yearly_report"] = report
        except Exception as error:
            st.error(f"Could not generate yearly report: {error}")

    report = st.session_state.get("yearly_report")

    if report and report.get("period") == str(year):
        st.divider()
        st.markdown(f"### Financial Overview — {year}")

        render_summary_metrics(report["summary"])

        monthly_data = report["monthly_breakdown"]
        monthly_df = pd.DataFrame(monthly_data)

        st.markdown("#### Monthly Income and Expenses")

        chart_df = monthly_df.set_index("month_name")[
            ["income", "expenses"]
        ]

        st.bar_chart(chart_df)

        st.markdown("#### Monthly Details")

        st.dataframe(
            monthly_df,
            use_container_width=True,
            hide_index=True,
        )

        csv_data = monthly_df.to_csv(index=False)

        st.download_button(
            "Download Yearly Report CSV",
            data=csv_data,
            file_name=f"finance_yearly_report_{year}.csv",
            mime="text/csv",
        )


def render_savings_report():
    st.subheader("Savings Goals Report")

    if st.button("Generate Savings Report", type="primary"):
        try:
            st.session_state["savings_report"] = generate_savings_report()
        except Exception as error:
            st.error(f"Could not generate savings report: {error}")

    report = st.session_state.get("savings_report")

    if report:
        summary = report["summary"]

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Goals", summary["total_goals"])
        col2.metric("Total Saved", format_currency(summary["total_saved"]))
        col3.metric(
            "Remaining Amount",
            format_currency(summary["total_remaining"]),
        )

        goals = report.get("goals", [])

        if goals:
            goals_df = pd.DataFrame(goals)

            st.markdown("#### Goal Details")

            st.dataframe(
                goals_df,
                use_container_width=True,
                hide_index=True,
            )

            csv_data = goals_df.to_csv(index=False)

            st.download_button(
                "Download Savings Report CSV",
                data=csv_data,
                file_name="finance_savings_report.csv",
                mime="text/csv",
            )
        else:
            st.info("No savings goals found.")


def render_reports_page():
    st.title("Financial Reports")
    st.caption(
        "Generate, analyze, and export your personal financial reports."
    )

    tab1, tab2, tab3 = st.tabs([
        "Monthly Report",
        "Yearly Report",
        "Savings Report",
    ])

    with tab1:
        render_monthly_report()

    with tab2:
        render_yearly_report()

    with tab3:
        render_savings_report()
