# orchestrator.py

"""
FinanceAI Agent Orchestrator.

Coordinates:
- Planning and tool authorization
- Short-term conversation memory
- Long-term memory
- Groq reasoning
- Shared Knowledge Base RAG
- Conversation-specific documents
- Actual tool-execution tracking
"""

from dataclasses import dataclass, field
from typing import Optional

from agent.planner import create_plan

from agent.llm import (
    generate_agent_response,
    format_groq_error,
)

from memory.short_term import (
    initialize_memory_tables,
    create_conversation,
    save_message,
    get_recent_messages,
)

from memory.long_term import (
    initialize_long_term_memory,
    search_memories,
    save_memory,
    delete_memory,
)

from memory.memory_suggestions import (
    suggest_memories_from_message,
)

from rag.conversation_documents import (
    retrieve_conversation_document_chunks,
)


DEFAULT_SESSION_ID = "financeai_default"


# =========================================================
# AGENT RESPONSE
# =========================================================

@dataclass
class AgentResponse:
    """Structured result returned by FinanceAI."""

    user_message: str
    intent: str

    # Planner information.
    planned_tools: list[str] = field(default_factory=list)
    reasoning: str = ""

    # Actual execution information.
    executed_tools: list[dict] = field(default_factory=list)
    successful_tools: list[str] = field(default_factory=list)
    failed_tools: list[str] = field(default_factory=list)

    # Final response.
    response: str = ""
    success: bool = True
    error: Optional[str] = None

    @property
    def tool_execution_count(self) -> int:
        """Return the number of actual tool executions."""
        return len(self.executed_tools)

    @property
    def has_tool_failures(self) -> bool:
        """Return whether any tool execution failed."""
        return bool(self.failed_tools)


# =========================================================
# TOOL EXECUTION REPORT
# =========================================================

def summarize_tool_execution(
    execution_log: list[dict],
) -> tuple[list[str], list[str]]:
    """Separate successful and failed tool executions."""

    successful_tools = []
    failed_tools = []

    for execution in execution_log:

        tool_name = execution.get("tool", "unknown")
        status = execution.get("status")

        if status == "success":
            successful_tools.append(tool_name)

        elif status == "failed":
            failed_tools.append(tool_name)

    return successful_tools, failed_tools


# =========================================================
# ERROR HANDLING
# =========================================================

def get_friendly_error(error: Exception) -> str:
    """Convert technical Groq errors into understandable messages."""

    return format_groq_error(error)


# =========================================================
# SHORT-TERM MEMORY
# =========================================================

def save_agent_message(
    session_id: str,
    role: str,
    content: str,
):
    """Save a conversation message."""

    save_message(
        session_id=session_id,
        role=role,
        content=content,
    )


# =========================================================
# LONG-TERM MEMORY
# =========================================================

def get_relevant_long_term_memories(
    user_message: str,
) -> list:
    """Retrieve relevant long-term memories."""

    try:

        return search_memories(
            query=user_message,
            limit=5,
        )

    except Exception as error:

        print(
            f"Long-term memory retrieval warning: {error}"
        )

        return []


def format_memory_context(memories: list) -> str:
    """Format stored memories for the FinanceAI agent."""

    if not memories:
        return ""

    lines = []

    for memory in memories:

        lines.append(
            f"- Category: {memory.get('category', 'general')}\n"
            f"  Key: {memory.get('memory_key', '')}\n"
            f"  Information: {memory.get('memory_value', '')}"
        )

    return (
        "RELEVANT LONG-TERM USER MEMORIES:\n"
        "These are previously saved user-provided facts or "
        "preferences. Use them only when relevant. They are "
        "not verified financial account records. Use authorized "
        "financial tools for actual balances, transactions, "
        "budgets, and savings progress.\n\n"
        + "\n".join(lines)
    )


def save_user_memory(
    memory_key: str,
    memory_value: str,
    category: str = "general",
):
    """Save a memory after explicit user approval."""

    return save_memory(
        memory_key=memory_key,
        memory_value=memory_value,
        category=category,
        metadata={"source": "user_approved"},
    )


def remove_user_memory(memory_key: str):
    """Delete a long-term memory."""

    return delete_memory(memory_key)


# =========================================================
# CONVERSATION DOCUMENT RETRIEVAL
# =========================================================

def get_conversation_document_context(
    session_id: str,
    user_message: str,
) -> str:
    """Retrieve relevant documents from the current conversation."""

    try:

        results = retrieve_conversation_document_chunks(
            session_id=session_id,
            query=user_message,
            top_k=4,
        )

        if not results:
            return ""

        passages = []

        for result in results:

            source = result.get(
                "source",
                "Unknown document",
            )

            chunk_index = result.get(
                "chunk_index",
                0,
            )

            score = result.get(
                "score",
                0,
            )

            content = result.get(
                "text",
                "",
            )

            passages.append(
                f"Source: {source}\n"
                f"Section: {chunk_index + 1}\n"
                f"Relevance score: {score}\n"
                f"Content:\n{content}"
            )

        return "\n\n---\n\n".join(passages)

    except Exception as error:

        print(
            f"Conversation document retrieval warning: {error}"
        )

        return ""


# =========================================================
# AGENT RESPONSE FACTORY
# =========================================================

