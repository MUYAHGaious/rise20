"""FastAPI application factory."""

from collections.abc import Awaitable, Callable

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.errors import install_error_handlers
from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.board.router import router as board_router
from app.modules.chat.router import router as chat_router
from app.modules.community.router import router as community_router
from app.modules.demo.router import router as demo_router
from app.modules.events import lifespan
from app.modules.events import router as events_router
from app.modules.notifications.router import router as notifications_router
from app.modules.profile.router import router as profile_router
from app.schemas.common import ErrorBody, ErrorDetail, Health
from app.security.sessions import COOKIE_NAME

API_PREFIX = "/api/v1"
_UNSAFE = frozenset({"POST", "PUT", "PATCH", "DELETE"})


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
        lifespan=lifespan,
    )
    install_error_handlers(app)

    @app.middleware("http")
    async def same_origin_writes(  # pyright: ignore[reportUnusedFunction]
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Cookie-authenticated writes must come from the site itself (CSRF defence).
        Requests without the session cookie (sign-in, a future mobile app) are not affected."""
        if request.method in _UNSAFE and COOKIE_NAME in request.cookies:
            origin = request.headers.get("origin")
            fetch_site = request.headers.get("sec-fetch-site")
            allowed = (
                origin == get_settings().public_origin if origin else fetch_site == "same-origin"
            )
            if not allowed:
                body = ErrorBody(
                    error=ErrorDetail(code="forbidden", message="Request blocked: wrong origin.")
                )
                return JSONResponse(body.model_dump(), status_code=403)
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    app.include_router(_health_router(), prefix=API_PREFIX)
    app.include_router(auth_router, prefix=API_PREFIX)
    app.include_router(profile_router, prefix=API_PREFIX)
    app.include_router(board_router, prefix=API_PREFIX)
    app.include_router(chat_router, prefix=API_PREFIX)
    app.include_router(community_router, prefix=API_PREFIX)
    app.include_router(notifications_router, prefix=API_PREFIX)
    app.include_router(admin_router, prefix=API_PREFIX)
    app.include_router(events_router, prefix=API_PREFIX)
    app.include_router(demo_router, prefix=API_PREFIX)
    return app


app = create_app()
