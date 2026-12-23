from datetime import date, datetime, timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import AuthContext, require_roles
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.enums import (
    AppointmentStatus,
    AshaAssignmentStatus,
    ConsentType,
    ContactStatus,
    OrganizationType,
    ReferralRecipientStatus,
    ReferralStatus,
    UserRole,
)
from app.models.organization import (
    AshaProfile,
    Department,
    Organization,
    OrganizationMembership,
    ServiceArea,
    User,
)
from app.models.patient import (
    DiagnosticReport,
    DiagnosticTest,
    Patient,
    PatientConsent,
)
from app.models.referral import (
    Appointment,
    AshaAssignment,
    Followup,
    Referral,
    ReferralRecipient,
    ReferralStatusHistory,
)
from app.models.support import AuditLog, Notification
from app.schemas.clinic import (
    DiagnosticReportResponse,
    DiagnosticTestResponse,
    PatientActivityItem,
    ReferralStatusHistoryItem,
)
from app.schemas.common import PaginatedResponse
from app.schemas.hospital import (
    AppointmentCreateRequest,
    AppointmentResponse,
    AppointmentUpdateRequest,
    AshaAssistanceRequestCreate,
    AshaAssignmentCreateRequest,
    AshaAssignmentResponse,
    AshaCancelRequest,
    AshaReassignRequest,
    AshaWorkerDirectoryItem,
    AttendanceConfirmRequest,
    HospitalDashboardResponse,
    HospitalReferralDetail,
    HospitalReferralSummary,
    ReferralApproveRequest,
    ReferralRejectRequest,
    ReferralRequestInfoRequest,
)
from app.services.audit import log_audit_event

router = APIRouter(prefix="/hospital", tags=["Hospital Portal"])

HOSPITAL_ACCESS = require_roles(
    [UserRole.HOSPITAL_ADMIN, UserRole.HOSPITAL_REVIEWER, UserRole.HOSPITAL_STAFF],
    allowed_org_types=[OrganizationType.HOSPITAL],
)

HOSPITAL_REVIEWER_ACCESS = require_roles(
    [UserRole.HOSPITAL_ADMIN, UserRole.HOSPITAL_REVIEWER],
    allowed_org_types=[OrganizationType.HOSPITAL],
)

APPOINTMENT_ELIGIBLE_STATUSES = {
    ReferralStatus.APPROVED,
    ReferralStatus.AWAITING_ASHA_ALLOCATION,
    ReferralStatus.ASHA_ASSIGNED,
    ReferralStatus.PATIENT_CONTACTED,
    ReferralStatus.VISIT_SCHEDULED,
}

ASHA_ELIGIBLE_STATUSES = {
    ReferralStatus.APPROVED,
    ReferralStatus.AWAITING_ASHA_ALLOCATION,
    ReferralStatus.VISIT_SCHEDULED,
}

ACTIVE_APPOINTMENT_STATUSES = {
    AppointmentStatus.SCHEDULED,
    AppointmentStatus.RESCHEDULED,
}


def _require_hospital_org_id(ctx: AuthContext) -> uuid.UUID:
    if ctx.organization_id is None:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="HOSPITAL_ORG_REQUIRED",
            message="Active hospital organization context is required",
        )
    return ctx.organization_id


def _hospital_referral_scope(hospital_org_id: uuid.UUID):
    return or_(
        Referral.receiving_hospital_id == hospital_org_id,
        Referral.id.in_(
            select(ReferralRecipient.referral_id).where(
                ReferralRecipient.hospital_id == hospital_org_id
            )
        ),
    )


def _get_recipient_row(
    db: Session, referral_id: uuid.UUID, hospital_org_id: uuid.UUID
) -> Optional[ReferralRecipient]:
    return db.scalar(
        select(ReferralRecipient).where(
            ReferralRecipient.referral_id == referral_id,
            ReferralRecipient.hospital_id == hospital_org_id,
        )
    )


def _get_hospital_referral_or_404(
    db: Session, referral_id: uuid.UUID, hospital_org_id: uuid.UUID
) -> tuple[Referral, Patient, Organization]:
    row = db.execute(
        select(Referral, Patient, Organization)
        .join(Patient, Referral.patient_id == Patient.id)
        .join(Organization, Referral.referring_clinic_id == Organization.id)
        .where(
            Referral.id == referral_id,
            _hospital_referral_scope(hospital_org_id),
            Referral.status != ReferralStatus.DRAFT,
        )
    ).first()
    if row is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REFERRAL_NOT_FOUND",
            message="Referral not found for your hospital",
        )
    return row[0], row[1], row[2]


def _check_patient_consent_active(db: Session, patient_id: uuid.UUID) -> bool:
    rows = db.scalars(
        select(PatientConsent)
        .where(PatientConsent.patient_id == patient_id)
        .order_by(PatientConsent.created_at.desc())
    ).all()
    latest: dict[ConsentType, bool] = {}
    for row in rows:
        if row.consent_type not in latest:
            latest[row.consent_type] = row.granted
    return bool(
        latest.get(ConsentType.DIAGNOSTIC_SHARING, False)
        and latest.get(ConsentType.REFERRAL_COORDINATION, False)
    )


def _to_referral_summary(
    referral: Referral,
    patient: Patient,
    clinic: Organization,
    recipient: Optional[ReferralRecipient] = None,
    hospital_org_id: Optional[uuid.UUID] = None,
) -> HospitalReferralSummary:
    return HospitalReferralSummary(
        id=referral.id,
        referral_code=referral.referral_code,
        patient_id=patient.id,
        patient_code=patient.patient_code,
        patient_name=patient.full_name,
        referring_clinic_id=clinic.id,
        referring_clinic_name=clinic.name,
        requested_department_name=referral.requested_department_name,
        referral_reason=referral.referral_reason,
        urgency=referral.urgency,
        status=referral.status,
        is_broadcast=referral.is_broadcast,
        recipient_status=recipient.status if recipient else None,
        accepted_hospital_id=referral.accepted_hospital_id,
        accepted_by_current_hospital=bool(
            hospital_org_id and referral.accepted_hospital_id == hospital_org_id
        ),
        created_at=referral.created_at,
        updated_at=referral.updated_at,
    )


def _to_hospital_report_response(
    db: Session, report: DiagnosticReport
) -> DiagnosticReportResponse:
    uploader = db.get(User, report.uploaded_by_user_id)
    verifier = (
        db.get(User, report.verified_by_user_id)
        if report.verified_by_user_id
        else None
    )
    return DiagnosticReportResponse(
        id=report.id,
        patient_id=report.patient_id,
        title=report.title,
        report_reference_number=report.report_reference_number,
        diagnostic_centre=report.diagnostic_centre,
        report_date=report.report_date,
        original_filename=report.original_filename,
        mime_type=report.mime_type,
        file_size_bytes=report.file_size_bytes,
        extraction_status=report.extraction_status,
        uploaded_by_name=uploader.full_name if uploader else None,
        verified_by_name=verifier.full_name if verifier else None,
        verified_at=report.verified_at,
        duplicate_warning=None,
        download_url=f"/api/v1/hospital/reports/{report.id}/download",
        created_at=report.created_at,
    )


def _to_appointment_response(
    db: Session, appt: Appointment
) -> AppointmentResponse:
    referral = db.get(Referral, appt.referral_id)
    patient = db.get(Patient, appt.patient_id)
    return AppointmentResponse(
        id=appt.id,
        referral_id=appt.referral_id,
        referral_code=referral.referral_code if referral else None,
        patient_id=appt.patient_id,
        patient_name=patient.full_name if patient else None,
        patient_code=patient.patient_code if patient else None,
        hospital_id=appt.hospital_id,
        department_id=appt.department_id,
        department_name=appt.department_name,
        appointment_date=appt.appointment_date,
        appointment_time=appt.appointment_time,
        instructions=appt.instructions,
        assigned_doctor_name=appt.assigned_doctor_name,
        status=appt.status,
        cancellation_reason=appt.cancellation_reason,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
    )


