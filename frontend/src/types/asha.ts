import type { ReferralStatus, ReferralStatusHistoryItem } from './clinic';
import type { AppointmentStatus, AshaAssignmentStatus } from './hospital';

export type AshaAssignmentFilter = 'all' | 'new' | 'active' | 'followup' | 'completed';

export interface AshaAppointmentSnippet {
  id: string;
  department_name: string;
  appointment_date: string;
  appointment_time: string;
  assigned_doctor_name?: string | null;
  instructions?: string | null;
  status: AppointmentStatus;
}

export interface AshaAssignmentSummary {
  id: string;
  referral_id: string;
  referral_code: string;
  referral_status: ReferralStatus;
  patient_id: string;
  patient_code: string;
  patient_name: string;
  patient_phone?: string | null;
  patient_age_years?: number | null;
  patient_gender?: string | null;
  hospital_id: string;
  hospital_name: string;
  requested_department_name: string;
  assistance_categories: string[];
  assistance_description?: string | null;
  notes?: string | null;
  priority: string;
  service_district?: string | null;
  service_mandal?: string | null;
  service_village?: string | null;
  assignment_status: AshaAssignmentStatus;
  contact_status: string;
  is_active: boolean;
  assigned_at?: string | null;
  requested_at?: string | null;
  upcoming_appointment?: AshaAppointmentSnippet | null;
  reassignment_reason?: string | null;
  cancellation_reason?: string | null;
  updated_at: string;
}

export interface AshaFollowupItem {
  id: string;
  contact_status: string;
  contacted_at: string;
  patient_response?: string | null;
  notes?: string | null;
  next_followup_at?: string | null;
}

export interface AshaAssignmentDetail extends AshaAssignmentSummary {
  patient_address?: string | null;
  followups: AshaFollowupItem[];
  status_history: ReferralStatusHistoryItem[];
}

export interface AshaDashboardData {
  metrics: {
    new_assignments: number;
    active_assignments: number;
    patient_contact_pending: number;
    followups_required: number;
    completed_assignments: number;
  };
  recent_assignments: AshaAssignmentSummary[];
  upcoming_appointments: AshaAppointmentSnippet[];
  unread_notifications: number;
}

export type SchemeApplicationStatus =
  | 'not_started'
  | 'recommended'
  | 'discussed_with_patient'
  | 'patient_interested'
  | 'potential_eligibility'
  | 'verification_pending'
  | 'documents_required'
  | 'documents_pending'
  | 'documents_collected'
  | 'ready_for_application'
  | 'in_progress'
  | 'application_initiated'
  | 'application_submitted'
  | 'application_submitted_externally'
  | 'under_official_review'
  | 'application_approved'
  | 'approved'
  | 'application_rejected'
  | 'rejected'
  | 'completed'
  | 'assistance_completed'
  | 'withdrawn';

export type SchemeEligibilityStatus =
  | 'potentially_eligible'
  | 'needs_information'
  | 'not_matched'
  | 'officially_verified';

export interface GovernmentSchemeItem {
  id: string;
  code: string;
  name: string;
  jurisdiction?: string | null;
  authority?: string | null;
  category?: string | null;
  subcategory?: string | null;
  beneficiary_category?: string | null;
  description: string;
  eligibility_summary: string;
  benefits_summary?: string | null;
  required_documents: string[];
  application_instructions: string;
  official_source_name: string;
  official_source_url: string;
  official_application_url?: string | null;
  source_verified_at: string;
  next_review_date?: string | null;
  data_confidence?: string | null;
  version?: number;
  is_live_api: boolean;
  state_scope?: string | null;
  is_stale?: boolean;
  stale_warning?: string | null;
  is_active: boolean;
}

export interface SchemeDocumentChecklistItem {
  name: string;
  collected: boolean;
  notes?: string | null;
}

export interface SchemeAssistanceCase {
  id: string;
  referral_id: string;
  referral_code: string;
  patient_id: string;
  patient_code: string;
  patient_name: string;
  hospital_id: string;
  hospital_name: string;
  scheme_id: string;
  scheme_code: string;
  scheme_name: string;
  scheme_authority?: string | null;
  official_source_url: string;
  assisted_by_user_id: string;
  assisted_by_name: string;
  status: SchemeApplicationStatus;
  assistance_required?: string | null;
  document_checklist: SchemeDocumentChecklistItem[];
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SchemeAssistanceHistoryItem {
  id: string;
  from_status?: SchemeApplicationStatus | null;
  to_status: SchemeApplicationStatus;
  actor_name?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface SchemeAssistanceListResponse {
  metrics: {
    total_cases: number;
    pending_documents: number;
    in_progress: number;
    completed: number;
  };
  cases: SchemeAssistanceCase[];
}

export type TransportStatus =
  | 'not_required'
  | 'required'
  | 'requested'
  | 'assistance_requested'
  | 'contacting_provider'
  | 'arranged'
  | 'transport_arranged'
  | 'patient_informed'
  | 'unavailable'
  | 'transport_unavailable'
  | 'cancelled'
  | 'completed';

export interface TransportRequestItem {
  id: string;
  referral_id: string;
  referral_code: string;
  patient_id: string;
  patient_code: string;
  patient_name: string;
  patient_phone?: string | null;
  hospital_id?: string | null;
  destination_hospital_name: string;
  pickup_location?: string | null;
  required_date?: string | null;
  preferred_time?: string | null;
  transport_requirement?: string | null;
  mobility_assistance?: string | null;
  priority: string;
  provider_name?: string | null;
  contact_person?: string | null;
  contact_phone?: string | null;
  confirmed_pickup_time?: string | null;
  arrangement_notes?: string | null;
  cancellation_reason?: string | null;
  notes?: string | null;
  status: TransportStatus;
  created_at: string;
  updated_at: string;
}

export interface TransportHistoryItem {
  id: string;
  from_status?: TransportStatus | null;
  to_status: TransportStatus;
  actor_name?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface TransportListResponse {
  metrics: {
    new_requests: number;
    pending_arrangements: number;
    arranged: number;
    completed: number;
    cancelled_or_unavailable: number;
  };
  requests: TransportRequestItem[];
}

export interface SuggestedSchemeItem {
  scheme: GovernmentSchemeItem;
  eligibility_status: SchemeEligibilityStatus;
  reasons: string[];
  satisfied_conditions: string[];
  missing_information: string[];
  verification_required: string[];
  unmet_mandatory_conditions: string[];
  required_documents: string[];
  is_stale: boolean;
  stale_warning?: string | null;
  advisory_note: string;
}

export interface PatientEligibilityInfo {
  patient_id?: string;
  has_ration_card?: boolean | null;
  ration_card_type?: string | null;
  is_bpl?: boolean | null;
  bpl_verified: boolean;
  is_pregnant_or_lactating?: boolean | null;
  pregnancy_registered?: boolean | null;
  has_disability?: boolean | null;
  disability_certificate_available?: boolean | null;
  is_tb_notified?: boolean | null;
  has_chronic_severe_condition?: boolean | null;
  residence_type?: string | null;
  consent_confirmed: boolean;
  notes?: string | null;
  updated_at?: string | null;
}
