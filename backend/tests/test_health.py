from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_fails_when_the_database_is_down(monkeypatch):
    monkeypatch.setattr("app.main.database_is_reachable", lambda: False)
    response = client.get("/health")
    assert response.status_code == 503
