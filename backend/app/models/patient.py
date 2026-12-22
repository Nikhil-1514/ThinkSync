from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ConsentType, ExtractionStatus, Gender


class Patient(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "patient_code", name="uq_patient_org_code"
        ),
        Index("ix_patients_org_name", "organization_id", "full_name"),
        Index("ix_patients_phone_dob", "phone", "date_of_birth"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    patient_code: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    age_years: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    gender: Mapped[Gender] = mapped_column(
        Enum(Gender, name="gender_enum", native_enum=False), nullable=False
    )
    phone: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    alternate_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    village: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    district: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    state: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    pincode: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    medical_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    service_area_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_areas.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    service_area_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(
        String(200), nullable=True
    )
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(
        String(30), nullable=True
    )

    consents: Mapped[list["PatientConsent"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    diagnostic_reports: Mapped[list["DiagnosticReport"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    referrals: Mapped[list["Referral"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )


class PatientConsent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "patient_consents"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    recorded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    consent_type: Mapped[ConsentType] = mapped_column(
        Enum(ConsentType, name="consent_type_enum", native_enum=False), nullable=False
    )
    granted: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    patient: Mapped["Patient"] = relationship(back_populates="consents")


class DiagnosticCentre(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "diagnostic_centres"

    centre_code: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    centre_type: Mapped[str] = mapped_column(String(80), nullable=False)
    district: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    mandal: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    location: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DiagnosticReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "diagnostic_reports"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    report_reference_number: Mapped[Optional[str]] = mapped_column(
        String(120), nullable=True
    )
    diagnostic_centre_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("diagnostic_centres.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    diagnostic_centre: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    report_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    extraction_status: Mapped[ExtractionStatus] = mapped_column(
        Enum(ExtractionStatus, name="extraction_status_enum", native_enum=False),
        default=ExtractionStatus.PENDING,
        nullable=False,
        index=True,
    )
    ocr_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extraction_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    verified_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    patient: Mapped["Patient"] = relationship(back_populates="diagnostic_reports")
    tests: Mapped[list["DiagnosticTest"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )


class DiagnosticTest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "diagnostic_tests"
    __table_args__ = (
        Index("ix_diagnostic_tests_patient_name", "patient_id", "standardized_name"),
    )

    report_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("diagnostic_reports.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entered_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    raw_test_name: Mapped[str] = mapped_column(String(200), nullable=False)
    standardized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    standardized_code: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    test_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    test_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    result_value: Mapped[str] = mapped_column(String(200), nullable=False)
    numeric_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    reference_range: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_abnormal: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    specimen_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    testing_methodology: Mapped[Optional[str]] = mapped_column(
        String(150), nullable=True
    )
    diagnostic_centre_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("diagnostic_centres.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    diagnostic_centre: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    report: Mapped["DiagnosticReport"] = relationship(back_populates="tests")
