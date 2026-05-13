import type { KPIThresholds, KPIThresholdsUpdate } from '@/types/api-contract';

import { request } from './client';

export const settingsApi = {
  async getKPIThresholds(): Promise<KPIThresholds> {
    return request<KPIThresholds>('/api/settings/kpi-thresholds');
  },

  async updateKPIThresholds(data: KPIThresholdsUpdate): Promise<KPIThresholds> {
    return request<KPIThresholds>('/api/settings/kpi-thresholds', {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },
};
