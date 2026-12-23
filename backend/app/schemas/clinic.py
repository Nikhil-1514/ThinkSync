from datetime import date, datetime
from typing import Any, List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    ConsentType,
    ExtractionStatus,
    Gender,
    ReferralRecipientStatus,
    ReferralStatus,
    ReferralUrgency,
)


class PatientCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    date_of_birth: Optional[date] = None
    age_years: Optional[int] = Field(default=None, ge=0, le=130)
    gender: Gender
    phone: str = Field(min_length=7, max_length=30)
    alternate_phone: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = None
    village: Optional[str] = Field(default=None, max_length=150)
    district: str = Field(min_length=2, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    pincode: Optional[str] = Field(default=None, max_length=20)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=200)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=30)
    medical_notes: Optional[str] = None
    consent_granted: bool = True

    @model_validator(mode="after")
    def check_dob_or_age(self) -> "PatientCreate":
        if self.date_of_birth is None and self.age_years is None:
            raise ValueError("Provide either date_of_birth or age_years")
        if self.date_of_birth is not None and self.date_of_birth > date.today():
            raise ValueError("date_of_birth cannot be in the future")
        return self


class PatientUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    date_of_birth: Optional[date] = None
    age_years: Optional[int] = Field(default=None, ge=0, le=130)
    gender: Optional[Gender] = None
    phone: Optional[str] = Field(default=None, min_length=7, max_length=30)
    alternate_phone: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = None
    village: Optional[str] = Field(default=None, max_length=150)
    district: Optional[str] = Field(default=None, min_length=2, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    pincode: Optional[str] = Field(default=None, max_length=20)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=200)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=30)
    medical_notes: Optional[str] = None


class PatientConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    consent_type: ConsentType
    granted: bool
    granted_at: datetime
    revoked_at: Optional[datetime] = None
    recorded_by_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class ConsentUpdateRequest(BaseModel):
    consent_type: ConsentType
    granted: bool
    notes: Optional[str] = None


class PatientActivityItem(BaseModel):
    id: uuid.UUID
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    actor_name: Optional[str] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime


class PatientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    patient_code: str
    full_name: str
    date_of_birth: Optional[date] = None
    age_years: Optional[int] = None
    gender: Gender
    phone: str
    alternate_phone: Optional[str] = None
    address: Optional[str] = None
    village: Optional[str] = None
    district: str
    state: Optional[str] = None
    pincode: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    medical_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PatientDetailResponse(PatientResponse):
    consents: List[PatientConsentResponse] = []
    current_consents: dict[str, bool] = {}
    missing_fields: List[str] = []
    recent_activity: List[PatientActivityItem] = []
    reports_count: int = 0
    tests_count: int = 0
    referrals_count: int = 0


class DiagnosticReportResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    title: str
    report_reference_number: Optional[str] = None
    diagnostic_centre_id: Optional[uuid.UUID] = None
    diagnostic_centre: Optional[str] = None
    report_date: Optional[date] = None
    original_filename: str
    mime_type: str
    file_size_bytes: int
    extraction_status: ExtractionStatus
    uploaded_by_name: Optional[str] = None
    verified_by_name: Optional[str] = None
    verified_at: Optional[datetime] = None
    duplicate_warning: Optional[str] = None
    download_url: str
    created_at: datetime


class ReportVerificationUpdate(BaseModel):
    status: ExtractionStatus


class DiagnosticTestCreate(BaseModel):
    raw_test_name: str = Field(min_length=1, max_length=200)
    test_category: Optional[str] = Field(default=None, max_length=100)
    result_value: str = Field(min_length=1, max_length=200)
    unit: Optional[str] = Field(default=None, max_length=60)
    reference_range: Optional[str] = Field(default=None, max_length=120)
    test_date: Optional[date] = None
    diagnostic_centre_id: Optional[uuid.UUID] = None
    diagnostic_centre: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = None
    report_id: Optional[uuid.UUID] = None


class DiagnosticTestBatchCreate(BaseModel):
    tests: List[DiagnosticTestCreate] = Field(min_length=1, max_length=50)


class DiagnosticTestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_id: Optional[uuid.UUID] = None
    patient_id: uuid.UUID
    raw_test_name: str
    standardized_name: str
    standardized_code: Optional[str] = None
    test_category: Optional[str] = None
    result_value: str
    unit: Optional[str] = None
    reference_range: Optional[str] = None
    test_date: Optional[date] = None
    diagnostic_centre_id: Optional[uuid.UUID] = None
    diagnostic_centre: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class DiagnosticComparisonItem(BaseModel):
    standardized_name: str
    standardized_code: Optional[str] = None
    latest: DiagnosticTestResponse
    previous: Optional[DiagnosticTestResponse] = None
    history: List[DiagnosticTestResponse] = []


