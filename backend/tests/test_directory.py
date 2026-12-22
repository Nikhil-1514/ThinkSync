from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    Department,
    DiagnosticCentre,
    HospitalDoctor,
)


def _login(client: TestClient, email: str, password: str = "TestPass@123") -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_directory_apis_and_diagnostic_centre_integration(
    client: TestClient,
    db_session: Session,
    seed_orgs_and_users: dict,
    tmp_path: Path,
    monkeypatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path)

    hospital = seed_orgs_and_users["hospital"]
    hospital.district = "Visakhapatnam"
    hospital.mandal = "Visakhapatnam Urban"
    hospital.facility_type = "Government Hospital"

    dept = Department(hospital_id=hospital.id, name="Cardiology", specialty_code="CARD")
    db_session.add(dept)
    db_session.flush()

    doc = HospitalDoctor(
        hospital_id=hospital.id,
        department_id=dept.id,
        full_name="Dr. Padmavathi Devi (Demo)",
        specialization="Cardiology",
        district="Visakhapatnam",
    )
    dc = DiagnosticCentre(
        centre_code="AP-DC-TEST-01",
        name="King George Hospital Diagnostic Department",
        centre_type="Hospital-based",
        district="Visakhapatnam",
        mandal="Visakhapatnam Urban",
        location="Maharanipeta",
    )
    db_session.add_all([doc, dc])
    db_session.commit()

    clinic_tok = _login(client, "doc@clinica.org")
    hosp_tok = _login(client, "admin@hospital.org")

    # 1. Directory hospital search & district filter
    h_res = client.get(
        "/api/v1/directory/hospitals?district=Visakhapatnam",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    )
    assert h_res.status_code == 200
    assert len(h_res.json()) == 1
    assert h_res.json()[0]["facility_type"] == "Government Hospital"

    # 2. Departments & doctors filtered by hospital and department
    d_res = client.get(
        f"/api/v1/directory/hospitals/{hospital.id}/departments",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    )
    assert d_res.status_code == 200
    assert d_res.json()[0]["name"] == "Cardiology"

    doc_res = client.get(
        f"/api/v1/directory/doctors?hospital_id={hospital.id}&department_id={dept.id}",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    )
    assert doc_res.status_code == 200
    assert doc_res.json()[0]["full_name"] == "Dr. Padmavathi Devi (Demo)"

    # 3. Diagnostic centre search & detail
    dc_res = client.get(
        "/api/v1/directory/diagnostic-centres?search=King George",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    )
    assert dc_res.status_code == 200
    assert len(dc_res.json()) == 1
    dc_id = dc_res.json()[0]["id"]

    dc_detail = client.get(
        f"/api/v1/directory/diagnostic-centres/{dc_id}",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    )
    assert dc_detail.status_code == 200

    # 4. Clinic registers patient, uploads report with diagnostic_centre_id, and manual test with "Other / Not Listed"
    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "Venkatesh Rao",
            "age_years": 45,
            "gender": "male",
            "phone": "+91-9000111222",
            "district": "Visakhapatnam",
            "consent_granted": True,
        },
    ).json()
    pat_id = pat["id"]

    rep = client.post(
        f"/api/v1/clinic/patients/{pat_id}/reports",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        data={"title": "Cardiac Panel", "diagnostic_centre_id": dc_id},
        files={"file": ("cardiac.pdf", BytesIO(b"%PDF-1.4 cardiac"), "application/pdf")},
    )
    assert rep.status_code == 201
    assert rep.json()["diagnostic_centre_id"] == dc_id
    assert "King George Hospital Diagnostic Department" in rep.json()["diagnostic_centre"]

    test_res = client.post(
        f"/api/v1/clinic/patients/{pat_id}/diagnostics",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "tests": [
                {
                    "raw_test_name": "FBS",
                    "result_value": "132",
                    "unit": "mg/dL",
                    "diagnostic_centre": "Sri Sai Diagnostics (Anakapalli)",
                }
            ]
        },
    )
    assert test_res.status_code == 201
    assert test_res.json()[0]["diagnostic_centre_id"] is None
    assert test_res.json()[0]["diagnostic_centre"] == "Sri Sai Diagnostics (Anakapalli)"

    # 5. Referral carries diagnostic centre info to hospital reviewer
    ref = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat_id,
            "receiving_hospital_id": str(hospital.id),
            "department_id": str(dept.id),
            "requested_department_name": "Cardiology",
            "referral_reason": "Evaluation of chest discomfort",
            "attached_report_ids": [rep.json()["id"]],
            "attached_test_ids": [test_res.json()[0]["id"]],
            "consent_confirmed": True,
        },
    ).json()

    hosp_ref = client.get(
        f"/api/v1/hospital/referrals/{ref['id']}",
        headers={"Authorization": f"Bearer {hosp_tok}"},
    )
    assert hosp_ref.status_code == 200
    assert (
        "King George Hospital Diagnostic Department"
        in hosp_ref.json()["attached_reports"][0]["diagnostic_centre"]
    )
    assert (
        hosp_ref.json()["attached_tests"][0]["diagnostic_centre"]
        == "Sri Sai Diagnostics (Anakapalli)"
    )
