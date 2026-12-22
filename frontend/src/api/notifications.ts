import { apiClient } from './client';

export interface NotificationItem {
  id: string;
  user_id: string;
  organization_id?: string | null;
  title: string;
  message: string;
  category: string;
  related_entity_type?: string | null;
  related_entity_id?: string | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  unread_count: number;
}

export const notificationsApi = {
  async list(unreadOnly = false): Promise<NotificationListResponse> {
    const { data } = await apiClient.get<NotificationListResponse>('/notifications', {
      params: { unread_only: unreadOnly },
    });
    return data;
  },

  async markRead(notificationId: string): Promise<NotificationItem> {
    const { data } = await apiClient.patch<NotificationItem>(
      `/notifications/${notificationId}/read`
    );
    return data;
  },

  async markAllRead(): Promise<{ message: string }> {
    const { data } = await apiClient.post<{ message: string }>('/notifications/read-all');
    return data;
  },
};
