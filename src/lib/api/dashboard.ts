import type {
  DashboardAdsMiniPnlV2,
  DashboardBucketRequest,
  DashboardExpenseStructureV2,
  DashboardKpiSummaryV2,
  DashboardOverviewRequest,
  DashboardOverviewV2,
  DashboardPeriodRequest,
  DashboardProfitWaterfallV2,
  DashboardSalesDynamicsV2,
  DashboardTopLeaksRequest,
  DashboardTopLeaksV2,
} from '@/types/api-contract';

import { request } from './client';

export const dashboardApi = {
  async getOverview(data: DashboardOverviewRequest): Promise<DashboardOverviewV2> {
    return request<DashboardOverviewV2>('/api/v1/dashboard/overview', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getKpiSummary(data: DashboardPeriodRequest): Promise<DashboardKpiSummaryV2> {
    return request<DashboardKpiSummaryV2>('/api/v1/dashboard/kpi-summary', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getProfitWaterfall(data: DashboardPeriodRequest): Promise<DashboardProfitWaterfallV2> {
    return request<DashboardProfitWaterfallV2>('/api/v1/dashboard/profit-waterfall', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getExpenseStructure(data: DashboardPeriodRequest): Promise<DashboardExpenseStructureV2> {
    return request<DashboardExpenseStructureV2>('/api/v1/dashboard/expense-structure', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getTopLeaks(data: DashboardTopLeaksRequest): Promise<DashboardTopLeaksV2> {
    return request<DashboardTopLeaksV2>('/api/v1/dashboard/top-leaks', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getAdsMiniPnl(data: DashboardBucketRequest): Promise<DashboardAdsMiniPnlV2> {
    return request<DashboardAdsMiniPnlV2>('/api/v1/dashboard/ads-mini-pnl', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getSalesDynamics(data: DashboardBucketRequest): Promise<DashboardSalesDynamicsV2> {
    return request<DashboardSalesDynamicsV2>('/api/v1/dashboard/sales-dynamics', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },
};
