from datetime import date, datetime, time
from typing import Any, List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    AppointmentStatus,
    AshaAssignmentStatus,
    ContactStatus,
    ReferralRecipientStatus,
    ReferralStatus,
    ReferralUrgency,
)
from app.schemas.clinic import (
    DiagnosticReportResponse,
    DiagnosticTestResponse,
    PatientActivityItem,
    ReferralStatusHistoryItem,
)


class HospitalReferralSummary(BaseModel):
    id: uuid.UUID
    referral_code: str
    patient_id: uuid.UUID
    patient_code: str
    patient_name: str
    referring_clinic_id: uuid.UUID
    referring_clinic_name: str
    requested_department_name: str
    referral_reason: str
    urgency: ReferralUrgency
    status: ReferralStatus
    is_broadcast: bool = False
    recipient_status: Optional[ReferralRecipientStatus] = None
    accepted_hospital_id: Optional[uuid.UUID] = None
    accepted_by_current_hospital: bool = False
    created_at: datetime
    updated_at: datetime


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    referral_id: uuid.UUID
    referral_code: Optional[str] = None
    patient_id: uuid.UUID
    patient_name: Optional[str] = None
    patient_code: Optional[str] = None
    hospital_id: uuid.UUID
    department_id: Optional[uuid.UUID] = None
    department_name: str
    appointment_date: date
    appointment_time: time
    instructions: Optional[str] = None
    assigned_doctor_name: Optional[str] = None
    status: AppointmentStatus
    cancellation_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AppointmentCreateRequest(BaseModel):
    appointment_date: date
    appointment_time: time
    department_id: Optional[uuid.UUID] = None
    department_name: Optional[str] = Field(default=None, max_length=150)
    instructions: Optional[str] = None
    assigned_doctor_name: Optional[str] = Field(default=None, max_length=200)


class AppointmentUpdateRequest(BaseModel):
    appointment_date: Optional[date] = None
    appointment_time: Optional[time] = None
    instructions: Optional[str] = None
    assigned_doctor_name: Optional[str] = Field(default=None, max_length=200)
    status: Optional[AppointmentStatus] = None
    reschedule_reason: Optional[str] = None
    cancellation_reason: Optional[str] = None


class AshaWorkerDirectoryItem(BaseModel):
    user_id: uuid.UUID
    full_name: str
    phone: Optional[str] = None
    worker_code: Optional[str] = None
    organization_name: str
    service_area_name: Optional[str] = None
    district: Optional[str] = None
    mandal: Optional[str] = None
    village: Optional[str] = None
    is_available: bool
    active_assignments: int
    max_active_assignments: int
    is_eligible: bool
    matches_patient_location: bool = False


class AshaAssistanceRequestCreate(BaseModel):
    assistance_categories: List[str] = Field(min_length=1)
    assistance_description: str = Field(min_length=5)
    priority: str = Field(default="routine", max_length=30)
    service_district: Optional[str] = Field(default=None, max_length=120)
    service_mandal: Optional[str] = Field(default=None, max_length=120)
    service_village: Optional[str] = Field(default=None, max_length=150)
    asha_user_id: Optional[uuid.UUID] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class AshaAssignmentCreateRequest(BaseModel):
    asha_user_id: uuid.UUID
    notes: Optional[str] = None
    assistance_categories: Optional[List[str]] = None
    assistance_description: Optional[str] = None
    priority: str = Field(default="routine", max_length=30)


class AshaReassignRequest(BaseModel):
    new_asha_user_id: uuid.UUID
    reason: str = Field(min_length=5)
    notes: Optional[str] = None


class AshaCancelRequest(BaseModel):
    reason: str = Field(min_length=5)


class AshaAssignmentResponse(BaseModel):
    id: uuid.UUID
    referral_id: uuid.UUID
    referral_code: str
    patient_id: uuid.UUID
    patient_name: str
    patient_code: str
    asha_user_id: Optional[uuid.UUID] = None
    asha_name: Optional[str] = None
    asha_phone: Optional[str] = None
    service_area_name: Optional[str] = None
    assigned_by_name: Optional[str] = None
    assigned_at: Optional[datetime] = None
    requested_by_name: Optional[str] = None
    requested_at: Optional[datetime] = None
    assistance_categories: Optional[List[str]] = None
    assistance_description: Optional[str] = None
    priority: Optional[str] = None
    service_district: Optional[str] = None
    service_mandal: Optional[str] = None
    service_village: Optional[str] = None
    assignment_status: AshaAssignmentStatus
    is_active: bool
    contact_status: ContactStatus
    notes: Optional[str] = None
    reassignment_reason: Optional[str] = None
    cancellation_reason: Optional[str] = None
    cancelled_at: Optional[datetime] = None


class HospitalReferralDetail(HospitalReferralSummary):
    clinical_notes: Optional[str] = None
    consent_confirmed: bool
    consent_active: bool
    review_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    scheduled_visit_at: Optional[datetime] = None
    attendance_confirmed_at: Optional[datetime] = None
    attendance_confirmed_by_name: Optional[str] = None
    completed_at: Optional[datetime] = None
    patient_overview: dict[str, Any]
    referring_clinic_details: dict[str, Any]
    attached_reports: List[DiagnosticReportResponse] = []
    attached_tests: List[DiagnosticTestResponse] = []
    appointments: List[AppointmentResponse] = []
    asha_assignment: Optional[AshaAssignmentResponse] = None
    asha_assignment_history: List[AshaAssignmentResponse] = []
    latest_followup: Optional[dict[str, Any]] = None
    status_history: List[ReferralStatusHistoryItem] = []


class ReferralApproveRequest(BaseModel):
    review_notes: Optional[str] = None


class ReferralRejectRequest(BaseModel):
    rejection_reason: str = Field(min_length=5)


class ReferralRequestInfoRequest(BaseModel):
    request_message: str = Field(min_length=5)


class AttendanceConfirmRequest(BaseModel):
    notes: Optional[str] = None
    mark_completed: bool = True


class HospitalDashboardResponse(BaseModel):
    total_incoming_referrals: int
    awaiting_review: int
    under_review: int
    more_info_requested: int
    approved_referrals: int
    rejected_referrals: int = 0
    upcoming_appointments: int
    pending_asha_assignments: int
    pending_asha_requests: int = 0
    assigned_asha_count: int = 0
    unacknowledged_asha_assignments: int = 0
    completed_asha_assignments: int = 0
    completed_referrals: int
    recent_referrals: List[HospitalReferralSummary]
    upcoming_appointment_items: List[AppointmentResponse]
    recent_activity: List[PatientActivityItem]