class PatientDiagnosticsResponse(BaseModel):
    reports: List[DiagnosticReportResponse]
    tests: List[DiagnosticTestResponse]
    comparisons: List[DiagnosticComparisonItem] = []


class HospitalDirectoryItem(BaseModel):
    id: uuid.UUID
    name: str
    facility_type: Optional[str] = None
    district: str
    mandal: Optional[str] = None
    town: Optional[str] = None
    state: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    departments: List[dict[str, Any]] = []


class ReferralCreate(BaseModel):
    patient_id: uuid.UUID
    broadcast_to_all: bool = False
    receiving_hospital_id: Optional[uuid.UUID] = None
    department_id: Optional[uuid.UUID] = None
    requested_department_name: Optional[str] = Field(default=None, max_length=150)
    referral_reason: Optional[str] = None
    clinical_notes: Optional[str] = None
    urgency: ReferralUrgency = ReferralUrgency.ROUTINE
    attached_report_ids: List[uuid.UUID] = []
    attached_test_ids: List[uuid.UUID] = []
    consent_confirmed: bool = False
    is_draft: bool = False


class ReferralUpdateDraft(BaseModel):
    broadcast_to_all: Optional[bool] = None
    receiving_hospital_id: Optional[uuid.UUID] = None
    department_id: Optional[uuid.UUID] = None
    requested_department_name: Optional[str] = Field(default=None, max_length=150)
    referral_reason: Optional[str] = None
    clinical_notes: Optional[str] = None
    urgency: Optional[ReferralUrgency] = None
    attached_report_ids: Optional[List[uuid.UUID]] = None
    attached_test_ids: Optional[List[uuid.UUID]] = None
    consent_confirmed: Optional[bool] = None
    submit: bool = False


class ReferralMoreInfoResponseRequest(BaseModel):
    response_notes: str = Field(min_length=3)
    attached_report_ids: List[uuid.UUID] = []
    attached_test_ids: List[uuid.UUID] = []


class ReferralStatusHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_status: Optional[ReferralStatus] = None
    to_status: ReferralStatus
    actor_name: Optional[str] = None
    organization_name: Optional[str] = None
    notes: Optional[str] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime


class BroadcastHospitalItem(BaseModel):
    id: uuid.UUID
    name: str
    facility_type: Optional[str] = None
    district: str
    mandal: Optional[str] = None


class ReferralRecipientItem(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    hospital_name: str
    hospital_district: Optional[str] = None
    status: ReferralRecipientStatus
    received_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    response_at: Optional[datetime] = None
    response_reason: Optional[str] = None


class ReferralRecipientSummary(BaseModel):
    total_notified: int
    received_count: int
    under_review_count: int
    more_info_requested_count: int
    rejected_count: int
    accepted_hospital_id: Optional[uuid.UUID] = None
    accepted_hospital_name: Optional[str] = None


class ReferralSummaryResponse(BaseModel):
    id: uuid.UUID
    referral_code: str
    patient_id: uuid.UUID
    patient_code: str
    patient_name: str
    receiving_hospital_id: Optional[uuid.UUID] = None
    receiving_hospital_name: str
    accepted_hospital_id: Optional[uuid.UUID] = None
    is_broadcast: bool = False
    requested_department_name: str
    referral_reason: str
    urgency: ReferralUrgency
    status: ReferralStatus
    created_at: datetime
    updated_at: datetime


class ReferralDetailResponse(ReferralSummaryResponse):
    clinical_notes: Optional[str] = None
    consent_confirmed: bool
    review_notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    scheduled_visit_at: Optional[datetime] = None
    patient_summary: Optional[dict[str, Any]] = None
    referring_clinic: Optional[dict[str, Any]] = None
    attached_reports: List[DiagnosticReportResponse] = []
    attached_tests: List[DiagnosticTestResponse] = []
    status_history: List[ReferralStatusHistoryItem] = []
    asha_assignment: Optional[dict[str, Any]] = None
    recipients: List[ReferralRecipientItem] = []
    recipient_summary: Optional[ReferralRecipientSummary] = None
    appointments: List[dict[str, Any]] = []


class ClinicDashboardResponse(BaseModel):
    total_patients: int
    patients_this_month: int
    total_diagnostic_reports: int
    total_diagnostic_tests: int
    total_referrals: int
    active_referrals: int
    awaiting_hospital_response: int
    more_info_requested_count: int
    completed_referrals: int
    avg_processing_hours: Optional[float] = None
    recent_patients: List[PatientResponse]
    recent_referrals: List[ReferralSummaryResponse]
    recent_diagnostic_tests: List[DiagnosticTestResponse] = []
    recent_activity: List[PatientActivityItem] = []
