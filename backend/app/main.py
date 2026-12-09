import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.api.dependencies import reject_test_clock_outside_nonproduction
from app.api.errors import register_exception_handlers
from app.api.routers.items import router as items_router
from app.api.routers.loans import router as loans_router
from app.api.routers.members import router as members_router
from app.api.routers.payments import router as payments_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, request_id_context

logger = logging.getLogger(__name__)


def _resolve_request_id(raw_value: str | None) -> str:
    if raw_value is None:
        return str(uuid4())
    cleaned = raw_value.strip()
    if not cleaned or len(cleaned) > 128:
        return str(uuid4())
    return cleaned


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or get_settings()
    configure_logging(app_settings.log_level)
    application = FastAPI(
        title=app_settings.app_name,
        description=(
            "Unauthenticated demonstration API for a community equipment rental system. "
            "Client-supplied member IDs are not secure identity verification."
        ),
        version="0.3.0",
        debug=False,
        dependencies=[Depends(reject_test_clock_outside_nonproduction)],
    )
    if app_settings.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=app_settings.cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "DELETE"],
            allow_headers=["Content-Type", "X-Test-Clock", "X-Request-ID"],
            expose_headers=["X-Request-ID"],
        )

    api_router_prefix = "/api/v1"
    application.include_router(members_router, prefix=api_router_prefix)
    application.include_router(items_router, prefix=api_router_prefix)
    application.include_router(loans_router, prefix=api_router_prefix)
    application.include_router(payments_router, prefix=api_router_prefix)
    register_exception_handlers(application)

    @application.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.middleware("http")
    async def log_request(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        request_id = _resolve_request_id(request.headers.get("X-Request-ID"))
        token = request_id_context.set(request_id)
        started_at = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.warning(
                "HTTP request failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": 500,
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
            )
            raise
        finally:
            request_id_context.reset(token)

        response.headers["X-Request-ID"] = request_id
        logger.info(
            "HTTP request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round((perf_counter() - started_at) * 1000, 2),
            },
        )
        return response

    return application


app = create_app()
