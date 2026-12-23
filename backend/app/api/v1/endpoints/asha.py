from datetime import date, datetime, timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require_roles
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.enums import (
    AppointmentStatus,
    AshaAssignmentStatus,
    ContactStatus,
    OrganizationType,
    ReferralStatus,
    SchemeApplicationStatus,
    SchemeEligibilityStatus,
    TransportStatus,
    UserRole,
)
from app.models.organization import Organization, OrganizationMembership, User
from app.models.patient import Patient
from app.models.referral import (
    Appointment,
    AshaAssignment,
    Followup,
    Referral,
    ReferralStatusHistory,
)
from app.models.support import (
    AuditLog,
    GovernmentScheme,
    Notification,
    PatientEligibilityProfile,
    SchemeApplication,
    SchemeAssistanceHistory,
    TransportCoordinationHistory,
    TransportRequest,
)
from app.services.scheme_eligibility_service import (
    SCHEME_CATEGORIES,
    evaluate_schemes_for_patient,
)
from app.schemas.asha import (
    AshaAppointmentSnippet,
    AshaAssignmentDetail,
    AshaAssignmentSummary,
    AshaCompleteRequest,
    AshaContactedRequest,
    AshaDashboardMetrics,
    AshaDashboardResponse,
    AshaDeclineRequest,
    AshaFollowupItem,
    AshaFollowupRequest,
    AshaStartRequest,
    GovernmentSchemeItem,
    PatientEligibilityInfoResponse,
    PatientEligibilityInfoUpsert,
    SchemeAssistanceCaseResponse,
    SchemeAssistanceCreateRequest,
    SchemeAssistanceDashboardMetrics,
    SchemeAssistanceHistoryItem,
    SchemeAssistanceListResponse,
    SchemeAssistanceUpdateRequest,
    SchemeDocumentChecklistItem,
    SchemeDocumentsUpdateRequest,
    SuggestedSchemeItem,
    TransportDashboardMetrics,
    TransportHistoryItem,
    TransportListResponse,
    TransportRequestCreate,
    TransportRequestResponse,
    TransportRequestUpdate,
)
from app.schemas.clinic import ReferralStatusHistoryItem

router = APIRouter(prefix="/asha", tags=["ASHA Worker Portal"])

ASHA_ACCESS = require_roles(
    [UserRole.ASHA_WORKER], [OrganizationType.COMMUNITY_HEALTH_ORG]
)

ACTIVE_WORKER_STATUSES = {
    AshaAssignmentStatus.ACCEPTED,
    AshaAssignmentStatus.PATIENT_CONTACTED,
    AshaAssignmentStatus.IN_PROGRESS,
    AshaAssignmentStatus.FOLLOW_UP_REQUIRED,
}


def _log_audit(
    db: Session,
    *,
    action: str,
    entity_id: str,
    actor_user_id: uuid.UUID,
    organization_id: Optional[uuid.UUID],
    details: Optional[dict] = None,
) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            action=action,
            entity_type="asha_assignment",
            entity_id=entity_id,
            details=details,
        )
    )


def _notify_hospital_for_assignment(
    db: Session,
    *,
    hospital_id: uuid.UUID,
    referral_id: uuid.UUID,
    title: str,
    message: str,
    category: str = "asha_update",
) -> None:
    reviewer_ids = db.scalars(
        select(OrganizationMembership.user_id).where(
            OrganizationMembership.organization_id == hospital_id,
            OrganizationMembership.is_active.is_(True),
            OrganizationMembership.role.in_(
                [
                    UserRole.HOSPITAL_ADMIN,
                    UserRole.HOSPITAL_REVIEWER,
                    UserRole.HOSPITAL_STAFF,
                ]
            ),
        )
    ).all()
    for uid in reviewer_ids:
        db.add(
            Notification(
                user_id=uid,
                organization_id=hospital_id,
                title=title,
                message=message,
                category=category,
                related_entity_type="referral",
                related_entity_id=str(referral_id),
            )
        )


def _get_upcoming_appointment(
    db: Session, referral_id: uuid.UUID
) -> Optional[AshaAppointmentSnippet]:
    appt = db.scalar(
        select(Appointment)
        .where(
            Appointment.referral_id == referral_id,
            Appointment.status.in_(
                [AppointmentStatus.SCHEDULED, AppointmentStatus.RESCHEDULED]
            ),
            Appointment.appointment_date >= date.today(),
        )
        .order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc())
    )
    if appt is None:
        return None
    return AshaAppointmentSnippet(
        id=appt.id,
        department_name=appt.department_name,
        appointment_date=appt.appointment_date,
        appointment_time=appt.appointment_time,
        assigned_doctor_name=appt.assigned_doctor_name,
        instructions=appt.instructions,
        status=appt.status,
    )


def _to_summary(
    db: Session,
    assignment: AshaAssignment,
    referral: Referral,
    patient: Patient,
    hospital: Organization,
) -> AshaAssignmentSummary:
    return AshaAssignmentSummary(
        id=assignment.id,
        referral_id=referral.id,
        referral_code=referral.referral_code,
        referral_status=referral.status,
        patient_id=patient.id,
        patient_code=patient.patient_code,
        patient_name=patient.full_name,
        patient_phone=patient.phone,
        patient_age_years=patient.age_years,
        patient_gender=patient.gender.value if patient.gender else None,
        hospital_id=hospital.id,
        hospital_name=hospital.name,
        requested_department_name=referral.requested_department_name,
        assistance_categories=assignment.assistance_categories or [],
        assistance_description=assignment.assistance_description,
        notes=assignment.notes,
        priority=(assignment.priority or "ROUTINE").upper(),
        service_district=assignment.service_district or patient.district,
        service_mandal=assignment.service_mandal,
        service_village=assignment.service_village or patient.village,
        assignment_status=assignment.assignment_status,
        contact_status=assignment.contact_status,
        is_active=assignment.is_active,
        assigned_at=assignment.assigned_at,
        requested_at=assignment.requested_at,
        upcoming_appointment=_get_upcoming_appointment(db, referral.id),
        reassignment_reason=assignment.reassignment_reason,
        cancellation_reason=assignment.cancellation_reason,
        updated_at=assignment.updated_at,
    )


def _get_worker_assignment_or_error(
    db: Session, assignment_id: uuid.UUID, worker_user_id: uuid.UUID
) -> tuple[AshaAssignment, Referral, Patient, Organization]:
    row = db.execute(
        select(AshaAssignment, Referral, Patient, Organization)
        .join(Referral, AshaAssignment.referral_id == Referral.id)
        .join(Patient, Referral.patient_id == Patient.id)
        .join(Organization, Referral.receiving_hospital_id == Organization.id)
        .where(AshaAssignment.id == assignment_id)
    ).first()
    if row is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="ASHA_ASSIGNMENT_NOT_FOUND",
            message="ASHA assignment not found",
        )
    assignment, referral, patient, hospital = row
    if assignment.asha_user_id != worker_user_id:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ASHA_ACCESS_DENIED",
            message="You are not authorized to access this assignment",
        )
    return assignment, referral, patient, hospital


