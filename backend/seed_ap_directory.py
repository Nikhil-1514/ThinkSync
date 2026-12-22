"""Idempotent Andhra Pradesh healthcare directory seed script (Development/Demo only).

Safe to run multiple times:
    python seed_ap_directory.py
"""

import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import (
    AshaProfile,
    Department,
    DiagnosticCentre,
    HospitalDoctor,
    Organization,
    OrganizationMembership,
    OrganizationType,
    ServiceArea,
    User,
    UserRole,
)

AP_HOSPITALS = [
    {
        "code": "AP-HSP-KGH-VSP",
        "name": "King George Hospital (KGH)",
        "facility_type": "Government Hospital",
        "district": "Visakhapatnam",
        "mandal": "Visakhapatnam Urban",
        "town": "Maharanipeta",
        "address": "Maharanipeta, Visakhapatnam, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Neurology", "Orthopaedics", "Paediatrics", "Gynaecology", "ENT", "Ophthalmology", "General Surgery"],
    },
    {
        "code": "AP-HSP-GGH-GNT",
        "name": "Government General Hospital, Guntur",
        "facility_type": "Government Hospital",
        "district": "Guntur",
        "mandal": "Guntur East",
        "town": "Guntur",
        "address": "Sambasiva Pet, Guntur, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Neurology", "Orthopaedics", "Gynaecology", "Dermatology", "General Surgery"],
    },
    {
        "code": "AP-HSP-GGH-KKD",
        "name": "Government General Hospital, Kakinada",
        "facility_type": "Government Hospital",
        "district": "Kakinada",
        "mandal": "Kakinada Urban",
        "town": "Kakinada",
        "address": "Rangaraya Medical College Campus, Kakinada, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Paediatrics", "Gynaecology", "Orthopaedics", "Ophthalmology"],
    },
    {
        "code": "AP-HSP-GGH-VJA",
        "name": "Government General Hospital, Vijayawada",
        "facility_type": "Government Hospital",
        "district": "NTR",
        "mandal": "Vijayawada Central",
        "town": "Vijayawada",
        "address": "Gunadala / Suryaraopet, Vijayawada, NTR District, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Neurology", "Paediatrics", "ENT", "General Surgery"],
    },
    {
        "code": "AP-HSP-SVRR-TPT",
        "name": "SVRR Government General Hospital, Tirupati",
        "facility_type": "Government Hospital",
        "district": "Tirupati",
        "mandal": "Tirupati Urban",
        "town": "Tirupati",
        "address": "Alipiri Road, Tirupati, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Neurology", "Orthopaedics", "Paediatrics", "Dermatology"],
    },
    {
        "code": "AP-HSP-AH-AKP",
        "name": "Area Hospital, Anakapalli",
        "facility_type": "Area Hospital",
        "district": "Anakapalli",
        "mandal": "Anakapalli",
        "town": "Anakapalli",
        "address": "Main Road, Anakapalli, Andhra Pradesh",
        "depts": ["General Medicine", "Paediatrics", "Gynaecology", "Orthopaedics"],
    },
    {
        "code": "AP-HSP-DH-VZM",
        "name": "District Hospital, Vizianagaram",
        "facility_type": "District Hospital",
        "district": "Vizianagaram",
        "mandal": "Vizianagaram",
        "town": "Vizianagaram",
        "address": "Cantonment Area, Vizianagaram, Andhra Pradesh",
        "depts": ["General Medicine", "Paediatrics", "Gynaecology", "General Surgery", "ENT"],
    },
    {
        "code": "AP-HSP-DH-SKL",
        "name": "Government General Hospital, Srikakulam",
        "facility_type": "District Hospital",
        "district": "Srikakulam",
        "mandal": "Srikakulam",
        "town": "Srikakulam",
        "address": "Balaga, Srikakulam, Andhra Pradesh",
        "depts": ["General Medicine", "Paediatrics", "Gynaecology", "Orthopaedics"],
    },
    {
        "code": "AP-HSP-GGH-RJM",
        "name": "Government General Hospital, Rajamahendravaram",
        "facility_type": "Government Hospital",
        "district": "East Godavari",
        "mandal": "Rajamahendravaram Urban",
        "town": "Rajamahendravaram",
        "address": "Korukonda Road, Rajamahendravaram, East Godavari, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Gynaecology", "Paediatrics", "Ophthalmology"],
    },
    {
        "code": "AP-HSP-DH-ELR",
        "name": "Government General Hospital, Eluru",
        "facility_type": "District Hospital",
        "district": "West Godavari",
        "mandal": "Eluru",
        "town": "Eluru",
        "address": "Powerpet, Eluru, Andhra Pradesh",
        "depts": ["General Medicine", "Paediatrics", "Gynaecology", "General Surgery"],
    },
    {
        "code": "AP-HSP-DH-MTM",
        "name": "Government General Hospital, Machilipatnam",
        "facility_type": "District Hospital",
        "district": "Krishna",
        "mandal": "Machilipatnam",
        "town": "Machilipatnam",
        "address": "Chilakalapudi, Machilipatnam, Krishna District, Andhra Pradesh",
        "depts": ["General Medicine", "Paediatrics", "Gynaecology", "Orthopaedics"],
    },
    {
        "code": "AP-HSP-DH-CTR",
        "name": "District Hospital, Chittoor",
        "facility_type": "District Hospital",
        "district": "Chittoor",
        "mandal": "Chittoor",
        "town": "Chittoor",
        "address": "Kattamanchi, Chittoor, Andhra Pradesh",
        "depts": ["General Medicine", "Paediatrics", "Gynaecology", "ENT"],
    },
    {
        "code": "AP-HSP-GGH-OGL",
        "name": "Government General Hospital, Ongole",
        "facility_type": "Government Hospital",
        "district": "Prakasam",
        "mandal": "Ongole",
        "town": "Ongole",
        "address": "Bhagyanagar, Ongole, Prakasam District, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Gynaecology", "Orthopaedics"],
    },
    {
        "code": "AP-HSP-GGH-NLR",
        "name": "Government General Hospital, Nellore",
        "facility_type": "Government Hospital",
        "district": "Nellore",
        "mandal": "Nellore Urban",
        "town": "Nellore",
        "address": "ACSR Medical College Campus, Nellore, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Neurology", "Gynaecology", "Paediatrics"],
    },
    {
        "code": "AP-HSP-GGH-KNL",
        "name": "Government General Hospital, Kurnool",
        "facility_type": "Government Hospital",
        "district": "Kurnool",
        "mandal": "Kurnool Urban",
        "town": "Kurnool",
        "address": "Budhwarpet, Kurnool, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Neurology", "Orthopaedics", "General Surgery"],
    },
    {
        "code": "AP-HSP-GGH-ATP",
        "name": "Government General Hospital, Anantapur",
        "facility_type": "Government Hospital",
        "district": "Anantapur",
        "mandal": "Anantapur",
        "town": "Anantapur",
        "address": "Sai Nagar, Anantapur, Andhra Pradesh",
        "depts": ["General Medicine", "Paediatrics", "Gynaecology", "Orthopaedics"],
    },
    {
        "code": "AP-HSP-GGH-KDP",
        "name": "Government General Hospital, Kadapa",
        "facility_type": "Government Hospital",
        "district": "Kadapa",
        "mandal": "Kadapa",
        "town": "Kadapa",
        "address": "RIMS Campus, Kadapa, Andhra Pradesh",
        "depts": ["General Medicine", "Cardiology", "Paediatrics", "Dermatology", "General Surgery"],
    },
    {
        "code": "AP-CHC-CDV-DEMO",
        "name": "Chodavaram Community Health Centre (Demo)",
        "facility_type": "Community Health Centre (CHC)",
        "district": "Anakapalli",
        "mandal": "Chodavaram",
        "town": "Chodavaram",
        "address": "Sample CHC Road, Chodavaram, Anakapalli (Demo)",
        "depts": ["General Medicine", "Paediatrics", "Gynaecology"],
    },
    {
        "code": "AP-PVT-AMR-DEMO",
        "name": "Amaravati Multi-Speciality Hospital (Demo)",
        "facility_type": "Multi-speciality Hospital",
        "district": "Guntur",
        "mandal": "Mangalagiri",
        "town": "Mangalagiri",
        "address": "Sample Health Corridor, Mangalagiri, Guntur (Demo)",
        "depts": ["General Medicine", "Cardiology", "Neurology", "Orthopaedics"],
    },
]

