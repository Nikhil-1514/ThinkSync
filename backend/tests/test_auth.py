from fastapi.testclient import TestClient


def test_health_check(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_login_and_me_flow(client: TestClient, seed_orgs_and_users: dict) -> None:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "doc@clinica.org", "password": "TestPass@123"},
    )
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert data["user"]["email"] == "doc@clinica.org"
    assert data["user"]["active_membership"]["role"] == "clinic_doctor"

    token = data["access_token"]
    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["full_name"] == "Clinic A Doctor"


def test_login_invalid_credentials(
    client: TestClient, seed_orgs_and_users: dict
) -> None:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "doc@clinica.org", "password": "WrongPassword"},
    )
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_protected_route_requires_auth(client: TestClient) -> None:
    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "AUTH_REQUIRED"
