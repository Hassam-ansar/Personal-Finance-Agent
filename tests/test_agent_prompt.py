
from agent.prompts import get_system_prompt


def test_system_prompt_loads():
    prompt = get_system_prompt()

    assert isinstance(prompt, str)
    assert len(prompt) > 0


def test_prompt_contains_tool_result_analysis():
    prompt = get_system_prompt()

    assert "TOOL RESULT ANALYSIS" in prompt


def test_prompt_contains_financial_safety():
    prompt = get_system_prompt()

    assert "FINANCIAL SAFETY RULES" in prompt


def test_prompt_contains_agent_identity():
    prompt = get_system_prompt()

    assert "FinanceAI" in prompt


if __name__ == "__main__":
    tests = [
        test_system_prompt_loads,
        test_prompt_contains_tool_result_analysis,
        test_prompt_contains_financial_safety,
        test_prompt_contains_agent_identity,
    ]

    for test in tests:
        test()
        print(f"PASSED: {test.__name__}")

    print("\nAll system prompt tests passed!")
