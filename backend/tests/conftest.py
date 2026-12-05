import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.main import app
from backend.seed import seed


@pytest.fixture
def client(tmp_path, monkeypatch):
    """A backend client over a freshly seeded temporary database."""
    db_path = tmp_path / "undercover.db"
    seed(db_path)
    monkeypatch.setattr(db, "DB_PATH", db_path)
    with TestClient(app) as test_client:
        yield test_client
