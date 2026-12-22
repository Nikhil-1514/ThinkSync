import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest-suite-123456")

from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Organization,
    OrganizationMembership,
    OrganizationType,
    User,
    UserRole,
)


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def seed_orgs_and_users(db_session: Session) -> dict:
    clinic_a = Organization(
        name="Clinic Alpha",
        org_type=OrganizationType.CLINIC,
        district="Varanasi",
    )
    clinic_b = Organization(
        name="Clinic Beta",
        org_type=OrganizationType.CLINIC,
        district="Varanasi",
    )
    hospital = Organization(
        name="Hospital One",
        org_type=OrganizationType.HOSPITAL,
        district="Varanasi",
    )
    db_session.add_all([clinic_a, clinic_b, hospital])
    db_session.flush()

    pw = hash_password("TestPass@123")
    clinic_admin = User(
        email="admin@clinica.org",
        hashed_password=pw,
        full_name="Clinic A Admin",
    )
    clinic_doctor = User(
        email="doc@clinica.org",
        hashed_password=pw,
        full_name="Clinic A Doctor",
    )
    hospital_admin = User(
        email="admin@hospital.org",
        hashed_password=pw,
        full_name="Hospital Admin",
    )
    platform_admin = User(
        email="super@medibridge.org",
        hashed_password=pw,
        full_name="Platform Admin",
        is_platform_admin=True,
    )
    db_session.add_all([clinic_admin, clinic_doctor, hospital_admin, platform_admin])
    db_session.flush()

    db_session.add_all(
        [
            OrganizationMembership(
                user_id=clinic_admin.id,
                organization_id=clinic_a.id,
                role=UserRole.CLINIC_ADMIN,
            ),
            OrganizationMembership(
                user_id=clinic_doctor.id,
                organization_id=clinic_a.id,
                role=UserRole.CLINIC_DOCTOR,
            ),
            OrganizationMembership(
                user_id=hospital_admin.id,
                organization_id=hospital.id,
                role=UserRole.HOSPITAL_ADMIN,
            ),
        ]
    )
    db_session.commit()

    return {
        "clinic_a": clinic_a,
        "clinic_b": clinic_b,
        "hospital": hospital,
        "clinic_admin": clinic_admin,
        "clinic_doctor": clinic_doctor,
        "hospital_admin": hospital_admin,
        "platform_admin": platform_admin,
    }
