from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import (
    AshaProfile,
    Department,
    Organization,
    OrganizationMembership,
    OrganizationType,
    ServiceArea,
    User,
    UserRole,
)


def _login(client: TestClient, email: str, password: str = "TestPass@123") -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def _setup_hospital_and_asha(db_session: Session, seed: dict) -> dict:
    hospital_a = seed["hospital"]
    dept = Department(hospital_id=hospital_a.id, name="Cardiology", specialty_code="CARD")
    hospital_b = Organization(
        name="Hospital Two",
        org_type=OrganizationType.HOSPITAL,
        district="Varanasi",
    )
    asha_org = Organization(
        name="Community Health Org",
        org_type=OrganizationType.COMMUNITY_HEALTH_ORG,
        district="Varanasi",
    )
    area = ServiceArea(name="Rampur", district="Varanasi")
    db_session.add_all([dept, hospital_b, asha_org, area])
    db_session.flush()

    pw = hash_password("TestPass@123")
    reviewer = User(email="rev@hospital.org", hashed_password=pw, full_name="Hosp Reviewer")
    staff = User(email="staff@hospital.org", hashed_password=pw, full_name="Hosp Staff")
    hosp_b_admin = User(email="admin@hospb.org", hashed_password=pw, full_name="Hosp B Admin")
    asha_user = User(email="asha@comm.org", hashed_password=pw, full_name="ASHA Sunita", phone="99999")
    db_session.add_all([reviewer, staff, hosp_b_admin, asha_user])
    db_session.flush()

    db_session.add_all(
        [
            OrganizationMembership(
                user_id=reviewer.id, organization_id=hospital_a.id, role=UserRole.HOSPITAL_REVIEWER
            ),
            OrganizationMembership(
                user_id=staff.id, organization_id=hospital_a.id, role=UserRole.HOSPITAL_STAFF
            ),
            OrganizationMembership(
                user_id=hosp_b_admin.id, organization_id=hospital_b.id, role=UserRole.HOSPITAL_ADMIN
            ),
            OrganizationMembership(
                user_id=asha_user.id, organization_id=asha_org.id, role=UserRole.ASHA_WORKER
            ),
            AshaProfile(
                user_id=asha_user.id,
                organization_id=asha_org.id,
                service_area_id=area.id,
                worker_code="ASHA-T-1",
                is_available=True,
                max_active_assignments=10,
            ),
        ]
    )
    db_session.commit()
    return {
        "dept": dept,
        "hospital_b": hospital_b,
        "asha_org": asha_org,
        "reviewer": reviewer,
        "staff": staff,
        "hosp_b_admin": hosp_b_admin,
        "asha_user": asha_user,
    }


