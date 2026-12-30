
import pytest

from agent.planner import create_plan


# Real-world FinanceAI evaluation cases.
EVALUATION_CASES = [
    {
        "question": "Show my financial summary for November 2026.",
        "expected_intent": "financial_summary",
        "expected_tools": ["get_monthly_summary"],
    },
    {
        "question": "How much did I spend in each category?",
        "expected_intent": "expense_analysis",
        "expected_tools": [
            "get_monthly_summary",
            "get_category_spending",
            "get_top_expense_categories",
            "get_financial_insights",
        ],
    },
    {
        "question": "Which category has the highest expenses?",
        "expected_intent": "expense_analysis",
        "expected_tools": [
            "get_monthly_summary",
            "get_category_spending",
            "get_top_expense_categories",
            "get_financial_insights",
        ],
    },
    {
        "question": "Check my budget and overspending.",
        "expected_intent": "budget_analysis",
        "expected_tools": [
            "get_budget_summary",
            "get_budgets",
        ],
    },
    {
        "question": "Show my savings goals and progress.",
        "expected_intent": "savings_analysis",
        "expected_tools": [
            "get_savings_goals",
            "calculate_goal_progress",
        ],
    },
    {
        "question": "Compare my expenses over recent months.",
        "expected_intent": "financial_trends",
        "expected_tools": [
            "get_monthly_trends",
            "get_average_monthly_expenses",
        ],
    },
    {
        "question": "Give me a complete financial analysis.",
        "expected_intent": "financial_analysis",
        "expected_tools": [
            "get_monthly_summary",
            "get_category_spending",
            "get_top_expense_categories",
            "get_monthly_trends",
            "get_average_monthly_expenses",
            "get_financial_insights",
            "get_budget_summary",
            "get_budgets",
            "get_savings_goals",
            "calculate_goal_progress",
        ],
    },
    {
        "question": "What is the difference between saving and investing?",
        "expected_intent": "general_question",
        "expected_tools": [],
    },
    {
        "question": "Explain what an emergency fund is.",
        "expected_intent": "general_question",
        "expected_tools": [],
    },
    {
        "question": "How can I reduce my monthly expenses?",
        "expected_intent": "expense_analysis",
        "expected_tools": [
            "get_monthly_summary",
            "get_category_spending",
            "get_top_expense_categories",
            "get_financial_insights",
        ],
    },

    # Financial recommendation evaluation cases.
    {
        "question": "What financial improvements do you recommend based on my actual data?",
        "expected_intent": "financial_analysis",
        "expected_tools": [
            "get_monthly_summary",
            "get_category_spending",
            "get_top_expense_categories",
            "get_monthly_trends",
            "get_average_monthly_expenses",
            "get_financial_insights",
            "get_budget_summary",
            "get_budgets",
            "get_savings_goals",
            "calculate_goal_progress",
        ],
    },
    {
        "question": "How can I improve my financial situation?",
        "expected_intent": "financial_analysis",
        "expected_tools": [
            "get_monthly_summary",
            "get_category_spending",
            "get_top_expense_categories",
            "get_monthly_trends",
            "get_average_monthly_expenses",
            "get_financial_insights",
            "get_budget_summary",
            "get_budgets",
            "get_savings_goals",
            "calculate_goal_progress",
        ],
    },
    {
        "question": "Give me personalized financial recommendations.",
        "expected_intent": "financial_analysis",
        "expected_tools": [
            "get_monthly_summary",
            "get_category_spending",
            "get_top_expense_categories",
            "get_monthly_trends",
            "get_average_monthly_expenses",
            "get_financial_insights",
            "get_budget_summary",
            "get_budgets",
            "get_savings_goals",
            "calculate_goal_progress",
        ],
    },
    {
        "question": "How can I manage my money better?",
        "expected_intent": "financial_analysis",
        "expected_tools": [
            "get_monthly_summary",
            "get_category_spending",
            "get_top_expense_categories",
            "get_monthly_trends",
            "get_average_monthly_expenses",
            "get_financial_insights",
            "get_budget_summary",
            "get_budgets",
            "get_savings_goals",
            "calculate_goal_progress",
        ],
    },
]


@pytest.mark.parametrize(
    "case",
    EVALUATION_CASES,
    ids=lambda case: case["question"],
)
def test_real_world_planner_evaluation(case):
    """Check intent detection and tool selection."""

    plan = create_plan(case["question"])

    assert plan.intent == case["expected_intent"]

    assert plan.tools == case["expected_tools"]