AP_DIAGNOSTIC_CENTRES = [
    {
        "code": "AP-DC-VSP-GGH",
        "name": "Government General Hospital Diagnostic Department",
        "centre_type": "Hospital-based",
        "district": "Visakhapatnam",
        "mandal": "Visakhapatnam Urban",
        "location": "Maharanipeta, Visakhapatnam",
        "is_demo": False,
    },
    {
        "code": "AP-DC-VSP-KGH",
        "name": "King George Hospital Diagnostic Department",
        "centre_type": "Hospital-based",
        "district": "Visakhapatnam",
        "mandal": "Visakhapatnam Urban",
        "location": "KGH Campus, Visakhapatnam",
        "is_demo": False,
    },
    {
        "code": "AP-DC-AKP-GH",
        "name": "Government Hospital Diagnostic Department",
        "centre_type": "Government",
        "district": "Anakapalli",
        "mandal": "Anakapalli",
        "location": "Area Hospital Campus, Anakapalli",
        "is_demo": False,
    },
    {
        "code": "AP-DC-VZM-DH",
        "name": "District Hospital Diagnostic Department",
        "centre_type": "Government",
        "district": "Vizianagaram",
        "mandal": "Vizianagaram",
        "location": "Cantonment, Vizianagaram",
        "is_demo": False,
    },
    {
        "code": "AP-DC-GNT-GGH",
        "name": "Government General Hospital Diagnostic Department",
        "centre_type": "Hospital-based",
        "district": "Guntur",
        "mandal": "Guntur East",
        "location": "Sambasiva Pet, Guntur",
        "is_demo": False,
    },
    {
        "code": "AP-DC-KKD-GGH",
        "name": "Government General Hospital Diagnostic Department",
        "centre_type": "Hospital-based",
        "district": "Kakinada",
        "mandal": "Kakinada Urban",
        "location": "RMC Campus, Kakinada",
        "is_demo": False,
    },
    {
        "code": "AP-DC-NTR-VJA",
        "name": "Government General Hospital Diagnostic Department – Vijayawada",
        "centre_type": "Hospital-based",
        "district": "NTR",
        "mandal": "Vijayawada Central",
        "location": "Vijayawada, NTR District",
        "is_demo": False,
    },
    {
        "code": "AP-DC-TPT-GGH",
        "name": "Government General Hospital Diagnostic Department",
        "centre_type": "Hospital-based",
        "district": "Tirupati",
        "mandal": "Tirupati Urban",
        "location": "Alipiri Road, Tirupati",
        "is_demo": False,
    },
    {
        "code": "AP-DC-SKL-DEMO",
        "name": "Srikakulam Central Diagnostics (Demo)",
        "centre_type": "Private",
        "district": "Srikakulam",
        "mandal": "Srikakulam",
        "location": "GT Road, Srikakulam (Sample)",
        "is_demo": True,
    },
    {
        "code": "AP-DC-KNL-DEMO",
        "name": "Rayalaseema Diagnostic Lab (Demo)",
        "centre_type": "Private",
        "district": "Kurnool",
        "mandal": "Kurnool Urban",
        "location": "RS Road, Kurnool (Sample)",
        "is_demo": True,
    },
    {
        "code": "AP-DC-NLR-DEMO",
        "name": "Nellore Coastal Diagnostics (Demo)",
        "centre_type": "Private",
        "district": "Nellore",
        "mandal": "Nellore Urban",
        "location": "Trunk Road, Nellore (Sample)",
        "is_demo": True,
    },
]

