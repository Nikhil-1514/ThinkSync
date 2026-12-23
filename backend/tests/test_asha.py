from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    AshaProfile,
    Department,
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


def _setup_asha_env(db_session: Session, seed: dict) -> dict:
    hospital = seed["hospital"]
    dept = Department(hospital_id=hospital.id, name="General Medicine", specialty_code="GM")
    asha_org = Organization(
        name="AP Community Health Org",
        org_type=OrganizationType.COMMUNITY_HEALTH_ORG,
        district="Visakhapatnam",
    )
    db_session.add_all([dept, asha_org])
    db_session.flush()

    pw = hash_password("TestPass@123")
    reviewer = User(email="rev_asha@hospital.org", hashed_password=pw, full_name="Hosp Rev")
    asha1 = User(
        email="asha1@comm.org",
        hashed_password=pw,
        full_name="Kavita ASHA",
        phone="+91-9876500001",
    )
    asha2 = User(
        email="asha2@comm.org",
        hashed_password=pw,
        full_name="Radha ASHA",
        phone="+91-9876500002",
    )
    db_session.add_all([reviewer, asha1, asha2])
    db_session.flush()

    db_session.add_all(
        [
            OrganizationMembership(
                user_id=reviewer.id,
                organization_id=hospital.id,
                role=UserRole.HOSPITAL_REVIEWER,
            ),
            OrganizationMembership(
                user_id=asha1.id,
                organization_id=asha_org.id,
                role=UserRole.ASHA_WORKER,
            ),
            OrganizationMembership(
                user_id=asha2.id,
                organization_id=asha_org.id,
                role=UserRole.ASHA_WORKER,
            ),
            AshaProfile(
                user_id=asha1.id,
                organization_id=asha_org.id,
                worker_code="ASHA-P4-1",
                is_available=True,
                max_active_assignments=10,
            ),
            AshaProfile(
                user_id=asha2.id,
                organization_id=asha_org.id,
                worker_code="ASHA-P4-2",
                is_available=True,
                max_active_assignments=10,
            ),
        ]
    )
    db_session.commit()
    return {"dept": dept, "reviewer": reviewer, "asha1": asha1, "asha2": asha2}


