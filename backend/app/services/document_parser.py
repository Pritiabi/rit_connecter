"""Text extraction for the Document-Based and Mixed-Mode AI generation
methods. Supports PDF (PyMuPDF), DOCX (python-docx), and TXT (stdlib)."""
import io

from fastapi import HTTPException, status

SUPPORTED_EXTENSIONS = {"pdf", "docx", "txt"}

# Caps how much extracted text is ever sent to Gemini — keeps prompt size
# (and cost) bounded regardless of how large the source document is. The
# frontend is told via `truncated` in the response when this kicks in.
MAX_DOCUMENT_CHARS = 12_000


def _extract_pdf(content: bytes) -> str:
    import fitz  # PyMuPDF

    try:
        document = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises its own, non-HTTP-friendly errors
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not read this PDF file: {exc}",
        ) from exc

    try:
        pages = [page.get_text() for page in document]
    finally:
        document.close()
    return "\n".join(pages)


def _extract_docx(content: bytes) -> str:
    import docx

    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not read this DOCX file: {exc}",
        ) from exc

    return "\n".join(paragraph.text for paragraph in document.paragraphs)


def _extract_txt(content: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Could not decode this text file — unrecognized encoding.",
    )


def extract_text(filename: str, content: bytes) -> tuple[str, bool]:
    """Returns (text, truncated). Raises HTTPException for unsupported file
    types or empty/unreadable documents — the two failure modes explicitly
    called out for this phase."""
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type '.{extension}'. Upload a PDF, DOCX, or TXT file.",
        )

    if extension == "pdf":
        text = _extract_pdf(content)
    elif extension == "docx":
        text = _extract_docx(content)
    else:
        text = _extract_txt(content)

    text = text.strip()
    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No extractable text was found in this document.",
        )

    truncated = len(text) > MAX_DOCUMENT_CHARS
    return text[:MAX_DOCUMENT_CHARS], truncated