def _to_asha_assignment_response(
    db: Session,
    assignment: AshaAssignment,
    referral: Referral,
    patient: Patient,
) -> AshaAssignmentResponse:
    asha_user = (
        db.get(User, assignment.asha_user_id)
        if assignment.asha_user_id
        else None
    )
    assigner = (
        db.get(User, assignment.assigned_by_user_id)
        if assignment.assigned_by_user_id
        else None
    )
    requester = (
        db.get(User, assignment.requested_by_user_id)
        if assignment.requested_by_user_id
        else None
    )
    profile = (
        db.scalar(
            select(AshaProfile).where(AshaProfile.user_id == assignment.asha_user_id)
        )
        if assignment.asha_user_id
        else None
    )
    area = (
        db.get(ServiceArea, profile.service_area_id)
        if profile and profile.service_area_id
        else None
    )
    return AshaAssignmentResponse(
        id=assignment.id,
        referral_id=referral.id,
        referral_code=referral.referral_code,
        patient_id=patient.id,
        patient_name=patient.full_name,
        patient_code=patient.patient_code,
        asha_user_id=assignment.asha_user_id,
        asha_name=asha_user.full_name if asha_user else None,
        asha_phone=asha_user.phone if asha_user else None,
        service_area_name=area.name if area else None,
        assigned_by_name=assigner.full_name if assigner else None,
        assigned_at=assignment.assigned_at,
        requested_by_name=requester.full_name if requester else None,
        requested_at=assignment.requested_at,
        assistance_categories=assignment.assistance_categories,
        assistance_description=assignment.assistance_description,
        priority=assignment.priority,
        service_district=assignment.service_district,
        service_mandal=assignment.service_mandal,
        service_village=assignment.service_village,
        assignment_status=assignment.assignment_status,
        is_active=assignment.is_active,
        contact_status=assignment.contact_status,
        notes=assignment.notes,
        reassignment_reason=assignment.reassignment_reason,
        cancellation_reason=assignment.cancellation_reason,
        cancelled_at=assignment.cancelled_at,
    )


def _notify_clinic_for_referral(
    db: Session,
    *,
    referral: Referral,
    title: str,
    message: str,
) -> None:
    db.add(
        Notification(
            user_id=referral.referring_user_id,
            organization_id=referral.referring_clinic_id,
            title=title,
            message=message,
            category="referral_update",
            related_entity_type="referral",
            related_entity_id=str(referral.id),
        )
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@router.get("/dashboard", response_model=HospitalDashboardResponse)
def get_hospital_dashboard(
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> HospitalDashboardResponse:
    hospital_org_id = _require_hospital_org_id(ctx)
    today = date.today()

    base_ref = select(func.count(Referral.id)).where(
        _hospital_referral_scope(hospital_org_id),
        Referral.status.notin_([ReferralStatus.DRAFT, ReferralStatus.WITHDRAWN]),
    )

    total_incoming = db.scalar(base_ref) or 0
    awaiting_review = (
        db.scalar(base_ref.where(Referral.status == ReferralStatus.SUBMITTED)) or 0
    )
    under_review = (
        db.scalar(base_ref.where(Referral.status == ReferralStatus.UNDER_REVIEW)) or 0
    )
    more_info_requested = (
        db.scalar(base_ref.where(Referral.status == ReferralStatus.MORE_INFO_REQUESTED))
        or 0
    )
    approved_referrals = (
        db.scalar(base_ref.where(Referral.status == ReferralStatus.APPROVED)) or 0
    )
    rejected_referrals = (
        db.scalar(base_ref.where(Referral.status == ReferralStatus.REJECTED)) or 0
    )
    completed_referrals = (
        db.scalar(base_ref.where(Referral.status == ReferralStatus.COMPLETED)) or 0
    )

    upcoming_appointments = (
        db.scalar(
            select(func.count(Appointment.id)).where(
                Appointment.hospital_id == hospital_org_id,
                Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
                Appointment.appointment_date >= today,
            )
        )
        or 0
    )

    assigned_ref_ids = select(AshaAssignment.referral_id).where(
        AshaAssignment.is_active.is_(True),
        AshaAssignment.asha_user_id.is_not(None),
    )
    pending_asha_assignments = (
        db.scalar(
            select(func.count(Referral.id)).where(
                Referral.receiving_hospital_id == hospital_org_id,
                Referral.status.in_(
                    {ReferralStatus.APPROVED, ReferralStatus.AWAITING_ASHA_ALLOCATION}
                ),
                Referral.id.notin_(assigned_ref_ids),
            )
        )
        or 0
    )

    pending_asha_requests = (
        db.scalar(
            select(func.count(AshaAssignment.id))
            .join(Referral, AshaAssignment.referral_id == Referral.id)
            .where(
                Referral.receiving_hospital_id == hospital_org_id,
                AshaAssignment.is_active.is_(True),
                AshaAssignment.assignment_status == AshaAssignmentStatus.REQUESTED,
            )
        )
        or 0
    )
    assigned_asha_count = (
        db.scalar(
            select(func.count(AshaAssignment.id))
            .join(Referral, AshaAssignment.referral_id == Referral.id)
            .where(
                Referral.receiving_hospital_id == hospital_org_id,
                AshaAssignment.is_active.is_(True),
                AshaAssignment.asha_user_id.is_not(None),
            )
        )
        or 0
    )
    unacknowledged_asha_assignments = (
        db.scalar(
            select(func.count(AshaAssignment.id))
            .join(Referral, AshaAssignment.referral_id == Referral.id)
            .where(
                Referral.receiving_hospital_id == hospital_org_id,
                AshaAssignment.is_active.is_(True),
                AshaAssignment.assignment_status == AshaAssignmentStatus.ASSIGNED,
            )
        )
        or 0
    )
    completed_asha_assignments = (
        db.scalar(
            select(func.count(AshaAssignment.id))
            .join(Referral, AshaAssignment.referral_id == Referral.id)
            .where(
                Referral.receiving_hospital_id == hospital_org_id,
                AshaAssignment.assignment_status == AshaAssignmentStatus.COMPLETED,
            )
        )
        or 0
    )

    recent_ref_rows = db.execute(
        select(Referral, Patient, Organization)
        .join(Patient, Referral.patient_id == Patient.id)
        .join(Organization, Referral.referring_clinic_id == Organization.id)
        .where(
            _hospital_referral_scope(hospital_org_id),
            Referral.status != ReferralStatus.DRAFT,
        )
        .order_by(Referral.created_at.desc())
        .limit(5)
    ).all()

    upcoming_appts = db.scalars(
        select(Appointment)
        .where(
            Appointment.hospital_id == hospital_org_id,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
            Appointment.appointment_date >= today,
        )
        .order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc())
        .limit(5)
    ).all()

    audit_rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.organization_id == hospital_org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(8)
    ).all()
    recent_activity: List[PatientActivityItem] = []
    for log in audit_rows:
        actor = db.get(User, log.actor_user_id) if log.actor_user_id else None
        recent_activity.append(
            PatientActivityItem(
                id=log.id,
                action=log.action,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                actor_name=actor.full_name if actor else None,
                details=log.details,
                created_at=log.created_at,
            )
        )

    return HospitalDashboardResponse(
        total_incoming_referrals=total_incoming,
        awaiting_review=awaiting_review,
        under_review=under_review,
        more_info_requested=more_info_requested,
        approved_referrals=approved_referrals,
        rejected_referrals=rejected_referrals,
        upcoming_appointments=upcoming_appointments,
        pending_asha_assignments=pending_asha_assignments,
        pending_asha_requests=pending_asha_requests,
        assigned_asha_count=assigned_asha_count,
        unacknowledged_asha_assignments=unacknowledged_asha_assignments,
        completed_asha_assignments=completed_asha_assignments,
        completed_referrals=completed_referrals,
        recent_referrals=[
            _to_referral_summary(r, p, c) for r, p, c in recent_ref_rows
        ],
        upcoming_appointment_items=[
            _to_appointment_response(db, a) for a in upcoming_appts
        ],
        recent_activity=recent_activity,
    )


# ---------------------------------------------------------------------------
# Referral Inbox & Detail
# ---------------------------------------------------------------------------


