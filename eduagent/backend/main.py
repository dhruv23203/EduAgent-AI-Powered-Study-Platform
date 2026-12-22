import logging
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.middleware.gzip import GZipMiddleware

from agents.llm import AIError
from config import get_settings
from db import models  # noqa: F401  registers the tables
from db.database import IS_POSTGRES, Base, engine
from routers import auth, chat, plans, progress, quizzes
from services import cache
from services.clock import set_zone

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("eduagent")
settings = get_settings()
setup_problems = settings.production_problems()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if setup_problems:
        log.error("setup is not finished: %s", "; ".join(setup_problems))
    elif not IS_POSTGRES:  # Postgres is managed by Alembic migrations
        Base.metadata.create_all(engine)
    yield


app = FastAPI(
    title="EduAgent API",
    version="2.0.0",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

CSP = (
    "default-src 'self'; img-src 'self' data: blob: https://*.googleusercontent.com; style-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/style; "
    "script-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/client; frame-src https://accounts.google.com/gsi/; "
    "connect-src 'self' https://accounts.google.com/gsi/; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
MAX_BODY = (settings.max_request_mb + 1) * 1024 * 1024


class RequestGuard:
    """Per-request learner time zone, body-size limit, and response headers."""

    def __init__(self, app) -> None:
        self.app = app

    @staticmethod
    def _capped(receive):
        """Chunked uploads announce no length, so count them and hang up past the limit."""
        seen = 0

        async def capped():
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            return message if seen <= MAX_BODY else {"type": "http.disconnect"}

        return capped

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        set_zone(headers.get(b"x-timezone", b"").decode("latin-1"))
        path = scope["path"]
        if setup_problems and path.startswith("/api/"):
            detail = "Setup is not finished. " + ". ".join(setup_problems) + ". Then redeploy."
            return await JSONResponse({"detail": detail}, status_code=503)(scope, receive, send)
        if scope["method"] not in ("GET", "HEAD"):
            length = headers.get(b"content-length", b"0")
            if not length.isdigit() or int(length) > MAX_BODY:
                return await JSONResponse({"detail": "That upload is too large."}, status_code=413)(scope, receive, send)
            receive = self._capped(receive)

        async def send_with_headers(message) -> None:
            if message["type"] == "http.response.start":
                extra = {
                    "x-content-type-options": "nosniff",
                    "referrer-policy": "strict-origin-when-cross-origin",
                    "x-frame-options": "DENY",
                    "permissions-policy": "camera=(), microphone=(), geolocation=()",
                }
                if not path.startswith("/docs"):
                    extra["content-security-policy"] = CSP
                if settings.is_production:
                    extra["strict-transport-security"] = "max-age=31536000"
                if path.startswith("/api/"):
                    extra["cache-control"] = "no-store"
                elif path.startswith("/_next/static/"):
                    extra["cache-control"] = "public, max-age=31536000, immutable"
                else:
                    extra["cache-control"] = "no-cache"
                message["headers"] = [*message["headers"], *((key.encode(), value.encode()) for key, value in extra.items())]
            await send(message)

        await self.app(scope, receive, send_with_headers)


app.add_middleware(RequestGuard)


@app.exception_handler(AIError)
async def ai_error(_: Request, exc: AIError) -> JSONResponse:
    return JSONResponse({"detail": str(exc), "code": exc.code}, status_code=429 if exc.code == "user_limit" else 503)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    """One readable sentence instead of a list of error objects."""
    first = exc.errors()[0]
    field = str(first["loc"][-1]).replace("_", " ").capitalize()
    message = re.sub(r"^Value error, ", "", first["msg"])
    return JSONResponse({"detail": message if first["type"] == "value_error" else f"{field}: {message}"}, status_code=422)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    reference = uuid.uuid4().hex[:8]
    log.error("unhandled error ref=%s path=%s", reference, request.url.path, exc_info=exc)
    return JSONResponse({"detail": f"Something went wrong on our side. Reference: {reference}"}, status_code=500)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/ready")
def ready() -> JSONResponse:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database = True
    except Exception:
        log.exception("database check failed")
        database = False
    checks = {"database": database, "redis": cache.ping()}
    return JSONResponse(checks, status_code=200 if all(checks.values()) else 503)


for module in (auth, plans, quizzes, progress, chat):
    app.include_router(module.router)


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
def unknown_api(path: str) -> JSONResponse:
    return JSONResponse({"detail": "Not found."}, status_code=404)


# In production the same server also serves the built website, so there is one service and one address.
if settings.static_dir and Path(settings.static_dir).is_dir():
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="site")
