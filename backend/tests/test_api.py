import pytest
from fastapi.testclient import TestClient
from app.main import app
import uuid

client = TestClient(app)

def test_read_health():
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_signup_validation():
    # Attempting to signup with invalid data should fail gracefully
    response = client.post("/api/v1/auth/signup", json={
        "email": "not-an-email",
        "password": "short",
        "full_name": "Test User"
    })
    assert response.status_code == 422 # Pydantic validation error

def test_location_ingest_requires_auth():
    # Accessing secured endpoint without token
    response = client.post("/api/v1/locations/ingest", json={
        "device_id_hash": "abc",
        "latitude": 40.0,
        "longitude": -73.0,
        "accuracy_m": 10.0,
        "timestamp": "2026-01-01T00:00:00Z"
    })
    assert response.status_code == 401
