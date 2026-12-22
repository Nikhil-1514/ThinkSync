"""Development and demo database seeding script.

Run this ONLY in development/demo environments:
    python seed_dev.py
"""

from datetime import date, datetime, timezone
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import (
    AshaProfile,
    ConsentType,
    Department,
    DiagnosticTest,
    Gender,
    Notification,
    Organization,
    OrganizationMembership,
    OrganizationType,
    Patient,
    PatientConsent,
    Referral,
    ReferralStatus,
    ReferralStatusHistory,
    ReferralUrgency,
    ServiceArea,
    User,
    UserRole,
)


def _get_or_create_service_area(
    db, *, name: str, district: str, block_or_ward: str, pincode: str
) -> ServiceArea:
    existing = db.scalar(
        select(ServiceArea).where(
            ServiceArea.name == name, ServiceArea.district == district
        )
    )
    if existing is not None:
        return existing
    area = ServiceArea(
        name=name, district=district, block_or_ward=block_or_ward, pincode=pincode
    )
    db.add(area)
    db.flush()
    return area


def _get_or_create_org(
    db,
    *,
    name: str,
    org_type: OrganizationType,
    registration_code: str,
    phone: str,
    email: str,
    address: str,
    district: str,
    state: str,
) -> Organization:
    existing = db.scalar(
        select(Organization).where(Organization.registration_code == registration_code)
    )
    if existing is not None:
        return existing
    org = Organization(
        name=name,
        org_type=org_type,
        registration_code=registration_code,
        phone=phone,
        email=email,
        address=address,
        district=district,
        state=state,
    )
    db.add(org)
    db.flush()
    return org


def _get_or_create_user(
    db,
    *,
    email: str,
    password: str,
    full_name: str,
    phone: str,
    is_platform_admin: bool = False,
) -> User:
    normalized_email = email.lower().strip()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        return existing
    user = User(
        email=normalized_email,
        hashed_password=hash_password(password),
        full_name=full_name,
        phone=phone,
        is_platform_admin=is_platform_admin,
    )
    db.add(user)
    db.flush()
    return user


def _ensure_membership(
    db, *, user: User, org: Organization, role: UserRole
) -> OrganizationMembership:
    existing = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.organization_id == org.id,
        )
    )
    if existing is not None:
        return existing
    membership = OrganizationMembership(
        user_id=user.id,
        organization_id=org.id,
        role=role,
        is_primary=True,
    )
    db.add(membership)
    db.flush()
    return membership


def _ensure_asha_profile(
    db,
    *,
    user: User,
    org: Organization,
    service_area: ServiceArea,
    worker_code: str,
    languages_spoken: str,
) -> AshaProfile:
    existing = db.scalar(
        select(AshaProfile).where(AshaProfile.user_id == user.id)
    )
    if existing is not None:
        return existing
    profile = AshaProfile(
        user_id=user.id,
        organization_id=org.id,
        service_area_id=service_area.id,
        worker_code=worker_code,
        is_available=True,
        max_active_assignments=12,
        languages_spoken=languages_spoken,
    )
    db.add(profile)
    db.flush()
    return profile


