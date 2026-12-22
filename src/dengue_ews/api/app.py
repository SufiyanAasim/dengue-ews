"""FastAPI application factory with CORS, request-ID logging, timeout, and OpenAPI."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections import defaultdict, deque
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from dengue_ews import __version__ as CODE_VERSION
from dengue_ews.api.errors import _problem_response, register_exception_handlers
from dengue_ews.api.regional_routes import router as regional_router
from dengue_ews.api.routes import router
from dengue_ews.config import get_settings
from dengue_ews.db.session import get_engine

logger = logging.getLogger("dengue_ews.api")


def create_app(*, rate_limit_per_minute: int | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    limit_rpm = (
        settings.rate_limit_per_minute
        if rate_limit_per_minute is None
        else rate_limit_per_minute
    )
    rate_buckets: dict[str, deque[float]] = defaultdict(deque)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        yield
        get_engine().dispose()

    app = FastAPI(
        title="Dengue Outbreak Prediction & Early Warning API",
        version=CODE_VERSION,
        description="Leakage-proof numerical SIR/SI dengue forecasting and analysis API.",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        req_id = request.headers.get("X-Request-ID", uuid.uuid4().hex[:12])
        request.state.request_id = req_id

        # Sliding-window rate limiter per client host
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = rate_buckets[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= limit_rpm:
            return _problem_response(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                title="Rate Limit Exceeded",
                detail=(
                    f"More than {limit_rpm} requests in one minute. "
                    "Wait a minute and try again."
                ),
                request_id=req_id,
            )
        bucket.append(now)

        t0 = time.perf_counter()
        try:
            response: Response = await asyncio.wait_for(
                call_next(request),
                timeout=settings.request_timeout_seconds,
            )
        except TimeoutError:
            return _problem_response(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                title="Request Timeout",
                detail=(
                    f"The calculation took longer than {settings.request_timeout_seconds:.0f} "
                    "seconds and was stopped. Try again, or choose fewer weeks."
                ),
                request_id=req_id,
            )
        except Exception:
            logger.exception("Unhandled error in request %s", req_id)
            return _problem_response(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                title="Internal Server Error",
                detail="An unexpected error occurred.",
                request_id=req_id,
            )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        response.headers["X-Request-ID"] = req_id
        logger.info(
            json.dumps(
                {
                    "request_id": req_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "elapsed_ms": elapsed_ms,
                }
            )
        )
        return response

    # Added last so that it is the outermost layer: the 429, 500 and 504 answers above need the
    # CORS header too, or the browser hides them from the dashboard.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.frontend_origin_regex,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(router)
    app.include_router(regional_router)

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    async def root() -> RedirectResponse:
        """The API has no page of its own at /; send visitors to the interactive docs."""
        return RedirectResponse(url="/docs", status_code=status.HTTP_307_TEMPORARY_REDIRECT)

    return app


def export_openapi_schema(output_path: Path = Path("docs/api/openapi.json")) -> Path:
    """Export the FastAPI OpenAPI schema to docs/api/openapi.json."""
    app = create_app()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(app.openapi(), indent=2), encoding="utf-8", newline="\n")
    return output_path


app = create_app()
