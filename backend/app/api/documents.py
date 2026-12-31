"""Document upload and owner-scoped metadata endpoints."""

from datetime import datetime
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db import get_db
from app.models import Document
from app.services.document_storage import LocalDocumentStorage, UploadTooLarge
from app.services.pdf_extraction import PDFExtractionError, extract_pdf

router = APIRouter(tags=["documents"])


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    original_filename: str
    size_bytes: int
    sha256: str
    page_count: int | None
    status: str
    created_at: datetime


def owner_id(x_user_id: UUID = Header(..., alias="X-User-ID")) -> UUID:
    """Temporary development identity; replace with authenticated principal."""
    return x_user_id


def storage(request: Request) -> LocalDocumentStorage:
    settings = request.app.state.settings
    return LocalDocumentStorage(settings.document_storage_dir, settings.max_upload_bytes)


@router.post("/documents", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    owner: UUID = Depends(owner_id),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    store = storage(request)
    filename = Path((file.filename or "").replace("\\", "/")).name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(415, "Only .pdf files are accepted")
    if file.content_type not in {"application/pdf", "application/x-pdf"}:
        raise HTTPException(415, "MIME type must identify a PDF")
    key = None
    try:
        key, size, digest = await store.save_upload(file)
        path = store.path_for(key)
        with path.open("rb") as source:
            if not source.read(5).startswith(b"%PDF-"):
                raise HTTPException(415, "Invalid PDF signature")
        try:
            extracted = extract_pdf(path)
        except PDFExtractionError as exc:
            raise HTTPException(422, str(exc)) from exc
        duplicate = db.scalar(select(Document.id).where(Document.owner_id == owner, Document.sha256 == digest))
        if duplicate:
            raise HTTPException(409, "This PDF has already been uploaded")
        document = Document(
            owner_id=owner,
            original_filename=filename,
            storage_key=key,
            mime_type="application/pdf",
            size_bytes=size,
            sha256=digest,
            page_count=extracted.page_count,
            status="ready",
        )
        db.add(document)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "This PDF has already been uploaded") from exc
        db.refresh(document)
        key = None
        return DocumentResponse.model_validate(document)
    except UploadTooLarge as exc:
        raise HTTPException(413, "PDF exceeds the configured upload limit") from exc
    except ValueError as exc:
        code = 422 if "empty" in str(exc).lower() else 415
        raise HTTPException(code, str(exc)) from exc
    finally:
        if key:
            store.delete(key)
        await file.close()


@router.get("/documents", response_model=list[DocumentResponse])
def list_documents(owner: UUID = Depends(owner_id), db: Session = Depends(get_db)) -> list[DocumentResponse]:
    rows = db.scalars(select(Document).where(Document.owner_id == owner).order_by(Document.created_at.desc()))
    return [DocumentResponse.model_validate(row) for row in rows]


@router.get("/documents/{document_id}", response_model=DocumentResponse)
def get_document(document_id: UUID, owner: UUID = Depends(owner_id), db: Session = Depends(get_db)) -> DocumentResponse:
    row = db.scalar(select(Document).where(Document.id == document_id, Document.owner_id == owner))
    if row is None:
        raise HTTPException(404, "Document not found")
    return DocumentResponse.model_validate(row)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: UUID,
    request: Request,
    owner: UUID = Depends(owner_id),
    db: Session = Depends(get_db),
) -> None:
    row = db.scalar(select(Document).where(Document.id == document_id, Document.owner_id == owner))
    if row is None:
        raise HTTPException(404, "Document not found")
    key = row.storage_key
    db.delete(row)
    db.commit()
    storage(request).delete(key)