def seed_development_data() -> None:
    settings = get_settings()
    if settings.APP_ENV.lower() == "production":
        print("Refusing to seed demo accounts in production environment.", file=sys.stderr)
        sys.exit(1)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # 1. Service Areas
        area_north = _get_or_create_service_area(
            db,
            name="Rampur Block",
            district="Varanasi",
            block_or_ward="Block A",
            pincode="221001",
        )
        area_south = _get_or_create_service_area(
            db,
            name="Chiraigaon Ward",
            district="Varanasi",
            block_or_ward="Ward 14",
            pincode="221112",
        )

        # 2. Organizations
        clinic = _get_or_create_org(
            db,
            name="Arogya Primary Health Clinic",
            org_type=OrganizationType.CLINIC,
            registration_code="CLN-VNS-001",
            phone="+91-542-2201100",
            email="contact@arogyaclinic.demo",
            address="14 Station Road, Rampur",
            district="Varanasi",
            state="Uttar Pradesh",
        )
        hospital = _get_or_create_org(
            db,
            name="District Apex Referral Hospital",
            org_type=OrganizationType.HOSPITAL,
            registration_code="HSP-VNS-001",
            phone="+91-542-2508800",
            email="referrals@districtapex.demo",
            address="Medical College Enclave, Varanasi",
            district="Varanasi",
            state="Uttar Pradesh",
        )
        asha_org = _get_or_create_org(
            db,
            name="Varanasi Community Health Network",
            org_type=OrganizationType.COMMUNITY_HEALTH_ORG,
            registration_code="CHO-VNS-001",
            phone="+91-542-2409900",
            email="coord@vnshealthnet.demo",
            address="Block Health Office, Chiraigaon",
            district="Varanasi",
            state="Uttar Pradesh",
        )

        if not clinic.working_hours:
            clinic.working_hours = "Mon–Sat, 9:00 AM – 5:00 PM"
        # 3. Hospital Departments
        dept_specs = [
            ("Cardiology", "CARD", "Cardiac diagnostics and interventional care"),
            ("Obstetrics & Gynecology", "OBGYN", "High-risk maternal and antenatal care"),
            ("General Medicine", "MED", "Internal medicine and infectious disease"),
            ("Pulmonology", "PULM", "Respiratory and TB referral unit"),
        ]
        for dept_name, code, desc in dept_specs:
            exists = db.scalar(
                select(Department).where(
                    Department.hospital_id == hospital.id,
                    Department.name == dept_name,
                )
            )
            if exists is None:
                db.add(
                    Department(
                        hospital_id=hospital.id,
                        name=dept_name,
                        specialty_code=code,
                        description=desc,
                    )
                )

        # 4. Primary Demo Accounts (Phase 1 Spec)
        primary_clinic_user = _get_or_create_user(
            db,
            email="clinic@medibridge.demo",
            password="Clinic@123",
            full_name="Dr. Ananya Sharma",
            phone="+91-9839011000",
        )
        _ensure_membership(
            db, user=primary_clinic_user, org=clinic, role=UserRole.CLINIC_DOCTOR
        )

        primary_hospital_user = _get_or_create_user(
            db,
            email="hospital@medibridge.demo",
            password="Hospital@123",
            full_name="Dr. Vikramaditya Rao",
            phone="+91-9839022000",
        )
        _ensure_membership(
            db, user=primary_hospital_user, org=hospital, role=UserRole.HOSPITAL_REVIEWER
        )

        primary_asha_user = _get_or_create_user(
            db,
            email="asha@medibridge.demo",
            password="Asha@123",
            full_name="Sunita Devi",
            phone="+91-9839033000",
        )
        _ensure_membership(
            db, user=primary_asha_user, org=asha_org, role=UserRole.ASHA_WORKER
        )
        _ensure_asha_profile(
            db,
            user=primary_asha_user,
            org=asha_org,
            service_area=area_north,
            worker_code="ASHA-VNS-100",
            languages_spoken="Hindi, Bhojpuri",
        )

        # 5. Additional Admin / Secondary Demo Accounts
        clinic_admin = _get_or_create_user(
            db,
            email="admin@clinic.medibridge.demo",
            password="DemoUser@123",
            full_name="Rajesh Verma",
            phone="+91-9839011002",
        )
        _ensure_membership(
            db, user=clinic_admin, org=clinic, role=UserRole.CLINIC_ADMIN
        )

        hospital_admin = _get_or_create_user(
            db,
            email="admin@hospital.medibridge.demo",
            password="DemoUser@123",
            full_name="Meera Nair",
            phone="+91-9839022002",
        )
        _ensure_membership(
            db, user=hospital_admin, org=hospital, role=UserRole.HOSPITAL_ADMIN
        )

        asha_worker_2 = _get_or_create_user(
            db,
            email="asha2@community.medibridge.demo",
            password="DemoUser@123",
            full_name="Kavita Yadav",
            phone="+91-9839033002",
        )
        _ensure_membership(
            db, user=asha_worker_2, org=asha_org, role=UserRole.ASHA_WORKER
        )
        _ensure_asha_profile(
            db,
            user=asha_worker_2,
            org=asha_org,
            service_area=area_south,
            worker_code="ASHA-VNS-102",
            languages_spoken="Hindi",
        )

        # 6. Fictional Clinic Demo Patients, Diagnostics & Referrals (Phase 2)
        db.flush()
        now = datetime.now(timezone.utc)
        demo_patients_spec = [
            {
                "patient_code": "PAT-DEMO-001",
                "full_name": "Kamla Devi",
                "age_years": 48,
                "gender": Gender.FEMALE,
                "phone": "+91-9839090001",
                "village": "Rampur",
                "district": "Varanasi",
                "state": "Uttar Pradesh",
                "pincode": "221001",
                "medical_notes": "History of exertional dyspnea and anemia.",
            },
            {
                "patient_code": "PAT-DEMO-002",
                "full_name": "Ramesh Kumar",
                "age_years": 56,
                "gender": Gender.MALE,
                "phone": "+91-9839090002",
                "village": "Chiraigaon",
                "district": "Varanasi",
                "state": "Uttar Pradesh",
                "pincode": "221112",
                "medical_notes": "Type 2 diabetes follow-up; elevated fasting glucose.",
            },
            {
                "patient_code": "PAT-DEMO-003",
                "full_name": "Priya Patel",
                "age_years": 29,
                "gender": Gender.FEMALE,
                "phone": "+91-9839090003",
                "village": "Rampur",
                "district": "Varanasi",
                "state": "Uttar Pradesh",
                "pincode": "221001",
                "medical_notes": "Antenatal checkup; mild hypertension.",
            },
        ]

        seeded_patients: dict[str, Patient] = {}
        for spec in demo_patients_spec:
            pat = db.scalar(
                select(Patient).where(
                    Patient.organization_id == clinic.id,
                    Patient.patient_code == spec["patient_code"],
                )
            )
            if pat is None:
                pat = Patient(
                    organization_id=clinic.id,
                    created_by_user_id=primary_clinic_user.id,
                    **spec,
                )
                db.add(pat)
                db.flush()
                for ctype in (
                    ConsentType.DIAGNOSTIC_SHARING,
                    ConsentType.REFERRAL_COORDINATION,
                ):
                    db.add(
                        PatientConsent(
                            patient_id=pat.id,
                            organization_id=clinic.id,
                            recorded_by_user_id=primary_clinic_user.id,
                            consent_type=ctype,
                            granted=True,
                            granted_at=now,
                            notes="Demo patient consent",
                        )
                    )
            seeded_patients[spec["patient_code"]] = pat

        # Demo Diagnostic Tests
        pat1 = seeded_patients["PAT-DEMO-001"]
        pat2 = seeded_patients["PAT-DEMO-002"]
        if (
            db.scalar(select(DiagnosticTest).where(DiagnosticTest.patient_id == pat1.id))
            is None
        ):
            db.add_all(
                [
                    DiagnosticTest(
                        patient_id=pat1.id,
                        entered_by_user_id=primary_clinic_user.id,
                        raw_test_name="Hb",
                        standardized_name="Hemoglobin",
                        standardized_code="HB",
                        test_category="Hematology",
                        result_value="8.9",
                        unit="g/dL",
                        reference_range="12.0 - 15.5",
                        test_date=date(2026, 12, 18),
                        diagnostic_centre="Arogya Clinic Lab",
                        needs_review=False,
                        is_verified=True,
                    ),
                    DiagnosticTest(
                        patient_id=pat1.id,
                        entered_by_user_id=primary_clinic_user.id,
                        raw_test_name="BP",
                        standardized_name="Blood Pressure",
                        standardized_code="BP",
                        test_category="Vitals",
                        result_value="148/94",
                        unit="mmHg",
                        test_date=date(2026, 12, 18),
                        diagnostic_centre="Arogya Clinic",
                        needs_review=False,
                        is_verified=True,
                    ),
                ]
            )
        if (
            db.scalar(select(DiagnosticTest).where(DiagnosticTest.patient_id == pat2.id))
            is None
        ):
            db.add(
                DiagnosticTest(
                    patient_id=pat2.id,
                    entered_by_user_id=primary_clinic_user.id,
                    raw_test_name="FBS",
                    standardized_name="Fasting Blood Sugar",
                    standardized_code="FBS",
                    test_category="Biochemistry",
                    result_value="178",
                    unit="mg/dL",
                    reference_range="70 - 100",
                    test_date=date(2026, 12, 19),
                    diagnostic_centre="Arogya Clinic Lab",
                    needs_review=False,
                    is_verified=True,
                )
            )

        # Demo Referrals
        card_dept = db.scalar(
            select(Department).where(
                Department.hospital_id == hospital.id,
                Department.name == "Cardiology",
            )
        )
        med_dept = db.scalar(
            select(Department).where(
                Department.hospital_id == hospital.id,
                Department.name == "General Medicine",
            )
        )
        if (
            db.scalar(select(Referral).where(Referral.referral_code == "REF-DEMO-001"))
            is None
        ):
            ref1 = Referral(
                referral_code="REF-DEMO-001",
                patient_id=pat1.id,
                referring_clinic_id=clinic.id,
                referring_user_id=primary_clinic_user.id,
                receiving_hospital_id=hospital.id,
                department_id=card_dept.id if card_dept else None,
                requested_department_name="Cardiology",
                referral_reason="Persistent exertional dyspnea with anemia and elevated BP.",
                clinical_notes="Patient advised specialist cardiac evaluation.",
                urgency=ReferralUrgency.URGENT,
                status=ReferralStatus.SUBMITTED,
                consent_confirmed=True,
            )
            db.add(ref1)
            db.flush()
            db.add(
                ReferralStatusHistory(
                    referral_id=ref1.id,
                    from_status=None,
                    to_status=ReferralStatus.SUBMITTED,
                    changed_by_user_id=primary_clinic_user.id,
                    notes="Referral submitted by clinic",
                )
            )

        if (
            db.scalar(select(Referral).where(Referral.referral_code == "REF-DEMO-002"))
            is None
        ):
            ref2 = Referral(
                referral_code="REF-DEMO-002",
                patient_id=pat2.id,
                referring_clinic_id=clinic.id,
                referring_user_id=primary_clinic_user.id,
                receiving_hospital_id=hospital.id,
                department_id=med_dept.id if med_dept else None,
                requested_department_name="General Medicine",
                referral_reason="Uncontrolled fasting blood sugar requiring specialist review.",
                clinical_notes="On oral hypoglycemic therapy.",
                urgency=ReferralUrgency.ROUTINE,
                status=ReferralStatus.MORE_INFO_REQUESTED,
                consent_confirmed=True,
                review_notes="Please share recent HbA1c value and current medication dosage.",
            )
            db.add(ref2)
            db.flush()
            db.add_all(
                [
                    ReferralStatusHistory(
                        referral_id=ref2.id,
                        from_status=None,
                        to_status=ReferralStatus.SUBMITTED,
                        changed_by_user_id=primary_clinic_user.id,
                        notes="Referral submitted by clinic",
                    ),
                    ReferralStatusHistory(
                        referral_id=ref2.id,
                        from_status=ReferralStatus.SUBMITTED,
                        to_status=ReferralStatus.MORE_INFO_REQUESTED,
                        changed_by_user_id=primary_hospital_user.id,
                        notes="Please share recent HbA1c value and current medication dosage.",
                    ),
                ]
            )

        ref2_existing = db.scalar(
            select(Referral).where(Referral.referral_code == "REF-DEMO-002")
        )
        if (
            ref2_existing is not None
            and db.scalar(
                select(Notification).where(
                    Notification.related_entity_id == str(ref2_existing.id)
                )
            )
            is None
        ):
            db.add(
                Notification(
                    user_id=primary_clinic_user.id,
                    organization_id=clinic.id,
                    title="More Information Requested (REF-DEMO-002)",
                    message="District Apex Referral Hospital requested recent HbA1c value and medication dosage.",
                    category="referral_update",
                    related_entity_type="referral",
                    related_entity_id=str(ref2_existing.id),
                )
            )

        db.commit()
        print("Development demo data seeded successfully (idempotent).")
        from seed_ap_directory import seed_andhra_pradesh_directory

        seed_andhra_pradesh_directory(db)
    finally:
        db.close()


if __name__ == "__main__":
    seed_development_data()
