
from unittest.mock import patch
import agent.orchestrator as orchestrator


def fake_groq_response(
    user_message,
    allowed_tools,
    conversation_history=None,
    memory_context="",
    document_context="",
    execution_log=None,
):
    print("Mock groq received the request.")
    print("Allowed tools:", allowed_tools)

    return "Mock financial analysis completed successfully."


def test_orchestrator_passes_planned_tools():

    with (
        patch.object(orchestrator, "initialize_memory_tables"),
        patch.object(orchestrator, "create_conversation"),
        patch.object(orchestrator, "get_recent_messages", return_value=[]),
        patch.object(orchestrator, "save_agent_message"),
        patch.object(
            orchestrator,
            "generate_agent_response",
            side_effect=fake_groq_response,
        ),
    ):

        result = orchestrator.run_agent(
            "Give me a comprehensive analysis of my entire financial situation, including expenses, budgets, savings goals, and monthly trends",
            session_id="test_orchestrator",
        )

    assert result.success is True
    assert result.intent == "financial_analysis"
    assert len(result.planned_tools) == 10

    print("\nPASS: Orchestrator completed successfully.")
    print("Intent:", result.intent)
    print("Planned tools:", len(result.planned_tools))
    print("Response:", result.response)


if __name__ == "__main__":
    test_orchestrator_passes_planned_tools()
    print("\nAll orchestrator integration tests passed!")
