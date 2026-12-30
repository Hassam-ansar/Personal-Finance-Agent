
import pytest

from agent.executor import (
    get_groq_tools,
    execute_tool,
    tool_authorization,
)


def test_groq_tool_filtering():

    selected = get_groq_tools([
        "get_monthly_summary",
        "get_budgets",
    ])

    assert len(selected) == 2

    names = [
        item["function"]["name"]
        for item in selected
    ]

    assert names == [
        "get_monthly_summary",
        "get_budgets",
    ]


def test_unauthorized_tool_execution():

    with tool_authorization(["get_monthly_summary"]):

        with pytest.raises(PermissionError):
            execute_tool(
                "get_budgets",
                {"month": "2026-11"},
            )


def test_unknown_tool():

    with pytest.raises(ValueError):
        execute_tool("delete_transaction")


def test_empty_tool_selection():

    selected = get_groq_tools([])

    assert selected == []


def test_unknown_tool_in_selection():

    with pytest.raises(ValueError):
        get_groq_tools(["unknown_tool"])


def test_tool_authorization_rejects_unknown_tool():

    with pytest.raises(ValueError):
        with tool_authorization(["unknown_tool"]):
            pass
