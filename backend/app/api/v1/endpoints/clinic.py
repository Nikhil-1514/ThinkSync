from collections import defaultdict
from datetime import date, datetime, timezone
import hashlib
from pathlib import Path
import secrets
from typing import List, Optional
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import AuthContext, require_roles
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.enums import (
    ConsentType,
    ExtractionStatus,
    OrganizationType,
    ReferralRecipientStatus,
    ReferralStatus,
    UserRole,
)
from app.models.organization import (
    Department,
    Organization,
    OrganizationMembership,
    User,
)
from app.models.patient import (
    DiagnosticCentre,
    DiagnosticReport,
    DiagnosticTest,
    Patient,
    PatientConsent,
)
from app.models.referral import (
    Appointment,
    AshaAssignment,
    Referral,
    ReferralRecipient,
    ReferralStatusHistory,
)
from app.models.support import AuditLog, Notification
from app.schemas.clinic import (
    BroadcastHospitalItem,
    ClinicDashboardResponse,
    ConsentUpdateRequest,
    DiagnosticComparisonItem,
    DiagnosticReportResponse,
    DiagnosticTestBatchCreate,
    DiagnosticTestResponse,
    HospitalDirectoryItem,
    PatientActivityItem,
    PatientConsentResponse,
    PatientCreate,
    PatientDetailResponse,
    PatientDiagnosticsResponse,
    PatientResponse,
    PatientUpdate,
    ReferralCreate,
    ReferralDetailResponse,
    ReferralMoreInfoResponseRequest,
    ReferralRecipientItem,
    ReferralRecipientSummary,
    ReferralStatusHistoryItem,
    ReferralSummaryResponse,
    ReferralUpdateDraft,
    ReportVerificationUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services.audit import log_audit_event
from app.services.test_standardization import standardize_test_name

router = APIRouter(prefix="/clinic", tags=["Clinic Portal"])

CLINIC_ACCESS = require_roles(
    [UserRole.CLINIC_ADMIN, UserRole.CLINIC_DOCTOR, UserRole.CLINIC_STAFF],
    allowed_org_types=[OrganizationType.CLINIC],
)

ALLOWED_REPORT_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_REPORT_MIMES = {"application/pdf", "image/jpeg", "image/png"}

AWAITING_HOSPITAL_STATUSES = {
    ReferralStatus.SUBMITTED,
    ReferralStatus.UNDER_REVIEW,
    ReferralStatus.MORE_INFO_REQUESTED,
}

INACTIVE_REFERRAL_STATUSES = {
    ReferralStatus.DRAFT,
    ReferralStatus.REJECTED,
    ReferralStatus.COMPLETED,
}


def _require_clinic_org_id(ctx: AuthContext) -> uuid.UUID:
    if ctx.organization_id is None:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CLINIC_ORG_REQUIRED",
            message="Active clinic organization context is required",
        )
    return ctx.organization_id


def _compute_age_from_dob(dob: date) -> int:
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _generate_unique_code(prefix: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    suffix = secrets.token_hex(3).upper()
    return f"{prefix}-{stamp}-{suffix}"


def _get_clinic_patient_or_404(
    db: Session, patient_id: uuid.UUID, clinic_org_id: uuid.UUID
) -> Patient:
    patient = db.scalar(
        select(Patient).where(
            Patient.id == patient_id,
            Patient.organization_id == clinic_org_id,
        )
    )
    if patient is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="PATIENT_NOT_FOUND",
            message="Patient not found in your clinic",
        )
    return patient


def _resolve_diagnostic_centre(
    db: Session,
    centre_id: Optional[uuid.UUID],
    manual_name: Optional[str],
) -> tuple[Optional[uuid.UUID], Optional[str]]:
    if centre_id is not None:
        centre = db.scalar(
            select(DiagnosticCentre).where(
                DiagnosticCentre.id == centre_id,
                DiagnosticCentre.is_active.is_(True),
            )
        )
        if centre is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DIAGNOSTIC_CENTRE_NOT_FOUND",
                message="Selected diagnostic centre not found or inactive",
            )
        return centre.id, f"{centre.name} – {centre.district}"
    cleaned = manual_name.strip() if manual_name else None
    return None, cleaned or None


def _to_report_response(
    db: Session,
    report: DiagnosticReport,
    duplicate_warning: Optional[str] = None,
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
        diagnostic_centre_id=report.diagnostic_centre_id,
        diagnostic_centre=report.diagnostic_centre,
        report_date=report.report_date,
        original_filename=report.original_filename,
        mime_type=report.mime_type,
        file_size_bytes=report.file_size_bytes,
        extraction_status=report.extraction_status,
        uploaded_by_name=uploader.full_name if uploader else None,
        verified_by_name=verifier.full_name if verifier else None,
        verified_at=report.verified_at,
        duplicate_warning=duplicate_warning,
        download_url=f"/api/v1/clinic/reports/{report.id}/download",
        created_at=report.created_at,
    )


def _get_active_registered_hospitals(db: Session) -> List[Organization]:
    """Return active Hospital organizations that have at least one active MediBridge user."""
    return list(
        db.scalars(
            select(Organization)
            .where(
                Organization.org_type == OrganizationType.HOSPITAL,
                Organization.is_active.is_(True),
                Organization.id.in_(
                    select(OrganizationMembership.organization_id)
                    .join(User, OrganizationMembership.user_id == User.id)
                    .where(
                        OrganizationMembership.is_active.is_(True),
                        User.is_active.is_(True),
                    )
                ),
            )
            .order_by(Organization.name.asc())
        ).all()
    )


def _to_referral_summary(
    referral: Referral,
    patient: Patient,
    hospital: Optional[Organization],
) -> ReferralSummaryResponse:
    return ReferralSummaryResponse(
        id=referral.id,
        referral_code=referral.referral_code,
        patient_id=patient.id,
        patient_code=patient.patient_code,
        patient_name=patient.full_name,
        receiving_hospital_id=hospital.id if hospital else referral.receiving_hospital_id,
        receiving_hospital_name=(
            hospital.name
            if hospital
            else ("Broadcast (Multi-Hospital)" if referral.is_broadcast else "Pending Hospital")
        ),
        accepted_hospital_id=referral.accepted_hospital_id,
        is_broadcast=referral.is_broadcast,
        requested_department_name=referral.requested_department_name,
        referral_reason=referral.referral_reason,
        urgency=referral.urgency,
        status=referral.status,
        created_at=referral.created_at,
        updated_at=referral.updated_at,
    )


def _get_latest_consent_map(
    db: Session, patient_id: uuid.UUID
) -> dict[ConsentType, bool]:
    rows = db.scalars(
        select(PatientConsent)
        .where(PatientConsent.patient_id == patient_id)
        .order_by(PatientConsent.created_at.desc())
    ).all()
    latest: dict[ConsentType, bool] = {}
    for row in rows:
        if row.consent_type not in latest:
            latest[row.consent_type] = row.granted
    return latest