def test_asha_portal_end_to_end_and_privacy(
    client: TestClient, db_session: Session, seed_orgs_and_users: dict
) -> None:
    env = _setup_asha_env(db_session, seed_orgs_and_users)

    # 1. Unauthenticated cannot access ASHA endpoints
    assert client.get("/api/v1/asha/dashboard").status_code == 401
    assert client.get("/api/v1/asha/assignments").status_code == 401

    clinic_tok = _login(client, "doc@clinica.org")
    hosp_tok = _login(client, "rev_asha@hospital.org")
    asha1_tok = _login(client, "asha1@comm.org")
    asha2_tok = _login(client, "asha2@comm.org")

    # 2. Non-ASHA user cannot access ASHA endpoints
    assert (
        client.get(
            "/api/v1/asha/dashboard",
            headers={"Authorization": f"Bearer {clinic_tok}"},
        ).status_code
        == 403
    )

    # Clinic registers patient and creates two referrals
    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "Rama Devi",
            "age_years": 48,
            "gender": "female",
            "phone": "+91-9839000111",
            "district": "Visakhapatnam",
            "village": "Anandapuram",
            "consent_granted": True,
        },
    ).json()

    ref1 = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat["id"],
            "receiving_hospital_id": str(seed_orgs_and_users["hospital"].id),
            "department_id": str(env["dept"].id),
            "requested_department_name": "General Medicine",
            "referral_reason": "Persistent fever and fatigue",
            "consent_confirmed": True,
        },
    ).json()

    ref2 = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat["id"],
            "receiving_hospital_id": str(seed_orgs_and_users["hospital"].id),
            "department_id": str(env["dept"].id),
            "requested_department_name": "General Medicine",
            "referral_reason": "Follow-up blood pressure check",
            "consent_confirmed": True,
        },
    ).json()

    # Hospital approves both referrals with internal review_notes
    for r in (ref1, ref2):
        assert (
            client.post(
                f"/api/v1/hospital/referrals/{r['id']}/approve",
                headers={"Authorization": f"Bearer {hosp_tok}"},
                json={"review_notes": "INTERNAL_HOSPITAL_ONLY_NOTE"},
            ).status_code
            == 200
        )

    # Hospital assigns ref1 and ref2 to asha1
    assign1 = client.post(
        f"/api/v1/hospital/referrals/{ref1['id']}/asha-request",
        headers={"Authorization": f"Bearer {hosp_tok}"},
        json={
            "assistance_categories": ["Patient contact", "Transportation coordination"],
            "assistance_description": "Help patient arrange transport to OPD",
            "priority": "URGENT",
            "asha_user_id": str(env["asha1"].id),
            "notes": "Call patient before 5 PM",
        },
    ).json()

    assign2 = client.post(
        f"/api/v1/hospital/referrals/{ref2['id']}/asha-request",
        headers={"Authorization": f"Bearer {hosp_tok}"},
        json={
            "assistance_categories": ["Patient contact"],
            "assistance_description": "Remind patient of visit",
            "asha_user_id": str(env["asha1"].id),
        },
    ).json()

    # 3. ASHA1 sees 2 new assignments on dashboard
    dash_res = client.get(
        "/api/v1/asha/dashboard",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    )
    assert dash_res.status_code == 200, dash_res.text
    dash = dash_res.json()
    assert dash["metrics"]["new_assignments"] == 2
    assert dash["metrics"]["active_assignments"] == 0

    # 4. ASHA2 cannot access ASHA1's assignment (403)
    assert (
        client.get(
            f"/api/v1/asha/assignments/{assign1['id']}",
            headers={"Authorization": f"Bearer {asha2_tok}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/asha/assignments/{assign1['id']}/accept",
            headers={"Authorization": f"Bearer {asha2_tok}"},
        ).status_code
        == 403
    )

    # 5. Privacy: internal hospital review_notes & diagnostic reports are not exposed
    detail1 = client.get(
        f"/api/v1/asha/assignments/{assign1['id']}",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    ).json()
    assert "review_notes" not in detail1
    assert "attached_reports" not in detail1
    assert detail1["notes"] == "Call patient before 5 PM"

    # 6. Accept assign1 -> Hospital portal sees 'accepted'
    acc = client.post(
        f"/api/v1/asha/assignments/{assign1['id']}/accept",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    )
    assert acc.status_code == 200
    assert acc.json()["assignment_status"] == "accepted"

    hosp_ref1 = client.get(
        f"/api/v1/hospital/referrals/{ref1['id']}",
        headers={"Authorization": f"Bearer {hosp_tok}"},
    ).json()
    assert hosp_ref1["asha_assignment"]["assignment_status"] == "accepted"

    # 7. Mark patient contacted
    cont = client.post(
        f"/api/v1/asha/assignments/{assign1['id']}/contacted",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"patient_response": "Agreed to visit", "notes": "Spoke with patient"},
    )
    assert cont.status_code == 200
    assert cont.json()["assignment_status"] == "patient_contacted"
    assert cont.json()["contact_status"] == "contacted"
    assert len(cont.json()["followups"]) == 1

    # 8. Start coordination
    started = client.post(
        f"/api/v1/asha/assignments/{assign1['id']}/start",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"notes": "Coordinating auto transport"},
    )
    assert started.status_code == 200
    assert started.json()["assignment_status"] == "in_progress"

    # 9. Request follow-up
    fu = client.post(
        f"/api/v1/asha/assignments/{assign1['id']}/follow-up",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"description": "Patient requested transport voucher confirmation"},
    )
    assert fu.status_code == 200
    assert fu.json()["assignment_status"] == "follow_up_required"

    # 10. Complete assign1 -> hospital notified and completion preserved
    comp = client.post(
        f"/api/v1/asha/assignments/{assign1['id']}/complete",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"completion_summary": "Patient reached hospital OPD safely"},
    )
    assert comp.status_code == 200
    assert comp.json()["assignment_status"] == "completed"
    assert comp.json()["is_active"] is False

    # 11. Decline assign2 -> hospital notified and referral returns to awaiting_asha_allocation
    dec = client.post(
        f"/api/v1/asha/assignments/{assign2['id']}/decline",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"reason": "Out of station for training"},
    )
    assert dec.status_code == 200
    assert dec.json()["assignment_status"] == "declined"
    assert dec.json()["is_active"] is False

    hosp_ref2 = client.get(
        f"/api/v1/hospital/referrals/{ref2['id']}",
        headers={"Authorization": f"Bearer {hosp_tok}"},
    ).json()
    assert hosp_ref2["status"] == "awaiting_asha_allocation"


