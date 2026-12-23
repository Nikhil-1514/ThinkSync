from datetime import date, datetime, time
from typing import List, Optional
import uuid

from pydantic import BaseModel, Field

from app.models.enums import (
    AppointmentStatus,
    AshaAssignmentStatus,
    ContactStatus,
    ReferralStatus,
    SchemeApplicationStatus,
    SchemeEligibilityStatus,
    TransportStatus,
)
from app.schemas.clinic import ReferralStatusHistoryItem


class AshaAppointmentSnippet(BaseModel):
    id: uuid.UUID
    department_name: str
    appointment_date: date
    appointment_time: time
    assigned_doctor_name: Optional[str] = None
    instructions: Optional[str] = None
    status: AppointmentStatus


class AshaAssignmentSummary(BaseModel):
    id: uuid.UUID
    referral_id: uuid.UUID
    referral_code: str
    referral_status: ReferralStatus
    patient_id: uuid.UUID
    patient_code: str
    patient_name: str
    patient_phone: Optional[str] = None
    patient_age_years: Optional[int] = None
    patient_gender: Optional[str] = None
    hospital_id: uuid.UUID
    hospital_name: str
    requested_department_name: str
    assistance_categories: List[str] = []
    assistance_description: Optional[str] = None
    notes: Optional[str] = None
    priority: str = "ROUTINE"
    service_district: Optional[str] = None
    service_mandal: Optional[str] = None
    service_village: Optional[str] = None
    assignment_status: AshaAssignmentStatus
    contact_status: ContactStatus
    is_active: bool
    assigned_at: Optional[datetime] = None
    requested_at: Optional[datetime] = None
    upcoming_appointment: Optional[AshaAppointmentSnippet] = None
    reassignment_reason: Optional[str] = None
    cancellation_reason: Optional[str] = None
    updated_at: datetime


class AshaFollowupItem(BaseModel):
    id: uuid.UUID
    contact_status: ContactStatus
    contacted_at: datetime
    patient_response: Optional[str] = None
    notes: Optional[str] = None
    next_followup_at: Optional[datetime] = None


class AshaAssignmentDetail(AshaAssignmentSummary):
    patient_address: Optional[str] = None
    followups: List[AshaFollowupItem] = []
    status_history: List[ReferralStatusHistoryItem] = []


class AshaDashboardMetrics(BaseModel):
    new_assignments: int
    active_assignments: int
    patient_contact_pending: int
    followups_required: int
    completed_assignments: int


class AshaDashboardResponse(BaseModel):
    metrics: AshaDashboardMetrics
    recent_assignments: List[AshaAssignmentSummary] = []
    upcoming_appointments: List[AshaAppointmentSnippet] = []
    unread_notifications: int = 0


class AshaDeclineRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class AshaContactedRequest(BaseModel):
    patient_response: Optional[str] = Field(default=None, max_length=1000)
    notes: Optional[str] = Field(default=None, max_length=1000)


class AshaStartRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)


class AshaFollowupRequest(BaseModel):
    description: str = Field(min_length=5, max_length=1000)
    next_followup_at: Optional[datetime] = None


class AshaCompleteRequest(BaseModel):
    completion_summary: str = Field(min_length=5, max_length=1000)


# ---------------------------------------------------------------------------
# Phase 4.1: Government Scheme Assistance
# ---------------------------------------------------------------------------


