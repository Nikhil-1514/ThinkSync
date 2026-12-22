from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str = "TestPass@123") -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_org_isolation_blocks_other_org_details(
    client: TestClient, seed_orgs_and_users: dict
) -> None:
    token = _login(client, "admin@clinica.org")
    clinic_b_id = str(seed_orgs_and_users["clinic_b"].id)

    res = client.get(
        f"/api/v1/organizations/{clinic_b_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "ORG_ISOLATION_VIOLATION"


def test_clinic_doctor_cannot_manage_memberships(
    client: TestClient, seed_orgs_and_users: dict
) -> None:
    token = _login(client, "doc@clinica.org")
    clinic_a_id = str(seed_orgs_and_users["clinic_a"].id)

    res = client.get(
        f"/api/v1/organizations/{clinic_a_id}/memberships",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "INSUFFICIENT_ROLE"


def test_clinic_admin_can_add_member_and_rejects_hospital_role(
    client: TestClient, seed_orgs_and_users: dict
) -> None:
    token = _login(client, "admin@clinica.org")
    clinic_a_id = str(seed_orgs_and_users["clinic_a"].id)

    # Rejects hospital role in clinic org
    bad_res = client.post(
        f"/api/v1/organizations/{clinic_a_id}/memberships",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "staff@clinica.org",
            "full_name": "Clinic Staff",
            "password": "Password@123",
            "role": "hospital_reviewer",
        },
    )
    assert bad_res.status_code == 400
    assert bad_res.json()["error"]["code"] == "INVALID_ROLE_FOR_ORG"

    # Accepts valid clinic_staff role
    ok_res = client.post(
        f"/api/v1/organizations/{clinic_a_id}/memberships",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "staff@clinica.org",
            "full_name": "Clinic Staff",
            "password": "Password@123",
            "role": "clinic_staff",
        },
    )
    assert ok_res.status_code == 201
    assert ok_res.json()["role"] == "clinic_staff"