AP_ASHA_DEMO = [
    {
        "email": "asha.visakhapatnam@ap.medibridge.demo",
        "name": "Lakshmi Narayana (Demo)",
        "phone": "+91-9000100101",
        "code": "AP-ASHA-VSP-01",
        "district": "Visakhapatnam",
        "mandal": "Bheemunipatnam",
        "village": "Tagarapuvalasa",
    },
    {
        "email": "asha.anakapalli@ap.medibridge.demo",
        "name": "Padma Kumari (Demo)",
        "phone": "+91-9000100102",
        "code": "AP-ASHA-AKP-01",
        "district": "Anakapalli",
        "mandal": "Chodavaram",
        "village": "Venkannapalem",
    },
    {
        "email": "asha.guntur@ap.medibridge.demo",
        "name": "Satyavati Devi (Demo)",
        "phone": "+91-9000100103",
        "code": "AP-ASHA-GNT-01",
        "district": "Guntur",
        "mandal": "Mangalagiri",
        "village": "Atmakur",
    },
    {
        "email": "asha.tirupati@ap.medibridge.demo",
        "name": "Anitha Reddy (Demo)",
        "phone": "+91-9000100104",
        "code": "AP-ASHA-TPT-01",
        "district": "Tirupati",
        "mandal": "Chandragiri",
        "village": "Narasingapuram",
    },
    {
        "email": "asha.kakinada@ap.medibridge.demo",
        "name": "Bhavani Prasad (Demo)",
        "phone": "+91-9000100105",
        "code": "AP-ASHA-KKD-01",
        "district": "Kakinada",
        "mandal": "Peddapuram",
        "village": "Vadlamuru",
    },
]

