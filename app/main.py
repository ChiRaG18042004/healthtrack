import os

from fastapi import FastAPI

from app.database import Base, build_engine, build_session_factory
from app.routes import router

DEFAULT_DATABASE_URL = "sqlite:///./healthtrack.db"


def create_app(database_url: str | None = None) -> FastAPI:
    database_url = database_url or os.getenv("HEALTHTRACK_DATABASE_URL", DEFAULT_DATABASE_URL)

    app = FastAPI(title="HealthTrack API", version="1.0.0")

    engine = build_engine(database_url)
    Base.metadata.create_all(engine)
    app.state.engine = engine
    app.state.session_factory = build_session_factory(engine)

    app.include_router(router)

    @app.get("/api/health", tags=["meta"])
    def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()