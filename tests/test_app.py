import pytest
from app import app

@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client

def test_home_page(client):
    assert client.get("/").status_code == 200

def test_get_buses(client):
    response = client.get("/api/buses")
    assert response.status_code == 200
    assert len(response.json) == 3

def test_update_bus(client):
    response = client.put("/api/buses/1", json={"status": "Delayed"})
    assert response.status_code == 200
    assert response.json["status"] == "Delayed"

def test_invalid_bus(client):
    response = client.put("/api/buses/99", json={"status": "Delayed"})
    assert response.status_code == 404
