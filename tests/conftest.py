import os

# Must be set before app.main is imported, so the module-level app does not
# create a healthtrack.db file in the working directory during tests.
os.environ.setdefault("HEALTHTRACK_DATABASE_URL", "sqlite://")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


@pytest.fixture
def app():
    # A fresh in-memory database for every test: no shared state between tests.
    return create_app("sqlite://")


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db(app):
    session = app.state.session_factory()
    try:
        yield session
    finally:
        session.close()
