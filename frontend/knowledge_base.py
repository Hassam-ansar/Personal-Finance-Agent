
import streamlit as st
from pathlib import Path

from rag.document_loader import (
    load_documents,
    save_uploaded_document,
)
from rag.retriever import (
    retrieve_relevant_chunks,
    format_retrieved_context,
)


KNOWLEDGE_BASE_DIR = (
    Path(__file__).resolve().parent.parent
    / "rag"
    / "knowledge_base"
)


def render_upload_section():
    st.subheader("Upload Financial Documents")

    st.write(
        "Upload financial PDFs, text files, or Markdown documents "
        "to build your FinanceAI knowledge base."
    )

    uploaded_files = st.file_uploader(
        "Choose documents",
        type=["pdf", "txt", "md"],
        accept_multiple_files=True,
        key="knowledge_upload",
    )

    if uploaded_files:
        if st.button("Upload Documents", type="primary"):
            uploaded_count = 0

            for uploaded_file in uploaded_files:
                try:
                    save_uploaded_document(
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        KNOWLEDGE_BASE_DIR,
                    )

                    uploaded_count += 1

                except Exception as error:
                    st.error(
                        f"Could not upload {uploaded_file.name}: {error}"
                    )

            if uploaded_count:
                st.success(
                    f"Successfully uploaded {uploaded_count} document(s)."
                )
                st.rerun()


def render_document_list():
    st.subheader("Knowledge Base Documents")

    documents = load_documents(KNOWLEDGE_BASE_DIR)

    if not documents:
        st.info("No documents uploaded yet.")
        return

    st.write(f"Total documents: **{len(documents)}**")

    for document in documents:
        with st.expander(document["source"]):
            col1, col2 = st.columns(2)

            with col1:
                st.write(f"File type: {document['file_type'].upper()}")
                st.write(
                    f"Characters: {document['character_count']:,}"
                )

            with col2:
                st.write("Status: Loaded")

                if st.button(
                    "Delete Document",
                    key=f"delete_{document['source']}",
                    type="secondary",
                ):
                    file_path = Path(document["file_path"])

                    try:
                        file_path.unlink()
                        st.success("Document deleted successfully.")
                        st.rerun()
                    except OSError as error:
                        st.error(f"Could not delete document: {error}")


def render_document_search():
    st.subheader("Search Financial Knowledge")

    query = st.text_input(
        "Ask a question about your uploaded documents",
        placeholder="Example: What does the document say about budgeting?",
    )

    top_k = st.slider(
        "Number of relevant passages",
        min_value=1,
        max_value=10,
        value=3,
    )

    if st.button("Search Knowledge Base", type="primary"):
        if not query.strip():
            st.warning("Please enter a question first.")
            return

        try:
            results = retrieve_relevant_chunks(
                query=query,
                knowledge_base_dir=KNOWLEDGE_BASE_DIR,
                top_k=top_k,
            )

            st.session_state["knowledge_search_results"] = results
            st.session_state["knowledge_search_query"] = query

        except Exception as error:
            st.error(f"Search failed: {error}")

    results = st.session_state.get("knowledge_search_results", [])
    previous_query = st.session_state.get(
        "knowledge_search_query", ""
    )

    if previous_query and results is not None:
        st.divider()
        st.markdown(f"**Search query:** {previous_query}")

        if not results:
            st.info("No relevant passages were found.")
        else:
            for index, result in enumerate(results, start=1):
                with st.expander(
                    f"Result {index} — {result['source']} "
                    f"(Score: {result['score']})",
                    expanded=index == 1,
                ):
                    st.write(result["text"])
                    st.caption(
                        f"Chunk: {result['chunk_index']} | "
                        f"Relevance score: {result['score']}"
                    )

            with st.expander("View combined retrieved context"):
                st.text(format_retrieved_context(results))


def render_knowledge_base_page():
    st.title("Financial Knowledge Base")

    st.caption(
        "Upload financial documents and search their contents "
        "using local AI-powered retrieval."
    )

    tab1, tab2, tab3 = st.tabs([
        "Upload Documents",
        "My Documents",
        "Search Knowledge",
    ])

    with tab1:
        render_upload_section()

    with tab2:
        render_document_list()

    with tab3:
        render_document_search()
