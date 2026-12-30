
import json

from agent.executor import (
    tool_authorization,
    execute_tool,
)


def test_groq_tools_return_real_results():

    allowed_tools = [
        "get_monthly_summary",
        "get_budgets",
        "get_savings_goals",
    ]

    with tool_authorization(allowed_tools):

        summary = execute_tool(
            "get_monthly_summary",
            {"month": "2026-11"},
        )

        budgets = execute_tool(
            "get_budgets",
            {"month": "2026-11"},
        )

        savings = execute_tool(
            "get_savings_goals",
            {"status": "active"},
        )

    # Verify actual result types.
    assert isinstance(summary, dict)
    assert isinstance(budgets, list)
    assert isinstance(savings, list)

    # Verify JSON serialization.
    json.dumps(summary)
    json.dumps(budgets)
    json.dumps(savings)


def test_groq_tool_authorization():

    with tool_authorization(["get_monthly_summary"]):

        try:
            execute_tool(
                "get_budgets",
                {"month": "2026-11"},
            )

        except PermissionError:
            return

        raise AssertionError(
            "Unauthorized tool execution was allowed!"
        )
