# planner.py

"""
FinanceAI Agent Planner.

Identifies the user's intent and determines which
financial tools are required to answer the request.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AgentPlan:
    """Represents the actions required for a user request."""

    intent: str
    tools: list[str] = field(default_factory=list)
    reasoning: str = ""
    requires_clarification: bool = False
    clarification_question: Optional[str] = None


AVAILABLE_TOOLS = {
    "get_monthly_summary":
        "Get monthly income, expenses, balance and savings rate.",

    "get_category_spending":
        "Analyze spending grouped by expense category.",

    "get_top_expense_categories":
        "Identify the highest expense categories.",

    "get_monthly_trends":
        "Analyze income and expenses across multiple months.",

    "get_average_monthly_expenses":
        "Calculate average monthly expenses.",

    "get_financial_insights":
        "Generate financial insights from transaction data.",

    "get_budget_summary":
        "Get monthly budget, actual spending and remaining amounts.",

    "get_budgets":
        "Retrieve individual category budgets.",

    "get_savings_goals":
        "Retrieve the user's savings goals.",

    "calculate_goal_progress":
        "Calculate progress, remaining amount and monthly requirements for a savings goal.",
}


def create_plan(user_message: str) -> AgentPlan:
    """
    Create a rule-based plan from the user's message.

    Comprehensive financial requests are checked first
    to prevent individual keywords from overriding them.
    """

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("User message cannot be empty.")

    message = user_message.lower().strip()

    # ------------------------------------------------
    # 1. COMPREHENSIVE FINANCIAL ANALYSIS
    # ------------------------------------------------

    comprehensive_phrases = [
        "financial situation",
        "financial analysis",
        "analyze my finances",
        "analyze my financial",
        "overall financial",
        "overall finances",
        "complete financial",
        "financial health",
        "full financial",
        "financial overview",
        "my financial records",
        "analyze everything",
        "complete analysis",
        "financial improvements",
        "improve my finances",
        "improve my financial situation",
        "improve my financial health",
        "financial recommendations",
        "recommendations based on my data",
        "recommendations based on my actual data",
        "what should i improve financially",
        "how can i improve my finances",
        "how can i manage my money better",
        "personalized financial recommendations",
        "personalized financial advice",
    ]

    if any(phrase in message for phrase in comprehensive_phrases):

        return AgentPlan(
            intent="financial_analysis",
            tools=[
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
            reasoning=(
                "Perform a comprehensive financial analysis "
                "using income, expenses, budgets, savings goals "
                "and historical trends."
            )
        )

    # ------------------------------------------------
    # 2. BUDGET ANALYSIS
    # ------------------------------------------------

    if any(word in message for word in [
        "budget",
        "overspending",
        "budget limit",
        "budget performance",
    ]):

        return AgentPlan(
            intent="budget_analysis",
            tools=[
                "get_budget_summary",
                "get_budgets",
            ],
            reasoning="Analyze the user's budgets and spending."
        )

    
    # ------------------------------------------------
    # 3. FINANCIAL TRENDS
    # ------------------------------------------------

    trend_phrases = [
        "trend",
        "monthly comparison",
        "compare months",
        "compare my expenses",
        "expenses over recent months",
        "spending over recent months",
        "compare my spending",
        "historical performance",
        "month over month",
        "month-to-month",
        "over the last few months",
    ]

    if any(phrase in message for phrase in trend_phrases):

        return AgentPlan(
            intent="financial_trends",
            tools=[
                "get_monthly_trends",
                "get_average_monthly_expenses",
            ],
            reasoning="Compare financial performance across months."
        )


    
    # ------------------------------------------------
    # 4. SAVINGS ANALYSIS
    # ------------------------------------------------

    
    savings_phrases = [
        "savings goal",
        "saving goal",
        "my savings",
        "my saving",
        "savings progress",
        "saving progress",
        "savings balance",
        "track my savings",
        "calculate my savings",
        "my emergency fund",
        "my emergency savings",
        "emergency fund progress",
        "emergency fund goal",
    ]


    if any(phrase in message for phrase in savings_phrases):

        return AgentPlan(
            intent="savings_analysis",
            tools=[
                "get_savings_goals",
                "calculate_goal_progress",
            ],
            reasoning=(
                "Retrieve all relevant savings goals, then calculate "
                "the progress of each goal using its goal ID. Use the "
                "actual tool results for current amount, target amount, "
                "remaining amount, progress percentage and monthly "
                "requirements. Do not guess deadline calculations."
            )
        )


    # ------------------------------------------------
    # 5. EXPENSE ANALYSIS
    # ------------------------------------------------

    if any(word in message for word in [
        "expense",
        "spending",
        "spent",
        "spend",
    ]):

        return AgentPlan(
            intent="expense_analysis",
            tools=[
                "get_monthly_summary",
                "get_category_spending",
                "get_top_expense_categories",
                "get_financial_insights",
            ],
            reasoning="Analyze expenses and identify spending patterns."
        )

    # ------------------------------------------------
    # 6. FINANCIAL SUMMARY
    # ------------------------------------------------

    if any(phrase in message for phrase in [
        "financial summary",
        "monthly summary",
        "financial report",
        "monthly report",
        "financial condition",
        "money report",
        "my report",
        "last month report",
        "this month report",
        "my balance",
        "income",
        "financial status",
        "account balance",
    ]):

        return AgentPlan(
            intent="financial_summary",
            tools=[
                "get_monthly_summary",
            ],
            reasoning="Retrieve the user's financial summary."
        )

    # ------------------------------------------------
    # 7. GENERAL QUESTION
    # ------------------------------------------------

    return AgentPlan(
        intent="general_question",
        tools=[],
        reasoning="The request appears to be a general question."
    )


def get_available_tools() -> dict:
    """Return all available financial tools."""
    return AVAILABLE_TOOLS.copy()
