import enum


class OrganizationType(str, enum.Enum):
    CLINIC = "clinic"
    HOSPITAL = "hospital"
    COMMUNITY_HEALTH_ORG = "community_health_org"


class UserRole(str, enum.Enum):
    CLINIC_ADMIN = "clinic_admin"
    CLINIC_DOCTOR = "clinic_doctor"
    CLINIC_STAFF = "clinic_staff"
    HOSPITAL_ADMIN = "hospital_admin"
    HOSPITAL_REVIEWER = "hospital_reviewer"
    HOSPITAL_STAFF = "hospital_staff"
    ASHA_WORKER = "asha_worker"
    PLATFORM_ADMIN = "platform_admin"


class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class ConsentType(str, enum.Enum):
    DIAGNOSTIC_SHARING = "diagnostic_sharing"
    REFERRAL_COORDINATION = "referral_coordination"
    ASHA_OUTREACH = "asha_outreach"
    SCHEME_ASSISTANCE = "scheme_assistance"


class ExtractionStatus(str, enum.Enum):
    PENDING = "pending"
    EXTRACTED = "extracted"
    NEEDS_REVIEW = "needs_review"
    VERIFIED = "verified"
    FAILED = "failed"


class ReferralUrgency(str, enum.Enum):
    ROUTINE = "routine"
    URGENT = "urgent"
    EMERGENCY = "emergency"


class ReferralStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    MORE_INFO_REQUESTED = "more_info_requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    AWAITING_ASHA_ALLOCATION = "awaiting_asha_allocation"
    ASHA_ASSIGNED = "asha_assigned"
    PATIENT_CONTACTED = "patient_contacted"
    VISIT_SCHEDULED = "visit_scheduled"
    ATTENDED = "attended"
    COMPLETED = "completed"
    WITHDRAWN = "withdrawn"


class ReferralRecipientStatus(str, enum.Enum):
    SENT = "sent"
    RECEIVED = "received"
    UNDER_REVIEW = "under_review"
    MORE_INFO_REQUESTED = "more_info_requested"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class ContactStatus(str, enum.Enum):
    NOT_CONTACTED = "not_contacted"
    CONTACTED = "contacted"
    AGREED_TO_VISIT = "agreed_to_visit"
    NEEDS_ASSISTANCE = "needs_assistance"
    VISIT_SCHEDULED = "visit_scheduled"
    VISITED = "visited"
    UNABLE_TO_ATTEND = "unable_to_attend"


class SchemeApplicationStatus(str, enum.Enum):
    NOT_STARTED = "not_started"
    RECOMMENDED = "recommended"
    DISCUSSED_WITH_PATIENT = "discussed_with_patient"
    PATIENT_INTERESTED = "patient_interested"
    POTENTIAL_ELIGIBILITY = "potential_eligibility"
    VERIFICATION_PENDING = "verification_pending"
    DOCUMENTS_REQUIRED = "documents_required"
    DOCUMENTS_PENDING = "documents_pending"
    DOCUMENTS_COLLECTED = "documents_collected"
    READY_FOR_APPLICATION = "ready_for_application"
    IN_PROGRESS = "in_progress"
    APPLICATION_INITIATED = "application_initiated"
    APPLICATION_SUBMITTED = "application_submitted"
    APPLICATION_SUBMITTED_EXTERNALLY = "application_submitted_externally"
    UNDER_OFFICIAL_REVIEW = "under_official_review"
    APPLICATION_APPROVED = "application_approved"
    APPROVED = "approved"
    APPLICATION_REJECTED = "application_rejected"
    REJECTED = "rejected"
    COMPLETED = "completed"
    ASSISTANCE_COMPLETED = "assistance_completed"
    WITHDRAWN = "withdrawn"


class SchemeEligibilityStatus(str, enum.Enum):
    POTENTIALLY_ELIGIBLE = "potentially_eligible"
    NEEDS_INFORMATION = "needs_information"
    NOT_MATCHED = "not_matched"
    OFFICIALLY_VERIFIED = "officially_verified"


class TransportStatus(str, enum.Enum):
    NOT_REQUIRED = "not_required"
    REQUIRED = "required"
    REQUESTED = "requested"
    ASSISTANCE_REQUESTED = "assistance_requested"
    CONTACTING_PROVIDER = "contacting_provider"
    ARRANGED = "arranged"
    TRANSPORT_ARRANGED = "transport_arranged"
    PATIENT_INFORMED = "patient_informed"
    UNAVAILABLE = "unavailable"
    TRANSPORT_UNAVAILABLE = "transport_unavailable"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class AppointmentStatus(str, enum.Enum):
    SCHEDULED = "scheduled"
    RESCHEDULED = "rescheduled"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    MISSED = "missed"


class AshaAssignmentStatus(str, enum.Enum):
    REQUESTED = "requested"
    ASSIGNED = "assigned"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    PATIENT_CONTACTED = "patient_contacted"
    IN_PROGRESS = "in_progress"
    FOLLOW_UP_REQUIRED = "follow_up_required"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
