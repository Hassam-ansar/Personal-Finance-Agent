# document_loader.py

from pathlib import Path
import re


SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


def extract_text(file_path):
    """Extract text from a supported PDF, TXT, or Markdown file."""
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")

    extension = path.suffix.lower()

    if extension == ".pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            pages = []

            for page_number, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                if page_text.strip():
                    pages.append(f"\n[Page {page_number}]\n{page_text}")

            text = "\n".join(pages)

        except Exception as error:
            raise ValueError(f"Could not read PDF: {error}") from error

    elif extension in {".txt", ".md"}:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = path.read_text(encoding="cp1252")

    else:
        raise ValueError(
            f"Unsupported file type: {extension}. "
            "Supported types are PDF, TXT, and MD."
        )

    # Normalize whitespace while keeping paragraph boundaries.
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = text.strip()

    if not text:
        raise ValueError("No readable text was found in this document.")

    return text


def load_document(file_path):
    """Load one document and return its text and metadata."""
    path = Path(file_path)

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported document: {path.name}")

    text = extract_text(path)

    return {
        "source": path.name,
        "file_path": str(path.resolve()),
        "file_type": path.suffix.lower().lstrip("."),
        "text": text,
        "character_count": len(text),
    }


def load_documents(directory):
    """Load all supported documents from a directory."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)

    documents = []

    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            try:
                documents.append(load_document(path))
            except Exception as error:
                print(f"Skipping {path.name}: {error}")

    return documents


def save_uploaded_document(file_name, file_bytes, directory):
    """Save uploaded document bytes safely into the knowledge base."""
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)

    safe_name = Path(file_name).name
    extension = Path(safe_name).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Only PDF, TXT, and Markdown files are supported.")

    if not file_bytes:
        raise ValueError("The uploaded document is empty.")

    destination = folder / safe_name
    destination.write_bytes(file_bytes)

    return str(destination.resolve())