@router.get("/referrals", response_model=PaginatedResponse[HospitalReferralSummary])
def list_hospital_referrals(
    inbox_only: bool = Query(default=False),
    status_filter: Optional[ReferralStatus] = Query(default=None, alias="status"),
    urgency: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> PaginatedResponse[HospitalReferralSummary]:
    hospital_org_id = _require_hospital_org_id(ctx)
    query = (
        select(Referral, Patient, Organization)
        .join(Patient, Referral.patient_id == Patient.id)
        .join(Organization, Referral.referring_clinic_id == Organization.id)
        .where(
            _hospital_referral_scope(hospital_org_id),
            Referral.status != ReferralStatus.DRAFT,
        )
    )

    if inbox_only:
        closed_rec_ids = select(ReferralRecipient.referral_id).where(
            ReferralRecipient.hospital_id == hospital_org_id,
            ReferralRecipient.status.in_(
                [ReferralRecipientStatus.REJECTED, ReferralRecipientStatus.WITHDRAWN]
            ),
        )
        query = query.where(
            Referral.status.in_(
                {
                    ReferralStatus.SUBMITTED,
                    ReferralStatus.UNDER_REVIEW,
                    ReferralStatus.MORE_INFO_REQUESTED,
                }
            ),
            Referral.accepted_hospital_id.is_(None),
            Referral.id.notin_(closed_rec_ids),
        )
    if status_filter is not None:
        query = query.where(Referral.status == status_filter)
    if urgency:
        query = query.where(Referral.urgency == urgency)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Referral.referral_code.ilike(term),
                Patient.full_name.ilike(term),
                Patient.patient_code.ilike(term),
                Organization.name.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    order_col = (
        Referral.created_at.asc()
        if sort_order == "asc"
        else Referral.created_at.desc()
    )
    rows = db.execute(
        query.order_by(order_col).offset((page - 1) * page_size).limit(page_size)
    ).all()

    return PaginatedResponse(
        items=[
            _to_referral_summary(
                r,
                p,
                c,
                _get_recipient_row(db, r.id, hospital_org_id),
                hospital_org_id,
            )
            for r, p, c in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/referrals/{referral_id}", response_model=HospitalReferralDetail)
def get_hospital_referral_detail(
    referral_id: uuid.UUID,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> HospitalReferralDetail:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, patient, clinic = _get_hospital_referral_or_404(
        db, referral_id, hospital_org_id
    )
    recipient = _get_recipient_row(db, referral.id, hospital_org_id)
    if recipient is not None and recipient.status == ReferralRecipientStatus.SENT:
        recipient.status = ReferralRecipientStatus.RECEIVED
        recipient.received_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(recipient)

    consent_active = _check_patient_consent_active(db, patient.id)

    report_uuids = [uuid.UUID(rid) for rid in (referral.attached_report_ids or [])]
    test_uuids = [uuid.UUID(tid) for tid in (referral.attached_test_ids or [])]

    attached_reports = (
        db.scalars(
            select(DiagnosticReport).where(DiagnosticReport.id.in_(report_uuids))
        ).all()
        if (consent_active and report_uuids)
        else []
    )
    attached_tests = (
        db.scalars(
            select(DiagnosticTest).where(DiagnosticTest.id.in_(test_uuids))
        ).all()
        if (consent_active and test_uuids)
        else []
    )

    appts = db.scalars(
        select(Appointment)
        .where(
            Appointment.referral_id == referral.id,
            Appointment.hospital_id == hospital_org_id,
        )
        .order_by(Appointment.created_at.desc())
    ).all()

    all_assignments = db.scalars(
        select(AshaAssignment)
        .where(AshaAssignment.referral_id == referral.id)
        .order_by(AshaAssignment.created_at.desc())
    ).all()
    active_assignment = next((a for a in all_assignments if a.is_active), None)
    asha_summary = (
        _to_asha_assignment_response(db, active_assignment, referral, patient)
        if active_assignment is not None
        else None
    )
    asha_history = [
        _to_asha_assignment_response(db, a, referral, patient) for a in all_assignments
    ]

    latest_followup_row = db.scalar(
        select(Followup)
        .where(Followup.referral_id == referral.id)
        .order_by(Followup.contacted_at.desc())
    )
    latest_followup = (
        {
            "contact_status": latest_followup_row.contact_status.value,
            "contacted_at": latest_followup_row.contacted_at.isoformat(),
            "patient_response": latest_followup_row.patient_response,
            "notes": latest_followup_row.notes,
        }
        if latest_followup_row is not None
        else None
    )

    history_rows = db.scalars(
        select(ReferralStatusHistory)
        .where(ReferralStatusHistory.referral_id == referral.id)
        .order_by(ReferralStatusHistory.created_at.asc())
    ).all()
    history_items: List[ReferralStatusHistoryItem] = []
    for h in history_rows:
        actor = db.get(User, h.changed_by_user_id)
        actor_mem = db.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == h.changed_by_user_id
            )
        )
        actor_org = db.get(Organization, actor_mem.organization_id) if actor_mem else None
        history_items.append(
            ReferralStatusHistoryItem(
                id=h.id,
                from_status=h.from_status,
                to_status=h.to_status,
                actor_name=actor.full_name if actor else None,
                organization_name=actor_org.name if actor_org else None,
                notes=h.notes,
                metadata_json=h.metadata_json,
                created_at=h.created_at,
            )
        )

    att_confirmer = (
        db.get(User, referral.attendance_confirmed_by_user_id)
        if referral.attendance_confirmed_by_user_id
        else None
    )

    summary = _to_referral_summary(
        referral, patient, clinic, recipient, hospital_org_id
    )
    return HospitalReferralDetail(
        **summary.model_dump(),
        clinical_notes=referral.clinical_notes,
        consent_confirmed=referral.consent_confirmed,
        consent_active=consent_active,
        review_notes=referral.review_notes,
        rejection_reason=referral.rejection_reason,
        scheduled_visit_at=referral.scheduled_visit_at,
        attendance_confirmed_at=referral.attendance_confirmed_at,
        attendance_confirmed_by_name=att_confirmer.full_name if att_confirmer else None,
        completed_at=referral.completed_at,
        patient_overview={
            "patient_code": patient.patient_code,
            "full_name": patient.full_name,
            "age_years": patient.age_years,
            "date_of_birth": str(patient.date_of_birth)
            if patient.date_of_birth
            else None,
            "gender": patient.gender.value,
            "phone": patient.phone if consent_active else "Restricted (No active consent)",
            "village": patient.village,
            "district": patient.district,
            "state": patient.state,
            "address": patient.address if consent_active else None,
        },
        referring_clinic_details={
            "id": str(clinic.id),
            "name": clinic.name,
            "phone": clinic.phone,
            "email": clinic.email,
            "address": clinic.address,
            "district": clinic.district,
            "working_hours": clinic.working_hours,
        },
        attached_reports=[_to_hospital_report_response(db, r) for r in attached_reports],
        attached_tests=[DiagnosticTestResponse.model_validate(t) for t in attached_tests],
        appointments=[_to_appointment_response(db, a) for a in appts],
        asha_assignment=asha_summary,
        asha_assignment_history=asha_history,
        latest_followup=latest_followup,
        status_history=history_items,
    )


@router.get("/referrals/{referral_id}/patient-records")
def get_authorized_patient_records(
    referral_id: uuid.UUID,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> dict:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, patient, _ = _get_hospital_referral_or_404(
        db, referral_id, hospital_org_id
    )

    if referral.accepted_hospital_id != hospital_org_id and not (
        not referral.is_broadcast and referral.receiving_hospital_id == hospital_org_id
    ):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="NOT_ACCEPTING_HOSPITAL",
            message="Only the hospital that accepted this referral can schedule an appointment",
        )
    if not _check_patient_consent_active(db, patient.id):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="PATIENT_CONSENT_MISSING",
            message="Patient consent is not active for viewing diagnostic records",
        )

    report_uuids = [uuid.UUID(rid) for rid in (referral.attached_report_ids or [])]
    test_uuids = [uuid.UUID(tid) for tid in (referral.attached_test_ids or [])]

    reports = (
        db.scalars(
            select(DiagnosticReport).where(DiagnosticReport.id.in_(report_uuids))
        ).all()
        if report_uuids
        else []
    )
    tests = (
        db.scalars(
            select(DiagnosticTest).where(DiagnosticTest.id.in_(test_uuids))
        ).all()
        if test_uuids
        else []
    )
    return {
        "patient_id": str(patient.id),
        "patient_code": patient.patient_code,
        "patient_name": patient.full_name,
        "reports": [_to_hospital_report_response(db, r) for r in reports],
        "tests": [DiagnosticTestResponse.model_validate(t) for t in tests],
    }


@router.get("/reports/{report_id}/download")
def download_authorized_report(
    report_id: uuid.UUID,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> FileResponse:
    hospital_org_id = _require_hospital_org_id(ctx)
    report = db.get(DiagnosticReport, report_id)
    if report is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REPORT_NOT_FOUND",
            message="Diagnostic report not found",
        )

    # Verify report is attached to an active non-draft referral addressed to this hospital
    hospital_referrals = db.scalars(
        select(Referral).where(
            _hospital_referral_scope(hospital_org_id),
            Referral.patient_id == report.patient_id,
            Referral.status != ReferralStatus.DRAFT,
        )
    ).all()
    is_attached = any(
        str(report.id) in (r.attached_report_ids or []) for r in hospital_referrals
    )
    if not is_attached:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="REPORT_ACCESS_DENIED",
            message="This report is not shared with your hospital via an active referral",
        )

    if not _check_patient_consent_active(db, report.patient_id):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="PATIENT_CONSENT_MISSING",
            message="Patient consent is not active for downloading diagnostic reports",
        )

    settings = get_settings()
    file_path = (settings.UPLOAD_DIR / report.storage_key).resolve()
    upload_root = settings.UPLOAD_DIR.resolve()
    if not str(file_path).startswith(str(upload_root)) or not file_path.is_file():
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REPORT_FILE_MISSING",
            message="Stored report file is not available",
        )

    log_audit_event(
        db,
        action="HOSPITAL_REPORT_DOWNLOADED",
        entity_type="diagnostic_report",
        entity_id=str(report.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
    )
    db.commit()

    return FileResponse(
        path=file_path,
        media_type=report.mime_type,
        filename=report.original_filename,
    )


# ---------------------------------------------------------------------------
# Referral Decision Workflow
# ---------------------------------------------------------------------------


@router.post("/referrals/{referral_id}/review", response_model=HospitalReferralDetail)
def start_referral_review(
    referral_id: uuid.UUID,
    ctx: AuthContext = Depends(HOSPITAL_REVIEWER_ACCESS),
    db: Session = Depends(get_db),
) -> HospitalReferralDetail:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, _, _ = _get_hospital_referral_or_404(db, referral_id, hospital_org_id)
    recipient = _get_recipient_row(db, referral.id, hospital_org_id)

    if referral.accepted_hospital_id is not None or referral.status == ReferralStatus.WITHDRAWN:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_CLOSED",
            message="This referral has already been accepted or withdrawn",
        )
    if recipient is not None and recipient.status in {
        ReferralRecipientStatus.REJECTED,
        ReferralRecipientStatus.WITHDRAWN,
    }:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="RECIPIENT_CLOSED",
            message="This referral request is closed for your hospital",
        )

    if referral.status not in {ReferralStatus.SUBMITTED, ReferralStatus.UNDER_REVIEW}:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_TRANSITION",
            message="Only submitted referrals can transition to Under Review",
        )

    now = datetime.now(timezone.utc)
    prev = referral.status
    referral.status = ReferralStatus.UNDER_REVIEW
    referral.reviewed_by_user_id = ctx.user.id
    if recipient is not None:
        recipient.status = ReferralRecipientStatus.UNDER_REVIEW
        recipient.reviewed_at = now
        recipient.reviewed_by_user_id = ctx.user.id

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=ReferralStatus.UNDER_REVIEW,
            changed_by_user_id=ctx.user.id,
            notes="Hospital review started",
        )
    )
    log_audit_event(
        db,
        action="REFERRAL_REVIEW_STARTED",
        entity_type="referral",
        entity_id=str(referral.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
    )
    db.commit()
    return get_hospital_referral_detail(referral.id, ctx=ctx, db=db)


@router.post("/referrals/{referral_id}/approve", response_model=HospitalReferralDetail)
def approve_referral(
    referral_id: uuid.UUID,
    payload: ReferralApproveRequest,
    ctx: AuthContext = Depends(HOSPITAL_REVIEWER_ACCESS),
    db: Session = Depends(get_db),
) -> HospitalReferralDetail:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, _, _ = _get_hospital_referral_or_404(db, referral_id, hospital_org_id)
    recipient = _get_recipient_row(db, referral.id, hospital_org_id)

    if recipient is not None and recipient.status in {
        ReferralRecipientStatus.REJECTED,
        ReferralRecipientStatus.WITHDRAWN,
    }:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="RECIPIENT_CLOSED",
            message="This referral request is closed for your hospital",
        )

    if referral.accepted_hospital_id is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_ALREADY_ACCEPTED",
            message="This referral has already been accepted by a hospital",
        )

    if referral.status not in {
        ReferralStatus.SUBMITTED,
        ReferralStatus.UNDER_REVIEW,
        ReferralStatus.MORE_INFO_REQUESTED,
    }:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_TRANSITION",
            message="Referral must be Submitted or Under Review before approval",
        )

    now = datetime.now(timezone.utc)
    prev = referral.status
    notes_clean = payload.review_notes.strip() if payload.review_notes else None

    # Conditional atomic update to prevent concurrent double-acceptance
    res = db.execute(
        update(Referral)
        .where(
            Referral.id == referral.id,
            Referral.accepted_hospital_id.is_(None),
            Referral.status.in_(
                [
                    ReferralStatus.SUBMITTED,
                    ReferralStatus.UNDER_REVIEW,
                    ReferralStatus.MORE_INFO_REQUESTED,
                ]
            ),
        )
        .values(
            accepted_hospital_id=hospital_org_id,
            receiving_hospital_id=hospital_org_id,
            status=ReferralStatus.APPROVED,
            reviewed_by_user_id=ctx.user.id,
            review_notes=notes_clean if notes_clean is not None else referral.review_notes,
        )
    )
    if res.rowcount == 0:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_ALREADY_ACCEPTED",
            message="This referral was already accepted by another hospital",
        )
    db.expire(referral)

    if recipient is not None:
        recipient.status = ReferralRecipientStatus.ACCEPTED
        recipient.reviewed_at = recipient.reviewed_at or now
        recipient.response_at = now
        recipient.response_reason = notes_clean
        recipient.reviewed_by_user_id = ctx.user.id

    # Withdraw all other pending hospital recipients and notify them
    other_recipients = db.scalars(
        select(ReferralRecipient).where(
            ReferralRecipient.referral_id == referral.id,
            ReferralRecipient.hospital_id != hospital_org_id,
            ReferralRecipient.status.notin_(
                [ReferralRecipientStatus.REJECTED, ReferralRecipientStatus.WITHDRAWN]
            ),
        )
    ).all()
    for other in other_recipients:
        other.status = ReferralRecipientStatus.WITHDRAWN
        other.response_at = now
        other.response_reason = "Accepted by another hospital"
        db.add(
            Notification(
                user_id=ctx.user.id,
                organization_id=other.hospital_id,
                title=f"Referral Accepted Elsewhere ({referral.referral_code})",
                message="This broadcast referral has been accepted by another MediBridge hospital and is now closed.",
                category="referral_update",
                related_entity_type="referral",
                related_entity_id=str(referral.id),
            )
        )

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=ReferralStatus.APPROVED,
            changed_by_user_id=ctx.user.id,
            notes=notes_clean
            if notes_clean
            else f"Referral accepted by {ctx.organization.name if ctx.organization else 'Hospital'}",
        )
    )
    _notify_clinic_for_referral(
        db,
        referral=referral,
        title=f"Referral Accepted ({referral.referral_code})",
        message=f"{ctx.organization.name if ctx.organization else 'Receiving Hospital'} accepted referral {referral.referral_code}.",
    )
    log_audit_event(
        db,
        action="REFERRAL_APPROVED",
        entity_type="referral",
        entity_id=str(referral.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
    )
    db.commit()
    return get_hospital_referral_detail(referral.id, ctx=ctx, db=db)


@router.post("/referrals/{referral_id}/reject", response_model=HospitalReferralDetail)
def reject_referral(
    referral_id: uuid.UUID,
    payload: ReferralRejectRequest,
    ctx: AuthContext = Depends(HOSPITAL_REVIEWER_ACCESS),
    db: Session = Depends(get_db),
) -> HospitalReferralDetail:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, _, _ = _get_hospital_referral_or_404(db, referral_id, hospital_org_id)
    recipient = _get_recipient_row(db, referral.id, hospital_org_id)

    if referral.accepted_hospital_id is not None or referral.status == ReferralStatus.WITHDRAWN:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_CLOSED",
            message="This referral has already been accepted or withdrawn",
        )
    if recipient is not None and recipient.status in {
        ReferralRecipientStatus.ACCEPTED,
        ReferralRecipientStatus.REJECTED,
        ReferralRecipientStatus.WITHDRAWN,
    }:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="RECIPIENT_CLOSED",
            message="This referral request is already closed for your hospital",
        )

    if referral.status not in {
        ReferralStatus.SUBMITTED,
        ReferralStatus.UNDER_REVIEW,
        ReferralStatus.MORE_INFO_REQUESTED,
    }:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_TRANSITION",
            message="Referral must be Submitted or Under Review before rejection",
        )

    now = datetime.now(timezone.utc)
    prev = referral.status
    reason = payload.rejection_reason.strip()

    if recipient is not None:
        recipient.status = ReferralRecipientStatus.REJECTED
        recipient.reviewed_at = recipient.reviewed_at or now
        recipient.response_at = now
        recipient.response_reason = reason
        recipient.reviewed_by_user_id = ctx.user.id

    if not referral.is_broadcast:
        referral.status = ReferralStatus.REJECTED
        referral.reviewed_by_user_id = ctx.user.id
        referral.rejection_reason = reason
    else:
        remaining_open = (
            db.scalar(
                select(func.count(ReferralRecipient.id)).where(
                    ReferralRecipient.referral_id == referral.id,
                    ReferralRecipient.status.notin_(
                        [ReferralRecipientStatus.REJECTED, ReferralRecipientStatus.WITHDRAWN]
                    ),
                )
            )
            or 0
        )
        if remaining_open == 0:
            referral.status = ReferralStatus.REJECTED
            referral.rejection_reason = reason

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=referral.status,
            changed_by_user_id=ctx.user.id,
            notes=f"{ctx.organization.name if ctx.organization else 'Hospital'} declined: {reason}",
        )
    )
    _notify_clinic_for_referral(
        db,
        referral=referral,
        title=f"Hospital Declined Referral ({referral.referral_code})",
        message=f"{ctx.organization.name if ctx.organization else 'Hospital'} declined: {reason}",
    )
    log_audit_event(
        db,
        action="REFERRAL_REJECTED",
        entity_type="referral",
        entity_id=str(referral.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
    )
    db.commit()
    return get_hospital_referral_detail(referral.id, ctx=ctx, db=db)


@router.post(
    "/referrals/{referral_id}/request-info", response_model=HospitalReferralDetail
)
def request_more_information(
    referral_id: uuid.UUID,
    payload: ReferralRequestInfoRequest,
    ctx: AuthContext = Depends(HOSPITAL_REVIEWER_ACCESS),
    db: Session = Depends(get_db),
) -> HospitalReferralDetail:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, _, _ = _get_hospital_referral_or_404(db, referral_id, hospital_org_id)
    recipient = _get_recipient_row(db, referral.id, hospital_org_id)

    if referral.accepted_hospital_id is not None or referral.status == ReferralStatus.WITHDRAWN:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_CLOSED",
            message="This referral has already been accepted or withdrawn",
        )
    if recipient is not None and recipient.status in {
        ReferralRecipientStatus.REJECTED,
        ReferralRecipientStatus.WITHDRAWN,
    }:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="RECIPIENT_CLOSED",
            message="This referral request is closed for your hospital",
        )

    if referral.status not in {ReferralStatus.SUBMITTED, ReferralStatus.UNDER_REVIEW}:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_TRANSITION",
            message="Can only request information when referral is Submitted or Under Review",
        )

    now = datetime.now(timezone.utc)
    prev = referral.status
    msg = payload.request_message.strip()
    referral.status = ReferralStatus.MORE_INFO_REQUESTED
    referral.reviewed_by_user_id = ctx.user.id
    referral.review_notes = msg
    if recipient is not None:
        recipient.status = ReferralRecipientStatus.MORE_INFO_REQUESTED
        recipient.reviewed_at = recipient.reviewed_at or now
        recipient.response_at = now
        recipient.response_reason = msg
        recipient.reviewed_by_user_id = ctx.user.id

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=ReferralStatus.MORE_INFO_REQUESTED,
            changed_by_user_id=ctx.user.id,
            notes=msg,
        )
    )
    _notify_clinic_for_referral(
        db,
        referral=referral,
        title=f"More Information Requested ({referral.referral_code})",
        message=msg,
    )
    log_audit_event(
        db,
        action="REFERRAL_MORE_INFO_REQUESTED",
        entity_type="referral",
        entity_id=str(referral.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
    )
    db.commit()
    return get_hospital_referral_detail(referral.id, ctx=ctx, db=db)


@router.post(
    "/referrals/{referral_id}/confirm-attendance",
    response_model=HospitalReferralDetail,
)
def confirm_hospital_attendance(
    referral_id: uuid.UUID,
    payload: AttendanceConfirmRequest,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> HospitalReferralDetail:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, _, _ = _get_hospital_referral_or_404(db, referral_id, hospital_org_id)

    if referral.status in {
        ReferralStatus.REJECTED,
        ReferralStatus.SUBMITTED,
        ReferralStatus.UNDER_REVIEW,
        ReferralStatus.MORE_INFO_REQUESTED,
        ReferralStatus.COMPLETED,
    }:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_ATTENDANCE_STATE",
            message="Attendance can only be confirmed for approved/active referrals",
        )

    now = datetime.now(timezone.utc)
    prev = referral.status
    referral.attendance_confirmed_at = now
    referral.attendance_confirmed_by_user_id = ctx.user.id

    target_status = (
        ReferralStatus.COMPLETED
        if payload.mark_completed
        else ReferralStatus.ATTENDED
    )
    referral.status = target_status
    if payload.mark_completed:
        referral.completed_at = now

    # Mark active scheduled appointment as completed
    active_appt = db.scalar(
        select(Appointment).where(
            Appointment.referral_id == referral.id,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
        )
    )
    if active_appt is not None:
        active_appt.status = AppointmentStatus.COMPLETED

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=target_status,
            changed_by_user_id=ctx.user.id,
            notes=payload.notes.strip()
            if payload.notes
            else "Hospital confirmed patient attendance",
        )
    )
    _notify_clinic_for_referral(
        db,
        referral=referral,
        title=f"Patient Attendance Confirmed ({referral.referral_code})",
        message=f"Patient attended hospital visit for {referral.referral_code}.",
    )
    log_audit_event(
        db,
        action="HOSPITAL_ATTENDANCE_CONFIRMED",
        entity_type="referral",
        entity_id=str(referral.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
    )
    db.commit()
    return get_hospital_referral_detail(referral.id, ctx=ctx, db=db)


# ---------------------------------------------------------------------------
# Appointments
# ---------------------------------------------------------------------------


@router.get("/appointments", response_model=List[AppointmentResponse])
def list_hospital_appointments(
    status_filter: Optional[AppointmentStatus] = Query(default=None, alias="status"),
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> List[AppointmentResponse]:
    hospital_org_id = _require_hospital_org_id(ctx)
    query = select(Appointment).where(Appointment.hospital_id == hospital_org_id)
    if status_filter is not None:
        query = query.where(Appointment.status == status_filter)
    rows = db.scalars(
        query.order_by(
            Appointment.appointment_date.asc(), Appointment.appointment_time.asc()
        )
    ).all()
    return [_to_appointment_response(db, a) for a in rows]


@router.post(
    "/referrals/{referral_id}/appointments",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def schedule_referral_appointment(
    referral_id: uuid.UUID,
    payload: AppointmentCreateRequest,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> AppointmentResponse:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, patient, _ = _get_hospital_referral_or_404(
        db, referral_id, hospital_org_id
    )

    if referral.accepted_hospital_id != hospital_org_id and not (
        not referral.is_broadcast and referral.receiving_hospital_id == hospital_org_id
    ):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="NOT_ACCEPTING_HOSPITAL",
            message="Only the hospital that accepted this referral can schedule an appointment",
        )

    if referral.status not in APPOINTMENT_ELIGIBLE_STATUSES:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_NOT_ELIGIBLE_FOR_APPOINTMENT",
            message="Only approved referrals can receive appointments",
        )

    if payload.appointment_date < date.today():
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="PAST_APPOINTMENT_DATE",
            message="Appointment date cannot be in the past",
        )

    existing_active = db.scalar(
        select(Appointment).where(
            Appointment.referral_id == referral.id,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
        )
    )
    if existing_active is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_ACTIVE_APPOINTMENT",
            message="This referral already has an active appointment. Reschedule or cancel it instead.",
        )

    dept_id = payload.department_id or referral.department_id
    dept_name = payload.department_name or referral.requested_department_name
    if dept_id is not None:
        dept = db.scalar(
            select(Department).where(
                Department.id == dept_id, Department.hospital_id == hospital_org_id
            )
        )
        if dept is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DEPARTMENT_NOT_FOUND",
                message="Department not found in your hospital",
            )
        dept_name = dept.name

    slot_conflict = db.scalar(
        select(Appointment).where(
            Appointment.hospital_id == hospital_org_id,
            Appointment.department_name == dept_name,
            Appointment.appointment_date == payload.appointment_date,
            Appointment.appointment_time == payload.appointment_time,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
        )
    )
    if slot_conflict is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="APPOINTMENT_SLOT_CONFLICT",
            message="Another active appointment already exists for this department and time slot",
        )

    appt = Appointment(
        referral_id=referral.id,
        patient_id=patient.id,
        hospital_id=hospital_org_id,
        department_id=dept_id,
        department_name=dept_name,
        appointment_date=payload.appointment_date,
        appointment_time=payload.appointment_time,
        instructions=payload.instructions.strip() if payload.instructions else None,
        assigned_doctor_name=payload.assigned_doctor_name.strip()
        if payload.assigned_doctor_name
        else None,
        status=AppointmentStatus.SCHEDULED,
        created_by_user_id=ctx.user.id,
    )
    db.add(appt)
    db.flush()

    prev = referral.status
    referral.scheduled_visit_at = datetime.combine(
        payload.appointment_date, payload.appointment_time, tzinfo=timezone.utc
    )
    if referral.status == ReferralStatus.APPROVED:
        referral.status = ReferralStatus.VISIT_SCHEDULED

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=referral.status,
            changed_by_user_id=ctx.user.id,
            notes=f"Appointment scheduled for {payload.appointment_date} at {payload.appointment_time.strftime('%H:%M')} ({dept_name})",
        )
    )
    _notify_clinic_for_referral(
        db,
        referral=referral,
        title=f"Appointment Scheduled ({referral.referral_code})",
        message=f"Visit scheduled on {payload.appointment_date} at {payload.appointment_time.strftime('%H:%M')} in {dept_name}.",
    )
    log_audit_event(
        db,
        action="APPOINTMENT_SCHEDULED",
        entity_type="appointment",
        entity_id=str(appt.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
    )
    db.commit()
    db.refresh(appt)
    return _to_appointment_response(db, appt)


@router.patch("/appointments/{appointment_id}", response_model=AppointmentResponse)
def update_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentUpdateRequest,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> AppointmentResponse:
    hospital_org_id = _require_hospital_org_id(ctx)
    appt = db.scalar(
        select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.hospital_id == hospital_org_id,
        )
    )
    if appt is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="APPOINTMENT_NOT_FOUND",
            message="Appointment not found in your hospital",
        )

    referral = db.get(Referral, appt.referral_id)
    if referral is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REFERRAL_NOT_FOUND",
            message="Linked referral not found",
        )

    if payload.status == AppointmentStatus.CANCELLED:
        if not payload.cancellation_reason or len(payload.cancellation_reason.strip()) < 3:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="CANCELLATION_REASON_REQUIRED",
                message="Cancellation reason is required",
            )
        appt.status = AppointmentStatus.CANCELLED
        appt.cancellation_reason = payload.cancellation_reason.strip()
        referral.scheduled_visit_at = None
        db.add(
            ReferralStatusHistory(
                referral_id=referral.id,
                from_status=referral.status,
                to_status=referral.status,
                changed_by_user_id=ctx.user.id,
                notes=f"Appointment cancelled: {appt.cancellation_reason}",
            )
        )
        _notify_clinic_for_referral(
            db,
            referral=referral,
            title=f"Appointment Cancelled ({referral.referral_code})",
            message=f"Reason: {appt.cancellation_reason}",
        )
    else:
        new_date = payload.appointment_date or appt.appointment_date
        new_time = payload.appointment_time or appt.appointment_time
        if new_date < date.today():
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="PAST_APPOINTMENT_DATE",
                message="Appointment date cannot be in the past",
            )
        if (
            payload.appointment_date is not None
            or payload.appointment_time is not None
        ):
            conflict = db.scalar(
                select(Appointment).where(
                    Appointment.id != appt.id,
                    Appointment.hospital_id == hospital_org_id,
                    Appointment.department_name == appt.department_name,
                    Appointment.appointment_date == new_date,
                    Appointment.appointment_time == new_time,
                    Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
                )
            )
            if conflict is not None:
                raise AppError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="APPOINTMENT_SLOT_CONFLICT",
                    message="Another active appointment already exists for this time slot",
                )
            appt.appointment_date = new_date
            appt.appointment_time = new_time
            appt.status = AppointmentStatus.RESCHEDULED
            referral.scheduled_visit_at = datetime.combine(
                new_date, new_time, tzinfo=timezone.utc
            )
            resched_note = f"Appointment rescheduled to {new_date} at {new_time.strftime('%H:%M')}"
            if payload.reschedule_reason and payload.reschedule_reason.strip():
                resched_note += f" — Reason: {payload.reschedule_reason.strip()}"
            db.add(
                ReferralStatusHistory(
                    referral_id=referral.id,
                    from_status=referral.status,
                    to_status=referral.status,
                    changed_by_user_id=ctx.user.id,
                    notes=resched_note,
                )
            )
            _notify_clinic_for_referral(
                db,
                referral=referral,
                title=f"Appointment Rescheduled ({referral.referral_code})",
                message=f"Visit rescheduled to {new_date} at {new_time.strftime('%H:%M')}.",
            )

        if payload.instructions is not None:
            appt.instructions = payload.instructions.strip()
        if payload.assigned_doctor_name is not None:
            appt.assigned_doctor_name = payload.assigned_doctor_name.strip()

    log_audit_event(
        db,
        action="APPOINTMENT_UPDATED",
        entity_type="appointment",
        entity_id=str(appt.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
        details={"status": appt.status.value},
    )
    db.commit()
    db.refresh(appt)
    return _to_appointment_response(db, appt)


# ---------------------------------------------------------------------------
# ASHA Worker Directory & Allocation
# ---------------------------------------------------------------------------


@router.get("/asha-workers", response_model=List[AshaWorkerDirectoryItem])
def list_asha_workers(
    district: Optional[str] = Query(default=None),
    mandal: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    referral_id: Optional[uuid.UUID] = Query(default=None),
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> List[AshaWorkerDirectoryItem]:
    hospital_org_id = _require_hospital_org_id(ctx)
    patient_district: Optional[str] = None
    patient_village: Optional[str] = None
    if referral_id is not None:
        _, patient, _ = _get_hospital_referral_or_404(db, referral_id, hospital_org_id)
        patient_district = (patient.district or "").strip().lower() or None
        patient_village = (patient.village or "").strip().lower() or None

    query = (
        select(AshaProfile, User, Organization, ServiceArea)
        .join(User, AshaProfile.user_id == User.id)
        .join(Organization, AshaProfile.organization_id == Organization.id)
        .outerjoin(ServiceArea, AshaProfile.service_area_id == ServiceArea.id)
        .where(User.is_active.is_(True), Organization.is_active.is_(True))
    )
    if district and district.strip():
        term = f"%{district.strip()}%"
        query = query.where(
            or_(ServiceArea.district.ilike(term), Organization.district.ilike(term))
        )
    if mandal and mandal.strip():
        query = query.where(ServiceArea.mandal.ilike(f"%{mandal.strip()}%"))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                User.full_name.ilike(term),
                ServiceArea.name.ilike(term),
                ServiceArea.village.ilike(term),
            )
        )

    rows = db.execute(query.order_by(User.full_name.asc())).all()

    items: List[AshaWorkerDirectoryItem] = []
    for profile, user, org, area in rows:
        active_count = (
            db.scalar(
                select(func.count(AshaAssignment.id)).where(
                    AshaAssignment.asha_user_id == user.id,
                    AshaAssignment.is_active.is_(True),
                )
            )
            or 0
        )
        is_eligible = profile.is_available and active_count < profile.max_active_assignments
        worker_district = ((area.district if area else org.district) or "").strip().lower()
        worker_village = ((area.village if area else None) or "").strip().lower()
        matches_location = bool(
            (patient_district and worker_district and patient_district == worker_district)
            or (patient_village and worker_village and patient_village == worker_village)
        )
        items.append(
            AshaWorkerDirectoryItem(
                user_id=user.id,
                full_name=user.full_name,
                phone=user.phone,
                worker_code=profile.worker_code,
                organization_name=org.name,
                service_area_name=area.name if area else None,
                district=area.district if area else org.district,
                mandal=area.mandal if area else None,
                village=area.village if area else None,
                is_available=profile.is_available,
                active_assignments=active_count,
                max_active_assignments=profile.max_active_assignments,
                is_eligible=is_eligible,
                matches_patient_location=matches_location,
            )
        )
    if referral_id is not None:
        items.sort(
            key=lambda x: (
                not x.matches_patient_location,
                not x.is_eligible,
                x.active_assignments,
                x.full_name.lower(),
            )
        )
    return items


