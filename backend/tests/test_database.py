"""Database configuration, metadata, and opt-in PostgreSQL integration checks."""

import os
from uuid import UUID

import pytest
from sqlalchemy import create_engine, text

from app.config import Settings
from app.models import Base, Chat, ChatDocument, Chunk, Document, Message, User


def test_database_url_is_loaded_from_environment_alias(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost/docmind_test")

    settings = Settings(_env_file=None)

    assert settings.database_url == "postgresql+psycopg://u:p@localhost/docmind_test"


def test_database_url_can_be_supplied_explicitly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings = Settings(_env_file=None, database_url="postgresql+psycopg://u:p@localhost/db")

    assert settings.database_url == "postgresql+psycopg://u:p@localhost/db"
    assert settings.embedding_dimensions == 384


def test_models_have_expected_tables_relationships_and_vector_dimension() -> None:
    assert set(Base.metadata.tables) == {
        "users",
        "documents",
        "document_chunks",
        "chats",
        "chat_documents",
        "messages",
    }
    assert Chunk.__table__.c.embedding.type.dim == 384
    assert Document.owner.property.back_populates == "documents"
    assert Chat.owner.property.back_populates == "chats"
    assert ChatDocument.chat.property.back_populates == "documents"
    assert Message.chat.property.back_populates == "messages"
    assert User.__table__.c.id.type.python_type is UUID


def _integration_engine():
    """Use only an explicitly named test URL; never fall back to app DATABASE_URL."""

    url = os.getenv("DOCMIND_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set DOCMIND_TEST_DATABASE_URL to opt in to PostgreSQL checks")
    return create_engine(url, pool_pre_ping=True)


def test_postgresql_connectivity() -> None:
    engine = _integration_engine()
    try:
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT 1")) == 1
    finally:
        engine.dispose()


def test_pgvector_extension_is_available() -> None:
    engine = _integration_engine()
    try:
        with engine.connect() as connection:
            installed = connection.scalar(
                text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
            )
            assert installed is True, "Run Alembic upgrade before the pgvector integration check"
    finally:
        engine.dispose()
