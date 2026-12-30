
import pytest

import agent.orchestrator as orchestrator


def prepare_orchestrator(monkeypatch, fake_response):
    """
    Mock external dependencies so tests do not modify
    the real database or call the Groq API.
    """

    monkeypatch.setattr(
        orchestrator,
        "initialize_memory_tables",
        lambda: None,
    )

    monkeypatch.setattr(
        orchestrator,
        "initialize_long_term_memory",
        lambda: None,
    )

    monkeypatch.setattr(
        orchestrator,
        "suggest_memories_from_message",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        orchestrator,
        "create_conversation",
        lambda *args, **kwargs: None,
    )

    monkeypatch.setattr(
        orchestrator,
        "get_recent_messages",
        lambda *args, **kwargs: [],
    )

    monkeypatch.setattr(
        orchestrator,
        "get_relevant_long_term_memories",
        lambda message: [],
    )

    monkeypatch.setattr(
        orchestrator,
        "get_conversation_document_context",
        lambda **kwargs: "",
    )

    monkeypatch.setattr(
        orchestrator,
        "save_agent_message",
        lambda *args, **kwargs: None,
    )

    monkeypatch.setattr(
        orchestrator,
        "generate_agent_response",
        fake_response,
    )


def test_tool_execution_summary():

    execution_log = [
        {
            "tool": "get_monthly_summary",
            "status": "success",
        },
        {
            "tool": "get_budgets",
            "status": "success",
        },
        {
            "tool": "get_savings_goals",
            "status": "failed",
        },
    ]

    successful, failed = orchestrator.summarize_tool_execution(
        execution_log
    )

    assert successful == [
        "get_monthly_summary",
        "get_budgets",
    ]

    assert failed == [
        "get_savings_goals",
    ]


def test_agent_response_tracks_execution_results():

    execution_log = [
        {
            "tool": "get_monthly_summary",
            "status": "success",
        },
        {
            "tool": "get_budgets",
            "status": "failed",
        },
    ]

    result = orchestrator.build_agent_response(
        user_message="Analyze my finances.",
        intent="financial_analysis",
        planned_tools=[
            "get_monthly_summary",
            "get_budgets",
            "get_savings_goals",
        ],
        reasoning="Comprehensive analysis.",
        response="Analysis completed.",
        execution_log=execution_log,
    )

    assert result.success is True

    assert result.tool_execution_count == 2

    assert result.successful_tools == [
        "get_monthly_summary",
    ]

    assert result.failed_tools == [
        "get_budgets",
    ]

    assert result.has_tool_failures is True


def test_orchestrator_records_actual_tool_execution(
    monkeypatch,
):

    def fake_response(
        user_message,
        allowed_tools,
        conversation_history=None,
        memory_context="",
        document_context="",
        execution_log=None,
    ):

        execution_log.append({
            "tool": "get_savings_goals",
            "status": "success",
        })

        execution_log.append({
            "tool": "calculate_goal_progress",
            "status": "success",
        })

        return "Savings analysis completed."

    prepare_orchestrator(
        monkeypatch,
        fake_response,
    )

    result = orchestrator.run_agent(
        "Show my savings goals and explain their progress.",
        session_id="test_savings",
    )

    assert result.success is True

    assert result.intent == "savings_analysis"

    assert result.tool_execution_count == 2

    assert result.successful_tools == [
        "get_savings_goals",
        "calculate_goal_progress",
    ]

    assert result.failed_tools == []

    assert result.has_tool_failures is False


def test_general_question_does_not_execute_tools(
    monkeypatch,
):

    def fake_response(
        user_message,
        allowed_tools,
        conversation_history=None,
        memory_context="",
        document_context="",
        execution_log=None,
    ):

        assert allowed_tools == []

        return "Saving means setting money aside for future use."

    prepare_orchestrator(
        monkeypatch,
        fake_response,
    )

    result = orchestrator.run_agent(
        "What is the difference between saving and investing?",
        session_id="test_general",
    )

    assert result.success is True

    assert result.intent == "general_question"

    assert result.planned_tools == []

    assert result.tool_execution_count == 0

    assert result.successful_tools == []

    assert result.failed_tools == []


def test_orchestrator_handles_groq_error(
    monkeypatch,
):

    def fake_response(
        user_message,
        allowed_tools,
        conversation_history=None,
        memory_context="",
        document_context="",
        execution_log=None,
    ):

        return "Groq API error: Simulated API failure."

    prepare_orchestrator(
        monkeypatch,
        fake_response,
    )

    result = orchestrator.run_agent(
        "Show my monthly financial summary.",
        session_id="test_groq_error",
    )

    assert result.success is False

    assert result.error is not None

    assert "Groq API error" in result.error