def test_asha_schemes_and_transport_modules(
    client: TestClient, db_session: Session, seed_orgs_and_users: dict
) -> None:
    from datetime import date

    from app.models import GovernmentScheme

    env = _setup_asha_env(db_session, seed_orgs_and_users)
    scheme = GovernmentScheme(
        code="TEST-PMJAY",
        name="Ayushman Bharat (Test)",
        authority="NHA",
        category="Health Insurance",
        beneficiary_category="Eligible families",
        description="Cashless tertiary care coverage",
        eligibility_summary="SECC verified",
        benefits_summary="Rs 5 lakh/year",
        required_documents=["Identity proof", "Ration Card"],
        application_instructions="Verify at Ayushman Mitra desk",
        official_source_name="NHA",
        official_source_url="https://pmjay.gov.in/",
        source_verified_at=date(2026, 12, 22),
        is_live_api=False,
        state_scope="All India",
        is_active=True,
    )
    db_session.add(scheme)
    db_session.commit()

    # Unauthenticated blocked
    assert client.get("/api/v1/asha/schemes").status_code == 401
    assert client.get("/api/v1/asha/scheme-assistance").status_code == 401
    assert client.get("/api/v1/asha/transport-requests").status_code == 401

    clinic_tok = _login(client, "doc@clinica.org")
    hosp_tok = _login(client, "rev_asha@hospital.org")
    asha1_tok = _login(client, "asha1@comm.org")
    asha2_tok = _login(client, "asha2@comm.org")

    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "Lakshmi Narayana",
            "age_years": 55,
            "gender": "female",
            "phone": "+91-9839000222",
            "district": "Visakhapatnam",
            "state": "Andhra Pradesh",
            "village": "Bheemunipatnam",
            "consent_granted": True,
        },
    ).json()

    ref = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat["id"],
            "receiving_hospital_id": str(seed_orgs_and_users["hospital"].id),
            "department_id": str(env["dept"].id),
            "requested_department_name": "General Medicine",
            "referral_reason": "Needs inpatient evaluation",
            "consent_confirmed": True,
        },
    ).json()

    assert (
        client.post(
            f"/api/v1/hospital/referrals/{ref['id']}/approve",
            headers={"Authorization": f"Bearer {hosp_tok}"},
            json={},
        ).status_code
        == 200
    )

    # Assign ref to asha1
    assign = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/asha-request",
        headers={"Authorization": f"Bearer {hosp_tok}"},
        json={
            "assistance_categories": [
                "Government health scheme guidance",
                "Transportation coordination",
            ],
            "assistance_description": "Assist with scheme & transport",
            "asha_user_id": str(env["asha1"].id),
        },
    ).json()
    assert (
        client.post(
            f"/api/v1/asha/assignments/{assign['id']}/accept",
            headers={"Authorization": f"Bearer {asha1_tok}"},
        ).status_code
        == 200
    )

    # 1. Scheme directory & explainable suggested schemes
    schemes_res = client.get(
        "/api/v1/asha/schemes?search=Ayushman",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    )
    assert schemes_res.status_code == 200
    assert len(schemes_res.json()) == 1

    sugg_res = client.get(
        f"/api/v1/asha/assignments/{assign['id']}/suggested-schemes",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    )
    assert sugg_res.status_code == 200
    suggestions = sugg_res.json()
    assert len(suggestions) >= 1
    assert suggestions[0]["scheme"]["code"] == "TEST-PMJAY"
    assert suggestions[0]["eligibility_status"] in {"needs_information", "potentially_eligible"}
    assert len(suggestions[0]["satisfied_conditions"]) >= 1
    assert "Advisory only" in suggestions[0]["advisory_note"]

    # 2. asha2 cannot create case for asha1's patient
    assert (
        client.post(
            "/api/v1/asha/scheme-assistance",
            headers={"Authorization": f"Bearer {asha2_tok}"},
            json={"referral_id": ref["id"], "scheme_id": str(scheme.id)},
        ).status_code
        == 403
    )

    # 3. asha1 creates scheme assistance case
    case_res = client.post(
        "/api/v1/asha/scheme-assistance",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={
            "referral_id": ref["id"],
            "scheme_id": str(scheme.id),
            "assistance_required": "Verify Ayushman card and collect ID",
            "notes": "Initial family check",
        },
    )
    assert case_res.status_code == 201
    case = case_res.json()
    assert len(case["document_checklist"]) == 2

    # 4. Update document checklist
    docs_res = client.post(
        f"/api/v1/asha/scheme-assistance/{case['id']}/documents",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={
            "document_checklist": [
                {"name": "Identity proof", "collected": True},
                {"name": "Ration Card", "collected": False},
            ]
        },
    )
    assert docs_res.status_code == 200
    assert docs_res.json()["document_checklist"][0]["collected"] is True

    # 5. Update status -> application_submitted -> completed
    upd_res = client.patch(
        f"/api/v1/asha/scheme-assistance/{case['id']}",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"status": "application_submitted", "notes": "Verified at Ayushman desk"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["status"] == "application_submitted"

    hist_res = client.get(
        f"/api/v1/asha/scheme-assistance/{case['id']}/history",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    )
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 3

    # asha2 cannot access asha1's scheme case
    assert (
        client.get(
            f"/api/v1/asha/scheme-assistance/{case['id']}",
            headers={"Authorization": f"Bearer {asha2_tok}"},
        ).status_code
        == 403
    )

    # 6. Transport coordination lifecycle
    tr_res = client.post(
        "/api/v1/asha/transport-requests",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={
            "referral_id": ref["id"],
            "pickup_location": "Bheemunipatnam Bus Stop",
            "required_date": "2026-12-28",
            "preferred_time": "08:30",
            "transport_requirement": "Wheelchair assistance",
            "priority": "URGENT",
        },
    )
    assert tr_res.status_code == 201
    tr = tr_res.json()
    assert tr["status"] == "requested"

    # asha2 cannot access asha1's transport request
    assert (
        client.get(
            f"/api/v1/asha/transport-requests/{tr['id']}",
            headers={"Authorization": f"Bearer {asha2_tok}"},
        ).status_code
        == 403
    )

    # Update -> arranged -> patient_informed -> completed
    arr_res = client.patch(
        f"/api/v1/asha/transport-requests/{tr['id']}",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={
            "status": "arranged",
            "provider_name": "Community Ambulance",
            "contact_person": "Raju",
            "contact_phone": "+91-9000011111",
            "confirmed_pickup_time": "08:15 AM",
        },
    )
    assert arr_res.status_code == 200
    assert arr_res.json()["status"] == "arranged"
    assert arr_res.json()["provider_name"] == "Community Ambulance"

    inf_res = client.patch(
        f"/api/v1/asha/transport-requests/{tr['id']}",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"status": "patient_informed"},
    )
    assert inf_res.status_code == 200
    assert inf_res.json()["status"] == "patient_informed"

    comp_res = client.patch(
        f"/api/v1/asha/transport-requests/{tr['id']}",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"status": "completed"},
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "completed"

    tr_hist = client.get(
        f"/api/v1/asha/transport-requests/{tr['id']}/history",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    )
    assert tr_hist.status_code == 200
    assert len(tr_hist.json()) == 4

    # Hospital received notifications
    notif_res = client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {hosp_tok}"},
    )
    assert notif_res.status_code == 200
    titles = [n["title"] for n in notif_res.json()["items"]]
    assert any("Scheme Assistance Update" in t for t in titles)
    assert any("Transport Update" in t for t in titles)


