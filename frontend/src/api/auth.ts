import { apiClient } from './client';
import type { LoginResponse, UserProfile } from '../types/auth';

export const authApi = {
  async login(email: string, password: string, organizationId?: string): Promise<LoginResponse> {
    const { data } = await apiClient.post<LoginResponse>('/auth/login', {
      email,
      password,
      organization_id: organizationId || undefined,
    });
    return data;
  },

  async logout(): Promise<void> {
    await apiClient.post('/auth/logout');
  },

  async me(): Promise<UserProfile> {
    const { data } = await apiClient.get<UserProfile>('/auth/me');
    return data;
  },

  async updateMe(payload: { full_name?: string; phone?: string }): Promise<UserProfile> {
    const { data } = await apiClient.patch<UserProfile>('/auth/me', payload);
    return data;
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<{ message: string }> {
    const { data } = await apiClient.post<{ message: string }>('/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
    return data;
  },
};
