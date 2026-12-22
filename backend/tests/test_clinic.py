from io import BytesIO
from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import (
    Department,
    OrganizationMembership,
    Referral,
    ReferralStatus,
    ReferralStatusHistory,
    User,
    UserRole,
)


def _login(client: TestClient, email: str, password: str = "TestPass@123") -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def _add_clinic_b_doctor(db_session: Session, seed: Dict) -> str:
    clinic_b = seed["clinic_b"]
    user = User(
        email="doc@clinicb.org",
        hashed_password=hash_password("TestPass@123"),
        full_name="Clinic B Doctor",
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(
        OrganizationMembership(
            user_id=user.id,
            organization_id=clinic_b.id,
            role=UserRole.CLINIC_DOCTOR,
        )
    )
    db_session.commit()
    return "doc@clinicb.org"


def test_patient_registration_duplicate_and_isolation(
    client: TestClient, db_session: Session, seed_orgs_and_users: dict
) -> None:
    clinic_a_token = _login(client, "doc@clinica.org")
    clinic_b_email = _add_clinic_b_doctor(db_session, seed_orgs_and_users)
    clinic_b_token = _login(client, clinic_b_email)

    payload = {
        "full_name": "Sunita Devi",
        "age_years": 35,
        "gender": "female",
        "phone": "+91-9839000111",
        "district": "Varanasi",
        "village": "Rampur",
        "consent_granted": True,
    }
    res = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json=payload,
    )
    assert res.status_code == 201
    patient = res.json()
    assert patient["patient_code"].startswith("PAT-")
    patient_id = patient["id"]

    # Duplicate name + phone in same clinic is rejected
    dup = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json=payload,
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_PATIENT"

    # Clinic B cannot read Clinic A's patient (IDOR protection)
    idor = client.get(
        f"/api/v1/clinic/patients/{patient_id}",
        headers={"Authorization": f"Bearer {clinic_b_token}"},
    )
    assert idor.status_code == 404

    # Search & pagination in Clinic A
    search_res = client.get(
        "/api/v1/clinic/patients?search=Sunita&page=1&page_size=10",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
    )
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1


def test_diagnostics_upload_validation_and_standardization(
    client: TestClient,
    db_session: Session,
    seed_orgs_and_users: dict,
    tmp_path: Path,
    monkeypatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path)

    clinic_a_token = _login(client, "doc@clinica.org")
    clinic_b_email = _add_clinic_b_doctor(db_session, seed_orgs_and_users)
    clinic_b_token = _login(client, clinic_b_email)
    hospital_token = _login(client, "admin@hospital.org")

    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "full_name": "Rohan Singh",
            "age_years": 42,
            "gender": "male",
            "phone": "+91-9839000222",
            "district": "Varanasi",
            "consent_granted": True,
        },
    ).json()
    pat_id = pat["id"]

    # Reject invalid file type
    bad_upload = client.post(
        f"/api/v1/clinic/patients/{pat_id}/reports",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        data={"title": "Invalid Script"},
        files={"file": ("malware.exe", BytesIO(b"MZ"), "application/x-msdownload")},
    )
    assert bad_upload.status_code == 400
    assert bad_upload.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

    # Accept valid PDF report
    ok_upload = client.post(
        f"/api/v1/clinic/patients/{pat_id}/reports",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        data={"title": "CBC Lab Report", "diagnostic_centre": "City Lab"},
        files={"file": ("cbc.pdf", BytesIO(b"%PDF-1.4 sample"), "application/pdf")},
    )
    assert ok_upload.status_code == 201
    report_id = ok_upload.json()["id"]

    # Clinic A can download
    dl_ok = client.get(
        f"/api/v1/clinic/reports/{report_id}/download",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
    )
    assert dl_ok.status_code == 200

    # Clinic B cannot download (IDOR)
    dl_other = client.get(
        f"/api/v1/clinic/reports/{report_id}/download",
        headers={"Authorization": f"Bearer {clinic_b_token}"},
    )
    assert dl_other.status_code == 404

    # Hospital user cannot access clinic endpoint
    dl_hosp = client.get(
        f"/api/v1/clinic/reports/{report_id}/download",
        headers={"Authorization": f"Bearer {hospital_token}"},
    )
    assert dl_hosp.status_code == 403

    # Manual test standardization (known + unknown)
    diag_res = client.post(
        f"/api/v1/clinic/patients/{pat_id}/diagnostics",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "tests": [
                {
                    "raw_test_name": "Hb",
                    "result_value": "10.2",
                    "unit": "g/dL",
                    "report_id": report_id,
                },
                {
                    "raw_test_name": "Custom Marker X",
                    "result_value": "Positive",
                },
            ]
        },
    )
    assert diag_res.status_code == 201
    tests = diag_res.json()
    assert tests[0]["standardized_name"] == "Hemoglobin"
    assert tests[0]["standardized_code"] == "HB"
    assert tests[1]["standardized_name"] == "Custom Marker X"