@router.get("/asha-assignments", response_model=List[AshaAssignmentResponse])
def list_hospital_asha_assignments(
    status_filter: Optional[AshaAssignmentStatus] = Query(default=None, alias="status"),
    active_only: Optional[bool] = Query(default=None),
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> List[AshaAssignmentResponse]:
    hospital_org_id = _require_hospital_org_id(ctx)
    query = (
        select(AshaAssignment, Referral, Patient)
        .join(Referral, AshaAssignment.referral_id == Referral.id)
        .join(Patient, Referral.patient_id == Patient.id)
        .where(Referral.receiving_hospital_id == hospital_org_id)
    )
    if status_filter is not None:
        query = query.where(AshaAssignment.assignment_status == status_filter)
    if active_only is True:
        query = query.where(AshaAssignment.is_active.is_(True))
    elif active_only is False:
        query = query.where(AshaAssignment.is_active.is_(False))

    rows = db.execute(
        query.order_by(
            func.coalesce(AshaAssignment.assigned_at, AshaAssignment.requested_at).desc()
        )
    ).all()
    return [_to_asha_assignment_response(db, a, r, p) for a, r, p in rows]


def _validate_asha_worker(db: Session, asha_user_id: uuid.UUID) -> tuple[AshaProfile, User]:
    profile = db.scalar(
        select(AshaProfile).where(AshaProfile.user_id == asha_user_id)
    )
    asha_user = db.get(User, asha_user_id)
    if profile is None or asha_user is None or not asha_user.is_active:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ASHA_WORKER_NOT_FOUND",
            message="Selected ASHA worker not found or inactive",
        )
    if not profile.is_available:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="ASHA_UNAVAILABLE",
            message="Selected ASHA worker is currently marked unavailable",
        )
    return profile, asha_user