def build_agent_response(
    user_message: str,
    intent: str,
    planned_tools: list[str],
    reasoning: str,
    response: str,
    execution_log: list[dict] | None = None,
    success: bool = True,
    error: Optional[str] = None,
) -> AgentResponse:
    """Build a structured response with execution information."""

    execution_log = execution_log or []

    successful_tools, failed_tools = summarize_tool_execution(
        execution_log
    )

    return AgentResponse(
        user_message=user_message,
        intent=intent,
        planned_tools=planned_tools,
        reasoning=reasoning,
        executed_tools=execution_log,
        successful_tools=successful_tools,
        failed_tools=failed_tools,
        response=response,
        success=success,
        error=error,
    )


# =========================================================
# MAIN AGENT WORKFLOW
# =========================================================

def run_agent(
    user_message: str,
    session_id: Optional[str] = None,
) -> AgentResponse:
    """
    Execute the complete FinanceAI agent workflow.

    Workflow:
    1. Validate user input.
    2. Initialize memory systems.
    3. Generate pending memory suggestions.
    4. Retrieve conversation history.
    5. Retrieve long-term memories.
    6. Retrieve conversation documents.
    7. Create a planning decision.
    8. Execute the Groq-powered agent.
    9. Collect actual tool-execution records.
    10. Save and return the final response.
    """

    # -----------------------------------------------------
    # 1. Validate input
    # -----------------------------------------------------

    if (
        not isinstance(user_message, str)
        or not user_message.strip()
    ):
        raise ValueError("User message cannot be empty.")

    user_message = user_message.strip()

    if session_id is None:
        session_id = DEFAULT_SESSION_ID

    if (
        not isinstance(session_id, str)
        or not session_id.strip()
    ):
        raise ValueError("Session ID must be a non-empty string.")

    session_id = session_id.strip()

    # -----------------------------------------------------
    # 2. Initialize memory systems
    # -----------------------------------------------------

    initialize_memory_tables()
    initialize_long_term_memory()

    # -----------------------------------------------------
    # 3. Generate pending memory suggestions
    # -----------------------------------------------------

    try:

        suggest_memories_from_message(
            user_message=user_message,
            session_id=session_id,
        )

    except Exception as error:

        print(
            f"Memory suggestion warning: {error}"
        )

    # -----------------------------------------------------
    # 4. Create conversation and retrieve history
    # -----------------------------------------------------

    create_conversation(
        session_id,
        title=user_message[:60],
    )

    conversation_history = get_recent_messages(
        session_id,
        limit=10,
    )

    # -----------------------------------------------------
    # 5. Retrieve long-term memories
    # -----------------------------------------------------

    relevant_memories = get_relevant_long_term_memories(
        user_message
    )

    memory_context = format_memory_context(
        relevant_memories
    )

    # -----------------------------------------------------
    # 6. Retrieve conversation documents
    # -----------------------------------------------------

    document_context = get_conversation_document_context(
        session_id=session_id,
        user_message=user_message,
    )

    # -----------------------------------------------------
    # 7. Save current user message
    # -----------------------------------------------------

    save_agent_message(
        session_id,
        "user",
        user_message,
    )

    # -----------------------------------------------------
    # 8. Create execution plan
    # -----------------------------------------------------

    try:

        plan = create_plan(user_message)

    except Exception as error:

        response_text = (
            "FinanceAI could not understand the request. "
            "Please try rephrasing your question."
        )

        save_agent_message(
            session_id,
            "assistant",
            response_text,
        )

        return build_agent_response(
            user_message=user_message,
            intent="planning_error",
            planned_tools=[],
            reasoning="Planning failed.",
            response=response_text,
            success=False,
            error=str(error),
        )

    planned_tools = list(plan.tools)

    # -----------------------------------------------------
    # 9. Handle clarification requests
    # -----------------------------------------------------

    if plan.requires_clarification:

        response_text = (
            plan.clarification_question
            or "Could you provide more details?"
        )

        save_agent_message(
            session_id,
            "assistant",
            response_text,
        )

        return build_agent_response(
            user_message=user_message,
            intent=plan.intent,
            planned_tools=planned_tools,
            reasoning=plan.reasoning,
            response=response_text,
        )

    # -----------------------------------------------------
    # 10. Execute Groq-powered agent
    # -----------------------------------------------------

    # This list will be populated by agent.llm during
    # actual tool execution.
    execution_log = []

    try:

        ai_response = generate_agent_response(
            user_message=user_message,
            allowed_tools=planned_tools,
            conversation_history=conversation_history,
            memory_context=memory_context,
            document_context=document_context,
            execution_log=execution_log,
        )

        save_agent_message(
            session_id,
            "assistant",
            ai_response,
        )

        # A returned error string should not be mistaken
        # for a successful financial analysis.
        response_failed = (
            isinstance(ai_response, str)
            and ai_response.startswith("Groq API error:")
        )

        return build_agent_response(
            user_message=user_message,
            intent=plan.intent,
            planned_tools=planned_tools,
            reasoning=plan.reasoning,
            response=ai_response,
            execution_log=execution_log,
            success=not response_failed,
            error=ai_response if response_failed else None,
        )

    except Exception as error:

        response_text = get_friendly_error(error)

        print(
            f"FinanceAI agent execution error: {error}"
        )

        save_agent_message(
            session_id,
            "assistant",
            response_text,
        )

        return build_agent_response(
            user_message=user_message,
            intent=plan.intent,
            planned_tools=planned_tools,
            reasoning=plan.reasoning,
            response=response_text,
            execution_log=execution_log,
            success=False,
            error=str(error),
        )
