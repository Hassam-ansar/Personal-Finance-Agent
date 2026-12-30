
from agent.executor import execute_tool, tool_authorization


def test_real_monthly_summary():

    # Allow only this tool to execute.
    with tool_authorization(["get_monthly_summary"]):

        result = execute_tool(
            "get_monthly_summary",
            {"month": "2026-11"}
        )

    print("\nREAL TOOL EXECUTION SUCCESSFUL")
    print("November 2026 Financial Summary:")
    print(result)

    assert isinstance(result, dict), "Expected a dictionary result."
    assert "total_income" in result
    assert "total_expenses" in result
    assert "balance" in result

    print("\nPASS: Real database tool executed successfully.")


if __name__ == "__main__":
    test_real_monthly_summary()