def test_phase43_scheme_intelligence_and_eligibility_engine(
    client: TestClient, db_session: Session, seed_orgs_and_users: dict
) -> None:
    from datetime import date, timedelta

    from app.models import GovernmentScheme

    env = _setup_asha_env(db_session, seed_orgs_and_users)
    stale_scheme = GovernmentScheme(
        code="AP-STALE-OAP",
        name="AP Senior Welfare (Stale Test)",
        jurisdiction="Andhra Pradesh",
        authority="SERP",
        category="Senior Citizen Welfare",
        beneficiary_category="Senior citizens 60+",
        description="Old age pension",
        eligibility_summary="Age 60+, AP resident, BPL",
        required_documents=["Age proof"],
        application_instructions="Apply at Secretariat",
        official_source_name="SERP AP",
        official_source_url="https://sspensions.ap.gov.in/",
        source_verified_at=date(2025, 1, 1),
        next_review_date=date.today() - timedelta(days=10),
        state_scope="Andhra Pradesh",
        eligibility_rules={"min_age": 60, "requires_bpl_or_ration": True},
        is_active=True,
    )
    child_scheme = GovernmentScheme(
        code="NHM-RBSK-TEST",
        name="RBSK Child Health",
        jurisdiction="Central",
        authority="MoHFW",
        category="Child Health and Nutrition",
        beneficiary_category="Children 0-18",
        description="Child screening",
        eligibility_summary="0-18 years",
        required_documents=["Birth certificate"],
        application_instructions="Visit DEIC",
        official_source_name="MoHFW",
        official_source_url="https://rbsk.gov.in/",
        source_verified_at=date(2026, 12, 22),
        next_review_date=date.today() + timedelta(days=180),
        state_scope="All India",
        eligibility_rules={"min_age": 0, "max_age": 18},
        is_active=True,
    )
    db_session.add_all([stale_scheme, child_scheme])
    db_session.commit()

    clinic_tok = _login(client, "doc@clinica.org")
    hosp_tok = _login(client, "rev_asha@hospital.org")
    asha1_tok = _login(client, "asha1@comm.org")
    asha2_tok = _login(client, "asha2@comm.org")

    pat = client.post(
        "/api/v1/clinic/patients",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "full_name": "Venkata Rao",
            "age_years": 65,
            "gender": "male",
            "phone": "+91-9839000333",
            "district": "Visakhapatnam",
            "state": "Andhra Pradesh",
            "consent_granted": True,
        },
    ).json()

    ref = client.post(
        "/api/v1/clinic/referrals",
        headers={"Authorization": f"Bearer {clinic_tok}"},
        json={
            "patient_id": pat["id"],
            "receiving_hospital_id": str(seed_orgs_and_users["hospital"].id),
            "department_id": str(env["dept"].id),
            "requested_department_name": "General Medicine",
            "referral_reason": "Geriatric evaluation",
            "consent_confirmed": True,
        },
    ).json()

    client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/approve",
        headers={"Authorization": f"Bearer {hosp_tok}"},
        json={},
    )
    assign = client.post(
        f"/api/v1/hospital/referrals/{ref['id']}/asha-request",
        headers={"Authorization": f"Bearer {hosp_tok}"},
        json={
            "assistance_categories": ["Government health scheme guidance"],
            "assistance_description": "Check senior schemes",
            "asha_user_id": str(env["asha1"].id),
        },
    ).json()

    # Categories & scheme detail endpoints
    cats = client.get(
        "/api/v1/asha/schemes/categories",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    )
    assert cats.status_code == 200
    assert "Health Insurance and Treatment Assistance" in cats.json()

    det = client.get(
        f"/api/v1/asha/schemes/{stale_scheme.id}",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    )
    assert det.status_code == 200
    assert det.json()["is_stale"] is True

    # Before eligibility info: AP-STALE-OAP -> needs_information, NHM-RBSK-TEST -> not_matched (age 65 > 18)
    sugg1 = client.get(
        f"/api/v1/asha/assignments/{assign['id']}/suggested-schemes",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    ).json()
    by_code1 = {x["scheme"]["code"]: x for x in sugg1}
    assert by_code1["AP-STALE-OAP"]["eligibility_status"] == "needs_information"
    assert by_code1["AP-STALE-OAP"]["is_stale"] is True
    assert by_code1["NHM-RBSK-TEST"]["eligibility_status"] == "not_matched"

    # Consent required to save eligibility info
    no_consent = client.post(
        f"/api/v1/asha/assignments/{assign['id']}/eligibility-information",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"is_bpl": True, "has_ration_card": True, "consent_confirmed": False},
    )
    assert no_consent.status_code == 400

    # Other ASHA worker blocked
    assert (
        client.post(
            f"/api/v1/asha/assignments/{assign['id']}/eligibility-information",
            headers={"Authorization": f"Bearer {asha2_tok}"},
            json={"is_bpl": True, "consent_confirmed": True},
        ).status_code
        == 403
    )

    # Save consented eligibility info -> AP-STALE-OAP becomes potentially_eligible
    ok_elig = client.post(
        f"/api/v1/asha/assignments/{assign['id']}/eligibility-information",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={
            "has_ration_card": True,
            "ration_card_type": "White",
            "is_bpl": True,
            "bpl_verified": False,
            "consent_confirmed": True,
        },
    )
    assert ok_elig.status_code == 200

    refreshed = client.post(
        f"/api/v1/asha/assignments/{assign['id']}/scheme-matches/refresh",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    ).json()
    by_code2 = {x["scheme"]["code"]: x for x in refreshed}
    assert by_code2["AP-STALE-OAP"]["eligibility_status"] == "potentially_eligible"

    # Create application and mark approved -> status becomes officially_verified
    case = client.post(
        "/api/v1/asha/scheme-assistance",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={
            "referral_id": ref["id"],
            "scheme_id": str(stale_scheme.id),
            "status": "recommended",
        },
    ).json()
    client.patch(
        f"/api/v1/asha/scheme-assistance/{case['id']}",
        headers={"Authorization": f"Bearer {asha1_tok}"},
        json={"status": "approved", "notes": "Verified by MPDO"},
    )
    sugg3 = client.get(
        f"/api/v1/asha/assignments/{assign['id']}/suggested-schemes",
        headers={"Authorization": f"Bearer {asha1_tok}"},
    ).json()
    by_code3 = {x["scheme"]["code"]: x for x in sugg3}
    assert by_code3["AP-STALE-OAP"]["eligibility_status"] == "officially_verified"