@router.post(
    "/referrals/{referral_id}/asha-request",
    response_model=AshaAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_asha_assistance_request(
    referral_id: uuid.UUID,
    payload: AshaAssistanceRequestCreate,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentResponse:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, patient, _ = _get_hospital_referral_or_404(
        db, referral_id, hospital_org_id
    )

    if referral.accepted_hospital_id != hospital_org_id and not (
        not referral.is_broadcast and referral.receiving_hospital_id == hospital_org_id
    ):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="NOT_ACCEPTING_HOSPITAL",
            message="Only the hospital that accepted this referral can schedule an appointment",
        )

    if referral.status not in ASHA_ELIGIBLE_STATUSES:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_NOT_ELIGIBLE_FOR_ASHA",
            message="Referral must be approved or scheduled before requesting ASHA assistance",
        )

    existing_active = db.scalar(
        select(AshaAssignment).where(
            AshaAssignment.referral_id == referral.id,
            AshaAssignment.is_active.is_(True),
        )
    )
    if existing_active is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_ASHA_ASSIGNMENT",
            message="This referral already has an active ASHA assistance request or assignment",
        )

    now = datetime.now(timezone.utc)
    profile: Optional[AshaProfile] = None
    asha_user: Optional[User] = None
    if payload.asha_user_id is not None:
        profile, asha_user = _validate_asha_worker(db, payload.asha_user_id)

    assignment_status = (
        AshaAssignmentStatus.ASSIGNED
        if asha_user is not None
        else AshaAssignmentStatus.REQUESTED
    )
    assignment = AshaAssignment(
        referral_id=referral.id,
        patient_id=patient.id,
        hospital_id=hospital_org_id,
        asha_user_id=asha_user.id if asha_user else None,
        requested_by_user_id=ctx.user.id,
        requested_at=now,
        assigned_by_user_id=ctx.user.id if asha_user else None,
        assigned_at=now if asha_user else None,
        is_active=True,
        assignment_status=assignment_status,
        contact_status=ContactStatus.NOT_CONTACTED,
        assistance_categories=[c.strip() for c in payload.assistance_categories if c.strip()],
        assistance_description=payload.assistance_description.strip(),
        priority=payload.priority.strip().upper(),
        service_district=(payload.service_district or patient.district or "").strip() or None,
        service_mandal=payload.service_mandal.strip() if payload.service_mandal else None,
        service_village=(payload.service_village or patient.village or "").strip() or None,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(assignment)
    db.flush()

    prev = referral.status
    if asha_user is not None:
        referral.status = ReferralStatus.ASHA_ASSIGNED
        history_note = f"ASHA assistance requested and assigned to {asha_user.full_name}"
    else:
        referral.status = ReferralStatus.AWAITING_ASHA_ALLOCATION
        history_note = "ASHA community assistance requested by hospital"

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=referral.status,
            changed_by_user_id=ctx.user.id,
            notes=history_note,
        )
    )

    if asha_user is not None and profile is not None:
        db.add(
            Notification(
                user_id=asha_user.id,
                organization_id=profile.organization_id,
                title=f"New Patient Assignment ({referral.referral_code})",
                message=f"You have been assigned to assist {patient.full_name} ({patient.district}).",
                category="asha_assignment",
                related_entity_type="referral",
                related_entity_id=str(referral.id),
            )
        )
        _notify_clinic_for_referral(
            db,
            referral=referral,
            title=f"ASHA Worker Assigned ({referral.referral_code})",
            message=f"{asha_user.full_name} has been assigned to coordinate patient outreach.",
        )

    log_audit_event(
        db,
        action="ASHA_ASSISTANCE_REQUESTED",
        entity_type="asha_assignment",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
        details={
            "referral_id": str(referral.id),
            "asha_user_id": str(asha_user.id) if asha_user else None,
            "categories": assignment.assistance_categories,
        },
    )
    db.commit()
    db.refresh(assignment)
    return _to_asha_assignment_response(db, assignment, referral, patient)


