"""Development and demo database seeding script.

Run this ONLY in development/demo environments:
    python seed_dev.py
"""

from datetime import date, datetime, time, timedelta, timezone
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import (
    Appointment,
    AppointmentStatus,
    AshaAssignment,
    AshaAssignmentStatus,
    AshaProfile,
    ConsentType,
    ContactStatus,
    Department,
    DiagnosticTest,
    Followup,
    Gender,
    GovernmentScheme,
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
    SchemeApplication,
    SchemeApplicationStatus,
    SchemeAssistanceHistory,
    ServiceArea,
    TransportCoordinationHistory,
    TransportRequest,
    TransportStatus,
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
            {
                "patient_code": "PAT-DEMO-003",
                "full_name": "Lakshmi Narayana (Demo)",
                "age_years": 56,
                "gender": Gender.FEMALE,
                "phone": "+91-9848011223",
                "address": "14-2 Main Road, Anandapuram",
                "village": "Anandapuram",
                "district": "Visakhapatnam",
                "state": "Andhra Pradesh",
                "pincode": "530052",
                "medical_notes": "Type 2 diabetes and chronic knee pain; requires specialist review.",
            },
            {
                "patient_code": "PAT-DEMO-004",
                "full_name": "Master Karthikeya (Demo)",
                "age_years": 9,
                "gender": Gender.MALE,
                "phone": "+91-9848022334",
                "address": "Near ZP High School, Bheemunipatnam",
                "village": "Bheemunipatnam",
                "district": "Visakhapatnam",
                "state": "Andhra Pradesh",
                "pincode": "531163",
                "medical_notes": "Recurrent wheezing; referred for pediatric respiratory evaluation.",
            },
            {
                "patient_code": "PAT-DEMO-005",
                "full_name": "Sita Mahalakshmi (Demo)",
                "age_years": 34,
                "gender": Gender.FEMALE,
                "phone": "+91-9848033445",
                "address": "Ward 6, Mangalagiri",
                "village": "Mangalagiri",
                "district": "Guntur",
                "state": "Andhra Pradesh",
                "pincode": "522503",
                "medical_notes": "Post-operative thyroid follow-up; needs transport coordination.",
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
        pat3 = seeded_patients["PAT-DEMO-003"]
        pat4 = seeded_patients["PAT-DEMO-004"]
        pat5 = seeded_patients["PAT-DEMO-005"]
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
        for p_obj, raw_n, std_n, code_n, cat_n, val_n, unit_n, ref_n in [
            (pat3, "HbA1c", "Glycated Hemoglobin", "HBA1C", "Biochemistry", "8.4", "%", "4.0 - 5.6"),
            (pat4, "CBC", "Complete Blood Count", "CBC", "Hematology", "11.8", "g/dL", "11.5 - 15.5"),
            (pat5, "TSH", "Thyroid Stimulating Hormone", "TSH", "Endocrinology", "4.8", "mIU/L", "0.4 - 4.0"),
        ]:
            if db.scalar(select(DiagnosticTest).where(DiagnosticTest.patient_id == p_obj.id)) is None:
                db.add(
                    DiagnosticTest(
                        patient_id=p_obj.id,
                        entered_by_user_id=primary_clinic_user.id,
                        raw_test_name=raw_n,
                        standardized_name=std_n,
                        standardized_code=code_n,
                        test_category=cat_n,
                        result_value=val_n,
                        unit=unit_n,
                        reference_range=ref_n,
                        test_date=date(2026, 12, 20),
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

        seed_government_schemes(db)
        db.flush()
        _seed_connected_workflow_scenarios(
            db=db,
            now=now,
            clinic=clinic,
            hospital=hospital,
            primary_clinic_user=primary_clinic_user,
            primary_hospital_user=primary_hospital_user,
            primary_asha_user=primary_asha_user,
            pat3=pat3,
            pat4=pat4,
            pat5=pat5,
            med_dept=med_dept,
            card_dept=card_dept,
        )
        db.commit()
        print("Development demo data seeded successfully (idempotent).")
        from seed_ap_directory import seed_andhra_pradesh_directory

        seed_andhra_pradesh_directory(db)
    finally:
        db.close()


def seed_government_schemes(db: Session) -> None:
    verified_date = date(2026, 12, 22)
    next_review = date(2027, 6, 30)
    schemes = [
        {
            "code": "AB-PMJAY",
            "name": "Ayushman Bharat – Pradhan Mantri Jan Arogya Yojana (AB-PMJAY)",
            "jurisdiction": "Central",
            "authority": "National Health Authority (NHA), Government of India",
            "category": "Health Insurance and Treatment Assistance",
            "subcategory": "Secondary & Tertiary Hospitalization",
            "beneficiary_category": "Economically vulnerable families (SECC / NFSA eligible)",
            "description": "Publicly funded health assurance scheme providing cashless secondary and tertiary hospitalization coverage at empanelled public and private hospitals.",
            "eligibility_summary": "Eligibility is determined against official SECC 2011 / state ration database criteria via the NHA portal or Common Service Centre (CSC).",
            "benefits_summary": "Up to Rs. 5 lakh per family per year for covered secondary and tertiary care procedures at empanelled hospitals.",
            "required_documents": [
                "Identity proof",
                "Ration Card / Family ID",
                "Address proof",
                "Relevant medical records / referral slip",
            ],
            "application_instructions": "Verify beneficiary status at an empanelled hospital Ayushman Mitra desk, CSC, or official PM-JAY beneficiary portal before generating an Ayushman card.",
            "official_source_name": "National Health Authority (PM-JAY)",
            "official_source_url": "https://nha.gov.in/PM-JAY",
            "official_application_url": "https://beneficiary.nha.gov.in/",
            "state_scope": "All India",
            "eligibility_rules": {
                "requires_bpl_or_ration": True,
                "healthcare_referral_relevant": True,
            },
        },
        {
            "code": "AP-NTR-VAIDYA-SEVA",
            "name": "Dr. NTR Vaidya Seva (Aarogyasri)",
            "jurisdiction": "Andhra Pradesh",
            "authority": "Dr. NTR Vaidya Seva Trust, Government of Andhra Pradesh",
            "category": "Health Insurance and Treatment Assistance",
            "subcategory": "State Cashless Tertiary Care",
            "beneficiary_category": "Eligible BPL / White Ration Card families in Andhra Pradesh",
            "description": "Andhra Pradesh state health assurance programme providing cashless specialist and tertiary medical care for identified procedures at network hospitals.",
            "eligibility_summary": "Requires an active Andhra Pradesh White / Rice Ration Card or state-verified Vaidya Seva health card.",
            "benefits_summary": "Cashless inpatient and follow-up treatment for listed specialty procedures at empanelled network hospitals.",
            "required_documents": [
                "Identity proof",
                "AP Ration Card / Vaidya Seva Health Card",
                "Income certificate (if applicable)",
                "Relevant medical documents and hospital referral",
            ],
            "application_instructions": "Contact the Aarogya Mithra desk at the empanelled network hospital or verify eligibility through the official state portal.",
            "official_source_name": "Dr. NTR Vaidya Seva Trust (AP)",
            "official_source_url": "https://www.ysraarogyasri.ap.gov.in/",
            "official_application_url": "https://www.ysraarogyasri.ap.gov.in/",
            "state_scope": "Andhra Pradesh",
            "eligibility_rules": {
                "requires_bpl_or_ration": True,
                "healthcare_referral_relevant": True,
            },
        },
        {
            "code": "NHM-JSY",
            "name": "Janani Suraksha Yojana (JSY)",
            "jurisdiction": "Central",
            "authority": "National Health Mission (NHM), Ministry of Health & Family Welfare",
            "category": "Maternal and Pregnancy Benefits",
            "subcategory": "Institutional Delivery Assistance",
            "beneficiary_category": "Pregnant women delivering in public or accredited health facilities",
            "description": "Safe motherhood intervention under the National Health Mission promoting institutional delivery among pregnant women.",
            "eligibility_summary": "Pregnant women meeting NHM state/district criteria for institutional delivery assistance.",
            "benefits_summary": "Cash assistance for institutional delivery and ASHA facilitation support as per NHM norms.",
            "required_documents": [
                "Identity proof",
                "MCP (Mother & Child Protection) Card",
                "Institutional delivery / hospital discharge slip",
            ],
            "application_instructions": "Coordinate with the local PHC/ANM/ASHA register and submit verified institutional delivery details at the public health facility.",
            "official_source_name": "National Health Mission (MoHFW)",
            "official_source_url": "https://nhm.gov.in/index1.php?lang=1&level=3&sublinkid=841&lid=309",
            "official_application_url": "https://nhm.gov.in/index1.php?lang=1&level=3&sublinkid=841&lid=309",
            "state_scope": "All India",
            "eligibility_rules": {
                "gender": "female",
                "min_age": 18,
                "max_age": 49,
                "requires_pregnancy": True,
            },
        },
        {
            "code": "NHM-JSSK",
            "name": "Janani Shishu Suraksha Karyakram (JSSK)",
            "jurisdiction": "Central",
            "authority": "National Health Mission (NHM), Ministry of Health & Family Welfare",
            "category": "Maternal and Pregnancy Benefits",
            "subcategory": "Free Maternity & Sick Infant Care",
            "beneficiary_category": "Pregnant women and sick infants up to 1 year accessing public health facilities",
            "description": "Provides completely free and cashless delivery, diagnostics, medicines, diet, and referral transport in public health institutions.",
            "eligibility_summary": "All pregnant women accessing public health facilities and sick newborns/infants up to 1 year of age.",
            "benefits_summary": "Free delivery (normal/C-section), diagnostics, drugs, diet, and free referral/drop-back transport at public facilities.",
            "required_documents": [
                "MCP Card / Antenatal registration",
                "Public health facility admission or referral slip",
            ],
            "application_instructions": "Available directly at government PHCs, CHCs, Area Hospitals, and District/Teaching Hospitals without income criteria.",
            "official_source_name": "myScheme / NHM (MoHFW)",
            "official_source_url": "https://www.myscheme.gov.in/schemes/jssk",
            "official_application_url": "https://nhm.gov.in/",
            "state_scope": "All India",
            "eligibility_rules": {
                "gender": "female",
                "requires_pregnancy": True,
            },
        },
        {
            "code": "PMMVY",
            "name": "Pradhan Mantri Matru Vandana Yojana (PMMVY)",
            "jurisdiction": "Central",
            "authority": "Ministry of Women and Child Development, Government of India",
            "category": "Maternal and Pregnancy Benefits",
            "subcategory": "Maternity Wage & Nutrition Support",
            "beneficiary_category": "Eligible pregnant women and lactating mothers",
            "description": "Maternity benefit programme providing partial wage compensation and nutrition support during pregnancy and childbirth.",
            "eligibility_summary": "Eligibility is governed by Ministry of Women & Child Development criteria and verified via Anganwadi / health centre registration.",
            "benefits_summary": "Direct Benefit Transfer (DBT) maternity assistance in instalments upon meeting health check-up and immunization milestones.",
            "required_documents": [
                "Identity proof",
                "MCP Card",
                "Income / category certificate (as applicable)",
            ],
            "application_instructions": "Apply through the local Anganwadi Worker (AWW), ASHA facilitation, or the official PMMVY portal.",
            "official_source_name": "Ministry of Women & Child Development",
            "official_source_url": "https://wcd.gov.in/",
            "official_application_url": "https://pmmvy.wcd.gov.in/",
            "state_scope": "All India",
            "eligibility_rules": {
                "gender": "female",
                "min_age": 18,
                "max_age": 49,
                "requires_pregnancy": True,
            },
        },
        {
            "code": "NHM-RBSK",
            "name": "Rashtriya Bal Swasthya Karyakram (RBSK)",
            "jurisdiction": "Central",
            "authority": "Ministry of Health & Family Welfare, Government of India",
            "category": "Child Health and Nutrition",
            "subcategory": "Early Screening & Intervention (0-18 yrs)",
            "beneficiary_category": "Children aged 0-18 years",
            "description": "Child health screening and early intervention services covering 4 Ds: Defects at birth, Deficiencies, Diseases, and Development delays.",
            "eligibility_summary": "Children (0-18 years) screened through Anganwadi centres, government schools, or public health facilities.",
            "benefits_summary": "Free screening, early intervention at District Early Intervention Centres (DEIC), and tertiary referral support.",
            "required_documents": [
                "Parent identity proof / Birth certificate",
                "RBSK screening / referral card",
                "Relevant medical documents",
            ],
            "application_instructions": "Coordinate through the nearest PHC, Anganwadi centre, or District Early Intervention Centre (DEIC).",
            "official_source_name": "RBSK Official Portal (MoHFW)",
            "official_source_url": "https://rbsk.gov.in/",
            "official_application_url": "https://rbsk.gov.in/",
            "state_scope": "All India",
            "eligibility_rules": {
                "min_age": 0,
                "max_age": 18,
                "healthcare_referral_relevant": True,
            },
        },
        {
            "code": "NHM-NPY",
            "name": "Nikshay Poshan Yojana (NPY)",
            "jurisdiction": "Central",
            "authority": "Central TB Division, Ministry of Health & Family Welfare",
            "category": "Other Government Health and Welfare Programmes",
            "subcategory": "Tuberculosis Nutritional Support",
            "beneficiary_category": "All notified Tuberculosis (TB) patients",
            "description": "Centrally sponsored scheme providing nutritional support incentives to tuberculosis patients registered on the Ni-kshay portal.",
            "eligibility_summary": "All patients diagnosed and notified with TB on the official Ni-kshay portal across public or registered private facilities.",
            "benefits_summary": "Monthly nutritional support incentive (DBT) for the duration of active anti-TB treatment as per MoHFW guidelines.",
            "required_documents": [
                "Ni-kshay notification ID / TB treatment card",
                "Identity proof",
            ],
            "application_instructions": "Confirm TB notification on the Ni-kshay portal via the nearest DOTS / TB unit or medical officer.",
            "official_source_name": "Ni-kshay / MoHFW",
            "official_source_url": "https://www.myscheme.gov.in/schemes/npy",
            "official_application_url": "https://nikshay.in/",
            "state_scope": "All India",
            "eligibility_rules": {
                "requires_tb_notification": True,
            },
        },
        {
            "code": "AP-NTR-BHAROSA-OAP",
            "name": "NTR Bharosa Pension – Old Age & Chronic Welfare (AP)",
            "jurisdiction": "Andhra Pradesh",
            "authority": "SERP / Government of Andhra Pradesh",
            "category": "Senior Citizen Welfare",
            "subcategory": "Social Security Pension",
            "beneficiary_category": "Senior citizens (60+ years) from BPL families in Andhra Pradesh",
            "description": "Monthly social security pension for economically vulnerable senior citizens in Andhra Pradesh.",
            "eligibility_summary": "Permanent resident of Andhra Pradesh, BPL household status, and age 60 years or above (subject to exclusion criteria).",
            "benefits_summary": "Monthly social security pension disbursed through Village/Ward Secretariats.",
            "required_documents": [
                "Identity & Age proof",
                "AP Ration Card / BPL verification",
                "Residence proof",
            ],
            "application_instructions": "Apply through the local Grama / Ward Sachivalayam (Village/Ward Secretariat) for MPDO/Municipal Commissioner verification.",
            "official_source_name": "AP Social Security Pensions Portal",
            "official_source_url": "https://sspensions.ap.gov.in/",
            "official_application_url": "https://sspensions.ap.gov.in/",
            "state_scope": "Andhra Pradesh",
            "eligibility_rules": {
                "min_age": 60,
                "requires_bpl_or_ration": True,
            },
        },
        {
            "code": "AP-NTR-BHAROSA-PWD",
            "name": "NTR Bharosa Pension – Persons with Disabilities (AP)",
            "jurisdiction": "Andhra Pradesh",
            "authority": "SERP / Government of Andhra Pradesh",
            "category": "Disability Assistance",
            "subcategory": "Disability Social Security Pension",
            "beneficiary_category": "Persons with verified disabilities from BPL families in Andhra Pradesh",
            "description": "Monthly financial assistance for persons with verified disabilities in Andhra Pradesh.",
            "eligibility_summary": "Permanent resident of Andhra Pradesh with SADAREM/official disability certificate and BPL eligibility.",
            "benefits_summary": "Monthly disability pension disbursed through Village/Ward Secretariats as per state norms.",
            "required_documents": [
                "Identity proof",
                "SADAREM / Official Disability Certificate",
                "AP Ration Card / BPL verification",
            ],
            "application_instructions": "Apply at the local Grama / Ward Sachivalayam with a valid SADAREM disability certificate.",
            "official_source_name": "AP Social Security Pensions Portal",
            "official_source_url": "https://sspensions.ap.gov.in/",
            "official_application_url": "https://sspensions.ap.gov.in/",
            "state_scope": "Andhra Pradesh",
            "eligibility_rules": {
                "requires_disability": True,
                "requires_bpl_or_ration": True,
            },
        },
        {
            "code": "AP-108-104-ACCESS",
            "name": "Andhra Pradesh 108 Emergency & 104 Mobile Health Access",
            "jurisdiction": "Andhra Pradesh",
            "authority": "Department of Health, Medical & Family Welfare, Govt of AP",
            "category": "Transportation and Emergency Access Assistance",
            "subcategory": "Public Emergency & Rural Outreach Transport",
            "beneficiary_category": "Residents of Andhra Pradesh needing emergency medical transport",
            "description": "State-operated free 108 emergency ambulance response and 104 rural mobile medical unit services.",
            "eligibility_summary": "Available across Andhra Pradesh for medical emergencies (108) and rural PHC outreach (104).",
            "benefits_summary": "Toll-free emergency ambulance transport to nearest public/network hospital.",
            "required_documents": [
                "No prior documents required for emergency 108 call",
            ],
            "application_instructions": "In any medical emergency, dial 108 or 112 directly. MediBridge does not dispatch 108 ambulances.",
            "official_source_name": "AP Health, Medical & Family Welfare",
            "official_source_url": "https://hmfw.ap.gov.in/",
            "official_application_url": "https://hmfw.ap.gov.in/",
            "state_scope": "Andhra Pradesh",
            "eligibility_rules": {},
        },
    ]

    for spec in schemes:
        existing = db.scalar(
            select(GovernmentScheme).where(GovernmentScheme.code == spec["code"])
        )
        if existing is None:
            db.add(
                GovernmentScheme(
                    code=spec["code"],
                    name=spec["name"],
                    jurisdiction=spec["jurisdiction"],
                    authority=spec["authority"],
                    category=spec["category"],
                    subcategory=spec["subcategory"],
                    beneficiary_category=spec["beneficiary_category"],
                    description=spec["description"],
                    eligibility_summary=spec["eligibility_summary"],
                    benefits_summary=spec["benefits_summary"],
                    required_documents=spec["required_documents"],
                    application_instructions=spec["application_instructions"],
                    official_source_name=spec["official_source_name"],
                    official_source_url=spec["official_source_url"],
                    official_application_url=spec["official_application_url"],
                    source_verified_at=verified_date,
                    next_review_date=next_review,
                    data_confidence="verified_official_source",
                    version=1,
                    is_live_api=False,
                    state_scope=spec["state_scope"],
                    eligibility_rules=spec["eligibility_rules"],
                    is_active=True,
                )
            )
        else:
            existing.name = spec["name"]
            existing.jurisdiction = spec["jurisdiction"]
            existing.authority = spec["authority"]
            existing.category = spec["category"]
            existing.subcategory = spec["subcategory"]
            existing.beneficiary_category = spec["beneficiary_category"]
            existing.description = spec["description"]
            existing.eligibility_summary = spec["eligibility_summary"]
            existing.benefits_summary = spec["benefits_summary"]
            existing.required_documents = spec["required_documents"]
            existing.application_instructions = spec["application_instructions"]
            existing.official_source_name = spec["official_source_name"]
            existing.official_source_url = spec["official_source_url"]
            existing.official_application_url = spec["official_application_url"]
            existing.source_verified_at = verified_date
            existing.next_review_date = next_review
            existing.data_confidence = "verified_official_source"
            existing.state_scope = spec["state_scope"]
            existing.eligibility_rules = spec["eligibility_rules"]


def _seed_connected_workflow_scenarios(
    *,
    db: Session,
    now: datetime,
    clinic: Organization,
    hospital: Organization,
    primary_clinic_user: User,
    primary_hospital_user: User,
    primary_asha_user: User,
    pat3: Patient,
    pat4: Patient,
    pat5: Patient,
    med_dept: Department | None,
    card_dept: Department | None,
) -> None:
    """Seed connected Referral -> Hospital -> ASHA -> Scheme/Transport demo scenarios."""
    pmjay = db.scalar(select(GovernmentScheme).where(GovernmentScheme.code == "AB-PMJAY"))
    ntr_vaidya = db.scalar(
        select(GovernmentScheme).where(GovernmentScheme.code == "AP-NTR-VAIDYA-SEVA")
    )
    rbsk = db.scalar(select(GovernmentScheme).where(GovernmentScheme.code == "NHM-RBSK"))

    # REF-DEMO-003: Submitted (Scenario A - New incoming referral for Hospital Inbox)
    if db.scalar(select(Referral).where(Referral.referral_code == "REF-DEMO-003")) is None:
        ref3 = Referral(
            referral_code="REF-DEMO-003",
            patient_id=pat3.id,
            referring_clinic_id=clinic.id,
            referring_user_id=primary_clinic_user.id,
            receiving_hospital_id=hospital.id,
            department_id=med_dept.id if med_dept else None,
            requested_department_name="General Medicine",
            referral_reason="Elevated HbA1c (8.4%) and chronic joint pain needing specialist review.",
            clinical_notes="Patient requests cashless scheme guidance if inpatient care is advised.",
            urgency=ReferralUrgency.ROUTINE,
            status=ReferralStatus.SUBMITTED,
            consent_confirmed=True,
        )
        db.add(ref3)
        db.flush()
        db.add(
            ReferralStatusHistory(
                referral_id=ref3.id,
                from_status=None,
                to_status=ReferralStatus.SUBMITTED,
                changed_by_user_id=primary_clinic_user.id,
                notes="Referral submitted by Arogya Primary Health Clinic",
            )
        )
        db.add(
            Notification(
                user_id=primary_hospital_user.id,
                organization_id=hospital.id,
                title="New Incoming Referral (REF-DEMO-003)",
                message="Arogya Primary Health Clinic referred Lakshmi Narayana (Demo) for General Medicine.",
                category="referral_new",
                related_entity_type="referral",
                related_entity_id=str(ref3.id),
            )
        )

    # REF-DEMO-004: ASHA Assigned (New assignment awaiting Sunita Devi acknowledgement)
    if db.scalar(select(Referral).where(Referral.referral_code == "REF-DEMO-004")) is None:
        ref4 = Referral(
            referral_code="REF-DEMO-004",
            patient_id=pat4.id,
            referring_clinic_id=clinic.id,
            referring_user_id=primary_clinic_user.id,
            receiving_hospital_id=hospital.id,
            department_id=med_dept.id if med_dept else None,
            requested_department_name="General Medicine",
            referral_reason="Pediatric recurrent wheezing; needs specialist respiratory evaluation.",
            clinical_notes="Parents need guidance on RBSK / AB-PMJAY child coverage and travel.",
            urgency=ReferralUrgency.URGENT,
            status=ReferralStatus.ASHA_ASSIGNED,
            reviewed_by_user_id=primary_hospital_user.id,
            consent_confirmed=True,
        )
        db.add(ref4)
        db.flush()
        db.add_all(
            [
                ReferralStatusHistory(
                    referral_id=ref4.id,
                    from_status=None,
                    to_status=ReferralStatus.SUBMITTED,
                    changed_by_user_id=primary_clinic_user.id,
                    notes="Referral submitted by clinic",
                ),
                ReferralStatusHistory(
                    referral_id=ref4.id,
                    from_status=ReferralStatus.SUBMITTED,
                    to_status=ReferralStatus.APPROVED,
                    changed_by_user_id=primary_hospital_user.id,
                    notes="Approved for outpatient respiratory evaluation",
                ),
                ReferralStatusHistory(
                    referral_id=ref4.id,
                    from_status=ReferralStatus.APPROVED,
                    to_status=ReferralStatus.ASHA_ASSIGNED,
                    changed_by_user_id=primary_hospital_user.id,
                    notes="Assigned to Sunita Devi for family outreach and RBSK guidance",
                ),
            ]
        )
        db.add(
            AshaAssignment(
                referral_id=ref4.id,
                patient_id=pat4.id,
                hospital_id=hospital.id,
                asha_user_id=primary_asha_user.id,
                requested_by_user_id=primary_hospital_user.id,
                requested_at=now - timedelta(hours=3),
                assigned_by_user_id=primary_hospital_user.id,
                assigned_at=now - timedelta(hours=2),
                is_active=True,
                assignment_status=AshaAssignmentStatus.ASSIGNED,
                contact_status=ContactStatus.NOT_CONTACTED,
                assistance_categories=[
                    "Patient contact",
                    "Government health scheme guidance",
                    "Transportation coordination",
                ],
                assistance_description="Contact family to confirm visit availability and review RBSK child health documentation.",
                priority="URGENT",
                service_district=pat4.district,
                service_village=pat4.village,
                notes="Please call parent before 6 PM and confirm if community transport is needed.",
            )
        )
        db.add(
            Notification(
                user_id=primary_asha_user.id,
                organization_id=primary_asha_user.memberships[0].organization_id,
                title="New Patient Assignment (REF-DEMO-004)",
                message="You have been assigned to assist Master Karthikeya (Demo) (Visakhapatnam).",
                category="asha_assignment",
                related_entity_type="referral",
                related_entity_id=str(ref4.id),
            )
        )

    # REF-DEMO-005: Active ASHA Coordination (Patient Contacted + Appointment + Scheme + Transport)
    if db.scalar(select(Referral).where(Referral.referral_code == "REF-DEMO-005")) is None:
        ref5 = Referral(
            referral_code="REF-DEMO-005",
            patient_id=pat5.id,
            referring_clinic_id=clinic.id,
            referring_user_id=primary_clinic_user.id,
            receiving_hospital_id=hospital.id,
            department_id=card_dept.id if card_dept else None,
            requested_department_name="Cardiology",
            referral_reason="Post-operative thyroid and cardiac follow-up requiring scheduled OPD review.",
            clinical_notes="Patient lives in Mangalagiri; needs transport and scheme documentation.",
            urgency=ReferralUrgency.ROUTINE,
            status=ReferralStatus.VISIT_SCHEDULED,
            reviewed_by_user_id=primary_hospital_user.id,
            consent_confirmed=True,
        )
        db.add(ref5)
        db.flush()
        db.add_all(
            [
                ReferralStatusHistory(
                    referral_id=ref5.id,
                    from_status=None,
                    to_status=ReferralStatus.SUBMITTED,
                    changed_by_user_id=primary_clinic_user.id,
                    notes="Referral submitted by clinic",
                ),
                ReferralStatusHistory(
                    referral_id=ref5.id,
                    from_status=ReferralStatus.SUBMITTED,
                    to_status=ReferralStatus.APPROVED,
                    changed_by_user_id=primary_hospital_user.id,
                    notes="Approved for Cardiology OPD",
                ),
                ReferralStatusHistory(
                    referral_id=ref5.id,
                    from_status=ReferralStatus.APPROVED,
                    to_status=ReferralStatus.VISIT_SCHEDULED,
                    changed_by_user_id=primary_hospital_user.id,
                    notes="OPD Appointment scheduled",
                ),
            ]
        )
        db.add(
            Appointment(
                referral_id=ref5.id,
                patient_id=pat5.id,
                hospital_id=hospital.id,
                department_id=card_dept.id if card_dept else None,
                department_name="Cardiology",
                appointment_date=date.today() + timedelta(days=3),
                appointment_time=time(10, 30),
                assigned_doctor_name="Dr. Vikramaditya Rao",
                instructions="Bring previous TSH report and discharge summary.",
                status=AppointmentStatus.SCHEDULED,
                created_by_user_id=primary_hospital_user.id,
            )
        )
        db.add(
            AshaAssignment(
                referral_id=ref5.id,
                patient_id=pat5.id,
                hospital_id=hospital.id,
                asha_user_id=primary_asha_user.id,
                requested_by_user_id=primary_hospital_user.id,
                requested_at=now - timedelta(days=2),
                assigned_by_user_id=primary_hospital_user.id,
                assigned_at=now - timedelta(days=2),
                is_active=True,
                assignment_status=AshaAssignmentStatus.PATIENT_CONTACTED,
                contact_status=ContactStatus.AGREED_TO_VISIT,
                assistance_categories=[
                    "Appointment reminders",
                    "Government health scheme guidance",
                    "Transportation coordination",
                ],
                assistance_description="Remind patient of Cardiology OPD slot and coordinate NTR Vaidya Seva / transport.",
                priority="ROUTINE",
                service_district=pat5.district,
                service_village=pat5.village,
                notes="Patient agreed to visit; arrange morning pickup from Mangalagiri.",
            )
        )
        db.add(
            Followup(
                referral_id=ref5.id,
                asha_user_id=primary_asha_user.id,
                contact_status=ContactStatus.AGREED_TO_VISIT,
                contacted_at=now - timedelta(days=1),
                patient_response="Confirmed availability for morning OPD slot.",
                notes="Verified Aadhaar and Ration Card availability during call.",
            )
        )
        if ntr_vaidya is not None:
            sc5 = SchemeApplication(
                referral_id=ref5.id,
                patient_id=pat5.id,
                scheme_id=ntr_vaidya.id,
                assisted_by_user_id=primary_asha_user.id,
                status=SchemeApplicationStatus.IN_PROGRESS,
                assistance_required="Collect AP Ration Card copy for Aarogya Mithra verification",
                document_checklist=[
                    {"name": "Identity proof (Aadhaar Card)", "collected": True, "notes": None},
                    {"name": "AP Ration Card / Vaidya Seva Health Card", "collected": True, "notes": None},
                    {"name": "Relevant medical documents and hospital referral", "collected": False, "notes": None},
                ],
                notes="Patient holds AP White Ration Card; hospital Aarogya Mithra verification pending.",
            )
            db.add(sc5)
            db.flush()
            db.add(
                SchemeAssistanceHistory(
                    application_id=sc5.id,
                    from_status=None,
                    to_status=SchemeApplicationStatus.IN_PROGRESS,
                    changed_by_user_id=primary_asha_user.id,
                    notes="Collected Aadhaar and Ration Card copies for NTR Vaidya Seva verification.",
                )
            )
        if pmjay is not None:
            sc5b = SchemeApplication(
                referral_id=ref5.id,
                patient_id=pat5.id,
                scheme_id=pmjay.id,
                assisted_by_user_id=primary_asha_user.id,
                status=SchemeApplicationStatus.DOCUMENTS_REQUIRED,
                assistance_required="Check SECC / Ayushman Bharat eligibility at hospital desk",
                document_checklist=[
                    {"name": "Identity proof (Aadhaar Card)", "collected": True, "notes": None},
                    {"name": "Ration Card / Family ID", "collected": False, "notes": None},
                ],
                notes="Pending family ID verification.",
            )
            db.add(sc5b)
            db.flush()
            db.add(
                SchemeAssistanceHistory(
                    application_id=sc5b.id,
                    from_status=None,
                    to_status=SchemeApplicationStatus.DOCUMENTS_REQUIRED,
                    changed_by_user_id=primary_asha_user.id,
                    notes="Opened AB-PMJAY document checklist.",
                )
            )
        tr5 = TransportRequest(
            referral_id=ref5.id,
            patient_id=pat5.id,
            hospital_id=hospital.id,
            requested_by_user_id=primary_asha_user.id,
            assigned_coordinator_name=primary_asha_user.full_name,
            transport_required=True,
            pickup_location="Ward 6, Mangalagiri Bus Stand",
            destination_hospital_name=hospital.name,
            required_date=date.today() + timedelta(days=3),
            preferred_time="08:30",
            transport_requirement="General transport",
            priority="ROUTINE",
            provider_name="Community Health Volunteer Van",
            contact_person="Ramesh Babu",
            contact_phone="+91-9848099887",
            confirmed_pickup_time="08:15 AM",
            arrangement_notes="Confirmed pickup with community volunteer driver.",
            status=TransportStatus.ARRANGED,
        )
        db.add(tr5)
        db.flush()
        db.add(
            TransportCoordinationHistory(
                transport_request_id=tr5.id,
                from_status=None,
                to_status=TransportStatus.ARRANGED,
                changed_by_user_id=primary_asha_user.id,
                notes="Confirmed community van pickup at 08:15 AM.",
            )
        )

    # REF-DEMO-006: Completed End-to-End Case (Completed Referral + Completed ASHA + Scheme + Transport)
    if db.scalar(select(Referral).where(Referral.referral_code == "REF-DEMO-006")) is None:
        pat1_ref = db.scalar(select(Patient).where(Patient.patient_code == "PAT-DEMO-001"))
        if pat1_ref is not None:
            ref6 = Referral(
                referral_code="REF-DEMO-006",
                patient_id=pat1_ref.id,
                referring_clinic_id=clinic.id,
                referring_user_id=primary_clinic_user.id,
                receiving_hospital_id=hospital.id,
                department_id=med_dept.id if med_dept else None,
                requested_department_name="General Medicine",
                referral_reason="Completed follow-up for severe anemia and blood pressure stabilization.",
                urgency=ReferralUrgency.ROUTINE,
                status=ReferralStatus.COMPLETED,
                reviewed_by_user_id=primary_hospital_user.id,
                attendance_confirmed_by_user_id=primary_hospital_user.id,
                attendance_confirmed_at=now - timedelta(days=1),
                completed_at=now - timedelta(days=1),
                consent_confirmed=True,
            )
            db.add(ref6)
            db.flush()
            db.add(
                AshaAssignment(
                    referral_id=ref6.id,
                    patient_id=pat1_ref.id,
                    hospital_id=hospital.id,
                    asha_user_id=primary_asha_user.id,
                    requested_by_user_id=primary_hospital_user.id,
                    requested_at=now - timedelta(days=4),
                    assigned_by_user_id=primary_hospital_user.id,
                    assigned_at=now - timedelta(days=4),
                    is_active=False,
                    assignment_status=AshaAssignmentStatus.COMPLETED,
                    contact_status=ContactStatus.VISITED,
                    assistance_categories=["Patient contact", "Transportation coordination"],
                    assistance_description="Assisted patient in attending hospital OPD.",
                    priority="ROUTINE",
                    service_district=pat1_ref.district,
                    service_village=pat1_ref.village,
                    notes="Patient attended hospital OPD and received treatment plan.",
                )
            )
            if rbsk is not None:
                sc6 = SchemeApplication(
                    referral_id=ref6.id,
                    patient_id=pat1_ref.id,
                    scheme_id=rbsk.id,
                    assisted_by_user_id=primary_asha_user.id,
                    status=SchemeApplicationStatus.COMPLETED,
                    assistance_required="Completed scheme counselling",
                    document_checklist=[
                        {"name": "Identity proof", "collected": True, "notes": None}
                    ],
                    notes="Scheme guidance completed.",
                )
                db.add(sc6)
                db.flush()
                db.add(
                    SchemeAssistanceHistory(
                        application_id=sc6.id,
                        from_status=None,
                        to_status=SchemeApplicationStatus.COMPLETED,
                        changed_by_user_id=primary_asha_user.id,
                        notes="Completed scheme assistance case.",
                    )
                )
            tr6 = TransportRequest(
                referral_id=ref6.id,
                patient_id=pat1_ref.id,
                hospital_id=hospital.id,
                requested_by_user_id=primary_asha_user.id,
                assigned_coordinator_name=primary_asha_user.full_name,
                transport_required=True,
                pickup_location="Cholapur PHC Gate",
                destination_hospital_name=hospital.name,
                required_date=date.today() - timedelta(days=1),
                preferred_time="09:00",
                transport_requirement="General transport",
                priority="ROUTINE",
                provider_name="Panchayat Auto Service",
                status=TransportStatus.COMPLETED,
            )
            db.add(tr6)
            db.flush()
            db.add(
                TransportCoordinationHistory(
                    transport_request_id=tr6.id,
                    from_status=None,
                    to_status=TransportStatus.COMPLETED,
                    changed_by_user_id=primary_asha_user.id,
                    notes="Patient safely reached hospital and returned home.",
                )
            )


if __name__ == "__main__":
    seed_development_data()
