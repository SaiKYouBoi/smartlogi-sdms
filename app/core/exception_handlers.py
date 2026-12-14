import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.exceptions import AppError, AuthenticationError
from app.core.schemas import ErrorBody, ErrorResponse


logger = logging.getLogger("app.errors")


def error_response(
    status: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    payload = ErrorResponse(
        error=ErrorBody(code=code, message=message, details=details or {})
    )
    return JSONResponse(
        status_code=status,
        content=payload.model_dump(mode="json"),
        headers=headers,
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    headers = (
        {"WWW-Authenticate": "Bearer"}
        if isinstance(exc, AuthenticationError) else None
    )
    return error_response(exc.status_code, exc.code, exc.message, headers=headers)


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = [
        {
            "field": ".".join(str(part) for part in error["loc"]),
            "type": error["type"],
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return error_response(
        422, "VALIDATION_ERROR", "Request validation failed.",
        details={"errors": errors},
    )


async def http_error_handler(
    request: Request, exc: HTTPException
) -> JSONResponse:
    codes = {
        401: "AUTHENTICATION_REQUIRED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
    }
    message = (
        exc.detail if isinstance(exc.detail, str)
        else "The request could not be completed."
    )
    return error_response(
        exc.status_code, codes.get(exc.status_code, "HTTP_ERROR"),
        message, headers=exc.headers,
    )


async def unexpected_error_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    route = request.scope.get("route")
    logger.error(
        "Unhandled request failure method=%s route=%s exception_type=%s",
        request.method,
        getattr(route, "path", "<unmatched>"),
        type(exc).__name__,
    )
    return error_response(
        500, "INTERNAL_ERROR", "An unexpected error occurred."
    )


def register_exception_handlers(application: FastAPI) -> None:
    application.add_exception_handler(AppError, app_error_handler)
    application.add_exception_handler(
        RequestValidationError, validation_error_handler
    )
    application.add_exception_handler(HTTPException, http_error_handler)
    application.add_exception_handler(Exception, unexpected_error_handler)