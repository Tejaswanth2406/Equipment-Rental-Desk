import logging
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.domain.errors import (
    ConcurrentOperation,
    DomainError,
    EntityNotFound,
    InvalidMonetaryAmount,
    InvalidStateTransition,
    InvalidTime,
    ItemUnavailable,
    MemberIneligible,
    PaymentExceedsBalance,
    ReservationExpired,
    ReservationNotOwned,
    WalletInsufficientFunds,
)

logger = logging.getLogger(__name__)


def _error_payload(
    code: str,
    message: str,
    details: Mapping[str, Any] | list[Any] | None = None,
) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"error": error}


async def handle_domain_error(_: Request, error: DomainError) -> JSONResponse:
    if isinstance(error, EntityNotFound):
        status_code = HTTPStatus.NOT_FOUND
    elif isinstance(error, ReservationNotOwned):
        status_code = HTTPStatus.FORBIDDEN
    elif isinstance(error, (InvalidMonetaryAmount, InvalidTime)):
        status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    elif isinstance(
        error,
        (
            ConcurrentOperation,
            InvalidStateTransition,
            ItemUnavailable,
            MemberIneligible,
            PaymentExceedsBalance,
            ReservationExpired,
            WalletInsufficientFunds,
        ),
    ):
        status_code = HTTPStatus.CONFLICT
    else:
        status_code = HTTPStatus.BAD_REQUEST

    details = {"reasons": list(error.reasons)} if isinstance(error, MemberIneligible) else None
    return JSONResponse(
        status_code=status_code,
        content=_error_payload(error.code, str(error), details),
    )


async def handle_validation_error(
    _: Request,
    error: RequestValidationError,
) -> JSONResponse:
    details = [
        {
            "location": entry["loc"],
            "message": entry["msg"],
            "type": entry["type"],
        }
        for entry in error.errors()
    ]
    return JSONResponse(
        status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
        content=_error_payload(
            "request_validation_error",
            "Request validation failed",
            details,
        ),
    )


async def handle_http_error(
    _: Request,
    error: StarletteHTTPException,
) -> JSONResponse:
    message = error.detail if isinstance(error.detail, str) else "Request failed"
    return JSONResponse(
        status_code=error.status_code,
        content=_error_payload(f"http_{error.status_code}", message),
        headers=error.headers,
    )


async def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
    logger.error(
        "Unhandled API error",
        extra={
            "method": request.method,
            "path": request.url.path,
            "error_type": type(error).__name__,
        },
    )
    return JSONResponse(
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
        content=_error_payload("internal_server_error", "An unexpected error occurred"),
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, handle_domain_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
