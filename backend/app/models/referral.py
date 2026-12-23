from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    AppointmentStatus,
    AshaAssignmentStatus,
    ContactStatus,
    ReferralRecipientStatus,
    ReferralStatus,
    ReferralUrgency,
)


class Referral(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "referrals"
    __table_args__ = (
        Index("ix_referrals_hospital_status", "receiving_hospital_id", "status"),
        Index("ix_referrals_clinic_status", "referring_clinic_id", "status"),
    )

    referral_code: Mapped[str] = mapped_column(
        String(60), unique=True, nullable=False, index=True
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    referring_clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    referring_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    receiving_hospital_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=True,
    )
    accepted_hospital_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_broadcast: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_department_name: Mapped[str] = mapped_column(String(150), nullable=False)
    referral_reason: Mapped[str] = mapped_column(Text, nullable=False)
    clinical_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    urgency: Mapped[ReferralUrgency] = mapped_column(
        Enum(ReferralUrgency, name="referral_urgency_enum", native_enum=False),
        default=ReferralUrgency.ROUTINE,
        nullable=False,
        index=True,
    )
    status: Mapped[ReferralStatus] = mapped_column(
        Enum(ReferralStatus, name="referral_status_enum", native_enum=False),
        default=ReferralStatus.SUBMITTED,
        nullable=False,
        index=True,
    )
    attached_report_ids: Mapped[Optional[list[str]]] = mapped_column(
        JSON, nullable=True
    )
    attached_test_ids: Mapped[Optional[list[str]]] = mapped_column(
        JSON, nullable=True
    )
    consent_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reviewed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    scheduled_visit_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    attendance_confirmed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    attendance_confirmed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    patient: Mapped["Patient"] = relationship(back_populates="referrals")
    status_history: Mapped[list["ReferralStatusHistory"]] = relationship(
        back_populates="referral", cascade="all, delete-orphan"
    )
    asha_assignments: Mapped[list["AshaAssignment"]] = relationship(
        back_populates="referral", cascade="all, delete-orphan"
    )
    followups: Mapped[list["Followup"]] = relationship(
        back_populates="referral", cascade="all, delete-orphan"
    )
    recipients: Mapped[list["ReferralRecipient"]] = relationship(
        back_populates="referral", cascade="all, delete-orphan"
    )


class ReferralRecipient(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "referral_recipients"
    __table_args__ = (
        UniqueConstraint(
            "referral_id", "hospital_id", name="uq_referral_recipient_hospital"
        ),
        Index("ix_referral_recipients_hospital_status", "hospital_id", "status"),
    )

    referral_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("referrals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    hospital_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[ReferralRecipientStatus] = mapped_column(
        Enum(
            ReferralRecipientStatus,
            name="referral_recipient_status_enum",
            native_enum=False,
        ),
        default=ReferralRecipientStatus.SENT,
        nullable=False,
    )
    received_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    response_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    response_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    referral: Mapped["Referral"] = relationship(back_populates="recipients")


class ReferralStatusHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "referral_status_history"

    referral_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("referrals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[Optional[ReferralStatus]] = mapped_column(
        Enum(ReferralStatus, name="referral_status_enum", native_enum=False),
        nullable=True,
    )
    to_status: Mapped[ReferralStatus] = mapped_column(
        Enum(ReferralStatus, name="referral_status_enum", native_enum=False),
        nullable=False,
    )
    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)

    referral: Mapped["Referral"] = relationship(back_populates="status_history")


class AshaAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "asha_assignments"
    __table_args__ = (
        Index("ix_asha_assignments_worker_active", "asha_user_id", "is_active"),
        Index("ix_asha_assignments_hospital_status", "hospital_id", "assignment_status"),
    )

    referral_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("referrals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    hospital_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    asha_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    assigned_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    assigned_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    requested_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    assistance_categories: Mapped[Optional[list[str]]] = mapped_column(
        JSON, nullable=True
    )
    assistance_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    priority: Mapped[Optional[str]] = mapped_column(
        String(30), default="routine", nullable=True
    )
    service_district: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    service_mandal: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    service_village: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    assignment_status: Mapped[AshaAssignmentStatus] = mapped_column(
        Enum(
            AshaAssignmentStatus,
            name="asha_assignment_status_enum",
            native_enum=False,
        ),
        default=AshaAssignmentStatus.ASSIGNED,
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    contact_status: Mapped[ContactStatus] = mapped_column(
        Enum(ContactStatus, name="contact_status_enum", native_enum=False),
        default=ContactStatus.NOT_CONTACTED,
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reassignment_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    referral: Mapped["Referral"] = relationship(back_populates="asha_assignments")


class Followup(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "followups"

    referral_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("referrals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    asha_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    contact_status: Mapped[ContactStatus] = mapped_column(
        Enum(ContactStatus, name="contact_status_enum", native_enum=False),
        nullable=False,
    )
    contacted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    patient_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    non_attendance_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    next_followup_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    scheduled_visit_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    referral: Mapped["Referral"] = relationship(back_populates="followups")


class Appointment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "appointments"
    __table_args__ = (
        Index(
            "ix_appointments_hospital_slot",
            "hospital_id",
            "department_id",
            "appointment_date",
            "appointment_time",
        ),
    )

    referral_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("referrals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    hospital_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    department_name: Mapped[str] = mapped_column(String(150), nullable=False)
    appointment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    appointment_time: Mapped[time] = mapped_column(Time, nullable=False)
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assigned_doctor_name: Mapped[Optional[str]] = mapped_column(
        String(200), nullable=True
    )
    status: Mapped[AppointmentStatus] = mapped_column(
        Enum(AppointmentStatus, name="appointment_status_enum", native_enum=False),
        default=AppointmentStatus.SCHEDULED,
        nullable=False,
        index=True,
    )
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
