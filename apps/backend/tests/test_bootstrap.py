from fastapi.testclient import TestClient

from app.main import create_app


def test_api_boots_without_external_services():
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": "smartin-backend"}
        assert "/api/v1/health" in client.get("/openapi.json").json()["paths"]


def test_frontend_cors_preflight():
    with TestClient(create_app()) as client:
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
