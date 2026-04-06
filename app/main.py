"""
FinTrack API — Finance Dashboard Backend
=========================================

Entry point for the FastAPI application. Responsibilities:
  - Configure the app with metadata for OpenAPI docs
  - Register all routers
  - Create database tables on startup (via lifespan)
  - Mount request-logging middleware and global exception handlers
"""

import time
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.v1.router import router as api_v1_router
from app.core.config import get_settings
from app.core.logging import get_logger

# Import models explicitly so SQLAlchemy's mapper registry picks them up
# before Base.metadata.create_all() runs in the lifespan handler.
from app.models.user import User               # noqa: F401 — mapper registration
from app.models.record import FinancialRecord  # noqa: F401 — mapper registration
from app.db.session import Base, engine

settings = get_settings()
logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Health response schema — typed so OpenAPI documents the response shape
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: Literal["ok"]
    app: str
    env: str


# ---------------------------------------------------------------------------
# Lifespan — create tables on startup
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s (env=%s)", settings.APP_NAME, settings.APP_ENV)
    if settings.SECRET_KEY == "insecure-default-change-in-production":
        logger.warning(
            "⚠️  SECRET_KEY is set to the insecure default — change this before deploying!"
        )
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables verified/created")
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "A role-based finance dashboard API supporting financial record management, "
        "user administration, and aggregated analytics. Built with FastAPI + SQLAlchemy."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    contact={"name": "FinTrack Engineering"},
    license_info={"name": "MIT"},
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# CORS
# Permissive in development. In production, set ALLOWED_ORIGINS in .env —
# an empty list will silently block all cross-origin requests, so the config
# fails loudly if the env var is missing.
# ---------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.APP_ENV == "development" else settings.ALLOWED_ORIGINS,
    # allow_credentials must be False when allow_origins=["*"] — the Fetch spec forbids
    # Access-Control-Allow-Origin: * together with Access-Control-Allow-Credentials: true.
    # Browsers silently reject credentialed cross-origin requests in this configuration.
    # JWT is sent in the Authorization header, so credentials mode is irrelevant here.
    # In production, allow_credentials can be True once ALLOWED_ORIGINS is a specific list.
    allow_credentials=settings.APP_ENV != "development",
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request logging middleware — logs every request with path, status, and duration
# ---------------------------------------------------------------------------

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "%s %s → %d (%.1fms)",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(api_v1_router)


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return a structured 422 with human-readable field errors."""
    errors = []
    for error in exc.errors():
        field = " → ".join(str(loc) for loc in error["loc"] if loc != "body")
        errors.append({"field": field or "request", "message": error["msg"]})
    logger.warning("Validation error on %s %s: %s", request.method, request.url.path, errors)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Validation failed.", "errors": errors},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Catch-all for unexpected errors — logs with traceback, never exposes internals."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected error occurred. Please try again later."},
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", response_model=HealthResponse, tags=["System"], summary="Health check")
def health() -> HealthResponse:
    return HealthResponse(status="ok", app=settings.APP_NAME, env=settings.APP_ENV)