@router.get("/dashboard", response_model=AshaDashboardResponse)
def get_asha_dashboard(
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> AshaDashboardResponse:
    worker_id = ctx.user.id
    rows = db.execute(
        select(AshaAssignment, Referral, Patient, Organization)
        .join(Referral, AshaAssignment.referral_id == Referral.id)
        .join(Patient, Referral.patient_id == Patient.id)
        .join(Organization, Referral.receiving_hospital_id == Organization.id)
        .where(AshaAssignment.asha_user_id == worker_id)
        .order_by(
            func.coalesce(AshaAssignment.assigned_at, AshaAssignment.requested_at).desc()
        )
    ).all()

    new_count = 0
    active_count = 0
    contact_pending = 0
    followups_req = 0
    completed_count = 0
    summaries: List[AshaAssignmentSummary] = []
    upcoming_appts: List[AshaAppointmentSnippet] = []
    seen_appt_ids: set[uuid.UUID] = set()

    for assignment, referral, patient, hospital in rows:
        st = assignment.assignment_status
        if assignment.is_active:
            if st == AshaAssignmentStatus.ASSIGNED:
                new_count += 1
            if st in ACTIVE_WORKER_STATUSES:
                active_count += 1
            if (
                assignment.contact_status == ContactStatus.NOT_CONTACTED
                and st in (ACTIVE_WORKER_STATUSES | {AshaAssignmentStatus.ASSIGNED})
            ):
                contact_pending += 1
            if st == AshaAssignmentStatus.FOLLOW_UP_REQUIRED:
                followups_req += 1
        if st == AshaAssignmentStatus.COMPLETED:
            completed_count += 1

        summary = _to_summary(db, assignment, referral, patient, hospital)
        if len(summaries) < 6:
            summaries.append(summary)
        if (
            assignment.is_active
            and summary.upcoming_appointment is not None
            and summary.upcoming_appointment.id not in seen_appt_ids
        ):
            seen_appt_ids.add(summary.upcoming_appointment.id)
            upcoming_appts.append(summary.upcoming_appointment)

    unread_notifications = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == worker_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    return AshaDashboardResponse(
        metrics=AshaDashboardMetrics(
            new_assignments=new_count,
            active_assignments=active_count,
            patient_contact_pending=contact_pending,
            followups_required=followups_req,
            completed_assignments=completed_count,
        ),
        recent_assignments=summaries,
        upcoming_appointments=upcoming_appts[:5],
        unread_notifications=unread_notifications,
    )


@router.get("/assignments", response_model=List[AshaAssignmentSummary])
def list_my_assignments(
    filter: Optional[str] = Query(default="all"),
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> List[AshaAssignmentSummary]:
    query = (
        select(AshaAssignment, Referral, Patient, Organization)
        .join(Referral, AshaAssignment.referral_id == Referral.id)
        .join(Patient, Referral.patient_id == Patient.id)
        .join(Organization, Referral.receiving_hospital_id == Organization.id)
        .where(AshaAssignment.asha_user_id == ctx.user.id)
    )

    f = (filter or "all").strip().lower()
    if f == "new":
        query = query.where(
            AshaAssignment.is_active.is_(True),
            AshaAssignment.assignment_status == AshaAssignmentStatus.ASSIGNED,
        )
    elif f == "active":
        query = query.where(
            AshaAssignment.is_active.is_(True),
            AshaAssignment.assignment_status.in_(list(ACTIVE_WORKER_STATUSES)),
        )
    elif f == "followup":
        query = query.where(
            AshaAssignment.is_active.is_(True),
            AshaAssignment.assignment_status == AshaAssignmentStatus.FOLLOW_UP_REQUIRED,
        )
    elif f == "completed":
        query = query.where(
            AshaAssignment.assignment_status == AshaAssignmentStatus.COMPLETED
        )

    rows = db.execute(
        query.order_by(
            func.coalesce(AshaAssignment.assigned_at, AshaAssignment.requested_at).desc()
        )
    ).all()
    return [_to_summary(db, a, r, p, h) for a, r, p, h in rows]


@router.get("/assignments/{assignment_id}", response_model=AshaAssignmentDetail)
def get_my_assignment_detail(
    assignment_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentDetail:
    assignment, referral, patient, hospital = _get_worker_assignment_or_error(
        db, assignment_id, ctx.user.id
    )
    summary = _to_summary(db, assignment, referral, patient, hospital)

    followup_rows = db.scalars(
        select(Followup)
        .where(
            Followup.referral_id == referral.id,
            Followup.asha_user_id == ctx.user.id,
        )
        .order_by(Followup.contacted_at.desc())
    ).all()

    history_rows = db.scalars(
        select(ReferralStatusHistory)
        .where(ReferralStatusHistory.referral_id == referral.id)
        .order_by(ReferralStatusHistory.created_at.asc())
    ).all()

    history_items: List[ReferralStatusHistoryItem] = []
    for h in history_rows:
        actor = db.get(User, h.changed_by_user_id) if h.changed_by_user_id else None
        history_items.append(
            ReferralStatusHistoryItem(
                id=h.id,
                from_status=h.from_status,
                to_status=h.to_status,
                changed_by_user_id=h.changed_by_user_id,
                actor_name=actor.full_name if actor else None,
                notes=h.notes,
                created_at=h.created_at,
            )
        )

    return AshaAssignmentDetail(
        **summary.model_dump(),
        patient_address=patient.address,
        followups=[
            AshaFollowupItem(
                id=f.id,
                contact_status=f.contact_status,
                contacted_at=f.contacted_at,
                patient_response=f.patient_response,
                notes=f.notes,
                next_followup_at=f.next_followup_at,
            )
            for f in followup_rows
        ],
        status_history=history_items,
    )


@router.post("/assignments/{assignment_id}/accept", response_model=AshaAssignmentDetail)
def accept_assignment(
    assignment_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentDetail:
    assignment, referral, patient, hospital = _get_worker_assignment_or_error(
        db, assignment_id, ctx.user.id
    )
    if (
        not assignment.is_active
        or assignment.assignment_status != AshaAssignmentStatus.ASSIGNED
    ):
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_ASSIGNMENT_TRANSITION",
            message="Only newly assigned active tasks can be accepted",
        )

    assignment.assignment_status = AshaAssignmentStatus.ACCEPTED
    _notify_hospital_for_assignment(
        db,
        hospital_id=hospital.id,
        referral_id=referral.id,
        title=f"ASHA Accepted Assignment ({referral.referral_code})",
        message=f"{ctx.user.full_name} accepted the ASHA coordination task for {patient.full_name}.",
    )
    _log_audit(
        db,
        action="ASHA_ASSIGNMENT_ACCEPTED",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization.id if ctx.organization else None,
        details={"referral_id": str(referral.id)},
    )
    db.commit()
    return get_my_assignment_detail(assignment.id, ctx=ctx, db=db)


@router.post("/assignments/{assignment_id}/decline", response_model=AshaAssignmentDetail)
def decline_assignment(
    assignment_id: uuid.UUID,
    payload: AshaDeclineRequest,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentDetail:
    assignment, referral, patient, hospital = _get_worker_assignment_or_error(
        db, assignment_id, ctx.user.id
    )
    if (
        not assignment.is_active
        or assignment.assignment_status != AshaAssignmentStatus.ASSIGNED
    ):
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_ASSIGNMENT_TRANSITION",
            message="Only newly assigned active tasks can be declined",
        )

    now = datetime.now(timezone.utc)
    reason = payload.reason.strip()
    assignment.assignment_status = AshaAssignmentStatus.DECLINED
    assignment.is_active = False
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
                notes=f"ASHA worker {ctx.user.full_name} declined assignment: {reason}",
            )
        )

    _notify_hospital_for_assignment(
        db,
        hospital_id=hospital.id,
        referral_id=referral.id,
        title=f"ASHA Declined Assignment ({referral.referral_code})",
        message=f"{ctx.user.full_name} declined the assignment for {patient.full_name}. Reason: {reason}. Please reassign.",
        category="asha_declined",
    )
    _log_audit(
        db,
        action="ASHA_ASSIGNMENT_DECLINED",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization.id if ctx.organization else None,
        details={"referral_id": str(referral.id), "reason": reason},
    )
    db.commit()
    return get_my_assignment_detail(assignment.id, ctx=ctx, db=db)


@router.post(
    "/assignments/{assignment_id}/contacted", response_model=AshaAssignmentDetail
)
def mark_patient_contacted(
    assignment_id: uuid.UUID,
    payload: AshaContactedRequest,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentDetail:
    assignment, referral, patient, hospital = _get_worker_assignment_or_error(
        db, assignment_id, ctx.user.id
    )
    allowed = {
        AshaAssignmentStatus.ACCEPTED,
        AshaAssignmentStatus.IN_PROGRESS,
        AshaAssignmentStatus.FOLLOW_UP_REQUIRED,
    }
    if not assignment.is_active or assignment.assignment_status not in allowed:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_ASSIGNMENT_TRANSITION",
            message="Assignment must be accepted or active before marking patient contacted",
        )

    now = datetime.now(timezone.utc)
    assignment.assignment_status = AshaAssignmentStatus.PATIENT_CONTACTED
    assignment.contact_status = ContactStatus.CONTACTED

    db.add(
        Followup(
            referral_id=referral.id,
            asha_user_id=ctx.user.id,
            contact_status=ContactStatus.CONTACTED,
            contacted_at=now,
            patient_response=payload.patient_response.strip()
            if payload.patient_response
            else None,
            notes=payload.notes.strip() if payload.notes else "Patient contacted by ASHA worker",
        )
    )

    if referral.status == ReferralStatus.ASHA_ASSIGNED:
        prev = referral.status
        referral.status = ReferralStatus.PATIENT_CONTACTED
        db.add(
            ReferralStatusHistory(
                referral_id=referral.id,
                from_status=prev,
                to_status=ReferralStatus.PATIENT_CONTACTED,
                changed_by_user_id=ctx.user.id,
                notes=f"Patient contacted by ASHA worker {ctx.user.full_name}",
            )
        )

    _notify_hospital_for_assignment(
        db,
        hospital_id=hospital.id,
        referral_id=referral.id,
        title=f"Patient Contacted ({referral.referral_code})",
        message=f"{ctx.user.full_name} contacted {patient.full_name}.",
    )
    _log_audit(
        db,
        action="ASHA_PATIENT_CONTACTED",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization.id if ctx.organization else None,
        details={"referral_id": str(referral.id)},
    )
    db.commit()
    return get_my_assignment_detail(assignment.id, ctx=ctx, db=db)


@router.post("/assignments/{assignment_id}/start", response_model=AshaAssignmentDetail)
def start_coordination(
    assignment_id: uuid.UUID,
    payload: AshaStartRequest,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentDetail:
    assignment, referral, _, _ = _get_worker_assignment_or_error(
        db, assignment_id, ctx.user.id
    )
    allowed = {
        AshaAssignmentStatus.ACCEPTED,
        AshaAssignmentStatus.PATIENT_CONTACTED,
        AshaAssignmentStatus.FOLLOW_UP_REQUIRED,
    }
    if not assignment.is_active or assignment.assignment_status not in allowed:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_ASSIGNMENT_TRANSITION",
            message="Assignment must be accepted or contacted before starting coordination",
        )

    assignment.assignment_status = AshaAssignmentStatus.IN_PROGRESS
    if payload.notes and payload.notes.strip():
        db.add(
            Followup(
                referral_id=referral.id,
                asha_user_id=ctx.user.id,
                contact_status=assignment.contact_status,
                contacted_at=datetime.now(timezone.utc),
                notes=payload.notes.strip(),
            )
        )

    _log_audit(
        db,
        action="ASHA_COORDINATION_STARTED",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization.id if ctx.organization else None,
        details={"referral_id": str(referral.id)},
    )
    db.commit()
    return get_my_assignment_detail(assignment.id, ctx=ctx, db=db)


@router.post(
    "/assignments/{assignment_id}/follow-up", response_model=AshaAssignmentDetail
)
def request_followup(
    assignment_id: uuid.UUID,
    payload: AshaFollowupRequest,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentDetail:
    assignment, referral, patient, hospital = _get_worker_assignment_or_error(
        db, assignment_id, ctx.user.id
    )
    allowed = {
        AshaAssignmentStatus.ACCEPTED,
        AshaAssignmentStatus.PATIENT_CONTACTED,
        AshaAssignmentStatus.IN_PROGRESS,
    }
    if not assignment.is_active or assignment.assignment_status not in allowed:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_ASSIGNMENT_TRANSITION",
            message="Assignment must be active before requesting a follow-up",
        )

    desc = payload.description.strip()
    assignment.assignment_status = AshaAssignmentStatus.FOLLOW_UP_REQUIRED
    assignment.contact_status = ContactStatus.NEEDS_ASSISTANCE

    db.add(
        Followup(
            referral_id=referral.id,
            asha_user_id=ctx.user.id,
            contact_status=ContactStatus.NEEDS_ASSISTANCE,
            contacted_at=datetime.now(timezone.utc),
            notes=desc,
            next_followup_at=payload.next_followup_at,
        )
    )

    _notify_hospital_for_assignment(
        db,
        hospital_id=hospital.id,
        referral_id=referral.id,
        title=f"ASHA Follow-up Requested ({referral.referral_code})",
        message=f"{ctx.user.full_name} flagged follow-up for {patient.full_name}: {desc}",
    )
    _log_audit(
        db,
        action="ASHA_FOLLOWUP_REQUESTED",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization.id if ctx.organization else None,
        details={"referral_id": str(referral.id), "description": desc},
    )
    db.commit()
    return get_my_assignment_detail(assignment.id, ctx=ctx, db=db)


@router.post(
    "/assignments/{assignment_id}/complete", response_model=AshaAssignmentDetail
)
def complete_assignment(
    assignment_id: uuid.UUID,
    payload: AshaCompleteRequest,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> AshaAssignmentDetail:
    assignment, referral, patient, hospital = _get_worker_assignment_or_error(
        db, assignment_id, ctx.user.id
    )
    allowed = {
        AshaAssignmentStatus.ACCEPTED,
        AshaAssignmentStatus.PATIENT_CONTACTED,
        AshaAssignmentStatus.IN_PROGRESS,
        AshaAssignmentStatus.FOLLOW_UP_REQUIRED,
    }
    if not assignment.is_active or assignment.assignment_status not in allowed:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_ASSIGNMENT_TRANSITION",
            message="Assignment must be accepted or active before completion",
        )

    summary = payload.completion_summary.strip()
    assignment.assignment_status = AshaAssignmentStatus.COMPLETED
    assignment.is_active = False

    db.add(
        Followup(
            referral_id=referral.id,
            asha_user_id=ctx.user.id,
            contact_status=assignment.contact_status,
            contacted_at=datetime.now(timezone.utc),
            notes=f"Completed: {summary}",
        )
    )
    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=referral.status,
            to_status=referral.status,
            changed_by_user_id=ctx.user.id,
            notes=f"ASHA coordination completed by {ctx.user.full_name}: {summary}",
        )
    )

    _notify_hospital_for_assignment(
        db,
        hospital_id=hospital.id,
        referral_id=referral.id,
        title=f"ASHA Coordination Completed ({referral.referral_code})",
        message=f"{ctx.user.full_name} completed outreach for {patient.full_name}: {summary}",
    )
    _log_audit(
        db,
        action="ASHA_ASSIGNMENT_COMPLETED",
        entity_id=str(assignment.id),
        actor_user_id=ctx.user.id,
        organization_id=ctx.organization.id if ctx.organization else None,
        details={"referral_id": str(referral.id), "summary": summary},
    )
    db.commit()
    return get_my_assignment_detail(assignment.id, ctx=ctx, db=db)


