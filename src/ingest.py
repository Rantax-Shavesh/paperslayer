"""Turn uploaded files into plain text."""

from __future__ import annotations

from io import BytesIO

TEXT_EXTENSIONS = {"txt", "md", "markdown", "csv", "log"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 50


class IngestError(ValueError):
    """Raised when a file cannot be read as text."""


def extract_text(filename: str, data: bytes) -> str:
    """Extract plain text from an uploaded file.

    Args:
        filename: Original file name, used to detect the format.
        data: Raw file bytes.

    Returns:
        The extracted text.

    Raises:
        IngestError: If the format is unsupported or the file is unreadable.
    """
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if len(data) > MAX_UPLOAD_BYTES:
        raise IngestError("This file is too large (max 10 MB).")
    if suffix in TEXT_EXTENSIONS:
        return data.decode("utf-8", errors="replace").strip()

    if suffix == "pdf":
        try:
            from pypdf import PdfReader
            from pypdf.errors import PdfReadError
        except ImportError as exc:  # pragma: no cover - dependency is declared
            raise IngestError("PDF support requires the 'pypdf' package.") from exc
        try:
            reader = PdfReader(BytesIO(data))
            pages: list[str] = []
            for index, page in enumerate(reader.pages):
                if index >= MAX_PDF_PAGES:
                    break
                pages.append(page.extract_text() or "")
        except (PdfReadError, ValueError, KeyError, OSError, TypeError, AttributeError) as exc:
            raise IngestError(
                "Could not read this PDF. Try exporting it again, or paste the text instead."
            ) from exc
        text = "\n".join(pages).strip()
        if not text:
            raise IngestError(
                "This PDF has no extractable text (is it a scan?). Paste the text instead."
            )
        return text

    raise IngestError(
        f"Unsupported file type '.{suffix}'. Upload a PDF, TXT or MD file, or paste the text."
    )