def test_referral_consent_isolation_and_more_info_response(
    client: TestClient, db_session: Session, seed_orgs_and_users: dict
) -> None:
    clinic_a_token = _login(client, "doc@clinica.org")
    clinic_b_email = _add_clinic_b_doctor(db_session, seed_orgs_and_users)
    clinic_b_token = _login(client, clinic_b_email)
    hospital = seed_orgs_and_users["hospital"]

    dept = Department(hospital_id=hospital.id, name="Cardiology", specialty_code="CARD")
    db_session.add(dept)
    db_session.commit()

    # Patient WITHOUT consent
    pat_no_consent = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "full_name": "No Consent Patient",
            "age_years": 50,
            "gender": "male",
            "phone": "+91-9839000333",
            "district": "Varanasi",
            "consent_granted": False,
        },
    ).json()

    blocked_ref = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "patient_id": pat_no_consent["id"],
            "receiving_hospital_id": str(hospital.id),
            "department_id": str(dept.id),
            "requested_department_name": "Cardiology",
            "referral_reason": "Chest pain evaluation",
            "urgency": "urgent",
            "consent_confirmed": True,
        },
    )
    assert blocked_ref.status_code == 403
    assert blocked_ref.json()["error"]["code"] == "PATIENT_CONSENT_MISSING"

    # Grant consent and submit referral
    client.post(
        f"/api/v1/clinic/patients/{pat_no_consent['id']}/consents",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={"consent_type": "diagnostic_sharing", "granted": True},
    )
    client.post(
        f"/api/v1/clinic/patients/{pat_no_consent['id']}/consents",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={"consent_type": "referral_coordination", "granted": True},
    )

    ref_res = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "patient_id": pat_no_consent["id"],
            "receiving_hospital_id": str(hospital.id),
            "department_id": str(dept.id),
            "requested_department_name": "Cardiology",
            "referral_reason": "Chest pain evaluation",
            "urgency": "urgent",
            "consent_confirmed": True,
        },
    )
    assert ref_res.status_code == 201
    ref_id = ref_res.json()["id"]
    assert ref_res.json()["status"] == "submitted"

    # Clinic B cannot view Clinic A's referral
    other_ref = client.get(
        f"/api/v1/clinic/referrals/{ref_id}",
        headers={"Authorization": f"Bearer {clinic_b_token}"},
    )
    assert other_ref.status_code == 404

    # Simulate hospital setting status to MORE_INFO_REQUESTED
    import uuid
    ref_obj = db_session.get(Referral, uuid.UUID(ref_id))
    assert ref_obj is not None
    ref_obj.status = ReferralStatus.MORE_INFO_REQUESTED
    db_session.add(
        ReferralStatusHistory(
            referral_id=ref_obj.id,
            from_status=ReferralStatus.SUBMITTED,
            to_status=ReferralStatus.MORE_INFO_REQUESTED,
            changed_by_user_id=seed_orgs_and_users["hospital_admin"].id,
            notes="Please attach baseline ECG findings.",
        )
    )
    db_session.commit()

    # Clinic responds to more-info request
    resp = client.post(
        f"/api/v1/clinic/referrals/{ref_id}/responses",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "response_notes": "Baseline ECG shows sinus tachycardia at 112 bpm.",
            "attached_report_ids": [],
            "attached_test_ids": [],
        },
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "under_review"
    assert len(resp.json()["status_history"]) == 3

    # Dashboard reflects live DB counts
    dash = client.get(
        "/api/v1/clinic/dashboard",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
    )
    assert dash.status_code == 200
    assert dash.json()["total_patients"] == 1
    assert dash.json()["total_referrals"] == 1


