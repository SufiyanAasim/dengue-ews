"""Problem-details (RFC 7807) error handling without stack traces."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError


class ProblemDetailError(Exception):
    """Domain error serialized as application/problem+json."""

    def __init__(self, *, status_code: int, title: str, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.title = title
        self.detail = detail


def _problem_response(
    *,
    status_code: int,
    title: str,
    detail: str,
    request_id: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        media_type="application/problem+json",
        content={
            "type": f"https://httpstatuses.com/{status_code}",
            "title": title,
            "status": status_code,
            "detail": detail,
            "request_id": request_id,
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach problem-details handlers for 404, 409, 422, 500, and 504."""

    @app.exception_handler(ProblemDetailError)
    async def handle_problem_detail(
        request: Request, exc: ProblemDetailError
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        return _problem_response(
            status_code=exc.status_code,
            title=exc.title,
            detail=exc.detail,
            request_id=req_id,
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exc(request: Request, exc: HTTPException) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        return _problem_response(
            status_code=exc.status_code,
            title="HTTP Error",
            detail=str(exc.detail),
            request_id=req_id,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_exc(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        msgs = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return _problem_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Validation Error",
            detail="; ".join(msgs),
            request_id=req_id,
        )

    @app.exception_handler(ValueError)
    async def handle_value_error(request: Request, exc: ValueError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        return _problem_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Invalid Input",
            detail=str(exc),
            request_id=req_id,
        )

    @app.exception_handler(OperationalError)
    async def handle_db_unavailable(
        request: Request, exc: OperationalError
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        return _problem_response(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            title="Database Unavailable",
            detail="Database connection failed or is unavailable.",
            request_id=req_id,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        return _problem_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            title="Internal Server Error",
            detail="An unexpected error occurred.",
            request_id=req_id,
        )
