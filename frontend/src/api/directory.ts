import { apiClient } from './client';

export interface DirectoryDepartmentItem {
  id: string;
  hospital_id: string;
  name: string;
  specialty_code?: string | null;
  description?: string | null;
  is_active: boolean;
}

export interface DirectoryHospitalItem {
  id: string;
  name: string;
  facility_type?: string | null;
  district: string;
  mandal?: string | null;
  town?: string | null;
  state?: string | null;
  address?: string | null;
  phone?: string | null;
  is_active: boolean;
  departments: DirectoryDepartmentItem[];
}

export interface DirectoryDoctorItem {
  id: string;
  hospital_id: string;
  hospital_name?: string | null;
  department_id?: string | null;
  department_name?: string | null;
  full_name: string;
  specialization: string;
  district: string;
  is_available: boolean;
  is_active: boolean;
  is_demo: boolean;
}

export interface DiagnosticCentreItem {
  id: string;
  centre_code: string;
  name: string;
  centre_type: string;
  district: string;
  mandal?: string | null;
  location?: string | null;
  phone?: string | null;
  is_active: boolean;
  is_demo: boolean;
}

export const directoryApi = {
  async listHospitals(params?: {
    district?: string;
    facility_type?: string;
    search?: string;
  }): Promise<DirectoryHospitalItem[]> {
    const { data } = await apiClient.get<DirectoryHospitalItem[]>(
      '/directory/hospitals',
      { params }
    );
    return data;
  },

  async listDepartments(hospitalId: string): Promise<DirectoryDepartmentItem[]> {
    const { data } = await apiClient.get<DirectoryDepartmentItem[]>(
      `/directory/hospitals/${hospitalId}/departments`
    );
    return data;
  },

  async listDoctors(params?: {
    hospital_id?: string;
    department_id?: string;
    district?: string;
  }): Promise<DirectoryDoctorItem[]> {
    const { data } = await apiClient.get<DirectoryDoctorItem[]>(
      '/directory/doctors',
      { params }
    );
    return data;
  },

  async listDiagnosticCentres(params?: {
    district?: string;
    search?: string;
  }): Promise<DiagnosticCentreItem[]> {
    const { data } = await apiClient.get<DiagnosticCentreItem[]>(
      '/directory/diagnostic-centres',
      { params }
    );
    return data;
  },
};
