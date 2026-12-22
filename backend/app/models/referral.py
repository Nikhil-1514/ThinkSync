from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ContactStatus, ReferralStatus, ReferralUrgency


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
    receiving_hospital_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
    )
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
    )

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
    )
    assigned_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    contact_status: Mapped[ContactStatus] = mapped_column(
        Enum(ContactStatus, name="contact_status_enum", native_enum=False),
        default=ContactStatus.NOT_CONTACTED,
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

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
