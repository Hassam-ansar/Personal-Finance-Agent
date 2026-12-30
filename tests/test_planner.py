
import pytest

from agent.planner import create_plan, get_available_tools


def test_expense_analysis():
    plan = create_plan(
        "Analyze my expenses for November 2026."
    )

    assert plan.intent == "expense_analysis"

    assert plan.tools == [
        "get_monthly_summary",
        "get_category_spending",
        "get_top_expense_categories",
        "get_financial_insights",
    ]


def test_budget_analysis():
    plan = create_plan(
        "Check my budget and identify overspending."
    )

    assert plan.intent == "budget_analysis"

    assert plan.tools == [
        "get_budget_summary",
        "get_budgets",
    ]


def test_savings_analysis():
    plan = create_plan(
        "Show my savings goals and explain their progress."
    )

    assert plan.intent == "savings_analysis"

    assert plan.tools == [
        "get_savings_goals",
        "calculate_goal_progress",
    ]


def test_financial_trends():
    plan = create_plan(
        "Show my monthly financial trends."
    )

    assert plan.intent == "financial_trends"

    assert plan.tools == [
        "get_monthly_trends",
        "get_average_monthly_expenses",
    ]


def test_comprehensive_financial_analysis():
    plan = create_plan(
        "Analyze my entire financial situation, "
        "including expenses, budgets, savings goals "
        "and monthly trends."
    )

    assert plan.intent == "financial_analysis"

    assert len(plan.tools) == 10

    assert set(plan.tools) == set(get_available_tools().keys())


def test_general_question_does_not_select_tools():
    plan = create_plan(
        "What is the difference between saving and investing?"
    )

    assert plan.intent == "general_question"
    assert plan.tools == []


def test_empty_message_is_rejected():

    with pytest.raises(ValueError):
        create_plan("")


def test_whitespace_message_is_rejected():

    with pytest.raises(ValueError):
        create_plan("   ")


def test_non_string_message_is_rejected():

    with pytest.raises(ValueError):
        create_plan(None)


def test_available_tools_returns_copy():

    tools = get_available_tools()

    assert isinstance(tools, dict)
    assert len(tools) == 10

    tools.clear()

    # Clearing the returned dictionary must not
    # modify the original planner tool registry.
    assert len(get_available_tools()) == 10