# ---------------------------------------------------------------------------
# Phase 4.1: Shared Assigned-Patient Authorization Helper
# ---------------------------------------------------------------------------


def _require_assigned_referral(
    db: Session, referral_id: uuid.UUID, worker_user_id: uuid.UUID
) -> tuple[Referral, Patient, Organization]:
    referral = db.get(Referral, referral_id)
    if referral is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REFERRAL_NOT_FOUND",
            message="Referral not found",
        )
    assignment = db.scalar(
        select(AshaAssignment).where(
            AshaAssignment.referral_id == referral_id,
            AshaAssignment.asha_user_id == worker_user_id,
            AshaAssignment.is_active.is_(True),
        )
    )
    if assignment is None:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ASHA_ACCESS_DENIED",
            message="You can only create or manage assistance for patients actively assigned to you",
        )
    patient = db.get(Patient, referral.patient_id)
    hospital = db.get(Organization, referral.receiving_hospital_id)
    if patient is None or hospital is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="RECORD_NOT_FOUND",
            message="Patient or hospital record not found",
        )
    return referral, patient, hospital


# ---------------------------------------------------------------------------
# Phase 4.1: Government Scheme Assistance
# ---------------------------------------------------------------------------


def _to_scheme_case_response(
    db: Session,
    app: SchemeApplication,
    referral: Referral,
    patient: Patient,
    hospital: Organization,
    scheme: GovernmentScheme,
) -> SchemeAssistanceCaseResponse:
    worker = db.get(User, app.assisted_by_user_id)
    checklist_raw = app.document_checklist or []
    checklist = [
        SchemeDocumentChecklistItem(
            name=item.get("name", ""),
            collected=bool(item.get("collected", False)),
            notes=item.get("notes"),
        )
        for item in checklist_raw
        if isinstance(item, dict)
    ]
    return SchemeAssistanceCaseResponse(
        id=app.id,
        referral_id=referral.id,
        referral_code=referral.referral_code,
        patient_id=patient.id,
        patient_code=patient.patient_code,
        patient_name=patient.full_name,
        hospital_id=hospital.id,
        hospital_name=hospital.name,
        scheme_id=scheme.id,
        scheme_code=scheme.code,
        scheme_name=scheme.name,
        scheme_authority=scheme.authority,
        official_source_url=scheme.official_source_url,
        assisted_by_user_id=app.assisted_by_user_id,
        assisted_by_name=worker.full_name if worker else "ASHA Worker",
        status=app.status,
        assistance_required=app.assistance_required,
        document_checklist=checklist,
        notes=app.notes,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


def _get_worker_scheme_case_or_error(
    db: Session, case_id: uuid.UUID, worker_user_id: uuid.UUID
) -> tuple[SchemeApplication, Referral, Patient, Organization, GovernmentScheme]:
    row = db.execute(
        select(SchemeApplication, Referral, Patient, Organization, GovernmentScheme)
        .join(Referral, SchemeApplication.referral_id == Referral.id)
        .join(Patient, SchemeApplication.patient_id == Patient.id)
        .join(Organization, Referral.receiving_hospital_id == Organization.id)
        .join(GovernmentScheme, SchemeApplication.scheme_id == GovernmentScheme.id)
        .where(SchemeApplication.id == case_id)
    ).first()
    if row is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="SCHEME_CASE_NOT_FOUND",
            message="Scheme assistance case not found",
        )
    app, referral, patient, hospital, scheme = row
    if app.assisted_by_user_id != worker_user_id:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ASHA_ACCESS_DENIED",
            message="You are not authorized to access this scheme assistance case",
        )
    return app, referral, patient, hospital, scheme


