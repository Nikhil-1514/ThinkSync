from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Organization,
    OrganizationMembership,
    OrganizationType,
    User,
    UserRole,
)


def _login(client: TestClient, email: str, password: str = "TestPass@123") -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def _setup_multi_hospitals(db_session: Session, seed: dict) -> dict:
    pw = hash_password("TestPass@123")
    hosp_a = seed["hospital"]
    hosp_b = Organization(
        name="Hospital Beta",
        org_type=OrganizationType.HOSPITAL,
        district="Visakhapatnam",
        is_active=True,
    )
    dir_only_hosp = Organization(
        name="Directory Only Facility",
        org_type=OrganizationType.HOSPITAL,
        district="Guntur",
        is_active=True,
    )
    db_session.add_all([hosp_b, dir_only_hosp])
    db_session.flush()

    rev_a = User(email="reva@hospa.org", hashed_password=pw, full_name="Reviewer A")
    rev_b = User(email="revb@hospb.org", hashed_password=pw, full_name="Reviewer B")
    db_session.add_all([rev_a, rev_b])
    db_session.flush()

    db_session.add_all(
        [
            OrganizationMembership(
                user_id=rev_a.id,
                organization_id=hosp_a.id,
                role=UserRole.HOSPITAL_REVIEWER,
            ),
            OrganizationMembership(
                user_id=rev_b.id,
                organization_id=hosp_b.id,
                role=UserRole.HOSPITAL_REVIEWER,
            ),
        ]
    )
    db_session.commit()
    return {"hosp_a": hosp_a, "hosp_b": hosp_b, "dir_only": dir_only_hosp}


