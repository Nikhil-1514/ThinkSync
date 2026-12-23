import type {
  DiagnosticReport,
  DiagnosticTest,
  PatientActivityItem,
  ReferralStatus,
  ReferralStatusHistoryItem,
  ReferralUrgency,
} from './clinic';

export type AppointmentStatus =
  | 'scheduled'
  | 'rescheduled'
  | 'cancelled'
  | 'completed'
  | 'missed';

export type AshaAssignmentStatus =
  | 'requested'
  | 'assigned'
  | 'accepted'
  | 'declined'
  | 'patient_contacted'
  | 'in_progress'
  | 'follow_up_required'
  | 'completed'
  | 'cancelled';

export interface HospitalReferralSummary {
  id: string;
  referral_code: string;
  patient_id: string;
  patient_code: string;
  patient_name: string;
  referring_clinic_id: string;
  referring_clinic_name: string;
  requested_department_name: string;
  referral_reason: string;
  urgency: ReferralUrgency;
  status: ReferralStatus;
  is_broadcast?: boolean;
  recipient_status?: string | null;
  accepted_hospital_id?: string | null;
  accepted_by_current_hospital?: boolean;
  created_at: string;
  updated_at: string;
}

export interface HospitalAppointment {
  id: string;
  referral_id: string;
  referral_code?: string | null;
  patient_id: string;
  patient_name?: string | null;
  patient_code?: string | null;
  hospital_id: string;
  department_id?: string | null;
  department_name: string;
  appointment_date: string;
  appointment_time: string;
  instructions?: string | null;
  assigned_doctor_name?: string | null;
  status: AppointmentStatus;
  cancellation_reason?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AshaWorkerDirectoryItem {
  user_id: string;
  full_name: string;
  phone?: string | null;
  worker_code?: string | null;
  organization_name: string;
  service_area_name?: string | null;
  district?: string | null;
  mandal?: string | null;
  village?: string | null;
  is_available: boolean;
  active_assignments: number;
  max_active_assignments: number;
  is_eligible: boolean;
  matches_patient_location: boolean;
}

export interface AshaAssignmentItem {
  id: string;
  referral_id: string;
  referral_code: string;
  patient_id: string;
  patient_name: string;
  patient_code: string;
  asha_user_id?: string | null;
  asha_name?: string | null;
  asha_phone?: string | null;
  service_area_name?: string | null;
  assigned_by_name?: string | null;
  requested_at?: string | null;
  assigned_at?: string | null;
  is_active: boolean;
  assignment_status: AshaAssignmentStatus;
  contact_status: string;
  assistance_categories: string[];
  assistance_description?: string | null;
  priority: string;
  service_district?: string | null;
  service_mandal?: string | null;
  service_village?: string | null;
  reassignment_reason?: string | null;
  cancellation_reason?: string | null;
  cancelled_at?: string | null;
  notes?: string | null;
}

export interface HospitalReferralDetail extends HospitalReferralSummary {
  clinical_notes?: string | null;
  consent_confirmed: boolean;
  consent_active: boolean;
  review_notes?: string | null;
  rejection_reason?: string | null;
  scheduled_visit_at?: string | null;
  attendance_confirmed_at?: string | null;
  attendance_confirmed_by_name?: string | null;
  completed_at?: string | null;
  patient_overview: {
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
  };
  referring_clinic_details: {
    id: string;
    name: string;
    phone?: string | null;
    email?: string | null;
    address?: string | null;
    district: string;
    working_hours?: string | null;
  };
  attached_reports: DiagnosticReport[];
  attached_tests: DiagnosticTest[];
  appointments: HospitalAppointment[];
  asha_assignment?: AshaAssignmentItem | null;
  asha_assignment_history?: AshaAssignmentItem[];
  latest_followup?: {
    contact_status: string;
    contacted_at: string;
    patient_response?: string | null;
    notes?: string | null;
  } | null;
  status_history: ReferralStatusHistoryItem[];
}

export interface HospitalDashboardData {
  total_incoming_referrals: number;
  awaiting_review: number;
  under_review: number;
  more_info_requested: number;
  approved_referrals: number;
  rejected_referrals: number;
  upcoming_appointments: number;
  pending_asha_assignments: number;
  pending_asha_requests: number;
  assigned_asha_count: number;
  unacknowledged_asha_assignments: number;
  completed_asha_assignments: number;
  completed_referrals: number;
  recent_referrals: HospitalReferralSummary[];
  upcoming_appointment_items: HospitalAppointment[];
  recent_activity: PatientActivityItem[];
}
