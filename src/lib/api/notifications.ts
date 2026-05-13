import type {
  NotificationActionResponse,
  NotificationCheckResponse,
  NotificationLogResponse,
  NotificationSettingsResponse,
  NotificationSettingsUpdate,
  NotificationTestResponse,
  NotificationUnreadSummaryResponse,
} from '@/types/api-contract';

import { request } from './client';

export const notificationsApi = {
  async getSettings(): Promise<NotificationSettingsResponse> {
    return request<NotificationSettingsResponse>('/api/notifications/settings');
  },

  async updateSettings(data: NotificationSettingsUpdate): Promise<NotificationSettingsResponse> {
    return request<NotificationSettingsResponse>('/api/notifications/settings', {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  },

  async getHistory(limit = 50, offset = 0): Promise<NotificationLogResponse[]> {
    return request<NotificationLogResponse[]>(`/api/notifications/history?limit=${limit}&offset=${offset}`);
  },

  async getUnreadSummary(): Promise<NotificationUnreadSummaryResponse> {
    return request<NotificationUnreadSummaryResponse>('/api/notifications/unread');
  },

  async markAllRead(): Promise<NotificationActionResponse> {
    return request<NotificationActionResponse>('/api/notifications/mark-read', {
      method: 'POST',
      body: JSON.stringify({ all: true }),
    });
  },

  async markRead(ids: number[]): Promise<NotificationActionResponse> {
    return request<NotificationActionResponse>('/api/notifications/mark-read', {
      method: 'POST',
      body: JSON.stringify({ ids }),
    });
  },

  async clearHistory(): Promise<NotificationActionResponse> {
    return request<NotificationActionResponse>('/api/notifications/clear', {
      method: 'POST',
      body: JSON.stringify({ all: true }),
    });
  },

  async sendTest(): Promise<NotificationTestResponse> {
    return request<NotificationTestResponse>('/api/notifications/test', {
      method: 'POST',
    });
  },

  async check(): Promise<NotificationCheckResponse> {
    return request<NotificationCheckResponse>('/api/notifications/check', {
      method: 'POST',
    });
  },
};