@router.post(
    "/referrals/{referral_id}/assign-asha",
    response_model=AshaAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def assign_asha_worker(
    referral_id: uuid.UUID,
    payload: AshaAssignmentCreateRequest,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentResponse:
    hospital_org_id = _require_hospital_org_id(ctx)
    referral, patient, _ = _get_hospital_referral_or_404(
        db, referral_id, hospital_org_id
    )

    if referral.accepted_hospital_id != hospital_org_id and not (
        not referral.is_broadcast and referral.receiving_hospital_id == hospital_org_id
    ):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="NOT_ACCEPTING_HOSPITAL",
            message="Only the hospital that accepted this referral can schedule an appointment",
        )

    if referral.status not in ASHA_ELIGIBLE_STATUSES:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_NOT_ELIGIBLE_FOR_ASHA",
            message="Referral must be approved or scheduled before assigning an ASHA worker",
        )

    existing_active = db.scalar(
        select(AshaAssignment).where(
            AshaAssignment.referral_id == referral.id,
            AshaAssignment.is_active.is_(True),
        )
    )
    if existing_active is not None and existing_active.asha_user_id is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_ASHA_ASSIGNMENT",
            message="This referral already has an active ASHA worker assigned",
        )

    profile, asha_user = _validate_asha_worker(db, payload.asha_user_id)
    now = datetime.now(timezone.utc)

    if existing_active is not None and existing_active.asha_user_id is None:
        assignment = existing_active
        assignment.asha_user_id = asha_user.id
        assignment.assigned_by_user_id = ctx.user.id
        assignment.assigned_at = now
        assignment.assignment_status = AshaAssignmentStatus.ASSIGNED
        if payload.assistance_categories:
            assignment.assistance_categories = [
                c.strip() for c in payload.assistance_categories if c.strip()
            ]
        if payload.assistance_description:
            assignment.assistance_description = payload.assistance_description.strip()
        if payload.priority:
            assignment.priority = payload.priority.strip().upper()
        if payload.notes:
            assignment.notes = payload.notes.strip()
    else:
        assignment = AshaAssignment(
            referral_id=referral.id,
            patient_id=patient.id,
            hospital_id=hospital_org_id,
            asha_user_id=asha_user.id,
            requested_by_user_id=ctx.user.id,
            requested_at=now,
            assigned_by_user_id=ctx.user.id,
            assigned_at=now,
            is_active=True,
            assignment_status=AshaAssignmentStatus.ASSIGNED,
            contact_status=ContactStatus.NOT_CONTACTED,
            assistance_categories=(
                [c.strip() for c in payload.assistance_categories if c.strip()]
                if payload.assistance_categories
                else ["General patient support"]
            ),
            assistance_description=(
                payload.assistance_description.strip()
                if payload.assistance_description
                else None
            ),
            priority=(payload.priority or "ROUTINE").strip().upper(),
            service_district=(patient.district or "").strip() or None,
            service_village=(patient.village or "").strip() or None,
            notes=payload.notes.strip() if payload.notes else None,
        )
        db.add(assignment)
    db.flush()

    prev = referral.status
    referral.status = ReferralStatus.ASHA_ASSIGNED

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=ReferralStatus.ASHA_ASSIGNED,
            changed_by_user_id=ctx.user.id,
            notes=f"Assigned ASHA worker {asha_user.full_name}"
            + (f": {payload.notes.strip()}" if payload.notes else ""),
        )
    )

    db.add(
        Notification(
            user_id=asha_user.id,
            organization_id=profile.organization_id,
            title=f"New Patient Assignment ({referral.referral_code})",
            message=f"You have been assigned to assist {patient.full_name} ({patient.district}).",
            category="asha_assignment",
            related_entity_type="referral",
            related_entity_id=str(referral.id),
        )
    )

    _notify_clinic_for_referral(
        db,
        referral=referral,
        title=f"ASHA Worker Assigned ({referral.referral_code})",
        message=f"{asha_user.full_name} has been assigned to coordinate patient outreach.",
    )

    log_audit_event(
        db,
        action="ASHA_ASSIGNED",
        entity_type="asha_assignment",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
        details={"asha_user_id": str(asha_user.id), "referral_id": str(referral.id)},
    )
    db.commit()
    db.refresh(assignment)
    return _to_asha_assignment_response(db, assignment, referral, patient)


