import { apiClient } from './client';
import type {
  Organization,
  OrganizationMembership,
  OrganizationType,
  PaginatedResponse,
  UserRole,
} from '../types/auth';

export const organizationsApi = {
  async list(params?: { org_type?: OrganizationType; district?: string; page?: number; page_size?: number }) {
    const { data } = await apiClient.get<PaginatedResponse<Organization>>('/organizations', { params });
    return data;
  },

  async getCurrent(): Promise<Organization> {
    const { data } = await apiClient.get<Organization>('/organizations/current');
    return data;
  },

  async update(orgId: string, payload: Partial<Organization>): Promise<Organization> {
    const { data } = await apiClient.patch<Organization>(`/organizations/${orgId}`, payload);
    return data;
  },

  async listMemberships(orgId: string): Promise<OrganizationMembership[]> {
    const { data } = await apiClient.get<OrganizationMembership[]>(`/organizations/${orgId}/memberships`);
    return data;
  },

  async addMembership(
    orgId: string,
    payload: {
      email: string;
      full_name: string;
      phone?: string;
      password?: string;
      role: UserRole;
    }
  ): Promise<OrganizationMembership> {
    const { data } = await apiClient.post<OrganizationMembership>(
      `/organizations/${orgId}/memberships`,
      payload
    );
    return data;
  },

  async updateMembership(
    orgId: string,
    membershipId: string,
    payload: { role?: UserRole; is_active?: boolean }
  ): Promise<OrganizationMembership> {
    const { data } = await apiClient.patch<OrganizationMembership>(
      `/organizations/${orgId}/memberships/${membershipId}`,
      payload
    );
    return data;
  },
};
