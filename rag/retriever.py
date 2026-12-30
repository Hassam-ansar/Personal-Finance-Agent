
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from rag.document_loader import load_documents
from rag.text_chunker import chunk_documents


DEFAULT_KNOWLEDGE_BASE = (
    Path(__file__).resolve().parent / "knowledge_base"
)


def retrieve_relevant_chunks(
    query,
    knowledge_base_dir=None,
    top_k=3,
    chunk_size=1000,
    overlap=150,
):
    """
    Retrieve relevant document chunks using TF-IDF
    and cosine similarity while preserving source metadata.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not isinstance(top_k, int) or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    folder = Path(knowledge_base_dir or DEFAULT_KNOWLEDGE_BASE)

    documents = load_documents(folder)

    if not documents:
        return []

    chunks = chunk_documents(
        documents,
        chunk_size=chunk_size,
        overlap=overlap,
    )

    if not chunks:
        return []

    corpus = [chunk["text"] for chunk in chunks]

    vectorizer = TfidfVectorizer(
        lowercase=True,
        stop_words="english",
        ngram_range=(1, 2),
    )

    try:
        document_vectors = vectorizer.fit_transform(corpus)
        query_vector = vectorizer.transform([query])

        scores = cosine_similarity(
            query_vector,
            document_vectors,
        ).flatten()

    except ValueError:
        return []

    ranked_indices = scores.argsort()[::-1][:top_k]

    results = []

    for index in ranked_indices:
        score = float(scores[index])

        if score <= 0:
            continue

        result = dict(chunks[index])
        result["score"] = round(score, 4)

        results.append(result)

    return results


def format_retrieved_context(results):
    """
    Format retrieved chunks with actual document metadata.

    Original filenames and chunk indices are retained.
    Temporary Source 1 / Source 2 citation labels are avoided.
    """
    if not results:
        return (
            "No relevant information was found in the "
            "knowledge base."
        )

    sections = []

    for result in results:
        source = result.get("source", "Unknown document")
        chunk_index = result.get("chunk_index", "Unknown")
        score = result.get("score", 0)
        content = result.get("text", "")

        sections.append(
            f"DOCUMENT REFERENCE:\n"
            f"Document: {source}\n"
            f"Chunk: {chunk_index}\n"
            f"Relevance score: {score}\n\n"
            f"DOCUMENT CONTENT:\n"
            f"{content}"
        )

    return "\n\n---\n\n".join(sections)
