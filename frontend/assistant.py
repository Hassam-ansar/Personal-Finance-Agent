"""
FinanceAI - Modern Conversational Assistant UI.
Streamlit frontend connected to the Agent Orchestrator
and Supabase PostgreSQL conversation memory (under RLS).
"""

import uuid
import streamlit as st

from agent.orchestrator import run_agent

from memory.short_term import (
    initialize_memory_tables,
    create_conversation,
    get_conversation_history,
    get_conversations,
    delete_conversation,
)

from memory.memory_suggestions import (
    get_pending_memory_suggestions,
    approve_memory_suggestion,
    reject_memory_suggestion,
)


def get_session_id():
    """Get or create the active conversation ID."""

    if "financeai_session_id" not in st.session_state:
        st.session_state.financeai_session_id = str(uuid.uuid4())

    return st.session_state.financeai_session_id


def start_new_conversation():
    """Create a new independent conversation."""

    st.session_state.financeai_session_id = str(uuid.uuid4())


def process_message(user_message, session_id):
    """Send a message to FinanceAI and handle its response."""

    with st.spinner("FinanceAI is thinking..."):
        try:
            result = run_agent(
                user_message=user_message,
                session_id=session_id,
            )

            if not result.success:
                st.warning(result.response)

            return result

        except Exception as error:
            st.error("An unexpected error occurred.")
            st.exception(error)
            return None


