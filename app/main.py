"""FastAPI entry point — wires the routers, static files, and DB lifecycle."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.middleware.gzip import GZipMiddleware

from .config import settings
from .database import close_mongo_connection, connect_to_mongo
from .routers import pages, survey

# Rate-limit the public submission endpoint — protects Mongo from runaway clients.
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.REDIS_URL or "memory://",
    default_limits=["60/minute"],
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await connect_to_mongo()
    try:
        yield
    finally:
        await close_mongo_connection()


app = FastAPI(
    title="COMMERCE Expedition",
    description="Joyful-learning field check-in + facilitator dashboard.",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(GZipMiddleware, minimum_size=500)

# Static assets (logo, css, etc.)
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Routers
app.include_router(pages.router)
app.include_router(survey.router)


@app.get("/healthz", include_in_schema=False)
async def healthz():
    return {"ok": True, "service": "commerce", "version": "1.0.0"}
