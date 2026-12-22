
import pytest
from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


def login_admin(client):
    """Log in using the admin account."""
    response = client.post(
        "/login",
        data={
            "username": "admin",
            "password": "Admin@12345",
            "role": "admin"
        },
        follow_redirects=True
    )

    return response


def test_home_page(client):
    response = client.get("/")

    # Unauthenticated users should be redirected to login.
    assert response.status_code == 302
    assert "/login" in response.location


def test_admin_login(client):
    response = login_admin(client)

    assert response.status_code == 200


def test_get_buses(client):
    login_admin(client)

    response = client.get("/api/buses")

    assert response.status_code == 200
    assert len(response.json) == 25


def test_update_bus(client):
    login_admin(client)

    response = client.put(
        "/api/buses/1",
        json={
            "status": "Delayed",
            "crowd": "Medium"
        }
    )

    assert response.status_code == 200
    assert response.json["status"] == "Delayed"


def test_invalid_bus(client):
    login_admin(client)

    response = client.put(
        "/api/buses/99",
        json={
            "status": "Delayed"
        }
    )

    assert response.status_code == 404


def test_get_routes(client):
    login_admin(client)

    response = client.get("/api/routes")

    assert response.status_code == 200
    assert len(response.json) == 8


def test_health_check(client):
    response = client.get("/health")

    assert response.status_code == 200
