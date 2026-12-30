
import streamlit as st
import pandas as pd

from tools.savings_calculator import (
    create_savings_goal,
    get_savings_goals,
    get_savings_goal,
    add_savings,
    update_savings_goal,
    delete_savings_goal,
    calculate_goal_progress,
)


def money(value):
    return f"Rs. {value:,.2f}"


def render_savings_page():
    st.title("🎯 Savings Goals")
    st.caption("Create savings targets and track your financial progress.")

    goals = get_savings_goals()

    # Summary metrics
    total_target = sum(g["target_amount"] for g in goals)
    total_saved = sum(g["current_amount"] for g in goals)
    total_remaining = sum(
        max(0, g["target_amount"] - g["current_amount"])
        for g in goals
    )
    completed = sum(1 for g in goals if g["status"] == "completed")
    active = sum(1 for g in goals if g["status"] == "active")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Target", money(total_target))
    col2.metric("Total Saved", money(total_saved))
    col3.metric("Remaining", money(total_remaining))
    col4.metric("Completed Goals", completed)

    st.divider()

    tab1, tab2, tab3, tab4 = st.tabs([
        "➕ Create Goal",
        "📊 Goals Overview",
        "💰 Add Savings",
        "✏️ Manage Goals",
    ])

    # CREATE GOAL
    with tab1:
        st.subheader("Create a New Savings Goal")

        with st.form("create_savings_goal_form"):
            goal_name = st.text_input(
                "Goal Name",
                placeholder="e.g. Buy a Laptop"
            )

            target_amount = st.number_input(
                "Target Amount (Rs.)",
                min_value=1.0,
                value=200000.0,
                step=1000.0
            )

            current_amount = st.number_input(
                "Already Saved (Rs.)",
                min_value=0.0,
                value=0.0,
                step=1000.0
            )

            target_date = st.date_input(
                "Target Date",
                value=None
            )

            submitted = st.form_submit_button(
                "Create Savings Goal",
                use_container_width=True
            )

            if submitted:
                try:
                    goal_id = create_savings_goal(
                        goal_name=goal_name,
                        target_amount=target_amount,
                        current_amount=current_amount,
                        target_date=(
                            target_date.isoformat()
                            if target_date else None
                        )
                    )

                    st.success(
                        f"Savings goal created successfully! ID: {goal_id}"
                    )
                    st.rerun()

                except (ValueError, TypeError) as error:
                    st.error(str(error))

    # GOALS OVERVIEW
    with tab2:
        st.subheader("Your Savings Goals")

        if not goals:
            st.info("No savings goals yet. Create your first goal!")
        else:
            for goal in goals:
                progress = calculate_goal_progress(goal["id"])

                with st.container(border=True):
                    col1, col2 = st.columns([3, 1])

                    with col1:
                        st.markdown(f"### {goal['goal_name']}")

                    with col2:
                        if goal["status"] == "completed":
                            st.success("Completed")
                        else:
                            st.info("Active")

                    st.progress(
                        min(
                            progress["progress_percentage"] / 100,
                            1.0
                        )
                    )

                    st.write(
                        f"**Progress:** "
                        f"{progress['progress_percentage']:.2f}%"
                    )

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Target",
                        money(progress["target_amount"])
                    )

                    col2.metric(
                        "Saved",
                        money(progress["current_amount"])
                    )

                    col3.metric(
                        "Remaining",
                        money(progress["remaining_amount"])
                    )

                    if progress["target_date"]:
                        st.write(
                            f"📅 Target Date: {progress['target_date']}"
                        )

                    if progress["monthly_required"] is not None:
                        st.write(
                            "**Estimated monthly savings required:** "
                            f"{money(progress['monthly_required'])}"
                        )

    # ADD SAVINGS
    with tab3:
        st.subheader("Add a Savings Contribution")

        active_goals = [
            g for g in goals
            if g["status"] == "active"
        ]

        if not active_goals:
            st.info("There are no active savings goals.")
        else:
            goal_options = {
                f"{g['goal_name']} (ID: {g['id']})": g["id"]
                for g in active_goals
            }

            with st.form("add_savings_form"):
                selected_goal = st.selectbox(
                    "Select Savings Goal",
                    list(goal_options.keys())
                )

                contribution = st.number_input(
                    "Contribution Amount (Rs.)",
                    min_value=1.0,
                    value=1000.0,
                    step=500.0
                )

                submitted = st.form_submit_button(
                    "Add Savings",
                    use_container_width=True
                )

                if submitted:
                    try:
                        goal_id = goal_options[selected_goal]
                        updated_goal = add_savings(
                            goal_id,
                            contribution
                        )

                        st.success(
                            f"Added {money(contribution)} successfully!"
                        )

                        st.write(
                            f"New saved amount: "
                            f"{money(updated_goal['current_amount'])}"
                        )
                        st.rerun()

                    except (ValueError, TypeError) as error:
                        st.error(str(error))

    # MANAGE GOALS
    with tab4:
        st.subheader("Edit or Delete Savings Goals")

        if not goals:
            st.info("No savings goals available.")
        else:
            goal_options = {
                f"{g['goal_name']} (ID: {g['id']})": g["id"]
                for g in goals
            }

            selected_label = st.selectbox(
                "Select Goal",
                list(goal_options.keys()),
                key="manage_savings_goal"
            )

            selected_id = goal_options[selected_label]
            selected_goal = get_savings_goal(selected_id)

            if selected_goal["status"] != "cancelled":
                st.markdown("#### Edit Goal")

                with st.form("edit_savings_goal_form"):
                    new_name = st.text_input(
                        "Goal Name",
                        value=selected_goal["goal_name"]
                    )

                    new_target = st.number_input(
                        "Target Amount (Rs.)",
                        min_value=1.0,
                        value=float(selected_goal["target_amount"]),
                        step=1000.0
                    )

                    existing_date = selected_goal["target_date"]

                    new_date = st.date_input(
                        "Target Date",
                        value=(
                            pd.to_datetime(existing_date).date()
                            if existing_date else None
                        ),
                        key="edit_savings_date"
                    )

                    submitted = st.form_submit_button(
                        "Update Goal",
                        use_container_width=True
                    )

                    if submitted:
                        try:
                            update_savings_goal(
                                selected_id,
                                goal_name=new_name,
                                target_amount=new_target,
                                target_date=(
                                    new_date.isoformat()
                                    if new_date else None
                                )
                            )

                            st.success("Savings goal updated!")
                            st.rerun()

                        except (ValueError, TypeError) as error:
                            st.error(str(error))

            st.divider()
            st.markdown("#### Delete Goal")

            confirm_delete = st.checkbox(
                "I confirm that I want to delete this goal.",
                key="confirm_delete_savings"
            )

            if st.button(
                "Delete Selected Goal",
                type="primary",
                disabled=not confirm_delete
            ):
                try:
                    delete_savings_goal(selected_id)
                    st.success("Savings goal deleted successfully!")
                    st.rerun()

                except (ValueError, TypeError) as error:
                    st.error(str(error))
