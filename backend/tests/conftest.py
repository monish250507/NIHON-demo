import os, tempfile

_d = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_d}/test.db"
os.environ["OPENROUTER_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient

from app.core.cache import cache
from app.main import app


@pytest.fixture()
def client():
    from sqlmodel import SQLModel
    from app.db import engine
    SQLModel.metadata.drop_all(engine)
    cache.clear()
    with TestClient(app) as c:
        yield c


ANS = dict(level="N5", reason="exam", experience="none", weak_area="listening", daily_minutes=10, style="speaking")


def signup(client, email="a@example.com"):
    r = client.post("/api/auth/register", json={"email": email, "password": "supersecret123", "display_name": "A"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def H(tok):
    return {"Authorization": f"Bearer {tok}"}