def _validate_active_referral_consent(db: Session, patient_id: uuid.UUID) -> None:
    latest = _get_latest_consent_map(db, patient_id)
    if not (
        latest.get(ConsentType.DIAGNOSTIC_SHARING, False)
        and latest.get(ConsentType.REFERRAL_COORDINATION, False)
    ):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="PATIENT_CONSENT_MISSING",
            message="Patient has not granted active diagnostic sharing and referral coordination consent",
        )


def _validate_attachments(
    db: Session,
    patient_id: uuid.UUID,
    clinic_org_id: uuid.UUID,
    report_ids: List[uuid.UUID],
    test_ids: List[uuid.UUID],
) -> None:
    if report_ids:
        found_reports = db.scalars(
            select(DiagnosticReport.id).where(
                DiagnosticReport.id.in_(report_ids),
                DiagnosticReport.patient_id == patient_id,
                DiagnosticReport.organization_id == clinic_org_id,
            )
        ).all()
        if len(found_reports) != len(set(report_ids)):
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="INVALID_REPORT_ATTACHMENT",
                message="One or more attached reports do not belong to this patient or clinic",
            )

    if test_ids:
        found_tests = db.scalars(
            select(DiagnosticTest.id).where(
                DiagnosticTest.id.in_(test_ids),
                DiagnosticTest.patient_id == patient_id,
            )
        ).all()
        if len(found_tests) != len(set(test_ids)):
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="INVALID_TEST_ATTACHMENT",
                message="One or more attached diagnostic tests do not belong to this patient",
            )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@router.get("/dashboard", response_model=ClinicDashboardResponse)
def get_clinic_dashboard(
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> ClinicDashboardResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    total_patients = (
        db.scalar(
            select(func.count(Patient.id)).where(
                Patient.organization_id == clinic_org_id
            )
        )
        or 0
    )
    patients_this_month = (
        db.scalar(
            select(func.count(Patient.id)).where(
                Patient.organization_id == clinic_org_id,
                Patient.created_at >= month_start,
            )
        )
        or 0
    )
    total_diagnostic_reports = (
        db.scalar(
            select(func.count(DiagnosticReport.id)).where(
                DiagnosticReport.organization_id == clinic_org_id
            )
        )
        or 0
    )
    total_diagnostic_tests = (
        db.scalar(
            select(func.count(DiagnosticTest.id))
            .join(Patient, DiagnosticTest.patient_id == Patient.id)
            .where(Patient.organization_id == clinic_org_id)
        )
        or 0
    )
    total_referrals = (
        db.scalar(
            select(func.count(Referral.id)).where(
                Referral.referring_clinic_id == clinic_org_id,
                Referral.status != ReferralStatus.DRAFT,
            )
        )
        or 0
    )
    active_referrals = (
        db.scalar(
            select(func.count(Referral.id)).where(
                Referral.referring_clinic_id == clinic_org_id,
                Referral.status.notin_(INACTIVE_REFERRAL_STATUSES),
            )
        )
        or 0
    )
    awaiting_hospital_response = (
        db.scalar(
            select(func.count(Referral.id)).where(
                Referral.referring_clinic_id == clinic_org_id,
                Referral.status.in_(AWAITING_HOSPITAL_STATUSES),
            )
        )
        or 0
    )
    more_info_requested_count = (
        db.scalar(
            select(func.count(Referral.id)).where(
                Referral.referring_clinic_id == clinic_org_id,
                Referral.status == ReferralStatus.MORE_INFO_REQUESTED,
            )
        )
        or 0
    )
    completed_referrals = (
        db.scalar(
            select(func.count(Referral.id)).where(
                Referral.referring_clinic_id == clinic_org_id,
                Referral.status == ReferralStatus.COMPLETED,
            )
        )
        or 0
    )

    completed_rows = db.scalars(
        select(Referral).where(
            Referral.referring_clinic_id == clinic_org_id,
            Referral.completed_at.is_not(None),
        )
    ).all()
    avg_processing_hours: Optional[float] = None
    if completed_rows:
        durations = [
            (r.completed_at - r.created_at).total_seconds() / 3600.0
            for r in completed_rows
            if r.completed_at is not None
        ]
        if durations:
            avg_processing_hours = round(sum(durations) / len(durations), 1)

    recent_patients_rows = db.scalars(
        select(Patient)
        .where(Patient.organization_id == clinic_org_id)
        .order_by(Patient.created_at.desc())
        .limit(5)
    ).all()

    recent_ref_rows = db.execute(
        select(Referral, Patient, Organization)
        .join(Patient, Referral.patient_id == Patient.id)
        .outerjoin(Organization, Referral.receiving_hospital_id == Organization.id)
        .where(Referral.referring_clinic_id == clinic_org_id)
        .order_by(Referral.updated_at.desc())
        .limit(5)
    ).all()

    recent_test_rows = db.scalars(
        select(DiagnosticTest)
        .join(Patient, DiagnosticTest.patient_id == Patient.id)
        .where(Patient.organization_id == clinic_org_id)
        .order_by(DiagnosticTest.created_at.desc())
        .limit(5)
    ).all()

    audit_rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.organization_id == clinic_org_id)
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
                actor_name=actor.full_name if actor else None,
                details=log.details,
                created_at=log.created_at,
            )
        )

    return ClinicDashboardResponse(
        total_patients=total_patients,
        patients_this_month=patients_this_month,
        total_diagnostic_reports=total_diagnostic_reports,
        total_diagnostic_tests=total_diagnostic_tests,
        total_referrals=total_referrals,
        active_referrals=active_referrals,
        awaiting_hospital_response=awaiting_hospital_response,
        more_info_requested_count=more_info_requested_count,
        completed_referrals=completed_referrals,
        avg_processing_hours=avg_processing_hours,
        recent_patients=[
            PatientResponse.model_validate(p) for p in recent_patients_rows
        ],
        recent_referrals=[
            _to_referral_summary(r, p, h) for r, p, h in recent_ref_rows
        ],
        recent_diagnostic_tests=[
            DiagnosticTestResponse.model_validate(t) for t in recent_test_rows
        ],
        recent_activity=recent_activity,
    )


# ---------------------------------------------------------------------------
# Patients & Consents
# ---------------------------------------------------------------------------