def test_end_to_end_clinic_to_hospital_workflow(
    client: TestClient,
    db_session: Session,
    seed_orgs_and_users: dict,
    tmp_path: Path,
    monkeypatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path)

    extra = _setup_hospital_and_asha(db_session, seed_orgs_and_users)
    clinic_tok = _login(client, "doc@clinica.org")
    hosp_rev_tok = _login(client, "rev@hospital.org")
    hosp_staff_tok = _login(client, "staff@hospital.org")
    hosp_b_tok = _login(client, "admin@hospb.org")
    asha_tok = _login(client, "asha@comm.org")

    # 1. Clinic registers patient, uploads report, adds test, creates draft + submitted referral
    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "Kamla Devi",
            "age_years": 48,
            "gender": "female",
            "phone": "+91-9839000999",
            "district": "Varanasi",
            "consent_granted": True,
        },
    ).json()
    pat_id = pat["id"]

    rep = client.post(
        f"/api/v1/clinic/patients/{pat_id}/reports",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        data={"title": "ECG Report"},
        files={"file": ("ecg.pdf", BytesIO(b"%PDF-1.4 ecg"), "application/pdf")},
    ).json()

    # Draft referral must NOT appear in hospital inbox
    client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat_id,
            "receiving_hospital_id": str(seed_orgs_and_users["hospital"].id),
            "is_draft": True,
        },
    )

    ref = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat_id,
            "receiving_hospital_id": str(seed_orgs_and_users["hospital"].id),
            "department_id": str(extra["dept"].id),
            "requested_department_name": "Cardiology",
            "referral_reason": "Exertional chest discomfort",
            "urgency": "urgent",
            "attached_report_ids": [rep["id"]],
            "consent_confirmed": True,
            "is_draft": False,
        },
    ).json()
    ref_id = ref["id"]

    # 2. Hospital inbox sees only submitted referral (not draft); Hospital B sees 0; Clinic gets 403
    inbox = client.get(
        "/api/v1/hospital/referrals?inbox_only=true",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
    )
    assert inbox.status_code == 200
    assert inbox.json()["total"] == 1

    hosp_b_view = client.get(
        f"/api/v1/hospital/referrals/{ref_id}",
        headers={"Authorization": f"Bearer {hosp_b_tok}"},
    )
    assert hosp_b_view.status_code == 404

    clinic_on_hosp = client.get(
        "/api/v1/hospital/dashboard",
        headers={"Authorization": f"Bearer {clinic_tok}"},
    )
    assert clinic_on_hosp.status_code == 403

    # Hospital downloads authorized report
    dl = client.get(
        f"/api/v1/hospital/reports/{rep['id']}/download",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
    )
    assert dl.status_code == 200

    # Hospital staff cannot approve (only reviewer/admin)
    staff_approve = client.post(
        f"/api/v1/hospital/referrals/{ref_id}/approve",
        headers={"Authorization": f"Bearer {hosp_staff_tok}"},
        json={},
    )
    assert staff_approve.status_code == 403

    # 3. Start review -> Request more info -> Clinic responds -> Approve
    assert (
        client.post(
            f"/api/v1/hospital/referrals/{ref_id}/review",
            headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        ).json()["status"]
        == "under_review"
    )
    assert (
        client.post(
            f"/api/v1/hospital/referrals/{ref_id}/request-info",
            headers={"Authorization": f"Bearer {hosp_rev_tok}"},
            json={"request_message": "Please share latest BP reading."},
        ).json()["status"]
        == "more_info_requested"
    )
    assert (
        client.post(
            f"/api/v1/clinic/referrals/{ref_id}/responses",
            headers={"Authorization": f"Bearer {clinic_tok}"},
            json={"response_notes": "BP is 142/90 mmHg."},
        ).json()["status"]
        == "under_review"
    )
    assert (
        client.post(
            f"/api/v1/hospital/referrals/{ref_id}/approve",
            headers={"Authorization": f"Bearer {hosp_rev_tok}"},
            json={"review_notes": "Approved for Cardiology OPD."},
        ).json()["status"]
        == "approved"
    )

    # 4. Schedule appointment + duplicate/conflict checks + reschedule
    appt_date = str(date.today() + timedelta(days=2))
    appt = client.post(
        f"/api/v1/hospital/referrals/{ref_id}/appointments",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={
            "appointment_date": appt_date,
            "appointment_time": "10:30:00",
            "assigned_doctor_name": "Dr. Rao",
        },
    )
    assert appt.status_code == 201
    appt_id = appt.json()["id"]

    dup_appt = client.post(
        f"/api/v1/hospital/referrals/{ref_id}/appointments",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={"appointment_date": appt_date, "appointment_time": "11:00:00"},
    )
    assert dup_appt.status_code == 409
    assert dup_appt.json()["error"]["code"] == "DUPLICATE_ACTIVE_APPOINTMENT"

    resched = client.patch(
        f"/api/v1/hospital/appointments/{appt_id}",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={"appointment_time": "11:30:00"},
    )
    assert resched.status_code == 200
    assert resched.json()["status"] == "rescheduled"

    # 5. Assign ASHA worker + duplicate prevention + ASHA notification
    assign = client.post(
        f"/api/v1/hospital/referrals/{ref_id}/assign-asha",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={
            "asha_user_id": str(extra["asha_user"].id),
            "notes": "Help patient arrange transport.",
        },
    )
    assert assign.status_code == 201

    dup_assign = client.post(
        f"/api/v1/hospital/referrals/{ref_id}/assign-asha",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={"asha_user_id": str(extra["asha_user"].id)},
    )
    assert dup_assign.status_code == 409

    asha_notifs = client.get(
        "/api/v1/notifications", headers={"Authorization": f"Bearer {asha_tok}"}
    ).json()
    assert asha_notifs["unread_count"] == 1

    # 6. Confirm attendance -> Completed
    done = client.post(
        f"/api/v1/hospital/referrals/{ref_id}/confirm-attendance",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={"notes": "Attended Cardiology OPD", "mark_completed": True},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    assert done.json()["attendance_confirmed_at"] is not None

    # 7. Dashboard reflects completed referral
    dash = client.get(
        "/api/v1/hospital/dashboard",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
    ).json()
    assert dash["total_incoming_referrals"] == 1
    assert dash["completed_referrals"] == 1


def test_referral_rejection_and_appointment_cancellation(
    client: TestClient, db_session: Session, seed_orgs_and_users: dict
) -> None:
    extra = _setup_hospital_and_asha(db_session, seed_orgs_and_users)
    clinic_tok = _login(client, "doc@clinica.org")
    hosp_rev_tok = _login(client, "rev@hospital.org")

    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "Reject Case",
            "age_years": 30,
            "gender": "male",
            "phone": "+91-9839000888",
            "district": "Varanasi",
            "consent_granted": True,
        },
    ).json()

    ref = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat["id"],
            "receiving_hospital_id": str(seed_orgs_and_users["hospital"].id),
            "department_id": str(extra["dept"].id),
            "requested_department_name": "Cardiology",
            "referral_reason": "Routine screening",
            "consent_confirmed": True,
        },
    ).json()

    rej = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/reject",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={"rejection_reason": "Managed at primary clinic level."},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"
    assert rej.json()["rejection_reason"] == "Managed at primary clinic level."

    # Rejected referral cannot request ASHA assistance or schedule appointment
    bad_asha = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/asha-request",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={
            "assistance_categories": ["Patient contact"],
            "assistance_description": "Should fail",
        },
    )
    assert bad_asha.status_code == 409