def _to_scheme_item(s: GovernmentScheme) -> GovernmentSchemeItem:
    is_stale = bool(s.next_review_date and s.next_review_date < date.today())
    stale_warning = (
        f"Catalogue entry review date ({s.next_review_date.isoformat()}) has passed and requires manual verification."
        if is_stale and s.next_review_date
        else None
    )
    return GovernmentSchemeItem(
        id=s.id,
        code=s.code,
        name=s.name,
        jurisdiction=s.jurisdiction,
        authority=s.authority,
        category=s.category,
        subcategory=s.subcategory,
        beneficiary_category=s.beneficiary_category,
        description=s.description,
        eligibility_summary=s.eligibility_summary,
        benefits_summary=s.benefits_summary,
        required_documents=s.required_documents or [],
        application_instructions=s.application_instructions,
        official_source_name=s.official_source_name,
        official_source_url=s.official_source_url,
        official_application_url=s.official_application_url,
        source_verified_at=s.source_verified_at,
        next_review_date=s.next_review_date,
        data_confidence=s.data_confidence,
        version=s.version,
        is_live_api=s.is_live_api,
        state_scope=s.state_scope,
        applicable_districts=s.applicable_districts,
        eligibility_rules=s.eligibility_rules,
        is_stale=is_stale,
        stale_warning=stale_warning,
        is_active=s.is_active,
    )


