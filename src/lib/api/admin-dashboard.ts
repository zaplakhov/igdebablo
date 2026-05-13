import type { AdminDashboardResponse } from '@/types/api-contract';

import { request } from './client';

export const adminDashboardApi = {
  async getSummary(): Promise<AdminDashboardResponse> {
    return request<AdminDashboardResponse>('/api/admin/dashboard/summary');
  },
};
