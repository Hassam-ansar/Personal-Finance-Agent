
"""
FinanceAI Tool Executor.

Safely executes Planner-authorized financial tools
and exposes them through Groq-compatible function calling.
"""

import json
import re

from datetime import datetime, timedelta
from contextvars import ContextVar
from contextlib import contextmanager

from tools.expense_analyzer import (
    get_monthly_summary,
    get_category_spending,
    get_top_expense_categories,
    get_monthly_trends,
    get_average_monthly_expenses,
    get_financial_insights,
)

from tools.budget_optimizer import (
    get_budget_summary,
    get_budgets,
)

from tools.savings_calculator import (
    get_savings_goals,
    calculate_goal_progress,
)


# ============================================
# REGISTERED FINANCIAL TOOLS
# ============================================

TOOL_REGISTRY = {
    "get_monthly_summary": get_monthly_summary,
    "get_category_spending": get_category_spending,
    "get_top_expense_categories": get_top_expense_categories,
    "get_monthly_trends": get_monthly_trends,
    "get_average_monthly_expenses": get_average_monthly_expenses,
    "get_financial_insights": get_financial_insights,
    "get_budget_summary": get_budget_summary,
    "get_budgets": get_budgets,
    "get_savings_goals": get_savings_goals,
    "calculate_goal_progress": calculate_goal_progress,
}


# ============================================
# TOOL AUTHORIZATION
# ============================================

_ACTIVE_ALLOWED_TOOLS = ContextVar(
    "financeai_allowed_tools",
    default=None,
)


@contextmanager
def tool_authorization(allowed_tools):
    """Restrict tool execution to Planner-authorized tools."""

    if not isinstance(allowed_tools, (list, tuple, set)):
        raise TypeError(
            "Allowed tools must be a list, tuple, or set."
        )

    allowed_tools = set(allowed_tools)

    unknown_tools = allowed_tools - set(TOOL_REGISTRY)

    if unknown_tools:
        raise ValueError(
            f"Unknown tools in authorization list: "
            f"{sorted(unknown_tools)}"
        )

    token = _ACTIVE_ALLOWED_TOOLS.set(
        frozenset(allowed_tools)
    )

    try:
        yield
    finally:
        _ACTIVE_ALLOWED_TOOLS.reset(token)


def execute_tool(tool_name: str, arguments: dict | None = None):
    """Execute a registered tool only when authorized."""

    if tool_name not in TOOL_REGISTRY:
        raise ValueError(
            f"Unknown or unauthorized tool: {tool_name}"
        )

    allowed_tools = _ACTIVE_ALLOWED_TOOLS.get()

    if (
        allowed_tools is not None
        and tool_name not in allowed_tools
    ):
        raise PermissionError(
            f"Tool '{tool_name}' was not authorized "
            f"by the Agent Planner."
        )

    if arguments is None:
        arguments = {}

    if not isinstance(arguments, dict):
        raise TypeError(
            "Tool arguments must be a dictionary."
        )

    return TOOL_REGISTRY[tool_name](**arguments)


# ============================================
# MONTH ARGUMENT NORMALIZATION
# ============================================

def normalize_month(month_value):
    """
    Normalize recognizable month values to YYYY-MM.

    Supported examples:
        2026-12
        December 2026
        Dec 2026
        2026-12-13
        current month
        this month
        last month

    Returns None when the supplied value is None.
    Raises ValueError for unrecognized values.
    """

    if month_value is None:
        return None

    if not isinstance(month_value, str):
        raise TypeError(
            "Month must be provided as a string."
        )

    month_value = month_value.strip()

    if not month_value:
        return None

    now = datetime.now()

    # Current month.
    if month_value.lower() in (
        "current month",
        "this month",
        "current",
    ):
        return now.strftime("%Y-%m")

    # Previous month.
    if month_value.lower() in (
        "last month",
        "previous month",
    ):
        first_day = now.replace(day=1)
        previous_month = first_day - timedelta(days=1)

        return previous_month.strftime("%Y-%m")

    # Strict YYYY-MM.
    if re.fullmatch(
        r"\d{4}-(0[1-9]|1[0-2])",
        month_value,
    ):
        return month_value

    # ISO date: YYYY-MM-DD.
    if re.fullmatch(
        r"\d{4}-(0[1-9]|1[0-2])-\d{2}",
        month_value,
    ):
        try:
            parsed_date = datetime.strptime(
                month_value,
                "%Y-%m-%d",
            )
            return parsed_date.strftime("%Y-%m")

        except ValueError:
            raise ValueError(
                "Invalid calendar date supplied for month."
            )

    # Month names.
    for month_format in (
        "%B %Y",
        "%b %Y",
    ):
        try:
            parsed_month = datetime.strptime(
                month_value,
                month_format,
            )

            return parsed_month.strftime("%Y-%m")

        except ValueError:
            continue

    raise ValueError(
        f"Invalid month format: '{month_value}'. "
        "Use YYYY-MM, for example 2026-12."
    )


