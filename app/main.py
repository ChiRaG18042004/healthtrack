"""Application factory and entry point.

Run locally with:  uvicorn app.main:app --reload
"""

import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.database import Base, build_engine, build_session_factory
from app.routes import router
from app.schemas import ErrorDetail, ErrorResponse

logger = logging.getLogger("healthtrack")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
DEFAULT_DATABASE_URL = "sqlite:///./healthtrack.db"


def _field_name(loc: tuple) -> str:
    # loc looks like ("body", "severity") or ("path", "patient_id").
    parts = [str(p) for p in loc if p not in ("body", "query", "path")]
    return ".".join(parts) or "request"


FIELD_LABELS = {
    "patient_id": "Patient ID",
    "description": "Description",
    "severity": "Severity",
    "timestamp": "Timestamp",
    "days": "Days",
}


def _friendly_message(error: dict) -> str:
    field = _field_name(error.get("loc", ()))
    label = FIELD_LABELS.get(field, field)
    kind = error.get("type", "")
    ctx = error.get("ctx", {})
    if kind == "json_invalid":
        return "Request body is not valid JSON."
    if kind == "missing":
        return f"{label} is required."
    if field == "severity" and kind in ("greater_than_equal", "less_than_equal"):
        return "Severity must be between 1 and 10."
    if field == "severity" and kind.startswith("int"):
        return "Severity must be a whole number between 1 and 10."
    if field == "patient_id" and kind == "string_pattern_mismatch":
        return "Patient ID must be 1-64 characters: letters, digits, '-' or '_'."
    if kind == "string_too_long":
        return f"{label} must be at most {ctx.get('max_length')} characters."
    if kind == "extra_forbidden":
        return f"Unknown field '{field}'."
    if kind == "value_error":
        # Message raised by our own validators, minus Pydantic's prefix.
        return str(ctx.get("error", error.get("msg", "Invalid value.")))
    return error.get("msg", "Invalid value.")


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        ErrorDetail(
            field="body" if e.get("type") == "json_invalid" else _field_name(e.get("loc", ())),
            message=_friendly_message(e),
        )
        for e in exc.errors()
    ]
    body = ErrorResponse(
        message=errors[0].message if len(errors) == 1 else "Some fields are invalid.",
        errors=errors,
    )
    return JSONResponse(status_code=422, content=body.model_dump())


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Log the details server-side; never leak a stack trace to the client.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    body = ErrorResponse(message="Something went wrong on our side. Please try again.")
    return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content=body.model_dump())


def create_app(database_url: str | None = None) -> FastAPI:
    database_url = database_url or os.getenv("HEALTHTRACK_DATABASE_URL", DEFAULT_DATABASE_URL)

    app = FastAPI(
        title="HealthTrack API",
        description="Log patient symptoms and view severity trends.",
        version="1.0.0",
    )

    engine = build_engine(database_url)
    Base.metadata.create_all(engine)
    app.state.engine = engine
    app.state.session_factory = build_session_factory(engine)

    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
    app.include_router(router)

    @app.get("/api/health", tags=["meta"], summary="Liveness check")
    def health() -> dict:
        return {"status": "ok"}

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