@router.post(
    "/asha-assignments/{assignment_id}/reassign",
    response_model=AshaAssignmentResponse,
)
def reassign_asha_worker(
    assignment_id: uuid.UUID,
    payload: AshaReassignRequest,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentResponse:
    hospital_org_id = _require_hospital_org_id(ctx)
    row = db.execute(
        select(AshaAssignment, Referral, Patient)
        .join(Referral, AshaAssignment.referral_id == Referral.id)
        .join(Patient, Referral.patient_id == Patient.id)
        .where(
            AshaAssignment.id == assignment_id,
            Referral.receiving_hospital_id == hospital_org_id,
        )
    ).first()
    if row is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ASHA_ASSIGNMENT_NOT_FOUND",
            message="ASHA assignment not found for this hospital",
        )
    old_assignment, referral, patient = row
    if not old_assignment.is_active:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="ASSIGNMENT_INACTIVE",
            message="Only active assignments can be reassigned",
        )
    if old_assignment.asha_user_id == payload.new_asha_user_id:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="SAME_ASHA_WORKER",
            message="Please select a different ASHA worker for reassignment",
        )

    profile, new_asha_user = _validate_asha_worker(db, payload.new_asha_user_id)
    now = datetime.now(timezone.utc)
    reason = payload.reason.strip()

    old_assignment.is_active = False
    old_assignment.assignment_status = AshaAssignmentStatus.CANCELLED
    old_assignment.reassignment_reason = reason
    old_assignment.cancelled_at = now
    old_assignment.cancelled_by_user_id = ctx.user.id

    new_assignment = AshaAssignment(
        referral_id=referral.id,
        patient_id=patient.id,
        hospital_id=hospital_org_id,
        asha_user_id=new_asha_user.id,
        requested_by_user_id=old_assignment.requested_by_user_id or ctx.user.id,
        requested_at=old_assignment.requested_at or now,
        assigned_by_user_id=ctx.user.id,
        assigned_at=now,
        is_active=True,
        assignment_status=AshaAssignmentStatus.ASSIGNED,
        contact_status=ContactStatus.NOT_CONTACTED,
        assistance_categories=old_assignment.assistance_categories,
        assistance_description=old_assignment.assistance_description,
        priority=old_assignment.priority,
        service_district=old_assignment.service_district or patient.district,
        service_mandal=old_assignment.service_mandal,
        service_village=old_assignment.service_village or patient.village,
        notes=payload.notes.strip() if payload.notes else old_assignment.notes,
    )
    db.add(new_assignment)
    db.flush()

    prev = referral.status
    referral.status = ReferralStatus.ASHA_ASSIGNED
    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev,
            to_status=ReferralStatus.ASHA_ASSIGNED,
            changed_by_user_id=ctx.user.id,
            notes=f"Reassigned ASHA worker to {new_asha_user.full_name}. Reason: {reason}",
        )
    )

    db.add(
        Notification(
            user_id=new_asha_user.id,
            organization_id=profile.organization_id,
            title=f"New Patient Assignment ({referral.referral_code})",
            message=f"You have been assigned to assist {patient.full_name} ({patient.district}).",
            category="asha_assignment",
            related_entity_type="referral",
            related_entity_id=str(referral.id),
        )
    )
    _notify_clinic_for_referral(
        db,
        referral=referral,
        title=f"ASHA Worker Reassigned ({referral.referral_code})",
        message=f"{new_asha_user.full_name} is now assigned to coordinate patient outreach.",
    )

    log_audit_event(
        db,
        action="ASHA_REASSIGNED",
        entity_type="asha_assignment",
        entity_id=str(new_assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
        details={
            "previous_assignment_id": str(old_assignment.id),
            "new_asha_user_id": str(new_asha_user.id),
            "reason": reason,
        },
    )
    db.commit()
    db.refresh(new_assignment)
    return _to_asha_assignment_response(db, new_assignment, referral, patient)


@router.post(
    "/asha-assignments/{assignment_id}/cancel",
    response_model=AshaAssignmentResponse,
)
def cancel_asha_assignment(
    assignment_id: uuid.UUID,
    payload: AshaCancelRequest,
    ctx: AuthContext = Depends(HOSPITAL_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentResponse:
    hospital_org_id = _require_hospital_org_id(ctx)
    row = db.execute(
        select(AshaAssignment, Referral, Patient)
        .join(Referral, AshaAssignment.referral_id == Referral.id)
        .join(Patient, Referral.patient_id == Patient.id)
        .where(
            AshaAssignment.id == assignment_id,
            Referral.receiving_hospital_id == hospital_org_id,
        )
    ).first()
    if row is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ASHA_ASSIGNMENT_NOT_FOUND",
            message="ASHA assignment not found for this hospital",
        )
    assignment, referral, patient = row
    if not assignment.is_active:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="ASSIGNMENT_INACTIVE",
            message="This ASHA assignment is already inactive",
        )

    now = datetime.now(timezone.utc)
    reason = payload.reason.strip()
    prev_asha_id = assignment.asha_user_id

    assignment.is_active = False
    assignment.assignment_status = AshaAssignmentStatus.CANCELLED
    assignment.cancellation_reason = reason
    assignment.cancelled_at = now
    assignment.cancelled_by_user_id = ctx.user.id

    if referral.status == ReferralStatus.ASHA_ASSIGNED:
        prev = referral.status
        referral.status = ReferralStatus.AWAITING_ASHA_ALLOCATION
        db.add(
            ReferralStatusHistory(
                referral_id=referral.id,
                from_status=prev,
                to_status=ReferralStatus.AWAITING_ASHA_ALLOCATION,
                changed_by_user_id=ctx.user.id,
                notes=f"ASHA assignment cancelled. Reason: {reason}",
            )
        )

    if prev_asha_id is not None:
        prev_profile = db.scalar(
            select(AshaProfile).where(AshaProfile.user_id == prev_asha_id)
        )
        if prev_profile is not None:
            db.add(
                Notification(
                    user_id=prev_asha_id,
                    organization_id=prev_profile.organization_id,
                    title=f"ASHA Assignment Cancelled ({referral.referral_code})",
                    message=f"Assignment for {patient.full_name} was cancelled: {reason}",
                    category="asha_assignment",
                    related_entity_type="referral",
                    related_entity_id=str(referral.id),
                )
            )

    _notify_clinic_for_referral(
        db,
        referral=referral,
        title=f"ASHA Assignment Cancelled ({referral.referral_code})",
        message=f"Hospital cancelled ASHA assignment. Reason: {reason}",
    )

    log_audit_event(
        db,
        action="ASHA_ASSIGNMENT_CANCELLED",
        entity_type="asha_assignment",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=hospital_org_id,
        details={"referral_id": str(referral.id), "reason": reason},
    )
    db.commit()
    db.refresh(assignment)
    return _to_asha_assignment_response(db, assignment, referral, patient)