# ============================================
# GROQ FUNCTION DEFINITIONS
# ============================================

GROQ_TOOL_SCHEMAS = [

    # ----------------------------------------
    # 1. MONTHLY SUMMARY
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_monthly_summary",
            "description": (
                "Get actual monthly income, expenses, balance "
                "and savings rate from financial records."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "month": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional month in YYYY-MM format, "
                            "for example 2026-12. Use null "
                            "when no specific month is requested."
                        ),
                    }
                },
                "required": [],
            },
        },
    },

    # ----------------------------------------
    # 2. CATEGORY SPENDING
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_category_spending",
            "description": (
                "Get actual expenses grouped by category."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "month": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional month in YYYY-MM format. "
                            "Use null when no month is specified."
                        ),
                    }
                },
                "required": [],
            },
        },
    },

    # ----------------------------------------
    # 3. TOP EXPENSE CATEGORIES
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_top_expense_categories",
            "description": (
                "Find the highest expense categories for a month."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "month": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional month in YYYY-MM format. "
                            "Use null when no month is specified."
                        ),
                    },
                    "limit": {
                        "type": "integer",
                        "description": (
                            "Maximum number of categories."
                        ),
                    },
                },
                "required": [],
            },
        },
    },

    # ----------------------------------------
    # 4. MONTHLY TRENDS
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_monthly_trends",
            "description": (
                "Get income and expense trends across multiple months."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "months": {
                        "type": "integer",
                        "description": (
                            "Number of months to analyze."
                        ),
                    }
                },
                "required": [],
            },
        },
    },

    # ----------------------------------------
    # 5. AVERAGE MONTHLY EXPENSES
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_average_monthly_expenses",
            "description": (
                "Calculate average monthly expenses."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "months": {
                        "type": "integer",
                        "description": (
                            "Number of months to analyze."
                        ),
                    }
                },
                "required": [],
            },
        },
    },

    # ----------------------------------------
    # 6. FINANCIAL INSIGHTS
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_financial_insights",
            "description": (
                "Generate financial insights from actual transaction data."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "month": {
                        "type": ["string", "null"],
                        "description": (
                            "Optional month in YYYY-MM format. "
                            "Use null when no month is specified."
                        ),
                    }
                },
                "required": [],
            },
        },
    },

    # ----------------------------------------
    # 7. BUDGET SUMMARY
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_budget_summary",
            "description": (
                "Get monthly budget totals and actual spending. "
                "Use the current month if no month is specified."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "month": {
                        "type": ["string", "null"],
                        "description": (
                            "Month in YYYY-MM format. "
                            "Use null for the current month."
                        ),
                    }
                },
                "required": ["month"],
            },
        },
    },

    # ----------------------------------------
    # 8. CATEGORY BUDGETS
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_budgets",
            "description": (
                "Retrieve individual category budgets for a month. "
                "Use the current month if no month is specified."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "month": {
                        "type": ["string", "null"],
                        "description": (
                            "Month in YYYY-MM format. "
                            "Use null for the current month."
                        ),
                    }
                },
                "required": ["month"],
            },
        },
    },

    # ----------------------------------------
    # 9. SAVINGS GOALS
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "get_savings_goals",
            "description": (
                "Retrieve all savings goals, or filter them "
                "by active, completed, or cancelled status. "
                "Use null to retrieve all goals."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {
                        "type": ["string", "null"],
                        "enum": [
                            "active",
                            "completed",
                            "cancelled",
                            None,
                        ],
                        "description": (
                            "Optional status filter. "
                            "Use null to retrieve all goals."
                        ),
                    }
                },
                "required": [],
            },
        },
    },

    # ----------------------------------------
    # 10. SAVINGS GOAL PROGRESS
    # ----------------------------------------

    {
        "type": "function",
        "function": {
            "name": "calculate_goal_progress",
            "description": (
                "Calculate saved amount, remaining amount and "
                "progress for a savings goal."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "goal_id": {
                        "type": "integer",
                        "description": (
                            "ID of the savings goal."
                        ),
                    }
                },
                "required": ["goal_id"],
            },
        },
    },
]