@router.get("/schemes/categories", response_model=List[str])
def list_scheme_categories(
    ctx: AuthContext = Depends(ASHA_ACCESS),
) -> List[str]:
    return SCHEME_CATEGORIES


@router.get("/schemes", response_model=List[GovernmentSchemeItem])
def list_government_schemes(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    jurisdiction: Optional[str] = Query(default=None),
    active_only: bool = Query(default=True),
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> List[GovernmentSchemeItem]:
    query = select(GovernmentScheme)
    if active_only:
        query = query.where(GovernmentScheme.is_active.is_(True))
    if category and category.strip():
        query = query.where(GovernmentScheme.category.ilike(f"%{category.strip()}%"))
    if jurisdiction and jurisdiction.strip():
        query = query.where(
            GovernmentScheme.jurisdiction.ilike(f"%{jurisdiction.strip()}%")
        )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                GovernmentScheme.name.ilike(term),
                GovernmentScheme.code.ilike(term),
                GovernmentScheme.description.ilike(term),
                GovernmentScheme.authority.ilike(term),
                GovernmentScheme.beneficiary_category.ilike(term),
            )
        )
    rows = db.scalars(query.order_by(GovernmentScheme.name.asc())).all()
    return [_to_scheme_item(s) for s in rows]


@router.get("/schemes/{scheme_id}", response_model=GovernmentSchemeItem)
def get_government_scheme_detail(
    scheme_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> GovernmentSchemeItem:
    scheme = db.get(GovernmentScheme, scheme_id)
    if scheme is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="SCHEME_NOT_FOUND",
            message="Government scheme not found",
        )
    return _to_scheme_item(scheme)


