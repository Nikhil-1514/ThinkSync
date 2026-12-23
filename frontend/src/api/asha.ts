import { apiClient } from './client';
import type {
  AshaAssignmentDetail,
  AshaAssignmentFilter,
  AshaAssignmentSummary,
  AshaDashboardData,
  GovernmentSchemeItem,
  PatientEligibilityInfo,
  SchemeApplicationStatus,
  SchemeAssistanceCase,
  SchemeAssistanceHistoryItem,
  SchemeAssistanceListResponse,
  SchemeDocumentChecklistItem,
  SchemeEligibilityStatus,
  SuggestedSchemeItem,
  TransportHistoryItem,
  TransportListResponse,
  TransportRequestItem,
  TransportStatus,
} from '../types/asha';

export const ashaApi = {
  async getDashboard(): Promise<AshaDashboardData> {
    const { data } = await apiClient.get<AshaDashboardData>('/asha/dashboard');
    return data;
  },

  async listAssignments(
    filter: AshaAssignmentFilter = 'all'
  ): Promise<AshaAssignmentSummary[]> {
    const { data } = await apiClient.get<AshaAssignmentSummary[]>(
      '/asha/assignments',
      { params: { filter } }
    );
    return data;
  },

  async getAssignment(assignmentId: string): Promise<AshaAssignmentDetail> {
    const { data } = await apiClient.get<AshaAssignmentDetail>(
      `/asha/assignments/${assignmentId}`
    );
    return data;
  },

  async acceptAssignment(assignmentId: string): Promise<AshaAssignmentDetail> {
    const { data } = await apiClient.post<AshaAssignmentDetail>(
      `/asha/assignments/${assignmentId}/accept`
    );
    return data;
  },

  async declineAssignment(
    assignmentId: string,
    reason: string
  ): Promise<AshaAssignmentDetail> {
    const { data } = await apiClient.post<AshaAssignmentDetail>(
      `/asha/assignments/${assignmentId}/decline`,
      { reason }
    );
    return data;
  },

  async markContacted(
    assignmentId: string,
    payload: { patient_response?: string; notes?: string }
  ): Promise<AshaAssignmentDetail> {
    const { data } = await apiClient.post<AshaAssignmentDetail>(
      `/asha/assignments/${assignmentId}/contacted`,
      payload
    );
    return data;
  },

  async startCoordination(
    assignmentId: string,
    notes?: string
  ): Promise<AshaAssignmentDetail> {
    const { data } = await apiClient.post<AshaAssignmentDetail>(
      `/asha/assignments/${assignmentId}/start`,
      { notes: notes || undefined }
    );
    return data;
  },

  async requestFollowup(
    assignmentId: string,
    payload: { description: string; next_followup_at?: string }
  ): Promise<AshaAssignmentDetail> {
    const { data } = await apiClient.post<AshaAssignmentDetail>(
      `/asha/assignments/${assignmentId}/follow-up`,
      payload
    );
    return data;
  },

  async completeAssignment(
    assignmentId: string,
    completionSummary: string
  ): Promise<AshaAssignmentDetail> {
    const { data } = await apiClient.post<AshaAssignmentDetail>(
      `/asha/assignments/${assignmentId}/complete`,
      { completion_summary: completionSummary }
    );
    return data;
  },

  // Phase 4.1 & 4.3: Government Schemes
  async listSchemes(params?: {
    search?: string;
    category?: string;
    jurisdiction?: string;
  }): Promise<GovernmentSchemeItem[]> {
    const { data } = await apiClient.get<GovernmentSchemeItem[]>('/asha/schemes', {
      params,
    });
    return data;
  },

  async listSchemeCategories(): Promise<string[]> {
    const { data } = await apiClient.get<string[]>('/asha/schemes/categories');
    return data;
  },

  async getSchemeDetail(schemeId: string): Promise<GovernmentSchemeItem> {
    const { data } = await apiClient.get<GovernmentSchemeItem>(
      `/asha/schemes/${schemeId}`
    );
    return data;
  },

  async listSchemeAssistance(): Promise<SchemeAssistanceListResponse> {
    const { data } = await apiClient.get<SchemeAssistanceListResponse>(
      '/asha/scheme-assistance'
    );
    return data;
  },

  async createSchemeAssistance(payload: {
    referral_id: string;
    scheme_id: string;
    assistance_required?: string;
    notes?: string;
    status?: SchemeApplicationStatus;
  }): Promise<SchemeAssistanceCase> {
    const { data } = await apiClient.post<SchemeAssistanceCase>(
      '/asha/scheme-assistance',
      payload
    );
    return data;
  },

  async getSchemeAssistance(caseId: string): Promise<SchemeAssistanceCase> {
    const { data } = await apiClient.get<SchemeAssistanceCase>(
      `/asha/scheme-assistance/${caseId}`
    );
    return data;
  },

  async updateSchemeAssistance(
    caseId: string,
    payload: {
      status?: SchemeApplicationStatus;
      assistance_required?: string;
      notes?: string;
    }
  ): Promise<SchemeAssistanceCase> {
    const { data } = await apiClient.patch<SchemeAssistanceCase>(
      `/asha/scheme-assistance/${caseId}`,
      payload
    );
    return data;
  },

  async updateSchemeDocuments(
    caseId: string,
    payload: {
      document_checklist: SchemeDocumentChecklistItem[];
      notes?: string;
    }
  ): Promise<SchemeAssistanceCase> {
    const { data } = await apiClient.post<SchemeAssistanceCase>(
      `/asha/scheme-assistance/${caseId}/documents`,
      payload
    );
    return data;
  },

  async getSchemeAssistanceHistory(
    caseId: string
  ): Promise<SchemeAssistanceHistoryItem[]> {
    const { data } = await apiClient.get<SchemeAssistanceHistoryItem[]>(
      `/asha/scheme-assistance/${caseId}/history`
    );
    return data;
  },

  // Phase 4.1: Transport Coordination
  async listTransportRequests(): Promise<TransportListResponse> {
    const { data } = await apiClient.get<TransportListResponse>(
      '/asha/transport-requests'
    );
    return data;
  },

  async createTransportRequest(payload: {
    referral_id: string;
    pickup_location: string;
    destination_hospital_name?: string;
    required_date: string;
    preferred_time?: string;
    transport_requirement: string;
    mobility_assistance?: string;
    priority?: string;
    notes?: string;
  }): Promise<TransportRequestItem> {
    const { data } = await apiClient.post<TransportRequestItem>(
      '/asha/transport-requests',
      payload
    );
    return data;
  },

  async getTransportRequest(requestId: string): Promise<TransportRequestItem> {
    const { data } = await apiClient.get<TransportRequestItem>(
      `/asha/transport-requests/${requestId}`
    );
    return data;
  },

  async updateTransportRequest(
    requestId: string,
    payload: {
      status?: TransportStatus;
      provider_name?: string;
      contact_person?: string;
      contact_phone?: string;
      confirmed_pickup_time?: string;
      arrangement_notes?: string;
      cancellation_reason?: string;
      notes?: string;
    }
  ): Promise<TransportRequestItem> {
    const { data } = await apiClient.patch<TransportRequestItem>(
      `/asha/transport-requests/${requestId}`,
      payload
    );
    return data;
  },

  async getTransportHistory(requestId: string): Promise<TransportHistoryItem[]> {
    const { data } = await apiClient.get<TransportHistoryItem[]>(
      `/asha/transport-requests/${requestId}/history`
    );
    return data;
  },

  async getSuggestedSchemes(
    assignmentId: string,
    params?: {
      jurisdiction?: string;
      category?: string;
      eligibility_status?: SchemeEligibilityStatus;
    }
  ): Promise<SuggestedSchemeItem[]> {
    const { data } = await apiClient.get<SuggestedSchemeItem[]>(
      `/asha/assignments/${assignmentId}/suggested-schemes`,
      { params }
    );
    return data;
  },

  async refreshSchemeMatches(
    assignmentId: string
  ): Promise<SuggestedSchemeItem[]> {
    const { data } = await apiClient.post<SuggestedSchemeItem[]>(
      `/asha/assignments/${assignmentId}/scheme-matches/refresh`
    );
    return data;
  },

  async getEligibilityInfo(assignmentId: string): Promise<PatientEligibilityInfo> {
    const { data } = await apiClient.get<PatientEligibilityInfo>(
      `/asha/assignments/${assignmentId}/eligibility-information`
    );
    return data;
  },

  async saveEligibilityInfo(
    assignmentId: string,
    payload: PatientEligibilityInfo
  ): Promise<PatientEligibilityInfo> {
    const { data } = await apiClient.post<PatientEligibilityInfo>(
      `/asha/assignments/${assignmentId}/eligibility-information`,
      payload
    );
    return data;
  },
};
