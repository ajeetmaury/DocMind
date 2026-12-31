"""Synthetic PDF extraction and private storage checks."""

from io import BytesIO
from pathlib import Path

import fitz
import pytest
from starlette.datastructures import UploadFile

from app.services.document_storage import LocalDocumentStorage, UploadTooLarge
from app.services.pdf_extraction import PDFExtractionError, extract_pdf


def make_pdf(*page_text: str) -> bytes:
    document = fitz.open()
    for text in page_text:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


def test_extract_pdf_preserves_page_by_page_text_and_metadata(tmp_path: Path) -> None:
    path = tmp_path / "synthetic.pdf"
    path.write_bytes(make_pdf("first page", "second page"))

    result = extract_pdf(path)

    assert result.page_count == 2
    assert [(page.page_number, page.text.strip()) for page in result.pages] == [
        (1, "first page"),
        (2, "second page"),
    ]


def test_extraction_rejects_pdf_without_extractable_text(tmp_path: Path) -> None:
    path = tmp_path / "image-only.pdf"
    path.write_bytes(make_pdf(""))

    with pytest.raises(PDFExtractionError, match="no extractable text"):
        extract_pdf(path)


def test_extraction_rejects_corrupted_pdf(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-not-a-real-pdf")

    with pytest.raises(PDFExtractionError):
        extract_pdf(path)


@pytest.mark.anyio
async def test_storage_streams_and_hashes_pdf(tmp_path: Path) -> None:
    storage = LocalDocumentStorage(tmp_path / "private", max_bytes=1000)
    upload = UploadFile(filename="../example.pdf", file=BytesIO(b"%PDF-example"))

    key, size, digest = await storage.save_upload(upload)

    assert Path(key).name == key
    assert size == 12
    assert len(digest) == 64
    assert storage.path_for(key).read_bytes() == b"%PDF-example"


@pytest.mark.anyio
async def test_storage_removes_partial_upload_when_too_large(tmp_path: Path) -> None:
    storage = LocalDocumentStorage(tmp_path / "private", max_bytes=5)
    upload = UploadFile(filename="example.pdf", file=BytesIO(b"%PDF-too-large"))

    with pytest.raises(UploadTooLarge):
        await storage.save_upload(upload)

    assert list((tmp_path / "private").iterdir()) == []
