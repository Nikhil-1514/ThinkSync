export type Gender = 'male' | 'female' | 'other';
export type ConsentType =
  | 'diagnostic_sharing'
  | 'referral_coordination'
  | 'asha_outreach'
  | 'scheme_assistance';

export type ReferralUrgency = 'routine' | 'urgent' | 'emergency';

export type ReferralStatus =
  | 'draft'
  | 'submitted'
  | 'under_review'
  | 'more_info_requested'
  | 'approved'
  | 'rejected'
  | 'awaiting_asha_allocation'
  | 'asha_assigned'
  | 'patient_contacted'
  | 'visit_scheduled'
  | 'attended'
  | 'completed'
  | 'withdrawn';

export interface Patient {
  id: string;
  organization_id: string;
  patient_code: string;
  full_name: string;
  date_of_birth?: string | null;
  age_years?: number | null;
  gender: Gender;
  phone: string;
  alternate_phone?: string | null;
  address?: string | null;
  village?: string | null;
  district: string;
  state?: string | null;
  pincode?: string | null;
  emergency_contact_name?: string | null;
  emergency_contact_phone?: string | null;
  medical_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PatientConsent {
  id: string;
  consent_type: ConsentType;
  granted: boolean;
  granted_at: string;
  revoked_at?: string | null;
  recorded_by_name?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface PatientActivityItem {
  id: string;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  actor_name?: string | null;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export interface PatientDetail extends Patient {
  consents: PatientConsent[];
  current_consents: Record<string, boolean>;
  missing_fields: string[];
  recent_activity: PatientActivityItem[];
  reports_count: number;
  tests_count: number;
  referrals_count: number;
}

export interface PatientCreatePayload {
  full_name: string;
  date_of_birth?: string;
  age_years?: number;
  gender: Gender;
  phone: string;
  alternate_phone?: string;
  address?: string;
  village?: string;
  district: string;
  state?: string;
  pincode?: string;
  emergency_contact_name?: string;
  emergency_contact_phone?: string;
  medical_notes?: string;
  consent_granted: boolean;
}

export interface DiagnosticReport {
  id: string;
  patient_id: string;
  title: string;
  report_reference_number?: string | null;
  diagnostic_centre_id?: string | null;
  diagnostic_centre?: string | null;
  report_date?: string | null;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  extraction_status: 'pending' | 'extracted' | 'needs_review' | 'verified' | 'failed';
  uploaded_by_name?: string | null;
  verified_by_name?: string | null;
  verified_at?: string | null;
  duplicate_warning?: string | null;
  download_url: string;
  created_at: string;
}

export interface DiagnosticTest {
  id: string;
  report_id?: string | null;
  patient_id: string;
  raw_test_name: string;
  standardized_name: string;
  standardized_code?: string | null;
  test_category?: string | null;
  result_value: string;
  unit?: string | null;
  reference_range?: string | null;
  test_date?: string | null;
  diagnostic_centre_id?: string | null;
  diagnostic_centre?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface DiagnosticTestInput {
  raw_test_name: string;
  test_category?: string;
  result_value: string;
  unit?: string;
  reference_range?: string;
  test_date?: string;
  diagnostic_centre_id?: string;
  diagnostic_centre?: string;
  notes?: string;
  report_id?: string;
}

export interface DiagnosticComparisonItem {
  standardized_name: string;
  standardized_code?: string | null;
  latest: DiagnosticTest;
  previous?: DiagnosticTest | null;
  history: DiagnosticTest[];
}

export interface PatientDiagnostics {
  reports: DiagnosticReport[];
  tests: DiagnosticTest[];
  comparisons: DiagnosticComparisonItem[];
}

export interface HospitalDirectoryItem {
  id: string;
  name: string;
  facility_type?: string | null;
  district: string;
  mandal?: string | null;
  town?: string | null;
  state?: string | null;
  phone?: string | null;
  address?: string | null;
  departments: Array<{ id: string; name: string; specialty_code?: string | null }>;
}

export interface BroadcastHospitalItem {
  id: string;
  name: string;
  facility_type?: string | null;
  district: string;
  mandal?: string | null;
}

export interface ReferralRecipientItem {
  id: string;
  hospital_id: string;
  hospital_name: string;
  hospital_district?: string | null;
  status: string;
  received_at?: string | null;
  reviewed_at?: string | null;
  response_at?: string | null;
  response_reason?: string | null;
}

export interface ReferralRecipientSummary {
  total_notified: number;
  received_count: number;
  under_review_count: number;
  more_info_requested_count: number;
  rejected_count: number;
  accepted_hospital_id?: string | null;
  accepted_hospital_name?: string | null;
}

export interface ReferralSummary {
  id: string;
  referral_code: string;
  patient_id: string;
  patient_code: string;
  patient_name: string;
  receiving_hospital_id?: string | null;
  receiving_hospital_name: string;
  accepted_hospital_id?: string | null;
  is_broadcast?: boolean;
  requested_department_name: string;
  referral_reason: string;
  urgency: ReferralUrgency;
  status: ReferralStatus;
  created_at: string;
  updated_at: string;
}

export interface ReferralStatusHistoryItem {
  id: string;
  from_status?: ReferralStatus | null;
  to_status: ReferralStatus;
  actor_name?: string | null;
  organization_name?: string | null;
  notes?: string | null;
  metadata_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface ReferralDetail extends ReferralSummary {
  clinical_notes?: string | null;
  consent_confirmed: boolean;
  review_notes?: string | null;
  rejection_reason?: string | null;
  scheduled_visit_at?: string | null;
  patient_summary?: {
    patient_code: string;
    full_name: string;
    age_years?: number | null;
    date_of_birth?: string | null;
    gender: string;
    phone: string;
    village?: string | null;
    district: string;
    state?: string | null;
    address?: string | null;
  } | null;
  referring_clinic?: {
    name?: string | null;
    phone?: string | null;
    address?: string | null;
    district?: string | null;
    working_hours?: string | null;
  } | null;
  attached_reports: DiagnosticReport[];
  attached_tests: DiagnosticTest[];
  status_history: ReferralStatusHistoryItem[];
  asha_assignment?: {
    id: string;
    asha_name: string;
    contact_status: string;
    assigned_at: string;
  } | null;
  recipients?: ReferralRecipientItem[];
  recipient_summary?: ReferralRecipientSummary | null;
  appointments?: Array<{
    id: string;
    department_name: string;
    appointment_date: string;
    appointment_time: string;
    assigned_doctor_name?: string | null;
    instructions?: string | null;
    status: string;
  }>;
}

export interface ClinicDashboardData {
  total_patients: number;
  patients_this_month: number;
  total_diagnostic_reports: number;
  total_diagnostic_tests: number;
  total_referrals: number;
  active_referrals: number;
  awaiting_hospital_response: number;
  more_info_requested_count: number;
  completed_referrals: number;
  avg_processing_hours?: number | null;
  recent_patients: Patient[];
  recent_referrals: ReferralSummary[];
  recent_diagnostic_tests: DiagnosticTest[];
  recent_activity: PatientActivityItem[];
}