def test_phase25_consent_history_comparison_draft_and_notifications(
    client: TestClient,
    db_session: Session,
    seed_orgs_and_users: dict,
    tmp_path: Path,
    monkeypatch,
) -> None:
    from app.models import Notification

    settings = get_settings()
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path)

    clinic_a_token = _login(client, "doc@clinica.org")
    hospital = seed_orgs_and_users["hospital"]

    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "full_name": "Meena Kumari",
            "age_years": 38,
            "gender": "female",
            "phone": "+91-9839000555",
            "district": "Varanasi",
            "consent_granted": True,
        },
    ).json()
    pat_id = pat["id"]

    # Revoke then re-grant consent -> preserves immutable history (2 + 1 + 1 = 4 events)
    client.post(
        f"/api/v1/clinic/patients/{pat_id}/consents",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={"consent_type": "diagnostic_sharing", "granted": False, "notes": "Paused"},
    )
    client.post(
        f"/api/v1/clinic/patients/{pat_id}/consents",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={"consent_type": "diagnostic_sharing", "granted": True, "notes": "Re-granted"},
    )
    detail = client.get(
        f"/api/v1/clinic/patients/{pat_id}",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
    ).json()
    assert len(detail["consents"]) == 4
    assert detail["current_consents"]["diagnostic_sharing"] is True

    # Duplicate report upload triggers warning & verification status works
    r1 = client.post(
        f"/api/v1/clinic/patients/{pat_id}/reports",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        data={"title": "First Upload", "report_reference_number": "LAB-101"},
        files={"file": ("lab.pdf", BytesIO(b"%PDF-1.4 identical-bytes"), "application/pdf")},
    )
    assert r1.status_code == 201
    assert r1.json()["duplicate_warning"] is None
    r2 = client.post(
        f"/api/v1/clinic/patients/{pat_id}/reports",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        data={"title": "Second Upload"},
        files={"file": ("lab2.pdf", BytesIO(b"%PDF-1.4 identical-bytes"), "application/pdf")},
    )
    assert r2.status_code == 201
    assert r2.json()["duplicate_warning"] is not None

    ver = client.patch(
        f"/api/v1/clinic/reports/{r1.json()['id']}/verification",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={"status": "verified"},
    )
    assert ver.status_code == 200
    assert ver.json()["extraction_status"] == "verified"

    # Diagnostic comparison view (2 Hemoglobin entries)
    client.post(
        f"/api/v1/clinic/patients/{pat_id}/diagnostics",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "tests": [
                {"raw_test_name": "Hb", "result_value": "9.1", "unit": "g/dL", "test_date": "2026-12-01"},
                {"raw_test_name": "Hemoglobin", "result_value": "10.5", "unit": "g/dL", "test_date": "2026-12-20"},
            ]
        },
    )
    diag = client.get(
        f"/api/v1/clinic/patients/{pat_id}/diagnostics",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
    ).json()
    assert len(diag["comparisons"]) == 1
    assert diag["comparisons"][0]["standardized_name"] == "Hemoglobin"
    assert diag["comparisons"][0]["latest"]["result_value"] == "10.5"
    assert diag["comparisons"][0]["previous"]["result_value"] == "9.1"

    # Draft referral creation -> edit & submit
    draft = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "patient_id": pat_id,
            "receiving_hospital_id": str(hospital.id),
            "urgency": "routine",
            "is_draft": True,
        },
    )
    assert draft.status_code == 201
    assert draft.json()["status"] == "draft"

    submitted = client.patch(
        f"/api/v1/clinic/referrals/{draft.json()['id']}",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
        json={
            "requested_department_name": "General Medicine",
            "referral_reason": "Persistent anemia needing specialist evaluation",
            "consent_confirmed": True,
            "submit": True,
        },
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "submitted"
    assert len(submitted.json()["status_history"]) == 2

    # Notifications list & mark read
    notif = Notification(
        user_id=seed_orgs_and_users["clinic_doctor"].id,
        organization_id=seed_orgs_and_users["clinic_a"].id,
        title="Test Notification",
        message="Referral update",
        category="referral_update",
    )
    db_session.add(notif)
    db_session.commit()

    n_list = client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
    )
    assert n_list.status_code == 200
    assert n_list.json()["unread_count"] == 1
    n_id = n_list.json()["items"][0]["id"]

    mark = client.patch(
        f"/api/v1/notifications/{n_id}/read",
        headers={"Authorization": f"Bearer {clinic_a_token}"},
    )
    assert mark.status_code == 200
    assert mark.json()["is_read"] is True
