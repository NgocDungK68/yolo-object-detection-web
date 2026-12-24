from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import main


class EmptyBoxes:
    def tolist(self):
        return []


class DemoModel:
    def predict(self, frame, **kwargs):
        return [SimpleNamespace(boxes=SimpleNamespace(data=EmptyBoxes()), plot=lambda: frame)]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "load_model", DemoModel)
    with TestClient(main.app) as client:
        yield client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_valid_image(client):
    image = BytesIO()
    Image.new("RGB", (32, 32), "green").save(image, format="JPEG")
    response = client.post(
        "/api/detect/image",
        files={"file": ("test.jpg", image.getvalue(), "image/jpeg")},
        data={"confidence": "0.5"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["media_type"] == "image/jpeg"
    assert data["media_base64"]
    assert data["total"] == 0
    assert data["processing_ms"] >= 0


def test_invalid_image(client, monkeypatch):
    def open_with_optional_plugin(*args, **kwargs):
        raise ModuleNotFoundError("No module named 'pi_heif'")

    monkeypatch.setattr(Image, "open", open_with_optional_plugin)
    response = client.post(
        "/api/detect/image",
        files={"file": ("fake.jpg", b"not a JPEG", "image/jpeg")},
    )
    assert response.status_code == 400
    assert response.json()["detail"]
    assert client.get("/health").status_code == 200


def test_oversized_image(client, monkeypatch):
    monkeypatch.setattr(main, "MAX_BYTES", 1024)
    response = client.post(
        "/api/detect/image",
        files={"file": ("large.jpg", b"x" * 1025, "image/jpeg")},
    )
    assert response.status_code == 413


def test_cors_preflight(client):
    headers = {
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "X-Demo-Preflight",
    }
    allowed = client.options("/api/detect/image", headers=headers)
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == headers["Origin"]

    denied = client.options("/api/detect/image", headers={**headers, "Origin": "https://example.org"})
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers
