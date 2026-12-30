# text_chunker.py

def chunk_text(text, chunk_size=1000, overlap=150):
    """
    Divide text into overlapping chunks.

    chunk_size and overlap are measured in characters.
    """
    if not isinstance(text, str):
        raise TypeError("Text must be a string.")

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and smaller than chunk_size.")

    text = text.strip()

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        # Prefer ending at a word boundary.
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = end - overlap

    return chunks


def chunk_documents(documents, chunk_size=1000, overlap=150):
    """Convert loaded documents into chunks with source metadata."""
    all_chunks = []

    for document in documents:
        document_chunks = chunk_text(
            document["text"],
            chunk_size=chunk_size,
            overlap=overlap,
        )

        for index, content in enumerate(document_chunks):
            all_chunks.append({
                "source": document["source"],
                "file_path": document["file_path"],
                "chunk_index": index,
                "text": content,
            })

    return all_chunks
