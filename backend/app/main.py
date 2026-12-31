"""FastAPI application entry point for DocMind."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.documents import router as documents_router
from app.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the API application with the supplied or environment settings."""

    configured_settings = settings or get_settings()
    application = FastAPI(
        title=configured_settings.app_name,
        description="Backend API for DocMind.",
        version="0.1.0",
    )
    application.state.settings = configured_settings
    application.include_router(documents_router, prefix="/api/v1")
    # Compatibility with the unversioned paths in the Phase 3 request.
    application.include_router(documents_router)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=configured_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health", tags=["health"])
    def health_check() -> dict[str, str]:
        """Report that the API process is running."""

        return {"application": configured_settings.app_name, "status": "ok"}

    return application


app = create_app()

