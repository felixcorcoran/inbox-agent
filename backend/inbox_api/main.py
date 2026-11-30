import logging
import secrets
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from inbox_api import conversations  # noqa: F401  (registers job handlers)
from inbox_api.http import (
    assistant,
    billing,
    catalog,
    demo,
    health,
    inbox,
    internal,
    tenants,
    widget,
)
from inbox_api.http.errors import ApiError
from inbox_api.http.problems import problem

API_PREFIX = "/api/v1"

log = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title="inbox-agent API",
        version="0.1.0",
        # Docs live under the API prefix: the rest of the domain belongs to Next.js.
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
    )

    @app.middleware("http")
    async def request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # A caller-supplied id is accepted only if it looks like one of ours,
        # so logs cannot be filled with arbitrary text.
        incoming = request.headers.get("x-request-id", "")
        is_ours = len(incoming) == 32 and all(c in "0123456789abcdef" for c in incoming)
        request.state.request_id = incoming if is_ours else secrets.token_hex(16)
        response = await call_next(request)
        response.headers["X-Request-Id"] = request.state.request_id
        return response

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError) -> Response:
        return problem(request, exc.status, exc.type, exc.title, exc.detail)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> Response:
        return problem(request, exc.status_code, f"http-{exc.status_code}", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> Response:
        return problem(
            request,
            422,
            "validation-error",
            "The request is not valid",
            errors=[{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()],
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> Response:
        log.exception("unhandled error", extra={"request_id": request.state.request_id})
        return problem(request, 500, "internal-error", "Something went wrong on our side")

    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(tenants.router, prefix=API_PREFIX)
    app.include_router(catalog.router, prefix=API_PREFIX)
    app.include_router(inbox.router, prefix=API_PREFIX)
    app.include_router(assistant.router, prefix=API_PREFIX)
    app.include_router(widget.router, prefix=API_PREFIX)
    app.include_router(internal.router, prefix=API_PREFIX)
    app.include_router(demo.router, prefix=API_PREFIX)
    app.include_router(billing.router, prefix=API_PREFIX)
    return app


app = create_app()
