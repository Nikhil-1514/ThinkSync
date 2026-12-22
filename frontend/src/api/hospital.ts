import { apiClient } from './client';
import type { PaginatedResponse } from '../types/auth';
import type { ReferralStatus } from '../types/clinic';
import type {
  AppointmentStatus,
  AshaAssignmentItem,
  AshaAssignmentStatus,
  AshaWorkerDirectoryItem,
  HospitalAppointment,
  HospitalDashboardData,
  HospitalReferralDetail,
  HospitalReferralSummary,
} from '../types/hospital';

export const hospitalApi = {
  async getDashboard(): Promise<HospitalDashboardData> {
    const { data } = await apiClient.get<HospitalDashboardData>('/hospital/dashboard');
    return data;
  },

  async listReferrals(params?: {
    inbox_only?: boolean;
    status?: ReferralStatus;
    urgency?: string;
    search?: string;
    sort_order?: 'asc' | 'desc';
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<HospitalReferralSummary>> {
    const { data } = await apiClient.get<PaginatedResponse<HospitalReferralSummary>>(
      '/hospital/referrals',
      { params }
    );
    return data;
  },

  async getReferral(referralId: string): Promise<HospitalReferralDetail> {
    const { data } = await apiClient.get<HospitalReferralDetail>(
      `/hospital/referrals/${referralId}`
    );
    return data;
  },

  async getAuthorizedPatientRecords(referralId: string): Promise<{
    patient_id: string;
    patient_code: string;
    patient_name: string;
    reports: import('../types/clinic').DiagnosticReport[];
    tests: import('../types/clinic').DiagnosticTest[];
  }> {
    const { data } = await apiClient.get(
      `/hospital/referrals/${referralId}/patient-records`
    );
    return data;
  },

  async downloadReportBlob(reportId: string): Promise<Blob> {
    const { data } = await apiClient.get<Blob>(
      `/hospital/reports/${reportId}/download`,
      { responseType: 'blob' }
    );
    return data;
  },

  async startReview(referralId: string): Promise<HospitalReferralDetail> {
    const { data } = await apiClient.post<HospitalReferralDetail>(
      `/hospital/referrals/${referralId}/review`
    );
    return data;
  },

  async approveReferral(
    referralId: string,
    reviewNotes?: string
  ): Promise<HospitalReferralDetail> {
    const { data } = await apiClient.post<HospitalReferralDetail>(
      `/hospital/referrals/${referralId}/approve`,
      { review_notes: reviewNotes || undefined }
    );
    return data;
  },

  async rejectReferral(
    referralId: string,
    rejectionReason: string
  ): Promise<HospitalReferralDetail> {
    const { data } = await apiClient.post<HospitalReferralDetail>(
      `/hospital/referrals/${referralId}/reject`,
      { rejection_reason: rejectionReason }
    );
    return data;
  },

  async requestMoreInfo(
    referralId: string,
    requestMessage: string
  ): Promise<HospitalReferralDetail> {
    const { data } = await apiClient.post<HospitalReferralDetail>(
      `/hospital/referrals/${referralId}/request-info`,
      { request_message: requestMessage }
    );
    return data;
  },

  async confirmAttendance(
    referralId: string,
    notes?: string,
    markCompleted = true
  ): Promise<HospitalReferralDetail> {
    const { data } = await apiClient.post<HospitalReferralDetail>(
      `/hospital/referrals/${referralId}/confirm-attendance`,
      { notes: notes || undefined, mark_completed: markCompleted }
    );
    return data;
  },

  async listAppointments(status?: AppointmentStatus): Promise<HospitalAppointment[]> {
    const { data } = await apiClient.get<HospitalAppointment[]>(
      '/hospital/appointments',
      { params: status ? { status } : undefined }
    );
    return data;
  },

  async scheduleAppointment(
    referralId: string,
    payload: {
      appointment_date: string;
      appointment_time: string;
      department_id?: string;
      department_name?: string;
      instructions?: string;
      assigned_doctor_name?: string;
    }
  ): Promise<HospitalAppointment> {
    const { data } = await apiClient.post<HospitalAppointment>(
      `/hospital/referrals/${referralId}/appointments`,
      payload
    );
    return data;
  },

  async updateAppointment(
    appointmentId: string,
    payload: {
      appointment_date?: string;
      appointment_time?: string;
      instructions?: string;
      assigned_doctor_name?: string;
      status?: AppointmentStatus;
      reschedule_reason?: string;
      cancellation_reason?: string;
    }
  ): Promise<HospitalAppointment> {
    const { data } = await apiClient.patch<HospitalAppointment>(
      `/hospital/appointments/${appointmentId}`,
      payload
    );
    return data;
  },

  async listAshaWorkers(params?: {
    district?: string;
    mandal?: string;
    search?: string;
    referral_id?: string;
  }): Promise<AshaWorkerDirectoryItem[]> {
    const { data } = await apiClient.get<AshaWorkerDirectoryItem[]>(
      '/hospital/asha-workers',
      { params }
    );
    return data;
  },

  async listAshaAssignments(params?: {
    status?: AshaAssignmentStatus;
    active_only?: boolean;
  }): Promise<AshaAssignmentItem[]> {
    const { data } = await apiClient.get<AshaAssignmentItem[]>(
      '/hospital/asha-assignments',
      { params }
    );
    return data;
  },

  async createAshaRequest(
    referralId: string,
    payload: {
      assistance_categories: string[];
      assistance_description: string;
      priority?: string;
      service_district?: string;
      service_mandal?: string;
      service_village?: string;
      asha_user_id?: string;
      notes?: string;
    }
  ): Promise<AshaAssignmentItem> {
    const { data } = await apiClient.post<AshaAssignmentItem>(
      `/hospital/referrals/${referralId}/asha-request`,
      payload
    );
    return data;
  },

  async assignAsha(
    referralId: string,
    ashaUserId: string,
    notes?: string
  ): Promise<AshaAssignmentItem> {
    const { data } = await apiClient.post<AshaAssignmentItem>(
      `/hospital/referrals/${referralId}/assign-asha`,
      { asha_user_id: ashaUserId, notes: notes || undefined }
    );
    return data;
  },

  async reassignAsha(
    assignmentId: string,
    payload: {
      new_asha_user_id: string;
      reason: string;
      notes?: string;
    }
  ): Promise<AshaAssignmentItem> {
    const { data } = await apiClient.post<AshaAssignmentItem>(
      `/hospital/asha-assignments/${assignmentId}/reassign`,
      payload
    );
    return data;
  },

  async cancelAshaAssignment(
    assignmentId: string,
    reason: string
  ): Promise<AshaAssignmentItem> {
    const { data } = await apiClient.post<AshaAssignmentItem>(
      `/hospital/asha-assignments/${assignmentId}/cancel`,
      { reason }
    );
    return data;
  },
};
