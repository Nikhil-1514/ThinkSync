from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import SchemeApplicationStatus, TransportStatus


class GovernmentScheme(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "government_schemes"

    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility_summary: Mapped[str] = mapped_column(Text, nullable=False)
    required_documents: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    application_instructions: Mapped[str] = mapped_column(Text, nullable=False)
    official_source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    official_source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    source_verified_at: Mapped[date] = mapped_column(Date, nullable=False)
    is_live_api: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    state_scope: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    jurisdiction: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    authority: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    subcategory: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    beneficiary_category: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    benefits_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    applicable_districts: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    eligibility_rules: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    official_application_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    next_review_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    data_confidence: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PatientEligibilityProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "patient_eligibility_profiles"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    recorded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    has_ration_card: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    ration_card_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    is_bpl: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    bpl_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_pregnant_or_lactating: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    pregnancy_registered: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    has_disability: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    disability_certificate_available: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    is_tb_notified: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    has_chronic_severe_condition: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    residence_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    consent_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class SchemeApplication(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "scheme_applications"

    referral_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("referrals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scheme_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("government_schemes.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assisted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[SchemeApplicationStatus] = mapped_column(
        Enum(
            SchemeApplicationStatus,
            name="scheme_application_status_enum",
            native_enum=False,
        ),
        default=SchemeApplicationStatus.NOT_STARTED,
        nullable=False,
    )
    assistance_required: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    document_checklist: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(
        JSON, nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class SchemeAssistanceHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "scheme_assistance_history"

    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("scheme_applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[Optional[SchemeApplicationStatus]] = mapped_column(
        Enum(
            SchemeApplicationStatus,
            name="scheme_application_status_enum",
            native_enum=False,
        ),
        nullable=True,
    )
    to_status: Mapped[SchemeApplicationStatus] = mapped_column(
        Enum(
            SchemeApplicationStatus,
            name="scheme_application_status_enum",
            native_enum=False,
        ),
        nullable=False,
    )
    changed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class TransportRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "transport_requests"

    referral_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("referrals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    hospital_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_coordinator_name: Mapped[Optional[str]] = mapped_column(
        String(200), nullable=True
    )
    transport_required: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pickup_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    destination_hospital_name: Mapped[str] = mapped_column(String(255), nullable=False)
    required_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    preferred_time: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    transport_requirement: Mapped[Optional[str]] = mapped_column(
        String(120), nullable=True
    )
    mobility_assistance: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    priority: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    provider_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    contact_person: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    contact_phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    confirmed_pickup_time: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    arrangement_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[TransportStatus] = mapped_column(
        Enum(TransportStatus, name="transport_status_enum", native_enum=False),
        default=TransportStatus.REQUESTED,
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class TransportCoordinationHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "transport_coordination_history"

    transport_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("transport_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[Optional[TransportStatus]] = mapped_column(
        Enum(TransportStatus, name="transport_status_enum", native_enum=False),
        nullable=True,
    )
    to_status: Mapped[TransportStatus] = mapped_column(
        Enum(TransportStatus, name="transport_status_enum", native_enum=False),
        nullable=False,
    )
    changed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AuditLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_org_created", "organization_id", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )

    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read", "user_id", "is_read"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    related_entity_type: Mapped[Optional[str]] = mapped_column(
        String(80), nullable=True
    )
    related_entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