DEMO_DOCTOR_NAMES = {
    "General Medicine": "Dr. Srinivas Rao (Demo)",
    "Cardiology": "Dr. Padmavathi Devi (Demo)",
    "Neurology": "Dr. Venkata Ramana (Demo)",
    "Orthopaedics": "Dr. Kiran Babu (Demo)",
    "Paediatrics": "Dr. Madhavi Latha (Demo)",
    "Gynaecology": "Dr. Sailaja Kumari (Demo)",
    "Dermatology": "Dr. Harishankar (Demo)",
    "ENT": "Dr. Praveen Kumar (Demo)",
    "Ophthalmology": "Dr. Swapna Reddy (Demo)",
    "General Surgery": "Dr. Ramesh Naidu (Demo)",
}


def seed_andhra_pradesh_directory(db=None) -> None:
    settings = get_settings()
    if settings.APP_ENV.lower() == "production":
        print("Refusing to seed AP demo directory in production.", file=sys.stderr)
        sys.exit(1)

    own_session = db is None
    if own_session:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()

    try:
        # 1. AP Hospitals, Departments & Demo Doctors
        for spec in AP_HOSPITALS:
            hosp = db.scalar(
                select(Organization).where(
                    Organization.registration_code == spec["code"]
                )
            )
            if hosp is None:
                hosp = Organization(
                    name=spec["name"],
                    org_type=OrganizationType.HOSPITAL,
                    registration_code=spec["code"],
                    facility_type=spec["facility_type"],
                    district=spec["district"],
                    mandal=spec["mandal"],
                    town=spec["town"],
                    state="Andhra Pradesh",
                    address=spec["address"],
                    is_active=True,
                )
                db.add(hosp)
                db.flush()

            for dept_name in spec["depts"]:
                dept = db.scalar(
                    select(Department).where(
                        Department.hospital_id == hosp.id,
                        Department.name == dept_name,
                    )
                )
                if dept is None:
                    dept = Department(
                        hospital_id=hosp.id,
                        name=dept_name,
                        specialty_code=dept_name[:4].upper(),
                        is_active=True,
                    )
                    db.add(dept)
                    db.flush()

                doc_name = DEMO_DOCTOR_NAMES.get(
                    dept_name, f"Dr. {dept_name} Specialist (Demo)"
                )
                existing_doc = db.scalar(
                    select(HospitalDoctor).where(
                        HospitalDoctor.hospital_id == hosp.id,
                        HospitalDoctor.department_id == dept.id,
                        HospitalDoctor.full_name == doc_name,
                    )
                )
                if existing_doc is None:
                    db.add(
                        HospitalDoctor(
                            hospital_id=hosp.id,
                            department_id=dept.id,
                            full_name=doc_name,
                            specialization=dept_name,
                            district=spec["district"],
                            is_available=True,
                            is_active=True,
                            is_demo=True,
                        )
                    )

        # 2. AP Diagnostic Centres
        for dc in AP_DIAGNOSTIC_CENTRES:
            existing_dc = db.scalar(
                select(DiagnosticCentre).where(
                    DiagnosticCentre.centre_code == dc["code"]
                )
            )
            if existing_dc is None:
                db.add(
                    DiagnosticCentre(
                        centre_code=dc["code"],
                        name=dc["name"],
                        centre_type=dc["centre_type"],
                        district=dc["district"],
                        mandal=dc["mandal"],
                        location=dc["location"],
                        is_active=True,
                        is_demo=dc["is_demo"],
                    )
                )

        # 3. AP Community Health Org & Demo ASHA Workers
        ap_cho = db.scalar(
            select(Organization).where(
                Organization.registration_code == "AP-CHO-NET-DEMO"
            )
        )
        if ap_cho is None:
            ap_cho = Organization(
                name="Andhra Pradesh Community Health Network (Demo)",
                org_type=OrganizationType.COMMUNITY_HEALTH_ORG,
                registration_code="AP-CHO-NET-DEMO",
                district="Visakhapatnam",
                state="Andhra Pradesh",
                address="Sample Regional Health Office, Visakhapatnam",
            )
            db.add(ap_cho)
            db.flush()

        demo_pw = hash_password("Asha@123")
        for asha in AP_ASHA_DEMO:
            area = db.scalar(
                select(ServiceArea).where(
                    ServiceArea.name == asha["village"],
                    ServiceArea.district == asha["district"],
                )
            )
            if area is None:
                area = ServiceArea(
                    name=asha["village"],
                    district=asha["district"],
                    mandal=asha["mandal"],
                    village=asha["village"],
                    organization_id=ap_cho.id,
                )
                db.add(area)
                db.flush()

            user = db.scalar(select(User).where(User.email == asha["email"]))
            if user is None:
                user = User(
                    email=asha["email"],
                    hashed_password=demo_pw,
                    full_name=asha["name"],
                    phone=asha["phone"],
                )
                db.add(user)
                db.flush()

            mem = db.scalar(
                select(OrganizationMembership).where(
                    OrganizationMembership.user_id == user.id,
                    OrganizationMembership.organization_id == ap_cho.id,
                )
            )
            if mem is None:
                db.add(
                    OrganizationMembership(
                        user_id=user.id,
                        organization_id=ap_cho.id,
                        role=UserRole.ASHA_WORKER,
                    )
                )

            prof = db.scalar(
                select(AshaProfile).where(AshaProfile.user_id == user.id)
            )
            if prof is None:
                db.add(
                    AshaProfile(
                        user_id=user.id,
                        organization_id=ap_cho.id,
                        service_area_id=area.id,
                        worker_code=asha["code"],
                        is_available=True,
                        max_active_assignments=12,
                        languages_spoken="Telugu",
                    )
                )

        db.commit()
        print("Andhra Pradesh healthcare directory seeded successfully (idempotent).")
    finally:
        if own_session:
            db.close()


if __name__ == "__main__":
    seed_andhra_pradesh_directory()