# ============================================
# GET PLANNER-AUTHORIZED GROQ TOOLS
# ============================================

def get_groq_tools(allowed_tools=None) -> list:
    """
    Return Groq JSON-schema definitions.

    Only tools approved by the Planner are returned.
    """

    if allowed_tools is None:
        allowed_tools = list(TOOL_REGISTRY)

    if not isinstance(allowed_tools, (list, tuple, set)):
        raise TypeError(
            "Allowed tools must be a list, tuple, or set."
        )

    allowed_tools = set(allowed_tools)

    unknown_tools = allowed_tools - set(TOOL_REGISTRY)

    if unknown_tools:
        raise ValueError(
            f"Unknown tools requested: {sorted(unknown_tools)}"
        )

    return [
        schema
        for schema in GROQ_TOOL_SCHEMAS
        if schema["function"]["name"] in allowed_tools
    ]


# ============================================
# EXECUTE A GROQ TOOL CALL
# ============================================

def execute_groq_tool(tool_call):
    """
    Parse, normalize, and execute one Groq function call.

    Handles:
        - Groq tool-call objects.
        - Dictionary tool-call representations.
        - JSON string or dictionary arguments.
        - Optional null arguments.
        - Month normalization.
        - Required budget month defaults.

    Authorization is enforced by execute_tool().
    """

    # Support both Groq objects and dictionaries.
    if isinstance(tool_call, dict):
        function_data = tool_call.get("function", {})
    else:
        function_data = tool_call.function

    if isinstance(function_data, dict):
        function_name = function_data.get("name")
        raw_arguments = function_data.get("arguments", {})
    else:
        function_name = function_data.name
        raw_arguments = function_data.arguments

    if not function_name:
        raise ValueError(
            "Groq tool call does not contain a function name."
        )

    if function_name not in TOOL_REGISTRY:
        raise ValueError(
            f"Unknown financial tool: {function_name}"
        )

    # Parse arguments.
    if isinstance(raw_arguments, str):
        try:
            arguments = json.loads(raw_arguments)
        except json.JSONDecodeError as error:
            raise ValueError(
                f"Invalid JSON tool arguments: {error}"
            )

    elif isinstance(raw_arguments, dict):
        arguments = raw_arguments.copy()

    else:
        raise TypeError(
            "Invalid Groq tool arguments."
        )

    if not isinstance(arguments, dict):
        raise TypeError(
            "Groq tool arguments must be a JSON object."
        )

    # Remove optional null arguments.
    arguments = {
        key: value
        for key, value in arguments.items()
        if value is not None
    }

    # Normalize month arguments.
    if "month" in arguments:
        normalized_month = normalize_month(
            arguments["month"]
        )

        if normalized_month is None:
            arguments.pop("month", None)
        else:
            arguments["month"] = normalized_month

    # Budget tools require a month.
    # If Groq omits it or supplies null, use the current month.
    if function_name in (
        "get_budget_summary",
        "get_budgets",
    ):
        if not arguments.get("month"):
            arguments["month"] = datetime.now().strftime("%Y-%m")

    # Execute through the authorization layer.
    return execute_tool(
        function_name,
        arguments,
    )
