
from agent.executor import execute_tool, tool_authorization


def test_multiple_tools():

    allowed_tools = [
        "get_monthly_summary",
        "get_budgets",
        "get_savings_goals",
    ]

    with tool_authorization(allowed_tools):

        summary = execute_tool(
            "get_monthly_summary",
            {"month": "2026-11"}
        )

        budgets = execute_tool(
            "get_budgets",
            {"month": "2026-11"}
        )

        savings = execute_tool(
            "get_savings_goals",
            {}
        )

    print("\nMULTIPLE TOOL EXECUTION RESULTS")
    print("--------------------------------")

    print("\n1. Monthly Summary:")
    print(summary)

    print("\n2. Budgets:")
    print(budgets)

    print("\n3. Savings Goals:")
    print(savings)

    assert isinstance(summary, dict)
    assert isinstance(budgets, list)
    assert isinstance(savings, list)

    print("\nPASS: All three authorized tools executed successfully.")


if __name__ == "__main__":
    test_multiple_tools()
