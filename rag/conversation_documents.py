
"""
FinanceAI Conversation Document Manager.

Stores uploaded files separately for each conversation
and extracts readable text for document analysis.
"""

from pathlib import Path
from uuid import uuid4

from rag.document_loader import extract_text
from rag.text_chunker import chunk_text


PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPLOADS_DIR = PROJECT_ROOT / "uploads"

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}

MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB


def get_conversation_directory(session_id: str) -> Path:
    """Return the private document directory for one conversation."""

    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("A valid conversation ID is required.")

    # Prevent directory traversal and use only a safe identifier.
    safe_session_id = "".join(
        char for char in session_id
        if char.isalnum() or char in "-_"
    )

    if not safe_session_id:
        raise ValueError("Invalid conversation ID.")

    folder = UPLOADS_DIR / safe_session_id
    folder.mkdir(parents=True, exist_ok=True)

    return folder


def save_conversation_document(
    session_id: str,
    file_name: str,
    file_bytes: bytes,
) -> dict:
    """Save a document safely within its conversation directory."""

    if not file_bytes:
        raise ValueError("The uploaded file is empty.")

    if len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError("File size cannot exceed 15 MB.")

    safe_name = Path(file_name).name
    extension = Path(safe_name).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            "Supported document formats are PDF, TXT and Markdown."
        )

    folder = get_conversation_directory(session_id)

    # Unique filename prevents accidental overwriting.
    unique_name = f"{Path(safe_name).stem}_{uuid4().hex[:8]}{extension}"
    destination = folder / unique_name

    destination.write_bytes(file_bytes)

    return {
        "file_name": unique_name,
        "original_name": safe_name,
        "file_path": str(destination.resolve()),
        "file_type": extension.lstrip("."),
        "file_size": len(file_bytes),
    }


def get_conversation_documents(session_id: str) -> list[dict]:
    """List documents belonging to one conversation."""

    folder = get_conversation_directory(session_id)
    documents = []

    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            documents.append({
                "file_name": path.name,
                "file_path": str(path.resolve()),
                "file_type": path.suffix.lower().lstrip("."),
                "file_size": path.stat().st_size,
            })

    return documents


def delete_conversation_document(
    session_id: str,
    file_name: str,
) -> bool:
    """Delete one document from the current conversation only."""

    folder = get_conversation_directory(session_id)
    safe_name = Path(file_name).name
    target = folder / safe_name

    if not target.is_file():
        return False

    if target.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return False

    target.unlink()
    return True


def retrieve_conversation_document_chunks(
    session_id: str,
    query: str,
    top_k: int = 4,
    chunk_size: int = 1000,
    overlap: int = 150,
) -> list[dict]:
    """Retrieve relevant text chunks from this conversation's documents."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be greater than zero.")

    folder = get_conversation_directory(session_id)
    chunks = []

    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        try:
            text = extract_text(path)

            document_chunks = chunk_text(
                text,
                chunk_size=chunk_size,
                overlap=overlap,
            )

            for index, content in enumerate(document_chunks):
                chunks.append({
                    "source": path.name,
                    "file_path": str(path.resolve()),
                    "chunk_index": index,
                    "text": content,
                })

        except Exception as error:
            print(f"Document retrieval warning for {path.name}: {error}")

    if not chunks:
        return []

    # Use the existing TF-IDF approach.
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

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
