"""Tests for the DocMind API health endpoint."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_endpoint_returns_application_name_and_status() -> None:
    """The health endpoint returns the configured application identity."""

    application = create_app(
        Settings(
            app_name="DocMind Test API",
            cors_origins=["http://localhost:3000"],
        )
    )

    with TestClient(application) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "application": "DocMind Test API",
        "status": "ok",
    }


def test_health_endpoint_allows_local_frontend_origin() -> None:
    """The configured local frontend origin receives the CORS header."""

    application = create_app(
        Settings(cors_origins=["http://localhost:3000"])
    )

    with TestClient(application) as client:
        response = client.get(
            "/health",
            headers={"Origin": "http://localhost:3000"},
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"

