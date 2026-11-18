"""FastAPI application factory."""

from fastapi import APIRouter, FastAPI

from app.schemas.common import Health

API_PREFIX = "/api/v1"


def _health_router() -> APIRouter:
    router = APIRouter(tags=["system"])

    @router.get("/health", response_model=Health, operation_id="getHealth")
    def health() -> Health:  # pyright: ignore[reportUnusedFunction]
        return Health(status="ok")

    return router


def create_app() -> FastAPI:
    app = FastAPI(
        title="RISE 20 API",
        version="0.1.0",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
    )
    app.include_router(_health_router(), prefix=API_PREFIX)
    return app


app = create_app()
