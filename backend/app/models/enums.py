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


class ContactStatus(str, enum.Enum):
    NOT_CONTACTED = "not_contacted"
    CONTACTED = "contacted"
    AGREED_TO_VISIT = "agreed_to_visit"
    NEEDS_ASSISTANCE = "needs_assistance"
    VISIT_SCHEDULED = "visit_scheduled"
    VISITED = "visited"
    UNABLE_TO_ATTEND = "unable_to_attend"


class SchemeApplicationStatus(str, enum.Enum):
    POTENTIAL_ELIGIBILITY = "potential_eligibility"
    VERIFICATION_PENDING = "verification_pending"
    DOCUMENTS_REQUIRED = "documents_required"
    APPLICATION_INITIATED = "application_initiated"
    APPLICATION_APPROVED = "application_approved"
    APPLICATION_REJECTED = "application_rejected"


class TransportStatus(str, enum.Enum):
    NOT_REQUIRED = "not_required"
    REQUIRED = "required"
    ASSISTANCE_REQUESTED = "assistance_requested"
    TRANSPORT_ARRANGED = "transport_arranged"
    TRANSPORT_UNAVAILABLE = "transport_unavailable"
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
