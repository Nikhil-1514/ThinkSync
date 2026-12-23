import { apiClient } from './client';
import type { PaginatedResponse } from '../types/auth';
import type {
  BroadcastHospitalItem,
  ClinicDashboardData,
  ConsentType,
  DiagnosticReport,
  DiagnosticTest,
  DiagnosticTestInput,
  HospitalDirectoryItem,
  Patient,
  PatientConsent,
  PatientCreatePayload,
  PatientDetail,
  PatientDiagnostics,
  ReferralDetail,
  ReferralStatus,
  ReferralSummary,
  ReferralUrgency,
} from '../types/clinic';

export const clinicApi = {
  async getDashboard(): Promise<ClinicDashboardData> {
    const { data } = await apiClient.get<ClinicDashboardData>('/clinic/dashboard');
    return data;
  },

  async listPatients(params?: {
    search?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<Patient>> {
    const { data } = await apiClient.get<PaginatedResponse<Patient>>('/clinic/patients', {
      params,
    });
    return data;
  },

  async registerPatient(payload: PatientCreatePayload): Promise<Patient> {
    const { data } = await apiClient.post<Patient>('/clinic/patients', payload);
    return data;
  },

  async getPatient(patientId: string): Promise<PatientDetail> {
    const { data } = await apiClient.get<PatientDetail>(`/clinic/patients/${patientId}`);
    return data;
  },

  async updatePatient(
    patientId: string,
    payload: Partial<Omit<PatientCreatePayload, 'consent_granted'>>
  ): Promise<Patient> {
    const { data } = await apiClient.patch<Patient>(`/clinic/patients/${patientId}`, payload);
    return data;
  },

  async updateConsent(
    patientId: string,
    payload: { consent_type: ConsentType; granted: boolean; notes?: string }
  ): Promise<PatientConsent> {
    const { data } = await apiClient.post<PatientConsent>(
      `/clinic/patients/${patientId}/consents`,
      payload
    );
    return data;
  },

  async getPatientDiagnostics(patientId: string): Promise<PatientDiagnostics> {
    const { data } = await apiClient.get<PatientDiagnostics>(
      `/clinic/patients/${patientId}/diagnostics`
    );
    return data;
  },

  async addDiagnosticTests(
    patientId: string,
    tests: DiagnosticTestInput[]
  ): Promise<DiagnosticTest[]> {
    const { data } = await apiClient.post<DiagnosticTest[]>(
      `/clinic/patients/${patientId}/diagnostics`,
      { tests }
    );
    return data;
  },

  async uploadReport(
    patientId: string,
    formData: FormData
  ): Promise<DiagnosticReport> {
    const { data } = await apiClient.post<DiagnosticReport>(
      `/clinic/patients/${patientId}/reports`,
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
      }
    );
    return data;
  },

  async updateReportVerification(
    reportId: string,
    status: 'pending' | 'verified' | 'needs_review'
  ): Promise<DiagnosticReport> {
    const { data } = await apiClient.patch<DiagnosticReport>(
      `/clinic/reports/${reportId}/verification`,
      { status }
    );
    return data;
  },

  async downloadReportBlob(reportId: string): Promise<Blob> {
    const { data } = await apiClient.get<Blob>(`/clinic/reports/${reportId}/download`, {
      responseType: 'blob',
    });
    return data;
  },

  async listHospitals(): Promise<HospitalDirectoryItem[]> {
    const { data } = await apiClient.get<HospitalDirectoryItem[]>('/clinic/hospitals');
    return data;
  },

  async listBroadcastHospitals(): Promise<BroadcastHospitalItem[]> {
    const { data } = await apiClient.get<BroadcastHospitalItem[]>(
      '/clinic/broadcast-hospitals'
    );
    return data;
  },

  async listReferrals(params?: {
    status?: ReferralStatus;
    search?: string;
    patient_id?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<ReferralSummary>> {
    const { data } = await apiClient.get<PaginatedResponse<ReferralSummary>>(
      '/clinic/referrals',
      { params }
    );
    return data;
  },

  async createReferral(payload: {
    patient_id: string;
    broadcast_to_all?: boolean;
    receiving_hospital_id?: string;
    department_id?: string;
    requested_department_name?: string;
    referral_reason?: string;
    clinical_notes?: string;
    urgency: ReferralUrgency;
    attached_report_ids: string[];
    attached_test_ids: string[];
    consent_confirmed: boolean;
    is_draft?: boolean;
  }): Promise<ReferralDetail> {
    const { data } = await apiClient.post<ReferralDetail>('/clinic/referrals', payload);
    return data;
  },

  async updateDraftReferral(
    referralId: string,
    payload: {
      broadcast_to_all?: boolean;
      receiving_hospital_id?: string;
      department_id?: string;
      requested_department_name?: string;
      referral_reason?: string;
      clinical_notes?: string;
      urgency?: ReferralUrgency;
      attached_report_ids?: string[];
      attached_test_ids?: string[];
      consent_confirmed?: boolean;
      submit?: boolean;
    }
  ): Promise<ReferralDetail> {
    const { data } = await apiClient.patch<ReferralDetail>(
      `/clinic/referrals/${referralId}`,
      payload
    );
    return data;
  },

  async getReferral(referralId: string): Promise<ReferralDetail> {
    const { data } = await apiClient.get<ReferralDetail>(`/clinic/referrals/${referralId}`);
    return data;
  },

  async respondToMoreInfo(
    referralId: string,
    payload: {
      response_notes: string;
      attached_report_ids: string[];
      attached_test_ids: string[];
    }
  ): Promise<ReferralDetail> {
    const { data } = await apiClient.post<ReferralDetail>(
      `/clinic/referrals/${referralId}/responses`,
      payload
    );
    return data;
  },

  async withdrawReferral(referralId: string): Promise<ReferralDetail> {
    const { data } = await apiClient.post<ReferralDetail>(
      `/clinic/referrals/${referralId}/withdraw`
    );
    return data;
  },
};