def render_assistant_page():
    """Render the modern FinanceAI assistant."""

    initialize_memory_tables()

    session_id = get_session_id()

    create_conversation(
        session_id,
        title="FinanceAI Conversation",
    )

    # ----------------------------------------
    # CUSTOM ASSISTANT STYLING
    # ----------------------------------------

    st.markdown(
        """
        <style>

        .assistant-hero {
            padding: 28px 30px;
            border-radius: 18px;
            background: linear-gradient(
                135deg,
                #0f172a 0%,
                #1e3a8a 55%,
                #2563eb 100%
            );
            border: 1px solid rgba(147, 197, 253, 0.2);
            color: white;
            margin-top: 8px;
            margin-bottom: 18px;
        }

        .assistant-hero h1 {
            color: white !important;
            font-size: 32px;
            font-weight: 700;
            margin: 0 0 8px 0;
        }

        .assistant-hero p {
            color: #dbeafe !important;
            font-size: 15px;
            margin: 0;
        }

        .assistant-status {
            display: inline-block;
            padding: 5px 12px;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.14);
            color: #dcfce7;
            font-size: 12px;
            font-weight: 500;
            margin-bottom: 12px;
        }

        .assistant-section-title {
            font-size: 17px;
            font-weight: 650;
            margin-top: 12px;
            margin-bottom: 10px;
        }

        .assistant-card {
            padding: 16px;
            border-radius: 12px;
            background: rgba(59, 130, 246, 0.08);
            border: 1px solid rgba(59, 130, 246, 0.22);
            margin-bottom: 16px;
        }

        .assistant-card-title {
            font-size: 15px;
            font-weight: 650;
            margin-bottom: 4px;
        }

        .assistant-card-desc {
            font-size: 13px;
            opacity: 0.8;
        }

        div.stButton > button {
            border-radius: 10px;
            min-height: 44px;
            font-weight: 550;
        }

        div[data-testid="stChatMessage"] {
            border-radius: 14px;
            padding: 12px;
        }

        div[data-testid="stChatInput"] {
            border-radius: 14px;
        }

        </style>
        """,
        unsafe_allow_html=True,
    )

    # ----------------------------------------
    # TOP BAR: HISTORY (WITH DELETE) + NEW CHAT
    # ----------------------------------------

    history_col, new_chat_col = st.columns([4, 1], vertical_alignment="top")

    with history_col:
        with st.expander("Previous Conversations", expanded=False):
            conversations = get_conversations(limit=20)

            if not conversations:
                st.caption("No previous conversations yet.")
            else:
                st.caption("Select a conversation to reopen it, or click 🗑️ to delete.")

                confirm_delete_id = st.session_state.get("confirm_delete_chat")

                for conversation in conversations:
                    chat_id = conversation["session_id"]

                    preview = (
                        conversation.get("preview")
                        or conversation.get("title")
                        or "Untitled Conversation"
                    )
                    preview = preview.replace("\n", " ").strip()
                    if len(preview) > 50:
                        preview = preview[:50] + "..."

                    updated_at = conversation.get("updated_at", "")
                    updated_at = updated_at[:16].replace("T", " ")

                    is_current = chat_id == session_id
                    button_label = f"{'● ' if is_current else ''}{preview}"

                    chat_col, del_col = st.columns([5, 1], vertical_alignment="center")

                    with chat_col:
                        if st.button(
                            button_label,
                            key=f"history_{chat_id}",
                            use_container_width=True,
                            help=f"Last updated: {updated_at}",
                        ):
                            st.session_state.financeai_session_id = chat_id
                            st.session_state.pop("confirm_delete_chat", None)
                            st.rerun()

                    with del_col:
                        if st.button(
                            "🗑️",
                            key=f"delete_prompt_{chat_id}",
                            use_container_width=True,
                            help="Delete this conversation",
                        ):
                            st.session_state["confirm_delete_chat"] = chat_id
                            st.rerun()

                    if confirm_delete_id == chat_id:
                        st.warning("Delete this conversation permanently?")
                        yes_col, cancel_col = st.columns(2)
                        with yes_col:
                            if st.button(
                                "Confirm Delete",
                                key=f"confirm_delete_{chat_id}",
                                type="primary",
                                use_container_width=True,
                            ):
                                delete_conversation(chat_id)
                                st.session_state.pop("confirm_delete_chat", None)
                                if is_current:
                                    start_new_conversation()
                                st.rerun()
                        with cancel_col:
                            if st.button(
                                "Cancel",
                                key=f"cancel_delete_{chat_id}",
                                use_container_width=True,
                            ):
                                st.session_state.pop("confirm_delete_chat", None)
                                st.rerun()

                    st.caption(f"Last updated: {updated_at}")

    with new_chat_col:
        if st.button(
            "➕ New Chat",
            use_container_width=True,
            key="new_finance_chat",
            type="primary",
        ):
            start_new_conversation()
            st.rerun()

    # ----------------------------------------
    # LOAD CONVERSATION
    # ----------------------------------------

    messages = get_conversation_history(session_id)

    # ----------------------------------------
    # EMPTY STATE (WELCOME SCREEN)
    # ----------------------------------------

    if not messages:
        st.markdown(
            """
            <div class="assistant-hero">
                <div class="assistant-status">● FinanceAI Assistant</div>
                <h1>How can I help you today?</h1>
                <p>
                    Your intelligent personal finance companion.
                    Analyze expenses, optimize budgets, and achieve
                    your financial goals using your real data.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown(
                '<div class="assistant-card">'
                '<div class="assistant-card-title">📊 Expense Analysis</div>'
                '<div class="assistant-card-desc">Understand where your money goes</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        with col2:
            st.markdown(
                '<div class="assistant-card">'
                '<div class="assistant-card-title">🎯 Budget Optimization</div>'
                '<div class="assistant-card-desc">Spot overspending and save smarter</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        with col3:
            st.markdown(
                '<div class="assistant-card">'
                '<div class="assistant-card-title">💰 Savings Planning</div>'
                '<div class="assistant-card-desc">Track progress toward your goals</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        st.markdown(
            '<div class="assistant-section-title">✨ Start with a suggested question</div>',
            unsafe_allow_html=True,
        )

        suggestions = [
            "Analyze my financial situation",
            "Check my budget and overspending",
            "Show my monthly expenses",
            "Analyze my savings goals",
        ]

        suggestion_cols = st.columns(2)
        for index, question in enumerate(suggestions):
            with suggestion_cols[index % 2]:
                if st.button(
                    question,
                    key=f"quick_question_{index}",
                    use_container_width=True,
                ):
                    st.session_state["pending_finance_message"] = question
                    st.rerun()

    # ----------------------------------------
    # ACTIVE CONVERSATION
    # ----------------------------------------

    else:
        st.markdown("### FinanceAI Assistant")

        for message in messages:
            role = message.get("role", "assistant")
            content = message.get("content", "")

            if role not in ("user", "assistant"):
                continue

            with st.chat_message(
                role,
                avatar="🧑" if role == "user" else "💰",
            ):
                st.markdown(content)

    # ----------------------------------------
    # MEMORY SUGGESTIONS (COLLAPSED WHEN EMPTY)
    # ----------------------------------------

    try:
        pending_memories = get_pending_memory_suggestions()
        pending_count = len(pending_memories)

        with st.expander(
            f"🧠 Memory Suggestions ({pending_count})",
            expanded=pending_count > 0,
        ):
            st.caption(
                "FinanceAI can identify useful preferences from your messages. "
                "Review each suggestion before saving it to long-term memory."
            )

            if not pending_memories:
                st.caption(
                    "No pending suggestions right now. Keep chatting with FinanceAI!"
                )
            else:
                for suggestion in pending_memories:
                    suggestion_id = suggestion["id"]
                    memory_key = suggestion["memory_key"]
                    memory_value = suggestion["memory_value"]
                    category = suggestion["category"]

                    with st.container(border=True):
                        st.markdown(f"**{memory_key.replace('_', ' ').title()}**")
                        st.caption(f"Category: {category}")
                        st.write(memory_value)

                        save_col, reject_col = st.columns(2)

                        with save_col:
                            if st.button(
                                "✓ Save",
                                key=f"approve_memory_{suggestion_id}",
                                use_container_width=True,
                                type="primary",
                            ):
                                try:
                                    approved = approve_memory_suggestion(
                                        suggestion_id
                                    )
                                    if approved:
                                        st.success("Memory saved successfully!")
                                    else:
                                        st.warning(
                                            "This suggestion is no longer pending."
                                        )
                                    st.rerun()
                                except Exception as error:
                                    st.error("Could not save this memory.")
                                    st.exception(error)

                        with reject_col:
                            if st.button(
                                "✕ Reject",
                                key=f"reject_memory_{suggestion_id}",
                                use_container_width=True,
                            ):
                                try:
                                    rejected = reject_memory_suggestion(
                                        suggestion_id
                                    )
                                    if rejected:
                                        st.success("Suggestion rejected.")
                                    else:
                                        st.warning(
                                            "This suggestion is no longer pending."
                                        )
                                    st.rerun()
                                except Exception as error:
                                    st.error("Could not reject this suggestion.")
                                    st.exception(error)

    except Exception as error:
        st.warning("Could not load memory suggestions.")
        st.exception(error)

    # ----------------------------------------
    # MESSAGE PROCESSING
    # ----------------------------------------

    pending_message = st.session_state.pop("pending_finance_message", None)
    if pending_message:
        process_message(pending_message, session_id)
        st.rerun()

    # ----------------------------------------
    # CHAT INPUT
    # ----------------------------------------

    user_message = st.chat_input("Ask FinanceAI about your finances...")
    if user_message:
        process_message(user_message, session_id)
        st.rerun()

    # ----------------------------------------
    # FOOTER
    # ----------------------------------------

    st.caption(
        "Your conversations are stored securely in your private "
        "FinanceAI Supabase account."
    )