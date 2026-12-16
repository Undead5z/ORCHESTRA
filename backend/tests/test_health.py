from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_endpoint_returns_application_identity() -> None:
    app = create_app(Settings(app_name="ORCHESTRA", app_version="0.1.0", openrouter_api_key=None))
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "ORCHESTRA", "version": "0.1.0"}


def test_llm_health_reports_missing_key_without_network_request() -> None:
    app = create_app(Settings(llm_provider="openrouter", openrouter_api_key=None))
    with TestClient(app) as client:
        response = client.get("/api/health/llm")

    assert response.status_code == 200
    assert response.json()["status"] == "missing_api_key"
    assert response.json()["configured"] is False
    assert response.json()["verified"] is False


def test_openapi_uses_configured_version() -> None:
    app = create_app(Settings(app_version="0.1.0"))
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["version"] == "0.1.0"
