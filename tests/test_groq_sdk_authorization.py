
import pytest

from agent.executor import (
    execute_groq_tool,
    tool_authorization,
)


def test_groq_rejects_unauthorized_tool_call():

    tool_call = {
        "function": {
            "name": "get_monthly_summary",
            "arguments": '{"month": "2026-11"}',
        }
    }

    with tool_authorization([]):

        with pytest.raises(PermissionError):
            execute_groq_tool(tool_call)


def test_groq_accepts_authorized_tool_call():

    tool_call = {
        "function": {
            "name": "get_monthly_summary",
            "arguments": '{"month": "2026-11"}',
        }
    }

    with tool_authorization(["get_monthly_summary"]):

        result = execute_groq_tool(tool_call)

    assert isinstance(result, dict)