class GovernmentSchemeItem(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    jurisdiction: Optional[str] = None
    authority: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    beneficiary_category: Optional[str] = None
    description: str
    eligibility_summary: str
    benefits_summary: Optional[str] = None
    required_documents: List[str] = []
    application_instructions: str
    official_source_name: str
    official_source_url: str
    official_application_url: Optional[str] = None
    source_verified_at: date
    next_review_date: Optional[date] = None
    data_confidence: Optional[str] = None
    version: int = 1
    is_live_api: bool
    state_scope: Optional[str] = None
    applicable_districts: Optional[List[str]] = None
    eligibility_rules: Optional[dict] = None
    is_stale: bool = False
    stale_warning: Optional[str] = None
    is_active: bool


class SchemeDocumentChecklistItem(BaseModel):
    name: str
    collected: bool = False
    notes: Optional[str] = None


class SchemeAssistanceCreateRequest(BaseModel):
    referral_id: uuid.UUID
    scheme_id: uuid.UUID
    assistance_required: Optional[str] = Field(default=None, max_length=1000)
    notes: Optional[str] = Field(default=None, max_length=1000)
    status: SchemeApplicationStatus = SchemeApplicationStatus.DOCUMENTS_REQUIRED
    document_checklist: Optional[List[SchemeDocumentChecklistItem]] = None


class SchemeAssistanceUpdateRequest(BaseModel):
    status: Optional[SchemeApplicationStatus] = None
    assistance_required: Optional[str] = Field(default=None, max_length=1000)
    notes: Optional[str] = Field(default=None, max_length=1000)


class SchemeDocumentsUpdateRequest(BaseModel):
    document_checklist: List[SchemeDocumentChecklistItem]
    notes: Optional[str] = Field(default=None, max_length=1000)


class SchemeAssistanceHistoryItem(BaseModel):
    id: uuid.UUID
    from_status: Optional[SchemeApplicationStatus] = None
    to_status: SchemeApplicationStatus
    actor_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class SchemeAssistanceCaseResponse(BaseModel):
    id: uuid.UUID
    referral_id: uuid.UUID
    referral_code: str
    patient_id: uuid.UUID
    patient_code: str
    patient_name: str
    hospital_id: uuid.UUID
    hospital_name: str
    scheme_id: uuid.UUID
    scheme_code: str
    scheme_name: str
    scheme_authority: Optional[str] = None
    official_source_url: str
    assisted_by_user_id: uuid.UUID
    assisted_by_name: str
    status: SchemeApplicationStatus
    assistance_required: Optional[str] = None
    document_checklist: List[SchemeDocumentChecklistItem] = []
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SchemeAssistanceDashboardMetrics(BaseModel):
    total_cases: int
    pending_documents: int
    in_progress: int
    completed: int


class SchemeAssistanceListResponse(BaseModel):
    metrics: SchemeAssistanceDashboardMetrics
    cases: List[SchemeAssistanceCaseResponse] = []


# ---------------------------------------------------------------------------
# Phase 4.1: Patient Transport Coordination
# ---------------------------------------------------------------------------


class TransportRequestCreate(BaseModel):
    referral_id: uuid.UUID
    pickup_location: str = Field(min_length=2, max_length=255)
    destination_hospital_name: Optional[str] = Field(default=None, max_length=255)
    required_date: date
    preferred_time: Optional[str] = Field(default=None, max_length=50)
    transport_requirement: str = Field(default="General transport", max_length=120)
    mobility_assistance: Optional[str] = Field(default=None, max_length=500)
    priority: str = Field(default="ROUTINE", max_length=30)
    notes: Optional[str] = Field(default=None, max_length=1000)


class TransportRequestUpdate(BaseModel):
    status: Optional[TransportStatus] = None
    provider_name: Optional[str] = Field(default=None, max_length=200)
    contact_person: Optional[str] = Field(default=None, max_length=200)
    contact_phone: Optional[str] = Field(default=None, max_length=40)
    confirmed_pickup_time: Optional[str] = Field(default=None, max_length=80)
    arrangement_notes: Optional[str] = Field(default=None, max_length=1000)
    cancellation_reason: Optional[str] = Field(default=None, max_length=1000)
    notes: Optional[str] = Field(default=None, max_length=1000)


class TransportHistoryItem(BaseModel):
    id: uuid.UUID
    from_status: Optional[TransportStatus] = None
    to_status: TransportStatus
    actor_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class TransportRequestResponse(BaseModel):
    id: uuid.UUID
    referral_id: uuid.UUID
    referral_code: str
    patient_id: uuid.UUID
    patient_code: str
    patient_name: str
    patient_phone: Optional[str] = None
    hospital_id: Optional[uuid.UUID] = None
    destination_hospital_name: str
    pickup_location: Optional[str] = None
    required_date: Optional[date] = None
    preferred_time: Optional[str] = None
    transport_requirement: Optional[str] = None
    mobility_assistance: Optional[str] = None
    priority: str = "ROUTINE"
    provider_name: Optional[str] = None
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    confirmed_pickup_time: Optional[str] = None
    arrangement_notes: Optional[str] = None
    cancellation_reason: Optional[str] = None
    notes: Optional[str] = None
    status: TransportStatus
    created_at: datetime
    updated_at: datetime


class TransportDashboardMetrics(BaseModel):
    new_requests: int
    pending_arrangements: int
    arranged: int
    completed: int
    cancelled_or_unavailable: int


class TransportListResponse(BaseModel):
    metrics: TransportDashboardMetrics
    requests: List[TransportRequestResponse] = []


class SuggestedSchemeItem(BaseModel):
    scheme: GovernmentSchemeItem
    eligibility_status: SchemeEligibilityStatus
    reasons: List[str] = []
    satisfied_conditions: List[str] = []
    missing_information: List[str] = []
    verification_required: List[str] = []
    unmet_mandatory_conditions: List[str] = []
    required_documents: List[str] = []
    is_stale: bool = False
    stale_warning: Optional[str] = None
    advisory_note: str


class PatientEligibilityInfoUpsert(BaseModel):
    has_ration_card: Optional[bool] = None
    ration_card_type: Optional[str] = Field(default=None, max_length=60)
    is_bpl: Optional[bool] = None
    bpl_verified: bool = False
    is_pregnant_or_lactating: Optional[bool] = None
    pregnancy_registered: Optional[bool] = None
    has_disability: Optional[bool] = None
    disability_certificate_available: Optional[bool] = None
    is_tb_notified: Optional[bool] = None
    has_chronic_severe_condition: Optional[bool] = None
    residence_type: Optional[str] = Field(default=None, max_length=30)
    consent_confirmed: bool = False
    notes: Optional[str] = Field(default=None, max_length=1000)


class PatientEligibilityInfoResponse(PatientEligibilityInfoUpsert):
    patient_id: uuid.UUID
    updated_at: Optional[datetime] = None