def test_multi_hospital_broadcast_acceptance_and_withdrawal(
    client: TestClient, db_session: Session, seed_orgs_and_users: dict
) -> None:
    env = _setup_multi_hospitals(db_session, seed_orgs_and_users)
    clinic_tok = _login(client, "doc@clinica.org")
    hosp_a_tok = _login(client, "reva@hospa.org")
    hosp_b_tok = _login(client, "revb@hospb.org")

    # 1. Broadcast hospitals excludes directory-only facility
    b_hosps = client.get(
        "/api/v1/clinic/broadcast-hospitals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    ).json()
    b_ids = {h["id"] for h in b_hosps}
    assert str(env["hosp_a"].id) in b_ids
    assert str(env["hosp_b"].id) in b_ids
    assert str(env["dir_only"].id) not in b_ids

    # Patient without consent cannot broadcast
    pat_no_consent = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "No Consent",
            "age_years": 40,
            "gender": "male",
            "phone": "+91-9839000501",
            "district": "Visakhapatnam",
            "consent_granted": False,
        },
    ).json()
    assert (
        client.post(
            "/api/v1/clinic/referrals",
            headers={"Authorization": f"Bearer {clinic_tok}"},
            json={
                "patient_id": pat_no_consent["id"],
                "broadcast_to_all": True,
                "requested_department_name": "Cardiology",
                "referral_reason": "Chest pain evaluation",
                "consent_confirmed": True,
            },
        ).status_code
        == 403
    )

    # Patient with consent
    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "Broadcast Patient",
            "age_years": 50,
            "gender": "female",
            "phone": "+91-9839000502",
            "district": "Visakhapatnam",
            "consent_granted": True,
        },
    ).json()

    # 2. Clinic broadcasts ONE referral to all active registered hospitals
    b_res = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat["id"],
            "broadcast_to_all": True,
            "requested_department_name": "Cardiology",
            "referral_reason": "Specialist cardiology evaluation required",
            "urgency": "urgent",
            "consent_confirmed": True,
        },
    )
    assert b_res.status_code == 201
    ref = b_res.json()
    assert ref["is_broadcast"] is True
    assert ref["receiving_hospital_id"] is None
    assert ref["recipient_summary"]["total_notified"] == 2

    # 3. Both Hospital A and Hospital B see the referral in their inbox
    inbox_a = client.get(
        "/api/v1/hospital/referrals?inbox_only=true",
        headers={"Authorization": f"Bearer {hosp_a_tok}"},
    ).json()["items"]
    inbox_b = client.get(
        "/api/v1/hospital/referrals?inbox_only=true",
        headers={"Authorization": f"Bearer {hosp_b_tok}"},
    ).json()["items"]
    assert any(x["id"] == ref["id"] for x in inbox_a)
    assert any(x["id"] == ref["id"] for x in inbox_b)

    # Hospital B opens detail -> recipient becomes 'received', Hospital A requests info
    det_b = client.get(
        f"/api/v1/hospital/referrals/{ref['id']}",
        headers={"Authorization": f"Bearer {hosp_b_tok}"},
    ).json()
    assert det_b["recipient_status"] == "received"

    req_info = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/request-info",
        headers={"Authorization": f"Bearer {hosp_a_tok}"},
        json={"request_message": "Please share ECG summary"},
    )
    assert req_info.status_code == 200
    assert req_info.json()["status"] == "more_info_requested"

    # Clinic responds
    resp = client.post(
        f"/api/v1/clinic/referrals/{ref['id']}/responses",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "response_notes": "ECG shows sinus tachycardia",
            "attached_report_ids": [],
            "attached_test_ids": [],
        },
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "under_review"

    # 4. Hospital A accepts the referral
    acc_a = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/approve",
        headers={"Authorization": f"Bearer {hosp_a_tok}"},
        json={"review_notes": "Bed and specialist slot confirmed"},
    )
    assert acc_a.status_code == 200
    assert acc_a.json()["status"] == "approved"
    assert acc_a.json()["accepted_by_current_hospital"] is True

    # 5. Hospital B cannot accept afterward and cannot schedule appointment
    acc_b = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/approve",
        headers={"Authorization": f"Bearer {hosp_b_tok}"},
        json={"review_notes": "Late acceptance"},
    )
    assert acc_b.status_code == 409

    appt_b = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/appointments",
        headers={"Authorization": f"Bearer {hosp_b_tok}"},
        json={
            "appointment_date": (date.today() + timedelta(days=2)).isoformat(),
            "appointment_time": "10:00",
            "department_name": "Cardiology",
        },
    )
    assert appt_b.status_code == 403

    # 6. Hospital A schedules appointment
    appt_a = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/appointments",
        headers={"Authorization": f"Bearer {hosp_a_tok}"},
        json={
            "appointment_date": (date.today() + timedelta(days=2)).isoformat(),
            "appointment_time": "10:00",
            "department_name": "Cardiology",
        },
    )
    assert appt_a.status_code == 201

    # 7. Clinic sees accepted hospital, withdrawn Hospital B, and appointment
    clinic_det = client.get(
        f"/api/v1/clinic/referrals/{ref['id']}",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    ).json()
    assert clinic_det["recipient_summary"]["accepted_hospital_id"] == str(env["hosp_a"].id)
    assert len(clinic_det["appointments"]) == 1
    statuses_by_hosp = {r["hospital_id"]: r["status"] for r in clinic_det["recipients"]}
    assert statuses_by_hosp[str(env["hosp_a"].id)] == "accepted"
    assert statuses_by_hosp[str(env["hosp_b"].id)] == "withdrawn"

    # Cannot withdraw after acceptance
    assert (
        client.post(
            f"/api/v1/clinic/referrals/{ref['id']}/withdraw",
            headers={"Authorization": f"Bearer {clinic_tok}"},
        ).status_code
        == 409
    )

    # 8. Unaccepted broadcast referral can be withdrawn by clinic
    ref2 = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat["id"],
            "broadcast_to_all": True,
            "requested_department_name": "General Medicine",
            "referral_reason": "Second broadcast to test withdrawal",
            "consent_confirmed": True,
        },
    ).json()
    w_res = client.post(
        f"/api/v1/clinic/referrals/{ref2['id']}/withdraw",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    )
    assert w_res.status_code == 200
    assert w_res.json()["status"] == "withdrawn"
