
import streamlit as st

from memory.long_term import (
    initialize_long_term_memory,
    save_memory,
    search_memories,
    delete_memory,
)


def render_memory_page():
    st.title("🧠 Memory Management")
    st.write(
        "Manage information that FinanceAI can remember and reuse "
        "across future conversations."
    )

    # Ensure the long-term memory table exists.
    try:
        initialize_long_term_memory()
    except Exception as error:
        st.error(f"Could not initialize memory storage: {error}")
        return

    add_tab, view_tab, search_tab = st.tabs(
        ["➕ Add Memory", "📚 My Memories", "🔎 Search Memories"]
    )

    # ---------------------------------------------------------
    # TAB 1: ADD MEMORY
    # ---------------------------------------------------------
    with add_tab:
        st.subheader("Save a new memory")

        with st.form("add_memory_form"):
            memory_key = st.text_input(
                "Memory title / key",
                placeholder="e.g. monthly_income",
                help="Use a short, unique key to identify this memory.",
            )

            memory_value = st.text_area(
                "Information to remember",
                placeholder="e.g. My monthly income is Rs. 100,000.",
                height=120,
            )

            category = st.selectbox(
                "Category",
                [
                    "general",
                    "income",
                    "expenses",
                    "budget",
                    "savings",
                    "goals",
                    "preferences",
                ],
            )

            submitted = st.form_submit_button(
                "Save Memory",
                type="primary",
            )

            if submitted:
                if not memory_key.strip():
                    st.error("Please enter a memory title/key.")
                elif not memory_value.strip():
                    st.error("Please enter the information to remember.")
                else:
                    try:
                        save_memory(
                            memory_key=memory_key.strip(),
                            memory_value=memory_value.strip(),
                            category=category,
                            metadata={"source": "user_approved"},
                        )
                        st.success("Memory saved successfully!")
                        st.rerun()
                    except Exception as error:
                        st.error(f"Could not save memory: {error}")

    # ---------------------------------------------------------
    # TAB 2: VIEW ALL MEMORIES
    # ---------------------------------------------------------
    with view_tab:
        st.subheader("Your saved memories")

        try:
            memories = search_memories(query="", limit=100)

            if not memories:
                st.info(
                    "No memories saved yet. Use the Add Memory tab "
                    "to save your first memory."
                )
            else:
                st.caption(f"Total saved memories: {len(memories)}")

                for index, memory in enumerate(memories):
                    key = memory.get("memory_key", "Unknown")
                    value = memory.get("memory_value", "")
                    memory_category = memory.get("category", "general")

                    with st.container(border=True):
                        col1, col2 = st.columns([4, 1])

                        with col1:
                            st.markdown(f"**{key}**")
                            st.caption(f"Category: {memory_category}")
                            st.write(value)

                        with col2:
                            confirm_delete = st.checkbox(
                                "Confirm",
                                key=f"confirm_delete_{index}_{key}",
                            )

                            if st.button(
                                "🗑️ Delete",
                                key=f"delete_memory_{index}_{key}",
                                disabled=not confirm_delete,
                            ):
                                try:
                                    delete_memory(key)
                                    st.success(f"Deleted: {key}")
                                    st.rerun()
                                except Exception as error:
                                    st.error(
                                        f"Could not delete memory: {error}"
                                    )

        except Exception as error:
            st.error(f"Could not load memories: {error}")

    # ---------------------------------------------------------
    # TAB 3: SEARCH MEMORIES
    # ---------------------------------------------------------
    with search_tab:
        st.subheader("Search your memories")

        search_query = st.text_input(
            "Search by keyword",
            placeholder="e.g. income, laptop, savings",
        )

        search_category = st.selectbox(
            "Filter by category",
            [
                "All categories",
                "general",
                "income",
                "expenses",
                "budget",
                "savings",
                "goals",
                "preferences",
            ],
            key="memory_search_category",
        )

        if st.button("Search", type="primary"):
            try:
                category_filter = (
                    None
                    if search_category == "All categories"
                    else search_category
                )

                results = search_memories(
                    query=search_query.strip(),
                    category=category_filter,
                    limit=100,
                )

                if results:
                    st.success(f"Found {len(results)} matching memories.")

                    for memory in results:
                        with st.container(border=True):
                            st.markdown(
                                f"**{memory.get('memory_key', 'Unknown')}**"
                            )
                            st.caption(
                                f"Category: "
                                f"{memory.get('category', 'general')}"
                            )
                            st.write(memory.get("memory_value", ""))
                else:
                    st.info("No matching memories found.")

            except Exception as error:
                st.error(f"Memory search failed: {error}")
