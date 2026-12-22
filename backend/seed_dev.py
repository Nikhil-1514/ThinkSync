"""Development and demo database seeding script.

Run this ONLY in development/demo environments:
    python seed_dev.py
"""

from sqlalchemy import select

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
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


def seed_development_data() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing_org = db.scalar(select(Organization).limit(1))
        if existing_org is not None:
            print("Database already contains organizations; skipping seed.")
            return

        # 1. Service Areas
        area_north = ServiceArea(
            name="Rampur Block",
            district="Varanasi",
            block_or_ward="Block A",
            pincode="221001",
        )
        area_south = ServiceArea(
            name="Chiraigaon Ward",
            district="Varanasi",
            block_or_ward="Ward 14",
            pincode="221112",
        )
        db.add_all([area_north, area_south])
        db.flush()

        # 2. Organizations
        clinic = Organization(
            name="Arogya Primary Health Clinic",
            org_type=OrganizationType.CLINIC,
            registration_code="CLN-VNS-001",
            phone="+91-542-2201100",
            email="contact@arogyaclinic.demo",
            address="14 Station Road, Rampur",
            district="Varanasi",
            state="Uttar Pradesh",
        )
        hospital = Organization(
            name="District Apex Referral Hospital",
            org_type=OrganizationType.HOSPITAL,
            registration_code="HSP-VNS-001",
            phone="+91-542-2508800",
            email="referrals@districtapex.demo",
            address="Medical College Enclave, Varanasi",
            district="Varanasi",
            state="Uttar Pradesh",
        )
        asha_org = Organization(
            name="Varanasi Community Health Network",
            org_type=OrganizationType.COMMUNITY_HEALTH_ORG,
            registration_code="CHO-VNS-001",
            phone="+91-542-2409900",
            email="coord@vnshealthnet.demo",
            address="Block Health Office, Chiraigaon",
            district="Varanasi",
            state="Uttar Pradesh",
        )
        db.add_all([clinic, hospital, asha_org])
        db.flush()

        # 3. Hospital Departments
        depts = [
            Department(
                hospital_id=hospital.id,
                name="Cardiology",
                specialty_code="CARD",
                description="Cardiac diagnostics and interventional care",
            ),
            Department(
                hospital_id=hospital.id,
                name="Obstetrics & Gynecology",
                specialty_code="OBGYN",
                description="High-risk maternal and antenatal care",
            ),
            Department(
                hospital_id=hospital.id,
                name="General Medicine",
                specialty_code="MED",
                description="Internal medicine and infectious disease",
            ),
            Department(
                hospital_id=hospital.id,
                name="Pulmonology",
                specialty_code="PULM",
                description="Respiratory and TB referral unit",
            ),
        ]
        db.add_all(depts)

        # 4. Users & Memberships (Demo password: DemoUser@123)
        demo_pw = hash_password("DemoUser@123")

        clinic_doctor = User(
            email="doctor@clinic.medibridge.demo",
            hashed_password=demo_pw,
            full_name="Dr. Ananya Sharma",
            phone="+91-9839011001",
        )
        clinic_admin = User(
            email="admin@clinic.medibridge.demo",
            hashed_password=demo_pw,
            full_name="Rajesh Verma",
            phone="+91-9839011002",
        )
        hospital_reviewer = User(
            email="reviewer@hospital.medibridge.demo",
            hashed_password=demo_pw,
            full_name="Dr. Vikramaditya Rao",
            phone="+91-9839022001",
        )
        hospital_admin = User(
            email="admin@hospital.medibridge.demo",
            hashed_password=demo_pw,
            full_name="Meera Nair",
            phone="+91-9839022002",
        )
        asha_worker_1 = User(
            email="asha1@community.medibridge.demo",
            hashed_password=demo_pw,
            full_name="Sunita Devi",
            phone="+91-9839033001",
        )
        asha_worker_2 = User(
            email="asha2@community.medibridge.demo",
            hashed_password=demo_pw,
            full_name="Kavita Yadav",
            phone="+91-9839033002",
        )
        platform_admin = User(
            email="platform@medibridge.demo",
            hashed_password=demo_pw,
            full_name="MediBridge Platform Admin",
            phone="+91-9839000001",
            is_platform_admin=True,
        )

        db.add_all(
            [
                clinic_doctor,
                clinic_admin,
                hospital_reviewer,
                hospital_admin,
                asha_worker_1,
                asha_worker_2,
                platform_admin,
            ]
        )
        db.flush()

        db.add_all(
            [
                OrganizationMembership(
                    user_id=clinic_doctor.id,
                    organization_id=clinic.id,
                    role=UserRole.CLINIC_DOCTOR,
                ),
                OrganizationMembership(
                    user_id=clinic_admin.id,
                    organization_id=clinic.id,
                    role=UserRole.CLINIC_ADMIN,
                ),
                OrganizationMembership(
                    user_id=hospital_reviewer.id,
                    organization_id=hospital.id,
                    role=UserRole.HOSPITAL_REVIEWER,
                ),
                OrganizationMembership(
                    user_id=hospital_admin.id,
                    organization_id=hospital.id,
                    role=UserRole.HOSPITAL_ADMIN,
                ),
                OrganizationMembership(
                    user_id=asha_worker_1.id,
                    organization_id=asha_org.id,
                    role=UserRole.ASHA_WORKER,
                ),
                OrganizationMembership(
                    user_id=asha_worker_2.id,
                    organization_id=asha_org.id,
                    role=UserRole.ASHA_WORKER,
                ),
            ]
        )

        db.add_all(
            [
                AshaProfile(
                    user_id=asha_worker_1.id,
                    organization_id=asha_org.id,
                    service_area_id=area_north.id,
                    worker_code="ASHA-VNS-101",
                    is_available=True,
                    max_active_assignments=12,
                    languages_spoken="Hindi, Bhojpuri",
                ),
                AshaProfile(
                    user_id=asha_worker_2.id,
                    organization_id=asha_org.id,
                    service_area_id=area_south.id,
                    worker_code="ASHA-VNS-102",
                    is_available=True,
                    max_active_assignments=12,
                    languages_spoken="Hindi",
                ),
            ]
        )

        db.commit()
        print("Development demo data seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_development_data()
