
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import agent.llm as llm


class FakeGroqMessage:
    """Simulates a Groq assistant message."""

    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or []

    def model_dump(self, exclude_none=True):
        return {
            "role": "assistant",
            "content": self.content,
            "tool_calls": [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.function.name,
                        "arguments": call.function.arguments,
                    },
                }
                for call in self.tool_calls
            ],
        }


def make_tool_call(
    name="get_monthly_summary",
    arguments=None,
    call_id="call_001",
):
    """Create a simulated Groq tool call."""

    if arguments is None:
        arguments = {"month": "2026-11"}

    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(
            name=name,
            arguments=json.dumps(arguments),
        ),
    )


def make_groq_response(message):
    """Wrap a simulated assistant message in a Groq response."""

    return SimpleNamespace(
        choices=[
            SimpleNamespace(message=message)
        ]
    )


class FakeGroqClient:
    """Simulates the Groq client and records API requests."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.close = Mock()

        self.chat = SimpleNamespace(
            completions=SimpleNamespace(
                create=self.create_completion
            )
        )

    def create_completion(self, **kwargs):
        self.requests.append(kwargs)

        if not self.responses:
            raise AssertionError(
                "Unexpected additional Groq request."
            )

        return self.responses.pop(0)


def prepare_agent(monkeypatch, responses):
    """Prepare the agent without using external services."""

    client = FakeGroqClient(responses)

    monkeypatch.setattr(
        llm,
        "retrieve_knowledge_data",
        lambda message: ("", []),
    )

    monkeypatch.setattr(
        llm,
        "create_groq_client",
        lambda: client,
    )

    monkeypatch.setattr(
        llm,
        "get_groq_tools",
        lambda allowed_tools: [{"type": "function"}],
    )

    return client


def test_agent_executes_tool_and_produces_final_answer(
    monkeypatch,
):
    """Test the complete tool-to-final-answer workflow."""

    tool_call = make_tool_call()

    tool_message = FakeGroqMessage(
        content=None,
        tool_calls=[tool_call],
    )

    final_message = FakeGroqMessage(
        content=(
            "Your November income was PKR 100,000. "
            "Your expenses were PKR 0."
        ),
    )

    client = prepare_agent(
        monkeypatch,
        [
            make_groq_response(tool_message),
            make_groq_response(final_message),
        ],
    )

    monkeypatch.setattr(
        llm,
        "execute_groq_tool",
        lambda call: {
            "total_income": 100000,
            "total_expenses": 0,
            "balance": 100000,
        },
    )

    execution_log = []

    result = llm.generate_agent_response(
        user_message="Show my November financial summary.",
        allowed_tools=["get_monthly_summary"],
        execution_log=execution_log,
    )

    assert "PKR 100,000" in result

    assert len(client.requests) == 2

    assert execution_log[0]["tool"] == "get_monthly_summary"
    assert execution_log[0]["status"] == "success"

    second_request_messages = client.requests[1]["messages"]

    tool_messages = [
        message
        for message in second_request_messages
        if message["role"] == "tool"
    ]

    assert len(tool_messages) == 1

    tool_result = json.loads(tool_messages[0]["content"])

    assert tool_result["total_income"] == 100000
    assert tool_result["total_expenses"] == 0

    client.close.assert_called_once()


def test_agent_records_failed_tool_execution(
    monkeypatch,
):
    """Test that tool failures are recorded correctly."""

    tool_call = make_tool_call()

    tool_message = FakeGroqMessage(
        tool_calls=[tool_call],
    )

    final_message = FakeGroqMessage(
        content=(
            "I could not retrieve your financial summary. "
            "Please try again later."
        ),
    )

    client = prepare_agent(
        monkeypatch,
        [
            make_groq_response(tool_message),
            make_groq_response(final_message),
        ],
    )

    monkeypatch.setattr(
        llm,
        "execute_groq_tool",
        lambda call: {
            "success": False,
            "error": "Database unavailable.",
        },
    )

    execution_log = []

    result = llm.generate_agent_response(
        user_message="Show my November financial summary.",
        allowed_tools=["get_monthly_summary"],
        execution_log=execution_log,
    )

    assert "could not retrieve" in result.lower()

    assert len(execution_log) == 1

    assert execution_log[0]["tool"] == "get_monthly_summary"
    assert execution_log[0]["status"] == "failed"

    client.close.assert_called_once()


def test_agent_handles_empty_groq_choices(monkeypatch):
    """Test handling of a Groq response with no choices."""

    client = prepare_agent(
        monkeypatch,
        [
            SimpleNamespace(choices=[]),
        ],
    )

    with pytest.raises(
        RuntimeError,
        match="no response choices",
    ):
        llm.generate_agent_response(
            user_message="Show my financial summary.",
            allowed_tools=[],
        )

    client.close.assert_called_once()


def test_agent_handles_empty_final_answer(monkeypatch):
    """Test that an empty final answer is rejected."""

    empty_message = FakeGroqMessage(
        content="   ",
        tool_calls=[],
    )

    client = prepare_agent(
        monkeypatch,
        [
            make_groq_response(empty_message),
        ],
    )

    with pytest.raises(
        RuntimeError,
        match="empty agent response",
    ):
        llm.generate_agent_response(
            user_message="Explain my finances.",
            allowed_tools=[],
        )

    client.close.assert_called_once()


def test_agent_enforces_maximum_tool_calls(monkeypatch):
    """Test that the agent stops after its tool-call limit."""

    tool_calls = [
        make_tool_call(
            call_id=f"call_{number}",
        )
        for number in range(
            1,
            llm.MAX_TOOL_CALLS + 2,
        )
    ]

    tool_message = FakeGroqMessage(
        tool_calls=tool_calls,
    )

    client = prepare_agent(
        monkeypatch,
        [
            make_groq_response(tool_message),
        ],
    )

    execute_mock = Mock(
        return_value={
            "total_income": 100000,
        }
    )

    monkeypatch.setattr(
        llm,
        "execute_groq_tool",
        execute_mock,
    )

    execution_log = []

    result = llm.generate_agent_response(
        user_message="Analyze my finances.",
        allowed_tools=["get_monthly_summary"],
        execution_log=execution_log,
    )

    assert "maximum number of tool executions" in result.lower()

    assert execute_mock.call_count == llm.MAX_TOOL_CALLS

    assert len(execution_log) == llm.MAX_TOOL_CALLS

    client.close.assert_called_once()
