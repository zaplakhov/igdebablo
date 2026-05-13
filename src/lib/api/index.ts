import { adminDashboardApi } from './admin-dashboard';
import { authApi } from './auth';
import { costPricesApi } from './cost-prices';
import { dashboardApi } from './dashboard';
import { notificationsApi } from './notifications';
import { settingsApi } from './settings';
import { telegramApi } from './telegram';
import { usersApi } from './users';
import { wildberriesApi } from './wildberries';

export { ApiError } from './client';
export type { ImpersonationErrorCode } from './users';
export type * from '@/types/api-contract';

export const api = {
  auth: authApi,
  wb: wildberriesApi,
  dashboard: dashboardApi,
  costPrices: costPricesApi,
  telegram: telegramApi,
  notifications: notificationsApi,
  users: usersApi,
  adminDashboard: adminDashboardApi,
  settings: settingsApi,
} as const;
