"""API validation and document lifecycle tests using synthetic PDFs."""

from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID, uuid4

import fitz
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import get_db
from app.main import create_app
from app.models import Document


class MemorySession:
    """Small persistence double for API behavior without PostgreSQL."""

    def __init__(self) -> None:
        self.rows: list[Document] = []

    def scalar(self, query):
        predicates = query.whereclause
        # Query expressions are inspected by document identity/owner from their parameters.
        parameters = query.compile().params
        values = list(parameters.values())
        for row in self.rows:
            if str(row.id) in [str(value) for value in values] and str(row.owner_id) in [str(value) for value in values]:
                return row
            if row.sha256 in values and str(row.owner_id) in [str(value) for value in values]:
                return row.id
        return None

    def scalars(self, query):
        return iter(self.rows)

    def add(self, row):
        self.rows.append(row)

    def commit(self):
        pass

    def refresh(self, row):
        row.id = uuid4()
        row.created_at = datetime.now(UTC)

    def delete(self, row):
        self.rows.remove(row)

    def rollback(self):
        pass


def synthetic_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Synthetic test document")
    payload = doc.tobytes()
    doc.close()
    return payload


def client_for(tmp_path, db: MemorySession):
    app = create_app(Settings(document_storage_dir=tmp_path / "private", max_upload_bytes=1024))
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def test_valid_upload_persists_metadata_and_delete_removes_file(tmp_path) -> None:
    db = MemorySession()
    owner = uuid4()
    with client_for(tmp_path, db) as client:
        response = client.post(
            "/api/v1/documents",
            headers={"X-User-ID": str(owner)},
            files={"file": ("synthetic.pdf", BytesIO(synthetic_pdf()), "application/pdf")},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["status"] == "ready"
        assert body["page_count"] == 1
        assert body["sha256"] == db.rows[0].sha256
        assert db.rows[0].owner_id == owner
        stored_path = tmp_path / "private" / db.rows[0].storage_key
        assert stored_path.exists()

        deleted = client.delete(
            f"/api/v1/documents/{body['id']}", headers={"X-User-ID": str(owner)}
        )

    assert deleted.status_code == 204
    assert not stored_path.exists()
    assert db.rows == []


def test_upload_rejects_invalid_extension_signature_empty_corrupt_and_oversize(tmp_path) -> None:
    db = MemorySession()
    with client_for(tmp_path, db) as client:
        headers = {"X-User-ID": str(uuid4())}
        cases = [
            (("notes.txt", b"text", "text/plain"), 415),
            (("fake.pdf", b"not-pdf", "application/pdf"), 415),
            (("empty.pdf", b"", "application/pdf"), 422),
            (("broken.pdf", b"%PDF-corrupt", "application/pdf"), 422),
            (("large.pdf", b"%PDF-" + b"x" * 2000, "application/pdf"), 413),
        ]
        for (name, content, mime), expected in cases:
            response = client.post(
                "/documents", headers=headers, files={"file": (name, content, mime)}
            )
            assert response.status_code == expected, (name, response.text)
    assert db.rows == []


def test_document_routes_require_owner_header(tmp_path) -> None:
    with client_for(tmp_path, MemorySession()) as client:
        response = client.get("/api/v1/documents")

    assert response.status_code == 422


def test_duplicate_upload_is_scoped_to_same_owner(tmp_path) -> None:
    db = MemorySession()
    owner = uuid4()
    payload = synthetic_pdf()
    with client_for(tmp_path, db) as client:
        first = client.post(
            "/documents", headers={"X-User-ID": str(owner)},
            files={"file": ("one.pdf", payload, "application/pdf")},
        )
        second = client.post(
            "/documents", headers={"X-User-ID": str(owner)},
            files={"file": ("copy.pdf", payload, "application/pdf")},
        )
        other_owner = client.post(
            "/documents", headers={"X-User-ID": str(uuid4())},
            files={"file": ("one.pdf", payload, "application/pdf")},
        )

    assert first.status_code == 201
    assert second.status_code == 409
    assert other_owner.status_code == 201
    assert len(db.rows) == 2