@router.get("/patients", response_model=PaginatedResponse[PatientResponse])
def list_patients(
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PatientResponse]:
    clinic_org_id = _require_clinic_org_id(ctx)
    query = select(Patient).where(Patient.organization_id == clinic_org_id)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Patient.patient_code.ilike(term),
                Patient.full_name.ilike(term),
                Patient.phone.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(Patient.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedResponse(
        items=[PatientResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/patients",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_patient(
    payload: PatientCreate,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> PatientResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    clean_name = " ".join(payload.full_name.strip().split())
    clean_phone = payload.phone.strip()

    duplicate = db.scalar(
        select(Patient).where(
            Patient.organization_id == clinic_org_id,
            Patient.phone == clean_phone,
            func.lower(Patient.full_name) == clean_name.lower(),
        )
    )
    if duplicate is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_PATIENT",
            message=f"A patient named '{duplicate.full_name}' with phone '{clean_phone}' is already registered ({duplicate.patient_code}).",
        )

    computed_age = (
        _compute_age_from_dob(payload.date_of_birth)
        if payload.date_of_birth is not None
        else payload.age_years
    )

    patient = Patient(
        organization_id=clinic_org_id,
        created_by_user_id=ctx.user.id,
        patient_code=_generate_unique_code("PAT"),
        full_name=clean_name,
        date_of_birth=payload.date_of_birth,
        age_years=computed_age,
        gender=payload.gender,
        phone=clean_phone,
        alternate_phone=payload.alternate_phone.strip()
        if payload.alternate_phone
        else None,
        address=payload.address.strip() if payload.address else None,
        village=payload.village.strip() if payload.village else None,
        district=payload.district.strip(),
        state=payload.state.strip() if payload.state else None,
        pincode=payload.pincode.strip() if payload.pincode else None,
        emergency_contact_name=payload.emergency_contact_name.strip()
        if payload.emergency_contact_name
        else None,
        emergency_contact_phone=payload.emergency_contact_phone.strip()
        if payload.emergency_contact_phone
        else None,
        medical_notes=payload.medical_notes.strip()
        if payload.medical_notes
        else None,
    )
    db.add(patient)
    db.flush()

    now = datetime.now(timezone.utc)
    if payload.consent_granted:
        for ctype in (
            ConsentType.DIAGNOSTIC_SHARING,
            ConsentType.REFERRAL_COORDINATION,
        ):
            db.add(
                PatientConsent(
                    patient_id=patient.id,
                    organization_id=clinic_org_id,
                    recorded_by_user_id=ctx.user.id,
                    consent_type=ctype,
                    granted=True,
                    granted_at=now,
                    notes="Recorded at clinic patient registration",
                )
            )

    log_audit_event(
        db,
        action="PATIENT_REGISTERED",
        entity_type="patient",
        entity_id=str(patient.id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
        details={"patient_code": patient.patient_code},
    )
    db.commit()
    db.refresh(patient)
    return PatientResponse.model_validate(patient)


@router.get("/patients/{patient_id}", response_model=PatientDetailResponse)
def get_patient_detail(
    patient_id: uuid.UUID,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> PatientDetailResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    patient = _get_clinic_patient_or_404(db, patient_id, clinic_org_id)

    consent_rows = db.scalars(
        select(PatientConsent)
        .where(PatientConsent.patient_id == patient.id)
        .order_by(PatientConsent.created_at.desc())
    ).all()

    consent_history: List[PatientConsentResponse] = []
    current_consents: dict[str, bool] = {}
    for c in consent_rows:
        recorder = db.get(User, c.recorded_by_user_id)
        consent_history.append(
            PatientConsentResponse(
                id=c.id,
                consent_type=c.consent_type,
                granted=c.granted,
                granted_at=c.granted_at,
                revoked_at=c.revoked_at,
                recorded_by_name=recorder.full_name if recorder else None,
                notes=c.notes,
                created_at=c.created_at,
            )
        )
        if c.consent_type.value not in current_consents:
            current_consents[c.consent_type.value] = c.granted

    missing_fields: List[str] = []
    if patient.date_of_birth is None:
        missing_fields.append("Date of Birth")
    if not patient.village:
        missing_fields.append("Village / Ward")
    if not patient.address:
        missing_fields.append("Street Address")
    if not patient.emergency_contact_name or not patient.emergency_contact_phone:
        missing_fields.append("Emergency Contact")
    if not current_consents.get(ConsentType.DIAGNOSTIC_SHARING.value, False):
        missing_fields.append("Diagnostic Sharing Consent")
    if not current_consents.get(ConsentType.REFERRAL_COORDINATION.value, False):
        missing_fields.append("Referral Coordination Consent")

    audit_rows = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.organization_id == clinic_org_id,
            AuditLog.entity_id == str(patient.id),
        )
        .order_by(AuditLog.created_at.desc())
        .limit(10)
    ).all()
    recent_activity = []
    for log in audit_rows:
        actor = db.get(User, log.actor_user_id) if log.actor_user_id else None
        recent_activity.append(
            PatientActivityItem(
                id=log.id,
                action=log.action,
                entity_type=log.entity_type,
                actor_name=actor.full_name if actor else None,
                details=log.details,
                created_at=log.created_at,
            )
        )

    reports_count = (
        db.scalar(
            select(func.count(DiagnosticReport.id)).where(
                DiagnosticReport.patient_id == patient.id
            )
        )
        or 0
    )
    tests_count = (
        db.scalar(
            select(func.count(DiagnosticTest.id)).where(
                DiagnosticTest.patient_id == patient.id
            )
        )
        or 0
    )
    referrals_count = (
        db.scalar(
            select(func.count(Referral.id)).where(Referral.patient_id == patient.id)
        )
        or 0
    )

    base = PatientResponse.model_validate(patient)
    return PatientDetailResponse(
        **base.model_dump(),
        consents=consent_history,
        current_consents=current_consents,
        missing_fields=missing_fields,
        recent_activity=recent_activity,
        reports_count=reports_count,
        tests_count=tests_count,
        referrals_count=referrals_count,
    )


@router.patch("/patients/{patient_id}", response_model=PatientResponse)
def update_patient(
    patient_id: uuid.UUID,
    payload: PatientUpdate,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> PatientResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    patient = _get_clinic_patient_or_404(db, patient_id, clinic_org_id)

    update_data = payload.model_dump(exclude_unset=True)
    if "date_of_birth" in update_data and update_data["date_of_birth"] is not None:
        if update_data["date_of_birth"] > date.today():
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="INVALID_DOB",
                message="Date of birth cannot be in the future",
            )
        patient.date_of_birth = update_data["date_of_birth"]
        patient.age_years = _compute_age_from_dob(update_data["date_of_birth"])
        update_data.pop("age_years", None)
    elif "age_years" in update_data:
        patient.age_years = update_data["age_years"]

    for field in (
        "full_name",
        "gender",
        "phone",
        "alternate_phone",
        "address",
        "village",
        "district",
        "state",
        "pincode",
        "emergency_contact_name",
        "emergency_contact_phone",
        "medical_notes",
    ):
        if field in update_data:
            val = update_data[field]
            setattr(patient, field, val.strip() if isinstance(val, str) else val)

    log_audit_event(
        db,
        action="PATIENT_UPDATED",
        entity_type="patient",
        entity_id=str(patient.id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
    )
    db.commit()
    db.refresh(patient)
    return PatientResponse.model_validate(patient)


@router.post(
    "/patients/{patient_id}/consents",
    response_model=PatientConsentResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_patient_consent_event(
    patient_id: uuid.UUID,
    payload: ConsentUpdateRequest,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> PatientConsentResponse:
    """Append an immutable consent grant or revocation event (preserves full history)."""
    clinic_org_id = _require_clinic_org_id(ctx)
    patient = _get_clinic_patient_or_404(db, patient_id, clinic_org_id)

    now = datetime.now(timezone.utc)
    entry = PatientConsent(
        patient_id=patient.id,
        organization_id=clinic_org_id,
        recorded_by_user_id=ctx.user.id,
        consent_type=payload.consent_type,
        granted=payload.granted,
        granted_at=now,
        revoked_at=None if payload.granted else now,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(entry)
    db.flush()

    log_audit_event(
        db,
        action="PATIENT_CONSENT_GRANTED" if payload.granted else "PATIENT_CONSENT_REVOKED",
        entity_type="patient",
        entity_id=str(patient.id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
        details={"consent_type": payload.consent_type.value, "granted": payload.granted},
    )
    db.commit()
    db.refresh(entry)
    return PatientConsentResponse(
        id=entry.id,
        consent_type=entry.consent_type,
        granted=entry.granted,
        granted_at=entry.granted_at,
        revoked_at=entry.revoked_at,
        recorded_by_name=ctx.user.full_name,
        notes=entry.notes,
        created_at=entry.created_at,
    )


# ---------------------------------------------------------------------------
# Diagnostic Records, Verification & Comparison
# ---------------------------------------------------------------------------


@router.get(
    "/patients/{patient_id}/diagnostics",
    response_model=PatientDiagnosticsResponse,
)
def get_patient_diagnostics(
    patient_id: uuid.UUID,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> PatientDiagnosticsResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    _get_clinic_patient_or_404(db, patient_id, clinic_org_id)

    reports = db.scalars(
        select(DiagnosticReport)
        .where(
            DiagnosticReport.patient_id == patient_id,
            DiagnosticReport.organization_id == clinic_org_id,
        )
        .order_by(DiagnosticReport.report_date.desc(), DiagnosticReport.created_at.desc())
    ).all()

    tests = db.scalars(
        select(DiagnosticTest)
        .where(DiagnosticTest.patient_id == patient_id)
        .order_by(DiagnosticTest.test_date.desc(), DiagnosticTest.created_at.desc())
    ).all()

    test_responses = [DiagnosticTestResponse.model_validate(t) for t in tests]
    grouped: dict[str, List[DiagnosticTestResponse]] = defaultdict(list)
    for t_res in test_responses:
        grouped[t_res.standardized_name].append(t_res)

    comparisons: List[DiagnosticComparisonItem] = []
    for std_name, items in grouped.items():
        comparisons.append(
            DiagnosticComparisonItem(
                standardized_name=std_name,
                standardized_code=items[0].standardized_code,
                latest=items[0],
                previous=items[1] if len(items) > 1 else None,
                history=items,
            )
        )

    return PatientDiagnosticsResponse(
        reports=[_to_report_response(db, r) for r in reports],
        tests=test_responses,
        comparisons=comparisons,
    )


@router.post(
    "/patients/{patient_id}/diagnostics",
    response_model=List[DiagnosticTestResponse],
    status_code=status.HTTP_201_CREATED,
)
def add_patient_diagnostic_tests(
    patient_id: uuid.UUID,
    payload: DiagnosticTestBatchCreate,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> List[DiagnosticTestResponse]:
    clinic_org_id = _require_clinic_org_id(ctx)
    _get_clinic_patient_or_404(db, patient_id, clinic_org_id)

    created_tests: List[DiagnosticTest] = []
    for item in payload.tests:
        if item.report_id is not None:
            report = db.scalar(
                select(DiagnosticReport).where(
                    DiagnosticReport.id == item.report_id,
                    DiagnosticReport.patient_id == patient_id,
                    DiagnosticReport.organization_id == clinic_org_id,
                )
            )
            if report is None:
                raise AppError(
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="REPORT_NOT_FOUND",
                    message=f"Linked diagnostic report {item.report_id} not found for this patient",
                )

        std = standardize_test_name(item.raw_test_name, item.test_category)
        resolved_centre_id, resolved_centre_name = _resolve_diagnostic_centre(
            db, item.diagnostic_centre_id, item.diagnostic_centre
        )
        test_row = DiagnosticTest(
            report_id=item.report_id,
            patient_id=patient_id,
            entered_by_user_id=ctx.user.id,
            raw_test_name=std.raw_name,
            standardized_name=std.standardized_name,
            standardized_code=std.standardized_code,
            test_category=std.suggested_category,
            test_date=item.test_date,
            result_value=item.result_value.strip(),
            unit=item.unit.strip() if item.unit else None,
            reference_range=item.reference_range.strip()
            if item.reference_range
            else None,
            diagnostic_centre_id=resolved_centre_id,
            diagnostic_centre=resolved_centre_name,
            notes=item.notes.strip() if item.notes else None,
            needs_review=False,
            is_verified=True,
        )
        db.add(test_row)
        created_tests.append(test_row)

    db.flush()
    log_audit_event(
        db,
        action="DIAGNOSTIC_TESTS_RECORDED",
        entity_type="patient",
        entity_id=str(patient_id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
        details={"count": len(created_tests)},
    )
    db.commit()
    for t in created_tests:
        db.refresh(t)

    return [DiagnosticTestResponse.model_validate(t) for t in created_tests]


@router.post(
    "/patients/{patient_id}/reports",
    response_model=DiagnosticReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_diagnostic_report(
    patient_id: uuid.UUID,
    file: UploadFile = File(...),
    title: str = Form(...),
    report_reference_number: Optional[str] = Form(default=None),
    diagnostic_centre_id: Optional[uuid.UUID] = Form(default=None),
    diagnostic_centre: Optional[str] = Form(default=None),
    report_date: Optional[date] = Form(default=None),
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> DiagnosticReportResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    _get_clinic_patient_or_404(db, patient_id, clinic_org_id)
    settings = get_settings()

    if not file.filename:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_FILE",
            message="Uploaded file must have a filename",
        )

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_REPORT_EXTENSIONS or file.content_type not in ALLOWED_REPORT_MIMES:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="UNSUPPORTED_FILE_TYPE",
            message="Only PDF, JPG, JPEG, and PNG diagnostic reports are supported",
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) == 0:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="EMPTY_FILE",
            message="Uploaded file is empty",
        )
    if len(content) > max_bytes:
        raise AppError(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            code="FILE_TOO_LARGE",
            message=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB",
        )

    sha256 = hashlib.sha256(content).hexdigest()
    existing_dup = db.scalar(
        select(DiagnosticReport).where(
            DiagnosticReport.organization_id == clinic_org_id,
            DiagnosticReport.file_sha256 == sha256,
        )
    )
    duplicate_warning = (
        f"A document with identical content ('{existing_dup.title}') was already uploaded on {existing_dup.created_at.date()}."
        if existing_dup is not None
        else None
    )

    safe_name = f"{uuid.uuid4()}{ext}"
    org_dir = settings.UPLOAD_DIR / str(clinic_org_id)
    org_dir.mkdir(parents=True, exist_ok=True)
    target_path = org_dir / safe_name
    target_path.write_bytes(content)

    resolved_centre_id, resolved_centre_name = _resolve_diagnostic_centre(
        db, diagnostic_centre_id, diagnostic_centre
    )
    storage_key = f"{clinic_org_id}/{safe_name}"
    report = DiagnosticReport(
        patient_id=patient_id,
        organization_id=clinic_org_id,
        uploaded_by_user_id=ctx.user.id,
        title=title.strip(),
        report_reference_number=report_reference_number.strip()
        if report_reference_number
        else None,
        diagnostic_centre_id=resolved_centre_id,
        diagnostic_centre=resolved_centre_name,
        report_date=report_date,
        original_filename=Path(file.filename).name[:255],
        storage_key=storage_key,
        mime_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(content),
        file_sha256=sha256,
        extraction_status=ExtractionStatus.PENDING,
    )
    db.add(report)
    db.flush()

    log_audit_event(
        db,
        action="DIAGNOSTIC_REPORT_UPLOADED",
        entity_type="patient",
        entity_id=str(patient_id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
        details={
            "report_id": str(report.id),
            "mime_type": report.mime_type,
            "duplicate_detected": duplicate_warning is not None,
        },
    )
    db.commit()
    db.refresh(report)
    return _to_report_response(db, report, duplicate_warning=duplicate_warning)


@router.patch(
    "/reports/{report_id}/verification",
    response_model=DiagnosticReportResponse,
)
def update_report_verification(
    report_id: uuid.UUID,
    payload: ReportVerificationUpdate,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> DiagnosticReportResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    if payload.status not in {
        ExtractionStatus.PENDING,
        ExtractionStatus.VERIFIED,
        ExtractionStatus.NEEDS_REVIEW,
    }:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="INVALID_VERIFICATION_STATUS",
            message="Verification status must be pending, verified, or needs_review",
        )

    report = db.scalar(
        select(DiagnosticReport).where(
            DiagnosticReport.id == report_id,
            DiagnosticReport.organization_id == clinic_org_id,
        )
    )
    if report is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REPORT_NOT_FOUND",
            message="Diagnostic report not found",
        )

    report.extraction_status = payload.status
    if payload.status == ExtractionStatus.VERIFIED:
        report.verified_by_user_id = ctx.user.id
        report.verified_at = datetime.now(timezone.utc)
    else:
        report.verified_by_user_id = None
        report.verified_at = None

    log_audit_event(
        db,
        action="DIAGNOSTIC_REPORT_VERIFICATION_UPDATED",
        entity_type="diagnostic_report",
        entity_id=str(report.id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
        details={"status": payload.status.value},
    )
    db.commit()
    db.refresh(report)
    return _to_report_response(db, report)


@router.get("/reports/{report_id}/download")
def download_diagnostic_report(
    report_id: uuid.UUID,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> FileResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    report = db.scalar(
        select(DiagnosticReport).where(
            DiagnosticReport.id == report_id,
            DiagnosticReport.organization_id == clinic_org_id,
        )
    )
    if report is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REPORT_NOT_FOUND",
            message="Diagnostic report not found",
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
        action="DIAGNOSTIC_REPORT_DOWNLOADED",
        entity_type="diagnostic_report",
        entity_id=str(report.id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
    )
    db.commit()

    return FileResponse(
        path=file_path,
        media_type=report.mime_type,
        filename=report.original_filename,
    )


# ---------------------------------------------------------------------------
# Hospital Directory & Referrals (with Drafts & Timeline)
# ---------------------------------------------------------------------------


@router.get("/hospitals", response_model=List[HospitalDirectoryItem])
def list_registered_hospitals(
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> List[HospitalDirectoryItem]:
    hospitals = db.scalars(
        select(Organization)
        .options(joinedload(Organization.departments))
        .where(
            Organization.org_type == OrganizationType.HOSPITAL,
            Organization.is_active.is_(True),
        )
        .order_by(Organization.name.asc())
    ).unique().all()

    return [
        HospitalDirectoryItem(
            id=h.id,
            name=h.name,
            facility_type=h.facility_type,
            district=h.district,
            mandal=h.mandal,
            town=h.town,
            state=h.state,
            phone=h.phone,
            address=h.address,
            departments=[
                {"id": str(d.id), "name": d.name, "specialty_code": d.specialty_code}
                for d in h.departments
                if d.is_active
            ],
        )
        for h in hospitals
    ]


@router.get("/referrals", response_model=PaginatedResponse[ReferralSummaryResponse])
def list_clinic_referrals(
    status_filter: Optional[ReferralStatus] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    patient_id: Optional[uuid.UUID] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ReferralSummaryResponse]:
    clinic_org_id = _require_clinic_org_id(ctx)
    query = (
        select(Referral, Patient, Organization)
        .join(Patient, Referral.patient_id == Patient.id)
        .outerjoin(Organization, Referral.receiving_hospital_id == Organization.id)
        .where(Referral.referring_clinic_id == clinic_org_id)
    )

    if status_filter is not None:
        query = query.where(Referral.status == status_filter)
    if patient_id is not None:
        query = query.where(Referral.patient_id == patient_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Referral.referral_code.ilike(term),
                Patient.full_name.ilike(term),
                Patient.patient_code.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(
        query.order_by(Referral.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedResponse(
        items=[_to_referral_summary(r, p, h) for r, p, h in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/broadcast-hospitals", response_model=List[BroadcastHospitalItem])
def list_broadcast_hospitals(
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> List[BroadcastHospitalItem]:
    _require_clinic_org_id(ctx)
    hospitals = _get_active_registered_hospitals(db)
    return [
        BroadcastHospitalItem(
            id=h.id,
            name=h.name,
            facility_type=h.facility_type,
            district=h.district,
            mandal=h.mandal,
        )
        for h in hospitals
    ]


@router.post(
    "/referrals",
    response_model=ReferralDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_referral(
    payload: ReferralCreate,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> ReferralDetailResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    patient = _get_clinic_patient_or_404(db, payload.patient_id, clinic_org_id)

    hospital: Optional[Organization] = None
    target_hospitals: List[Organization] = []

    if payload.broadcast_to_all:
        target_hospitals = _get_active_registered_hospitals(db)
        if not target_hospitals:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="NO_REGISTERED_HOSPITALS",
                message="No active registered MediBridge hospitals are available for broadcasting",
            )
    else:
        if payload.receiving_hospital_id is None:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="HOSPITAL_REQUIRED",
                message="Please select a receiving hospital or choose Broadcast to all hospitals",
            )
        hospital = db.scalar(
            select(Organization).where(
                Organization.id == payload.receiving_hospital_id,
                Organization.org_type == OrganizationType.HOSPITAL,
                Organization.is_active.is_(True),
            )
        )
        if hospital is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="HOSPITAL_NOT_FOUND",
                message="Receiving hospital not found or inactive",
            )
        target_hospitals = [hospital]

        if payload.department_id is not None:
            dept = db.scalar(
                select(Department).where(
                    Department.id == payload.department_id,
                    Department.hospital_id == hospital.id,
                )
            )
            if dept is None:
                raise AppError(
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="DEPARTMENT_NOT_FOUND",
                    message="Selected department does not belong to the receiving hospital",
                )

    _validate_attachments(
        db,
        patient.id,
        clinic_org_id,
        payload.attached_report_ids,
        payload.attached_test_ids,
    )

    if not payload.is_draft:
        if not payload.referral_reason or len(payload.referral_reason.strip()) < 5:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="REFERRAL_REASON_REQUIRED",
                message="Referral reason (at least 5 characters) is required before submitting",
            )
        if not payload.requested_department_name or not payload.requested_department_name.strip():
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="DEPARTMENT_REQUIRED",
                message="Requested department is required before submitting",
            )
        if not payload.consent_confirmed:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="CONSENT_REQUIRED",
                message="Patient consent must be confirmed before submitting a hospital referral",
            )
        _validate_active_referral_consent(db, patient.id)

    initial_status = (
        ReferralStatus.DRAFT if payload.is_draft else ReferralStatus.SUBMITTED
    )

    referral = Referral(
        referral_code=_generate_unique_code("REF"),
        patient_id=patient.id,
        referring_clinic_id=clinic_org_id,
        referring_user_id=ctx.user.id,
        receiving_hospital_id=hospital.id if hospital else None,
        is_broadcast=payload.broadcast_to_all,
        department_id=payload.department_id if hospital else None,
        requested_department_name=(
            payload.requested_department_name.strip()
            if payload.requested_department_name
            else "General Medicine"
        ),
        referral_reason=(
            payload.referral_reason.strip()
            if payload.referral_reason
            else "Draft referral (pending completion)"
        ),
        clinical_notes=payload.clinical_notes.strip()
        if payload.clinical_notes
        else None,
        urgency=payload.urgency,
        status=initial_status,
        attached_report_ids=[str(rid) for rid in payload.attached_report_ids],
        attached_test_ids=[str(tid) for tid in payload.attached_test_ids],
        consent_confirmed=payload.consent_confirmed,
    )
    db.add(referral)
    db.flush()

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=None,
            to_status=initial_status,
            changed_by_user_id=ctx.user.id,
            notes=(
                "Referral saved as draft"
                if payload.is_draft
                else (
                    f"Referral broadcast to {len(target_hospitals)} active MediBridge hospital(s)"
                    if payload.broadcast_to_all
                    else "Referral submitted by clinic"
                )
            ),
        )
    )

    if not payload.is_draft:
        for h in target_hospitals:
            db.add(
                ReferralRecipient(
                    referral_id=referral.id,
                    hospital_id=h.id,
                    status=ReferralRecipientStatus.SENT,
                )
            )
            db.add(
                Notification(
                    user_id=ctx.user.id,
                    organization_id=h.id,
                    title=f"New {'Broadcast ' if payload.broadcast_to_all else ''}Referral ({referral.referral_code})",
                    message=f"Referral for {patient.full_name} ({referral.requested_department_name}).",
                    category="new_referral",
                    related_entity_type="referral",
                    related_entity_id=str(referral.id),
                )
            )

    log_audit_event(
        db,
        action="REFERRAL_DRAFT_CREATED"
        if payload.is_draft
        else ("REFERRAL_BROADCAST" if payload.broadcast_to_all else "REFERRAL_CREATED"),
        entity_type="referral",
        entity_id=str(referral.id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
        details={
            "referral_code": referral.referral_code,
            "is_broadcast": payload.broadcast_to_all,
            "recipient_count": len(target_hospitals),
            "status": initial_status.value,
        },
    )
    db.commit()
    return get_clinic_referral_detail(referral.id, ctx=ctx, db=db)


@router.patch("/referrals/{referral_id}", response_model=ReferralDetailResponse)
def update_draft_referral(
    referral_id: uuid.UUID,
    payload: ReferralUpdateDraft,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> ReferralDetailResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    referral = db.scalar(
        select(Referral).where(
            Referral.id == referral_id,
            Referral.referring_clinic_id == clinic_org_id,
        )
    )
    if referral is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REFERRAL_NOT_FOUND",
            message="Referral not found in your clinic",
        )

    if referral.status != ReferralStatus.DRAFT:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="NOT_A_DRAFT",
            message="Only draft referrals can be edited",
        )

    if payload.broadcast_to_all is True:
        referral.is_broadcast = True
        referral.receiving_hospital_id = None
    elif payload.broadcast_to_all is False:
        referral.is_broadcast = False

    if payload.receiving_hospital_id is not None:
        hospital = db.scalar(
            select(Organization).where(
                Organization.id == payload.receiving_hospital_id,
                Organization.org_type == OrganizationType.HOSPITAL,
                Organization.is_active.is_(True),
            )
        )
        if hospital is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="HOSPITAL_NOT_FOUND",
                message="Receiving hospital not found or inactive",
            )
        referral.receiving_hospital_id = hospital.id

    if payload.department_id is not None:
        referral.department_id = payload.department_id
    if payload.requested_department_name is not None:
        referral.requested_department_name = payload.requested_department_name.strip()
    if payload.referral_reason is not None:
        referral.referral_reason = payload.referral_reason.strip()
    if payload.clinical_notes is not None:
        referral.clinical_notes = payload.clinical_notes.strip()
    if payload.urgency is not None:
        referral.urgency = payload.urgency
    if payload.consent_confirmed is not None:
        referral.consent_confirmed = payload.consent_confirmed

    if (
        payload.attached_report_ids is not None
        or payload.attached_test_ids is not None
    ):
        r_ids = (
            payload.attached_report_ids
            if payload.attached_report_ids is not None
            else [uuid.UUID(x) for x in (referral.attached_report_ids or [])]
        )
        t_ids = (
            payload.attached_test_ids
            if payload.attached_test_ids is not None
            else [uuid.UUID(x) for x in (referral.attached_test_ids or [])]
        )
        _validate_attachments(
            db, referral.patient_id, clinic_org_id, r_ids, t_ids
        )
        referral.attached_report_ids = [str(x) for x in r_ids]
        referral.attached_test_ids = [str(x) for x in t_ids]

    if payload.submit:
        if len(referral.referral_reason.strip()) < 5:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="REFERRAL_REASON_REQUIRED",
                message="Referral reason (at least 5 characters) is required before submitting",
            )
        if not referral.consent_confirmed:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="CONSENT_REQUIRED",
                message="Patient consent must be confirmed before submitting",
            )
        _validate_active_referral_consent(db, referral.patient_id)
        referral.status = ReferralStatus.SUBMITTED
        db.add(
            ReferralStatusHistory(
                referral_id=referral.id,
                from_status=ReferralStatus.DRAFT,
                to_status=ReferralStatus.SUBMITTED,
                changed_by_user_id=ctx.user.id,
                notes="Draft referral finalized and submitted by clinic",
            )
        )
        target_hospitals: List[Organization] = []
        if referral.is_broadcast:
            target_hospitals = _get_active_registered_hospitals(db)
            if not target_hospitals:
                raise AppError(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="NO_REGISTERED_HOSPITALS",
                    message="No active registered MediBridge hospitals are available for broadcasting",
                )
        elif referral.receiving_hospital_id is not None:
            hosp = db.get(Organization, referral.receiving_hospital_id)
            if hosp is not None:
                target_hospitals = [hosp]

        for h in target_hospitals:
            db.add(
                ReferralRecipient(
                    referral_id=referral.id,
                    hospital_id=h.id,
                    status=ReferralRecipientStatus.SENT,
                )
            )
            db.add(
                Notification(
                    user_id=ctx.user.id,
                    organization_id=h.id,
                    title=f"New {'Broadcast ' if referral.is_broadcast else ''}Referral ({referral.referral_code})",
                    message=f"Referral submitted for {referral.requested_department_name}.",
                    category="new_referral",
                    related_entity_type="referral",
                    related_entity_id=str(referral.id),
                )
            )
        log_audit_event(
            db,
            action="REFERRAL_BROADCAST" if referral.is_broadcast else "REFERRAL_CREATED",
            entity_type="referral",
            entity_id=str(referral.id),
            actor_user_id=ctx.user.id,
            organization_id=clinic_org_id,
            details={"referral_code": referral.referral_code, "is_broadcast": referral.is_broadcast},
        )
    else:
        log_audit_event(
            db,
            action="REFERRAL_DRAFT_UPDATED",
            entity_type="referral",
            entity_id=str(referral.id),
            actor_user_id=ctx.user.id,
            organization_id=clinic_org_id,
        )

    db.commit()
    return get_clinic_referral_detail(referral.id, ctx=ctx, db=db)


@router.get("/referrals/{referral_id}", response_model=ReferralDetailResponse)
def get_clinic_referral_detail(
    referral_id: uuid.UUID,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> ReferralDetailResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    row = db.execute(
        select(Referral, Patient, Organization)
        .join(Patient, Referral.patient_id == Patient.id)
        .outerjoin(Organization, Referral.receiving_hospital_id == Organization.id)
        .where(
            Referral.id == referral_id,
            Referral.referring_clinic_id == clinic_org_id,
        )
    ).first()

    if row is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REFERRAL_NOT_FOUND",
            message="Referral not found in your clinic",
        )

    referral, patient, hospital = row
    clinic_org = db.get(Organization, clinic_org_id)

    report_uuids = [
        uuid.UUID(rid) for rid in (referral.attached_report_ids or [])
    ]
    test_uuids = [uuid.UUID(tid) for tid in (referral.attached_test_ids or [])]

    attached_reports = (
        db.scalars(
            select(DiagnosticReport).where(DiagnosticReport.id.in_(report_uuids))
        ).all()
        if report_uuids
        else []
    )
    attached_tests = (
        db.scalars(
            select(DiagnosticTest).where(DiagnosticTest.id.in_(test_uuids))
        ).all()
        if test_uuids
        else []
    )

    history_rows = db.scalars(
        select(ReferralStatusHistory)
        .where(ReferralStatusHistory.referral_id == referral.id)
        .order_by(ReferralStatusHistory.created_at.asc())
    ).all()

    history_items: List[ReferralStatusHistoryItem] = []
    for h in history_rows:
        actor = db.get(User, h.changed_by_user_id)
        actor_membership = db.scalar(
            select(OrganizationMembership)
            .options(joinedload(OrganizationMembership.organization))
            .where(OrganizationMembership.user_id == h.changed_by_user_id)
        )
        history_items.append(
            ReferralStatusHistoryItem(
                id=h.id,
                from_status=h.from_status,
                to_status=h.to_status,
                actor_name=actor.full_name if actor else None,
                organization_name=(
                    actor_membership.organization.name
                    if actor_membership and actor_membership.organization
                    else None
                ),
                notes=h.notes,
                metadata_json=h.metadata_json,
                created_at=h.created_at,
            )
        )

    assignment = db.scalar(
        select(AshaAssignment).where(
            AshaAssignment.referral_id == referral.id,
            AshaAssignment.is_active.is_(True),
        )
    )
    asha_summary = None
    if assignment is not None:
        asha_user = db.get(User, assignment.asha_user_id)
        asha_summary = {
            "id": str(assignment.id),
            "asha_name": asha_user.full_name if asha_user else "Assigned ASHA Worker",
            "contact_status": assignment.contact_status.value,
            "assigned_at": assignment.assigned_at.isoformat(),
        }

    recipient_rows = db.execute(
        select(ReferralRecipient, Organization)
        .join(Organization, ReferralRecipient.hospital_id == Organization.id)
        .where(ReferralRecipient.referral_id == referral.id)
        .order_by(Organization.name.asc())
    ).all()
    recipients_list = [
        ReferralRecipientItem(
            id=rr.id,
            hospital_id=org.id,
            hospital_name=org.name,
            hospital_district=org.district,
            status=rr.status,
            received_at=rr.received_at,
            reviewed_at=rr.reviewed_at,
            response_at=rr.response_at,
            response_reason=rr.response_reason,
        )
        for rr, org in recipient_rows
    ]
    accepted_org = (
        db.get(Organization, referral.accepted_hospital_id)
        if referral.accepted_hospital_id
        else None
    )
    recipient_summary = (
        ReferralRecipientSummary(
            total_notified=len(recipients_list),
            received_count=sum(
                1
                for r in recipients_list
                if r.status != ReferralRecipientStatus.SENT
            ),
            under_review_count=sum(
                1
                for r in recipients_list
                if r.status == ReferralRecipientStatus.UNDER_REVIEW
            ),
            more_info_requested_count=sum(
                1
                for r in recipients_list
                if r.status == ReferralRecipientStatus.MORE_INFO_REQUESTED
            ),
            rejected_count=sum(
                1
                for r in recipients_list
                if r.status == ReferralRecipientStatus.REJECTED
            ),
            accepted_hospital_id=referral.accepted_hospital_id,
            accepted_hospital_name=accepted_org.name if accepted_org else None,
        )
        if recipients_list
        else None
    )
    appt_rows = db.scalars(
        select(Appointment)
        .where(Appointment.referral_id == referral.id)
        .order_by(Appointment.appointment_date.asc(), Appointment.appointment_time.asc())
    ).all()
    appointments_list = [
        {
            "id": str(a.id),
            "department_name": a.department_name,
            "appointment_date": str(a.appointment_date),
            "appointment_time": str(a.appointment_time),
            "assigned_doctor_name": a.assigned_doctor_name,
            "instructions": a.instructions,
            "status": a.status.value,
        }
        for a in appt_rows
    ]

    summary = _to_referral_summary(referral, patient, hospital)
    return ReferralDetailResponse(
        **summary.model_dump(),
        clinical_notes=referral.clinical_notes,
        consent_confirmed=referral.consent_confirmed,
        review_notes=referral.review_notes,
        rejection_reason=referral.rejection_reason,
        scheduled_visit_at=referral.scheduled_visit_at,
        patient_summary={
            "patient_code": patient.patient_code,
            "full_name": patient.full_name,
            "age_years": patient.age_years,
            "date_of_birth": str(patient.date_of_birth)
            if patient.date_of_birth
            else None,
            "gender": patient.gender.value,
            "phone": patient.phone,
            "village": patient.village,
            "district": patient.district,
            "state": patient.state,
            "address": patient.address,
        },
        referring_clinic={
            "name": clinic_org.name if clinic_org else None,
            "phone": clinic_org.phone if clinic_org else None,
            "address": clinic_org.address if clinic_org else None,
            "district": clinic_org.district if clinic_org else None,
            "working_hours": clinic_org.working_hours if clinic_org else None,
        },
        attached_reports=[_to_report_response(db, r) for r in attached_reports],
        attached_tests=[DiagnosticTestResponse.model_validate(t) for t in attached_tests],
        status_history=history_items,
        asha_assignment=asha_summary,
        recipients=recipients_list,
        recipient_summary=recipient_summary,
        appointments=appointments_list,
    )


@router.post("/referrals/{referral_id}/withdraw", response_model=ReferralDetailResponse)
def withdraw_referral(
    referral_id: uuid.UUID,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> ReferralDetailResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    referral = db.scalar(
        select(Referral).where(
            Referral.id == referral_id,
            Referral.referring_clinic_id == clinic_org_id,
        )
    )
    if referral is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REFERRAL_NOT_FOUND",
            message="Referral not found in your clinic",
        )
    if referral.accepted_hospital_id is not None or referral.status in {
        ReferralStatus.APPROVED,
        ReferralStatus.VISIT_SCHEDULED,
        ReferralStatus.ASHA_ASSIGNED,
        ReferralStatus.PATIENT_CONTACTED,
        ReferralStatus.ATTENDED,
        ReferralStatus.COMPLETED,
    }:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="REFERRAL_ALREADY_ACCEPTED",
            message="Cannot withdraw a referral after a hospital has accepted it",
        )
    if referral.status == ReferralStatus.WITHDRAWN:
        return get_clinic_referral_detail(referral.id, ctx=ctx, db=db)

    now = datetime.now(timezone.utc)
    prev_status = referral.status
    referral.status = ReferralStatus.WITHDRAWN
    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev_status,
            to_status=ReferralStatus.WITHDRAWN,
            changed_by_user_id=ctx.user.id,
            notes="Referral withdrawn by referring clinic",
        )
    )
    recipients = db.scalars(
        select(ReferralRecipient).where(ReferralRecipient.referral_id == referral.id)
    ).all()
    for rr in recipients:
        if rr.status not in {ReferralRecipientStatus.REJECTED, ReferralRecipientStatus.WITHDRAWN}:
            rr.status = ReferralRecipientStatus.WITHDRAWN
            rr.response_at = now
            rr.response_reason = "Withdrawn by clinic"
            db.add(
                Notification(
                    user_id=ctx.user.id,
                    organization_id=rr.hospital_id,
                    title=f"Referral Withdrawn ({referral.referral_code})",
                    message="The referring clinic withdrew this referral request.",
                    category="referral_update",
                    related_entity_type="referral",
                    related_entity_id=str(referral.id),
                )
            )
    log_audit_event(
        db,
        action="REFERRAL_WITHDRAWN",
        entity_type="referral",
        entity_id=str(referral.id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
    )
    db.commit()
    return get_clinic_referral_detail(referral.id, ctx=ctx, db=db)


@router.post(
    "/referrals/{referral_id}/responses",
    response_model=ReferralDetailResponse,
)
def respond_to_more_info_request(
    referral_id: uuid.UUID,
    payload: ReferralMoreInfoResponseRequest,
    ctx: AuthContext = Depends(CLINIC_ACCESS),
    db: Session = Depends(get_db),
) -> ReferralDetailResponse:
    clinic_org_id = _require_clinic_org_id(ctx)
    referral = db.scalar(
        select(Referral).where(
            Referral.id == referral_id,
            Referral.referring_clinic_id == clinic_org_id,
        )
    )
    if referral is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REFERRAL_NOT_FOUND",
            message="Referral not found in your clinic",
        )

    if referral.status != ReferralStatus.MORE_INFO_REQUESTED:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_REFERRAL_STATE",
            message="Responses can only be submitted when the hospital has requested more information",
        )

    _validate_attachments(
        db,
        referral.patient_id,
        clinic_org_id,
        payload.attached_report_ids,
        payload.attached_test_ids,
    )

    existing_reports = list(referral.attached_report_ids or [])
    for rid in payload.attached_report_ids:
        if str(rid) not in existing_reports:
            existing_reports.append(str(rid))
    referral.attached_report_ids = existing_reports

    existing_tests = list(referral.attached_test_ids or [])
    for tid in payload.attached_test_ids:
        if str(tid) not in existing_tests:
            existing_tests.append(str(tid))
    referral.attached_test_ids = existing_tests

    prev_status = referral.status
    referral.status = ReferralStatus.UNDER_REVIEW

    db.add(
        ReferralStatusHistory(
            referral_id=referral.id,
            from_status=prev_status,
            to_status=ReferralStatus.UNDER_REVIEW,
            changed_by_user_id=ctx.user.id,
            notes=payload.response_notes.strip(),
            metadata_json={
                "type": "clinic_more_info_response",
                "added_report_ids": [str(r) for r in payload.attached_report_ids],
                "added_test_ids": [str(t) for t in payload.attached_test_ids],
            },
        )
    )

    log_audit_event(
        db,
        action="REFERRAL_MORE_INFO_RESPONDED",
        entity_type="referral",
        entity_id=str(referral.id),
        actor_user_id=ctx.user.id,
        organization_id=clinic_org_id,
    )
    notify_hospitals: List[uuid.UUID] = []
    if referral.receiving_hospital_id:
        notify_hospitals.append(referral.receiving_hospital_id)
    req_recipients = db.scalars(
        select(ReferralRecipient).where(
            ReferralRecipient.referral_id == referral.id,
            ReferralRecipient.status == ReferralRecipientStatus.MORE_INFO_REQUESTED,
        )
    ).all()
    for rr in req_recipients:
        rr.status = ReferralRecipientStatus.UNDER_REVIEW
        if rr.hospital_id not in notify_hospitals:
            notify_hospitals.append(rr.hospital_id)

    for h_id in notify_hospitals:
        db.add(
            Notification(
                user_id=ctx.user.id,
                organization_id=h_id,
                title=f"Clinic Responded ({referral.referral_code})",
                message="Additional information has been submitted by the referring clinic.",
                category="referral_update",
                related_entity_type="referral",
                related_entity_id=str(referral.id),
            )
        )
    db.commit()
    return get_clinic_referral_detail(referral.id, ctx=ctx, db=db)