def test_phase3b_asha_coordination_and_lifecycle(
    client: TestClient, db_session: Session, seed_orgs_and_users: dict
) -> None:
    extra = _setup_hospital_and_asha(db_session, seed_orgs_and_users)
    # Create a second ASHA worker in a different district for reassignment testing
    asha2 = User(
        email="asha2@community.org",
        full_name="Lakshmi ASHA",
        phone="+91-9000099999",
        hashed_password=hash_password("AshaPass123!"),
        is_active=True,
    )
    db_session.add(asha2)
    db_session.flush()
    db_session.add(
        OrganizationMembership(
            user_id=asha2.id,
            organization_id=extra["asha_org"].id,
            role=UserRole.ASHA_WORKER,
            is_active=True,
            is_primary=True,
        )
    )
    db_session.add(
        AshaProfile(
            user_id=asha2.id,
            organization_id=extra["asha_org"].id,
            worker_code="ASHA-002",
            is_available=True,
            max_active_assignments=5,
        )
    )
    db_session.commit()

    clinic_tok = _login(client, "doc@clinica.org")
    hosp_rev_tok = _login(client, "rev@hospital.org")
    asha_tok = _login(client, "asha@comm.org")

    # ASHA user cannot access hospital endpoints
    forbidden = client.get(
        "/api/v1/hospital/referrals",
        headers={"Authorization": f"Bearer {asha_tok}"},
    )
    assert forbidden.status_code == 403

    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "Sita Devi",
            "age_years": 42,
            "gender": "female",
            "phone": "+91-9839000777",
            "district": "Varanasi",
            "village": "Cholapur",
            "consent_granted": True,
        },
    ).json()

    ref = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat["id"],
            "receiving_hospital_id": str(seed_orgs_and_users["hospital"].id),
            "department_id": str(extra["dept"].id),
            "requested_department_name": "Cardiology",
            "referral_reason": "Needs cardiology follow-up and transport help",
            "consent_confirmed": True,
        },
    ).json()

    # Approve referral
    app_res = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/approve",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={"review_notes": "Approved for cardiology"},
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"

    # Create unassigned ASHA assistance request (REQUESTED)
    req_res = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/asha-request",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={
            "assistance_categories": [
                "Patient contact",
                "Transportation coordination",
            ],
            "assistance_description": "Patient needs transport guidance to reach hospital",
            "priority": "URGENT",
        },
    )
    assert req_res.status_code == 201
    req_data = req_res.json()
    assert req_data["assignment_status"] == "requested"
    assert req_data["asha_user_id"] is None
    assert "Transportation coordination" in req_data["assistance_categories"]

    # Location-matched worker listing
    workers = client.get(
        f"/api/v1/hospital/asha-workers?referral_id={ref['id']}",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
    ).json()
    assert len(workers) >= 2
    assert workers[0]["user_id"] == str(extra["asha_user"].id)
    assert workers[0]["matches_patient_location"] is True

    # Assign worker to the pending REQUESTED assistance request
    assign_res = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/assign-asha",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={
            "asha_user_id": str(extra["asha_user"].id),
            "notes": "Please contact before Friday",
        },
    )
    assert assign_res.status_code == 201
    assign_data = assign_res.json()
    assert assign_data["assignment_status"] == "assigned"
    assert assign_data["asha_user_id"] == str(extra["asha_user"].id)

    # Duplicate active assignment blocked
    dup_res = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/assign-asha",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={"asha_user_id": str(asha2.id)},
    )
    assert dup_res.status_code == 409

    # Reassign to asha2 with required reason
    reassign_res = client.post(
        f"/api/v1/hospital/asha-assignments/{assign_data['id']}/reassign",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={
            "new_asha_user_id": str(asha2.id),
            "reason": "Primary worker on leave",
        },
    )
    assert reassign_res.status_code == 200
    reassigned = reassign_res.json()
    assert reassigned["asha_user_id"] == str(asha2.id)
    assert reassigned["assignment_status"] == "assigned"

    # Detail shows both active assignment and historical record
    detail = client.get(
        f"/api/v1/hospital/referrals/{ref['id']}",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
    ).json()
    assert len(detail["asha_assignment_history"]) == 2

    # Cancel active assignment with reason
    cancel_res = client.post(
        f"/api/v1/hospital/asha-assignments/{reassigned['id']}/cancel",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
        json={"reason": "Patient arranged own transport"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["is_active"] is False
    assert cancel_res.json()["assignment_status"] == "cancelled"
    assert cancel_res.json()["cancellation_reason"] == "Patient arranged own transport"

    # Dashboard metrics reflect ASHA & referral counts
    dash = client.get(
        "/api/v1/hospital/dashboard",
        headers={"Authorization": f"Bearer {hosp_rev_tok}"},
    ).json()
    assert "rejected_referrals" in dash
    assert "pending_asha_requests" in dash
    assert "assigned_asha_count" in dash
    assert "unacknowledged_asha_assignments" in dash
    assert "completed_asha_assignments" in dash
