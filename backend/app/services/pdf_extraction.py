"""Page-aware PDF text extraction with PyMuPDF."""

from dataclasses import dataclass
from pathlib import Path

import fitz


class PDFExtractionError(ValueError):
    """A PDF could not be safely opened or had no extractable text."""


@dataclass(frozen=True)
class ExtractedPage:
    page_number: int
    text: str


@dataclass(frozen=True)
class PDFExtraction:
    page_count: int
    pages: list[ExtractedPage]
    metadata: dict[str, str | None]


def extract_pdf(path: Path) -> PDFExtraction:
    """Extract text while retaining one-based page numbers."""
    try:
        with fitz.open(path) as document:
            if document.is_encrypted:
                raise PDFExtractionError("Encrypted PDFs are not supported")
            pages = [
                ExtractedPage(page_number=index + 1, text=page.get_text("text"))
                for index, page in enumerate(document)
            ]
            if not any(page.text.strip() for page in pages):
                raise PDFExtractionError("PDF contains no extractable text")
            metadata = {
                key: (str(value) if value is not None else None)
                for key, value in (document.metadata or {}).items()
                if key in {"title", "author", "subject", "keywords", "creator", "producer"}
            }
            return PDFExtraction(len(pages), pages, metadata)
    except PDFExtractionError:
        raise
    except (fitz.FileDataError, RuntimeError, ValueError) as exc:
        raise PDFExtractionError("PDF is invalid or corrupted") from exc