@router.get("/scheme-assistance", response_model=SchemeAssistanceListResponse)
def list_scheme_assistance_cases(
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> SchemeAssistanceListResponse:
    rows = db.execute(
        select(SchemeApplication, Referral, Patient, Organization, GovernmentScheme)
        .join(Referral, SchemeApplication.referral_id == Referral.id)
        .join(Patient, SchemeApplication.patient_id == Patient.id)
        .join(Organization, Referral.receiving_hospital_id == Organization.id)
        .join(GovernmentScheme, SchemeApplication.scheme_id == GovernmentScheme.id)
        .where(SchemeApplication.assisted_by_user_id == ctx.user.id)
        .order_by(SchemeApplication.updated_at.desc())
    ).all()

    cases = [
        _to_scheme_case_response(db, app, ref, pat, hosp, sch)
        for app, ref, pat, hosp, sch in rows
    ]
    pending_docs = sum(
        1
        for c in cases
        if c.status
        in {
            SchemeApplicationStatus.NOT_STARTED,
            SchemeApplicationStatus.DOCUMENTS_REQUIRED,
        }
    )
    in_prog = sum(
        1
        for c in cases
        if c.status
        in {
            SchemeApplicationStatus.IN_PROGRESS,
            SchemeApplicationStatus.APPLICATION_INITIATED,
            SchemeApplicationStatus.APPLICATION_SUBMITTED,
            SchemeApplicationStatus.VERIFICATION_PENDING,
        }
    )
    completed = sum(
        1
        for c in cases
        if c.status
        in {
            SchemeApplicationStatus.COMPLETED,
            SchemeApplicationStatus.APPROVED,
            SchemeApplicationStatus.APPLICATION_APPROVED,
        }
    )
    return SchemeAssistanceListResponse(
        metrics=SchemeAssistanceDashboardMetrics(
            total_cases=len(cases),
            pending_documents=pending_docs,
            in_progress=in_prog,
            completed=completed,
        ),
        cases=cases,
    )


@router.post(
    "/scheme-assistance",
    response_model=SchemeAssistanceCaseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_scheme_assistance_case(
    payload: SchemeAssistanceCreateRequest,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> SchemeAssistanceCaseResponse:
    referral, patient, hospital = _require_assigned_referral(
        db, payload.referral_id, ctx.user.id
    )
    scheme = db.get(GovernmentScheme, payload.scheme_id)
    if scheme is None or not scheme.is_active:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="SCHEME_NOT_FOUND",
            message="Government scheme not found or inactive",
        )

    if payload.document_checklist is not None:
        checklist = [item.model_dump() for item in payload.document_checklist]
    else:
        docs = scheme.required_documents or [
            "Identity proof",
            "Address proof",
            "Income certificate",
            "Relevant medical documents",
        ]
        checklist = [{"name": d, "collected": False, "notes": None} for d in docs]

    app = SchemeApplication(
        referral_id=referral.id,
        patient_id=patient.id,
        scheme_id=scheme.id,
        assisted_by_user_id=ctx.user.id,
        status=payload.status,
        assistance_required=payload.assistance_required.strip()
        if payload.assistance_required
        else None,
        document_checklist=checklist,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(app)
    db.flush()

    db.add(
        SchemeAssistanceHistory(
            application_id=app.id,
            from_status=None,
            to_status=app.status,
            changed_by_user_id=ctx.user.id,
            notes=payload.notes.strip()
            if payload.notes
            else f"Opened scheme assistance case for {scheme.name}",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            organization_id=ctx.organization.id if ctx.organization else None,
            action="SCHEME_ASSISTANCE_CREATED",
            entity_type="scheme_application",
            entity_id=str(app.id),
            details={"referral_id": str(referral.id), "scheme_code": scheme.code},
        )
    )
    db.commit()
    db.refresh(app)
    return _to_scheme_case_response(db, app, referral, patient, hospital, scheme)


@router.get(
    "/scheme-assistance/{case_id}",
    response_model=SchemeAssistanceCaseResponse,
)
def get_scheme_assistance_case(
    case_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> SchemeAssistanceCaseResponse:
    app, referral, patient, hospital, scheme = _get_worker_scheme_case_or_error(
        db, case_id, ctx.user.id
    )
    return _to_scheme_case_response(db, app, referral, patient, hospital, scheme)


@router.patch(
    "/scheme-assistance/{case_id}",
    response_model=SchemeAssistanceCaseResponse,
)
def update_scheme_assistance_case(
    case_id: uuid.UUID,
    payload: SchemeAssistanceUpdateRequest,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> SchemeAssistanceCaseResponse:
    app, referral, patient, hospital, scheme = _get_worker_scheme_case_or_error(
        db, case_id, ctx.user.id
    )
    prev_status = app.status
    if payload.status is not None:
        app.status = payload.status
    if payload.assistance_required is not None:
        app.assistance_required = payload.assistance_required.strip() or None
    if payload.notes is not None:
        app.notes = payload.notes.strip() or None

    db.add(
        SchemeAssistanceHistory(
            application_id=app.id,
            from_status=prev_status,
            to_status=app.status,
            changed_by_user_id=ctx.user.id,
            notes=payload.notes.strip()
            if payload.notes
            else f"Updated status to {app.status.value}",
        )
    )

    if app.status in {
        SchemeApplicationStatus.IN_PROGRESS,
        SchemeApplicationStatus.APPLICATION_SUBMITTED,
        SchemeApplicationStatus.APPROVED,
        SchemeApplicationStatus.COMPLETED,
    }:
        _notify_hospital_for_assignment(
            db,
            hospital_id=hospital.id,
            referral_id=referral.id,
            title=f"Scheme Assistance Update ({referral.referral_code})",
            message=f"{ctx.user.full_name} updated {scheme.name} assistance for {patient.full_name} to {app.status.value.replace('_', ' ')}.",
            category="scheme_assistance",
        )

    db.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            organization_id=ctx.organization.id if ctx.organization else None,
            action="SCHEME_ASSISTANCE_UPDATED",
            entity_type="scheme_application",
            entity_id=str(app.id),
            details={"from": prev_status.value, "to": app.status.value},
        )
    )
    db.commit()
    db.refresh(app)
    return _to_scheme_case_response(db, app, referral, patient, hospital, scheme)


@router.post(
    "/scheme-assistance/{case_id}/documents",
    response_model=SchemeAssistanceCaseResponse,
)
def update_scheme_documents(
    case_id: uuid.UUID,
    payload: SchemeDocumentsUpdateRequest,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> SchemeAssistanceCaseResponse:
    app, referral, patient, hospital, scheme = _get_worker_scheme_case_or_error(
        db, case_id, ctx.user.id
    )
    app.document_checklist = [item.model_dump() for item in payload.document_checklist]
    collected_count = sum(1 for item in payload.document_checklist if item.collected)
    total_count = len(payload.document_checklist)

    db.add(
        SchemeAssistanceHistory(
            application_id=app.id,
            from_status=app.status,
            to_status=app.status,
            changed_by_user_id=ctx.user.id,
            notes=payload.notes.strip()
            if payload.notes
            else f"Document checklist updated ({collected_count}/{total_count} collected)",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            organization_id=ctx.organization.id if ctx.organization else None,
            action="SCHEME_DOCUMENTS_UPDATED",
            entity_type="scheme_application",
            entity_id=str(app.id),
            details={"collected": collected_count, "total": total_count},
        )
    )
    db.commit()
    db.refresh(app)
    return _to_scheme_case_response(db, app, referral, patient, hospital, scheme)


@router.get(
    "/scheme-assistance/{case_id}/history",
    response_model=List[SchemeAssistanceHistoryItem],
)
def get_scheme_assistance_history(
    case_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> List[SchemeAssistanceHistoryItem]:
    app, _, _, _, _ = _get_worker_scheme_case_or_error(db, case_id, ctx.user.id)
    rows = db.scalars(
        select(SchemeAssistanceHistory)
        .where(SchemeAssistanceHistory.application_id == app.id)
        .order_by(SchemeAssistanceHistory.created_at.desc())
    ).all()
    items: List[SchemeAssistanceHistoryItem] = []
    for h in rows:
        actor = db.get(User, h.changed_by_user_id) if h.changed_by_user_id else None
        items.append(
            SchemeAssistanceHistoryItem(
                id=h.id,
                from_status=h.from_status,
                to_status=h.to_status,
                actor_name=actor.full_name if actor else None,
                notes=h.notes,
                created_at=h.created_at,
            )
        )
    return items


# ---------------------------------------------------------------------------
# Phase 4.1: Patient Transport Coordination
# ---------------------------------------------------------------------------


def _to_transport_response(
    tr: TransportRequest, referral: Referral, patient: Patient
) -> TransportRequestResponse:
    return TransportRequestResponse(
        id=tr.id,
        referral_id=referral.id,
        referral_code=referral.referral_code,
        patient_id=patient.id,
        patient_code=patient.patient_code,
        patient_name=patient.full_name,
        patient_phone=patient.phone,
        hospital_id=tr.hospital_id or referral.receiving_hospital_id,
        destination_hospital_name=tr.destination_hospital_name,
        pickup_location=tr.pickup_location,
        required_date=tr.required_date,
        preferred_time=tr.preferred_time,
        transport_requirement=tr.transport_requirement,
        mobility_assistance=tr.mobility_assistance,
        priority=(tr.priority or "ROUTINE").upper(),
        provider_name=tr.provider_name,
        contact_person=tr.contact_person,
        contact_phone=tr.contact_phone,
        confirmed_pickup_time=tr.confirmed_pickup_time,
        arrangement_notes=tr.arrangement_notes,
        cancellation_reason=tr.cancellation_reason,
        notes=tr.notes,
        status=tr.status,
        created_at=tr.created_at,
        updated_at=tr.updated_at,
    )


def _get_worker_transport_or_error(
    db: Session, request_id: uuid.UUID, worker_user_id: uuid.UUID
) -> tuple[TransportRequest, Referral, Patient]:
    row = db.execute(
        select(TransportRequest, Referral, Patient)
        .join(Referral, TransportRequest.referral_id == Referral.id)
        .join(Patient, Referral.patient_id == Patient.id)
        .where(TransportRequest.id == request_id)
    ).first()
    if row is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="TRANSPORT_REQUEST_NOT_FOUND",
            message="Transport request not found",
        )
    tr, referral, patient = row
    if tr.requested_by_user_id != worker_user_id:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ASHA_ACCESS_DENIED",
            message="You are not authorized to access this transport request",
        )
    return tr, referral, patient


@router.get("/transport-requests", response_model=TransportListResponse)
def list_transport_requests(
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> TransportListResponse:
    rows = db.execute(
        select(TransportRequest, Referral, Patient)
        .join(Referral, TransportRequest.referral_id == Referral.id)
        .join(Patient, Referral.patient_id == Patient.id)
        .where(TransportRequest.requested_by_user_id == ctx.user.id)
        .order_by(TransportRequest.updated_at.desc())
    ).all()

    requests = [_to_transport_response(tr, ref, pat) for tr, ref, pat in rows]
    new_reqs = sum(
        1
        for r in requests
        if r.status in {TransportStatus.REQUESTED, TransportStatus.REQUIRED}
    )
    pending = sum(
        1
        for r in requests
        if r.status
        in {TransportStatus.CONTACTING_PROVIDER, TransportStatus.ASSISTANCE_REQUESTED}
    )
    arranged = sum(
        1
        for r in requests
        if r.status
        in {
            TransportStatus.ARRANGED,
            TransportStatus.TRANSPORT_ARRANGED,
            TransportStatus.PATIENT_INFORMED,
        }
    )
    completed = sum(1 for r in requests if r.status == TransportStatus.COMPLETED)
    cancelled_unavail = sum(
        1
        for r in requests
        if r.status
        in {
            TransportStatus.CANCELLED,
            TransportStatus.UNAVAILABLE,
            TransportStatus.TRANSPORT_UNAVAILABLE,
        }
    )

    return TransportListResponse(
        metrics=TransportDashboardMetrics(
            new_requests=new_reqs,
            pending_arrangements=pending,
            arranged=arranged,
            completed=completed,
            cancelled_or_unavailable=cancelled_unavail,
        ),
        requests=requests,
    )


@router.post(
    "/transport-requests",
    response_model=TransportRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_transport_request(
    payload: TransportRequestCreate,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> TransportRequestResponse:
    referral, patient, hospital = _require_assigned_referral(
        db, payload.referral_id, ctx.user.id
    )
    tr = TransportRequest(
        referral_id=referral.id,
        patient_id=patient.id,
        hospital_id=hospital.id,
        requested_by_user_id=ctx.user.id,
        assigned_coordinator_name=ctx.user.full_name,
        transport_required=True,
        pickup_location=payload.pickup_location.strip(),
        destination_hospital_name=(
            payload.destination_hospital_name.strip()
            if payload.destination_hospital_name
            else hospital.name
        ),
        required_date=payload.required_date,
        preferred_time=payload.preferred_time.strip() if payload.preferred_time else None,
        transport_requirement=payload.transport_requirement.strip(),
        mobility_assistance=payload.mobility_assistance.strip()
        if payload.mobility_assistance
        else None,
        priority=payload.priority.strip().upper(),
        notes=payload.notes.strip() if payload.notes else None,
        status=TransportStatus.REQUESTED,
    )
    db.add(tr)
    db.flush()

    db.add(
        TransportCoordinationHistory(
            transport_request_id=tr.id,
            from_status=None,
            to_status=TransportStatus.REQUESTED,
            changed_by_user_id=ctx.user.id,
            notes=f"Transport coordination requested ({tr.transport_requirement}) for {tr.required_date}",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            organization_id=ctx.organization.id if ctx.organization else None,
            action="TRANSPORT_REQUEST_CREATED",
            entity_type="transport_request",
            entity_id=str(tr.id),
            details={"referral_id": str(referral.id), "priority": tr.priority},
        )
    )
    db.commit()
    db.refresh(tr)
    return _to_transport_response(tr, referral, patient)


@router.get(
    "/transport-requests/{request_id}",
    response_model=TransportRequestResponse,
)
def get_transport_request(
    request_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> TransportRequestResponse:
    tr, referral, patient = _get_worker_transport_or_error(
        db, request_id, ctx.user.id
    )
    return _to_transport_response(tr, referral, patient)


@router.patch(
    "/transport-requests/{request_id}",
    response_model=TransportRequestResponse,
)
def update_transport_request(
    request_id: uuid.UUID,
    payload: TransportRequestUpdate,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> TransportRequestResponse:
    tr, referral, patient = _get_worker_transport_or_error(
        db, request_id, ctx.user.id
    )
    prev_status = tr.status

    if payload.status in {TransportStatus.CANCELLED, TransportStatus.UNAVAILABLE}:
        reason = (payload.cancellation_reason or payload.notes or "").strip()
        if len(reason) < 5:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="REASON_REQUIRED",
                message="Please provide a clear reason/explanation (at least 5 characters)",
            )
        tr.cancellation_reason = reason

    if payload.status is not None:
        tr.status = payload.status
    if payload.provider_name is not None:
        tr.provider_name = payload.provider_name.strip() or None
    if payload.contact_person is not None:
        tr.contact_person = payload.contact_person.strip() or None
    if payload.contact_phone is not None:
        tr.contact_phone = payload.contact_phone.strip() or None
    if payload.confirmed_pickup_time is not None:
        tr.confirmed_pickup_time = payload.confirmed_pickup_time.strip() or None
    if payload.arrangement_notes is not None:
        tr.arrangement_notes = payload.arrangement_notes.strip() or None
    if payload.notes is not None:
        tr.notes = payload.notes.strip() or None

    history_note = (
        payload.cancellation_reason
        or payload.arrangement_notes
        or payload.notes
        or f"Updated status to {tr.status.value.replace('_', ' ')}"
    )
    db.add(
        TransportCoordinationHistory(
            transport_request_id=tr.id,
            from_status=prev_status,
            to_status=tr.status,
            changed_by_user_id=ctx.user.id,
            notes=history_note.strip(),
        )
    )

    hospital_id = tr.hospital_id or referral.receiving_hospital_id
    if tr.status in {
        TransportStatus.ARRANGED,
        TransportStatus.UNAVAILABLE,
        TransportStatus.COMPLETED,
    }:
        _notify_hospital_for_assignment(
            db,
            hospital_id=hospital_id,
            referral_id=referral.id,
            title=f"Transport Update ({referral.referral_code})",
            message=f"{ctx.user.full_name} updated transport for {patient.full_name} to {tr.status.value.replace('_', ' ')}.",
            category="transport_update",
        )

    db.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            organization_id=ctx.organization.id if ctx.organization else None,
            action="TRANSPORT_REQUEST_UPDATED",
            entity_type="transport_request",
            entity_id=str(tr.id),
            details={"from": prev_status.value, "to": tr.status.value},
        )
    )
    db.commit()
    db.refresh(tr)
    return _to_transport_response(tr, referral, patient)


@router.get(
    "/transport-requests/{request_id}/history",
    response_model=List[TransportHistoryItem],
)
def get_transport_request_history(
    request_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> List[TransportHistoryItem]:
    tr, _, _ = _get_worker_transport_or_error(db, request_id, ctx.user.id)
    rows = db.scalars(
        select(TransportCoordinationHistory)
        .where(TransportCoordinationHistory.transport_request_id == tr.id)
        .order_by(TransportCoordinationHistory.created_at.desc())
    ).all()
    items: List[TransportHistoryItem] = []
    for h in rows:
        actor = db.get(User, h.changed_by_user_id) if h.changed_by_user_id else None
        items.append(
            TransportHistoryItem(
                id=h.id,
                from_status=h.from_status,
                to_status=h.to_status,
                actor_name=actor.full_name if actor else None,
                notes=h.notes,
                created_at=h.created_at,
            )
        )
    return items


# ---------------------------------------------------------------------------
# Phase 4.2: Explainable Rules-Based Scheme Recommendations
# ---------------------------------------------------------------------------


@router.get(
    "/assignments/{assignment_id}/suggested-schemes",
    response_model=List[SuggestedSchemeItem],
)
def get_suggested_schemes_for_assignment(
    assignment_id: uuid.UUID,
    jurisdiction: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    eligibility_status: Optional[SchemeEligibilityStatus] = Query(default=None),
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> List[SuggestedSchemeItem]:
    """Explainable, deterministic rules-based scheme intelligence (advisory only)."""
    assignment, referral, patient, _ = _get_worker_assignment_or_error(
        db, assignment_id, ctx.user.id
    )
    query = select(GovernmentScheme).where(GovernmentScheme.is_active.is_(True))
    if jurisdiction and jurisdiction.strip():
        query = query.where(
            GovernmentScheme.jurisdiction.ilike(f"%{jurisdiction.strip()}%")
        )
    if category and category.strip():
        query = query.where(GovernmentScheme.category.ilike(f"%{category.strip()}%"))

    schemes = db.scalars(query.order_by(GovernmentScheme.name.asc())).all()
    profile = db.scalar(
        select(PatientEligibilityProfile).where(
            PatientEligibilityProfile.patient_id == patient.id
        )
    )
    existing_apps = db.scalars(
        select(SchemeApplication).where(
            SchemeApplication.patient_id == patient.id,
            SchemeApplication.assisted_by_user_id == ctx.user.id,
        )
    ).all()
    apps_by_scheme = {a.scheme_id: a for a in existing_apps}

    results = evaluate_schemes_for_patient(
        schemes=list(schemes),
        patient=patient,
        profile=profile,
        referral=referral,
        assignment=assignment,
        applications_by_scheme=apps_by_scheme,
    )
    if eligibility_status is not None:
        results = [r for r in results if r.eligibility_status == eligibility_status]

    return [
        SuggestedSchemeItem(
            scheme=_to_scheme_item(r.scheme),
            eligibility_status=r.eligibility_status,
            reasons=r.reasons,
            satisfied_conditions=r.satisfied_conditions,
            missing_information=r.missing_information,
            verification_required=r.verification_required,
            unmet_mandatory_conditions=r.unmet_mandatory_conditions,
            required_documents=r.required_documents,
            is_stale=r.is_stale,
            stale_warning=r.stale_warning,
            advisory_note=r.advisory_note,
        )
        for r in results
    ]


@router.post(
    "/assignments/{assignment_id}/scheme-matches/refresh",
    response_model=List[SuggestedSchemeItem],
)
def refresh_scheme_matches_for_assignment(
    assignment_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> List[SuggestedSchemeItem]:
    return get_suggested_schemes_for_assignment(
        assignment_id=assignment_id,
        jurisdiction=None,
        category=None,
        eligibility_status=None,
        ctx=ctx,
        db=db,
    )


@router.get(
    "/assignments/{assignment_id}/eligibility-information",
    response_model=PatientEligibilityInfoResponse,
)
def get_patient_eligibility_information(
    assignment_id: uuid.UUID,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> PatientEligibilityInfoResponse:
    _, _, patient, _ = _get_worker_assignment_or_error(db, assignment_id, ctx.user.id)
    profile = db.scalar(
        select(PatientEligibilityProfile).where(
            PatientEligibilityProfile.patient_id == patient.id
        )
    )
    if profile is None:
        return PatientEligibilityInfoResponse(patient_id=patient.id)
    return PatientEligibilityInfoResponse(
        patient_id=patient.id,
        has_ration_card=profile.has_ration_card,
        ration_card_type=profile.ration_card_type,
        is_bpl=profile.is_bpl,
        bpl_verified=profile.bpl_verified,
        is_pregnant_or_lactating=profile.is_pregnant_or_lactating,
        pregnancy_registered=profile.pregnancy_registered,
        has_disability=profile.has_disability,
        disability_certificate_available=profile.disability_certificate_available,
        is_tb_notified=profile.is_tb_notified,
        has_chronic_severe_condition=profile.has_chronic_severe_condition,
        residence_type=profile.residence_type,
        consent_confirmed=profile.consent_confirmed,
        notes=profile.notes,
        updated_at=profile.updated_at,
    )


@router.post(
    "/assignments/{assignment_id}/eligibility-information",
    response_model=PatientEligibilityInfoResponse,
)
def upsert_patient_eligibility_information(
    assignment_id: uuid.UUID,
    payload: PatientEligibilityInfoUpsert,
    ctx: AuthContext = Depends(ASHA_ACCESS),
    db: Session = Depends(get_db),
) -> PatientEligibilityInfoResponse:
    _, _, patient, _ = _get_worker_assignment_or_error(db, assignment_id, ctx.user.id)
    if not payload.consent_confirmed:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CONSENT_REQUIRED",
            message="Patient consent must be confirmed before recording beneficiary eligibility information",
        )

    profile = db.scalar(
        select(PatientEligibilityProfile).where(
            PatientEligibilityProfile.patient_id == patient.id
        )
    )
    if profile is None:
        profile = PatientEligibilityProfile(
            patient_id=patient.id,
            recorded_by_user_id=ctx.user.id,
        )
        db.add(profile)

    profile.recorded_by_user_id = ctx.user.id
    profile.has_ration_card = payload.has_ration_card
    profile.ration_card_type = payload.ration_card_type
    profile.is_bpl = payload.is_bpl
    profile.bpl_verified = payload.bpl_verified
    profile.is_pregnant_or_lactating = payload.is_pregnant_or_lactating
    profile.pregnancy_registered = payload.pregnancy_registered
    profile.has_disability = payload.has_disability
    profile.disability_certificate_available = payload.disability_certificate_available
    profile.is_tb_notified = payload.is_tb_notified
    profile.has_chronic_severe_condition = payload.has_chronic_severe_condition
    profile.residence_type = payload.residence_type
    profile.consent_confirmed = payload.consent_confirmed
    profile.notes = payload.notes.strip() if payload.notes else None

    db.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            organization_id=ctx.organization.id if ctx.organization else None,
            action="PATIENT_ELIGIBILITY_INFO_UPDATED",
            entity_type="patient_eligibility_profile",
            entity_id=str(patient.id),
            details={"consent_confirmed": payload.consent_confirmed},
        )
    )
    db.commit()
    db.refresh(profile)
    return PatientEligibilityInfoResponse(
        patient_id=patient.id,
        has_ration_card=profile.has_ration_card,
        ration_card_type=profile.ration_card_type,
        is_bpl=profile.is_bpl,
        bpl_verified=profile.bpl_verified,
        is_pregnant_or_lactating=profile.is_pregnant_or_lactating,
        pregnancy_registered=profile.pregnancy_registered,
        has_disability=profile.has_disability,
        disability_certificate_available=profile.disability_certificate_available,
        is_tb_notified=profile.is_tb_notified,
        has_chronic_severe_condition=profile.has_chronic_severe_condition,
        residence_type=profile.residence_type,
        consent_confirmed=profile.consent_confirmed,
        notes=profile.notes,
        updated_at=profile.updated_at,
    )
