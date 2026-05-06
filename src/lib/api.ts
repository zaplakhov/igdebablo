/**
 * API клиент для взаимодействия с бэкендом
 */

import type {
  AuthLogoutResponse,
  DashboardKPIs,
  DashboardExpenseStructureV2,
  DashboardAdsMiniPnlV2,
  DashboardKpiSummaryV2,
  DashboardProfitWaterfallV2,
  DashboardSalesDynamicsV2,
  DashboardTopLeaksV2,
  KPIThresholds,
  KPIThresholdsUpdate,
  NotificationActionResponse,
  NotificationCheckResponse,
  NotificationLogResponse,
  NotificationSettingsResponse,
  NotificationSettingsUpdate,
  NotificationTestResponse,
  NotificationUnreadSummaryResponse,
  SalesData,
  SyncTask,
  UserGroup,
  User,
  WBAccount,
  WBAccountCreateResponse,
  WBClassificationAuditResponse,
} from '@/types/api-contract';
export type {
  AuthLogoutResponse,
  DashboardKPIs,
  DashboardExpenseStructureV2,
  DashboardAdsMiniPnlV2,
  DashboardKpiSummaryV2,
  DashboardProfitWaterfallV2,
  DashboardSalesDynamicsV2,
  DashboardTopLeaksV2,
  KPIThresholds,
  KPIThresholdsUpdate,
  NotificationActionResponse,
  NotificationCheckResponse,
  NotificationLogResponse,
  NotificationSettingsResponse,
  NotificationSettingsUpdate,
  NotificationTestResponse,
  NotificationUnreadSummaryResponse,
  SalesData,
  SyncTask,
  UserGroup,
  User,
  WBAccount,
  WBAccountCreateResponse,
  WBClassificationAuditResponse,
} from '@/types/api-contract';

export type AdminDashboardStatus = 'healthy' | 'warning' | 'critical' | 'unknown';

export interface AdminDashboardHealthCheck {
  status: AdminDashboardStatus;
  label: string;
  detail: string | null;
  checked_at: string;
}

export interface AdminDashboardSummary {
  critical_count: number;
  warning_count: number;
  degraded_sections_count: number;
  admin_users_count: number;
}

export interface AdminDashboardHealthSection {
  api: AdminDashboardHealthCheck;
  database: AdminDashboardHealthCheck;
  cache: AdminDashboardHealthCheck;
}

export interface AdminDashboardUserMetrics {
  total_users: number;
  active_users: number;
  blocked_users: number;
  admin_users: number;
  onboarding_pending_users: number;
}

export interface AdminDashboardDataMetrics {
  database_size_bytes: number | null;
  database_size_human: string;
  wb_accounts_total: number;
  wb_accounts_active: number;
  sales_rows_total: number;
  orders_rows_total: number;
}

export interface AdminDashboardSyncMetrics {
  pending_tasks: number;
  running_tasks: number;
  failed_tasks: number;
  completed_today: number;
  connected_wb_users: number;
}

export interface AdminDashboardFeatureFlags {
  status: AdminDashboardStatus;
  total_flags: number;
  force_enabled_flags: number;
  partial_rollout_flags: number;
  last_updated: string | null;
}

export interface AdminDashboardDegradedSection {
  section: string;
  status: Exclude<AdminDashboardStatus, 'healthy'>;
  message: string;
}

export interface AdminDashboardResponse {
  generated_at: string;
  overall_status: AdminDashboardStatus;
  summary: AdminDashboardSummary;
  health: AdminDashboardHealthSection;
  user_metrics: AdminDashboardUserMetrics;
  data_metrics: AdminDashboardDataMetrics;
  sync_metrics: AdminDashboardSyncMetrics;
  feature_flags: AdminDashboardFeatureFlags;
  degraded_sections: AdminDashboardDegradedSection[];
}

export type ImpersonationErrorCode =
  | 'missing_admin_session'
  | 'self_impersonation'
  | 'nested_impersonation'
  | 'inactive_target'
  | 'user_not_found';

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

function getImpersonationErrorCode(status: number, detail: string): ImpersonationErrorCode | undefined {
  if (detail === 'Не найдена исходная сессия администратора') {
    return 'missing_admin_session';
  }

  if (detail === 'Пользователь не найден') {
    return 'user_not_found';
  }

  if (status === 409 || detail === 'Нельзя начать вложенную имперсонацию') {
    return 'nested_impersonation';
  }

  if (detail === 'Нельзя войти под своим аккаунтом') {
    return 'self_impersonation';
  }

  if (detail === 'Нельзя войти под заблокированным пользователем') {
    return 'inactive_target';
  }

  return undefined;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// Утилита для получения токена (больше не используется, так как используем cookies)
// export function getToken(): string | null { ... }

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };

  // Authorization header больше не нужен, так как токен передается в cookie

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
    credentials: 'include', // Важно: отправка cookies с запросом
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }));
    throw new ApiError(error.detail || `HTTP error! status: ${response.status}`, response.status, error.code);
  }

  return response.json();
}

export const api = {
  auth: {
    async login(email: string, password: string): Promise<{ message: string; user_id: number }> {
      const formData = new URLSearchParams();
      formData.append('username', email);
      formData.append('password', password);

      const response = await fetch(`${API_BASE_URL}/api/auth/login`, {
        method: 'POST',
        // headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, // Браузер сам установит правильный заголовок для URLSearchParams
        body: formData,
        credentials: 'include', // Важно: для приема cookie
      });

      if (!response.ok) {
        throw new Error('Неверный email или пароль');
      }

      // Токен теперь в httpOnly cookie, нам не нужно его сохранять
      return response.json();
    },

    async register(email: string, password: string): Promise<User> {
      return request<User>('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
    },

    async getMe(): Promise<User> {
      return request<User>('/api/auth/me', {
        credentials: 'include'
      });
    },

    async updateProfile(data: {
      email?: string;
      nickname?: string;
      password?: string;
      telegram_id?: string | null;
      tax_accounting?: string | null;
    }): Promise<User> {
      return request<User>('/api/auth/me', {
        method: 'PATCH',
        body: JSON.stringify(data),
      });
    },

    async logout(): Promise<AuthLogoutResponse> {
      return request<AuthLogoutResponse>('/api/auth/logout', { method: 'POST' });
    },

    async completeOnboarding(): Promise<User> {
      return request<User>('/api/auth/complete-onboarding', {
        method: 'POST',
      });
    },
  },

  wb: {
    async getAccounts(): Promise<WBAccount[]> {
      return request<WBAccount[]>('/api/wb/accounts');
    },

    async createAccount(apiKey: string, dateFrom?: string, sellerId?: string): Promise<WBAccountCreateResponse> {
      return request<WBAccountCreateResponse>('/api/wb/accounts', {
        method: 'POST',
        body: JSON.stringify({ api_key: apiKey, date_from: dateFrom, seller_id: sellerId }),
      });
    },

    async deleteAccount(accountId: number): Promise<void> {
      return request<void>(`/api/wb/accounts/${accountId}`, {
        method: 'DELETE',
      });
    },

    async sync(dateFrom: string, dateTo: string, accountId?: number): Promise<{ message: string; count: number }> {
      return request<{ message: string; count: number }>('/api/wb/sync', {
        method: 'POST',
        body: JSON.stringify({
          date_from: dateFrom,
          date_to: dateTo,
          account_id: accountId,
        }),
      });
    },

    async getSales(params: {
      date_from?: string;
      date_to?: string;
      category?: string;
      sku?: string;
      wb_account_id?: number;
      dateFrom?: string;
      dateTo?: string;
      accountId?: number;
      deliveryType?: string;
    }): Promise<SalesData[]> {
      const queryParams = new URLSearchParams();
      // Поддержка обоих форматов параметров (snake_case и camelCase)
      const dateFrom = params.date_from || params.dateFrom;
      const dateTo = params.date_to || params.dateTo;
      const accountId = params.wb_account_id || params.accountId;

      if (dateFrom) queryParams.append('date_from', dateFrom);
      if (dateTo) queryParams.append('date_to', dateTo);
      if (params.category) queryParams.append('category', params.category);
      if (params.sku) queryParams.append('sku', params.sku);
      if (accountId) queryParams.append('wb_account_id', accountId.toString());
      if (params.deliveryType) queryParams.append('delivery_type', params.deliveryType);

      return request<SalesData[]>(`/api/wb/sales?${queryParams.toString()}`);
    },

    async getClassificationAudit(params: {
      date_from?: string;
      date_to?: string;
      wb_account_id?: number;
      dateFrom?: string;
      dateTo?: string;
      accountId?: number;
    }): Promise<WBClassificationAuditResponse> {
      const queryParams = new URLSearchParams();
      const dateFrom = params.date_from || params.dateFrom;
      const dateTo = params.date_to || params.dateTo;
      const accountId = params.wb_account_id || params.accountId;

      if (dateFrom) queryParams.append('date_from', dateFrom);
      if (dateTo) queryParams.append('date_to', dateTo);
      if (accountId) queryParams.append('wb_account_id', accountId.toString());

      return request<WBClassificationAuditResponse>(`/api/v1/wb/classification-audit?${queryParams.toString()}`);
    },

    async getDashboardKPIs(
      dateFrom: string,
      dateTo: string,
      accountId?: number,
      deliveryType?: string
    ): Promise<DashboardKPIs> {
      const queryParams = new URLSearchParams();
      queryParams.append('date_from', dateFrom);
      queryParams.append('date_to', dateTo);
      if (accountId) queryParams.append('wb_account_id', accountId.toString());
      if (deliveryType) queryParams.append('delivery_type', deliveryType);

      return request<DashboardKPIs>(`/api/wb/dashboard?${queryParams.toString()}`);
    },

    async getSyncTasks(): Promise<SyncTask[]> {
      return request<SyncTask[]>('/api/wb/sync-tasks');
    },

    async getSyncTask(taskId: number): Promise<SyncTask> {
      return request<SyncTask>(`/api/wb/sync-tasks/${taskId}`);
    },
  },

  dashboard: {
    async getKpiSummary(data: {
      period: { from: string; to: string };
      compare?: 'previous_period';
      account_id?: number;
      delivery_type?: string;
    }): Promise<DashboardKpiSummaryV2> {
      return request<DashboardKpiSummaryV2>('/api/v1/dashboard/kpi-summary', {
        method: 'POST',
        body: JSON.stringify(data),
      });
    },

    async getProfitWaterfall(data: {
      period: { from: string; to: string };
      compare?: 'previous_period';
      account_id?: number;
      delivery_type?: string;
    }): Promise<DashboardProfitWaterfallV2> {
      return request<DashboardProfitWaterfallV2>('/api/v1/dashboard/profit-waterfall', {
        method: 'POST',
        body: JSON.stringify(data),
      });
    },

    async getExpenseStructure(data: {
      period: { from: string; to: string };
      compare?: 'previous_period';
      account_id?: number;
      delivery_type?: string;
    }): Promise<DashboardExpenseStructureV2> {
      return request<DashboardExpenseStructureV2>('/api/v1/dashboard/expense-structure', {
        method: 'POST',
        body: JSON.stringify(data),
      });
    },

    async getTopLeaks(data: {
      period: { from: string; to: string };
      account_id?: number;
      delivery_type?: string;
      dimension?: 'sku' | 'category';
      limit?: number;
      offset?: number;
      sort?: { field: 'gross_profit' | 'margin_pct' | 'drr_pct' | 'logistics_pct' | 'returns_pct' | 'revenue'; direction: 'asc' | 'desc' };
    }): Promise<DashboardTopLeaksV2> {
      return request<DashboardTopLeaksV2>('/api/v1/dashboard/top-leaks', {
        method: 'POST',
        body: JSON.stringify(data),
      });
    },

    async getAdsMiniPnl(data: {
      period: { from: string; to: string };
      account_id?: number;
      delivery_type?: string;
      bucket?: 'day' | 'week' | 'month';
    }): Promise<DashboardAdsMiniPnlV2> {
      return request<DashboardAdsMiniPnlV2>('/api/v1/dashboard/ads-mini-pnl', {
        method: 'POST',
        body: JSON.stringify(data),
      });
    },

    async getSalesDynamics(data: {
      period: { from: string; to: string };
      account_id?: number;
      delivery_type?: string;
      bucket?: 'day' | 'week' | 'month';
    }): Promise<DashboardSalesDynamicsV2> {
      return request<DashboardSalesDynamicsV2>('/api/v1/dashboard/sales-dynamics', {
        method: 'POST',
        body: JSON.stringify(data),
      });
    },
  },

  costPrices: {
    async getAll(): Promise<Array<{ sku: string; cost_price: number }>> {
      return request<Array<{ sku: string; cost_price: number }>>('/api/cost-prices/');
    },

    async uploadCSV(file: File): Promise<{ message: string; records_imported: number }> {
      const formData = new FormData();
      formData.append('file', file);

      // Используем fetch напрямую для FormData, но с credentials: 'include'
      const response = await fetch(`${API_BASE_URL}/api/cost-prices/upload-csv`, {
        method: 'POST',
        credentials: 'include', // Аутентификация через cookie
        body: formData,
      });

      if (!response.ok) {
        throw new Error('Ошибка загрузки файла');
      }

      return response.json();
    },

    async getLastUploadDate(): Promise<{ has_data: boolean; last_upload: string | null }> {
      return request<{ has_data: boolean; last_upload: string | null }>('/api/cost-prices/last-upload-date');
    },

    async recalculateSales(): Promise<{ message: string; updated_count: number; updated_sales: number }> {
      return request<{ message: string; updated_count: number; updated_sales: number }>('/api/cost-prices/recalculate-sales', {
        method: 'POST',
      });
    },
  },

  telegram: {
    async generateBindingCode(): Promise<{ code: string; expires_in: number; bot_username: string }> {
      return request<{ code: string; expires_in: number; bot_username: string }>('/api/telegram/generate-binding-code', {
        method: 'POST',
      });
    },

    async checkBindingCode(code: string): Promise<{ status: string; telegram_id?: string; valid?: boolean }> {
      return request<{ status: string; telegram_id?: string; valid?: boolean }>(`/api/telegram/check-binding-code/${code}`);
    },
  },

  notifications: {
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
  },

  users: {
    async getAll(skip = 0, limit = 100): Promise<{ users: User[]; total: number }> {
      return request<{ users: User[]; total: number }>(`/api/users/?skip=${skip}&limit=${limit}`);
    },

    async getById(userId: number): Promise<User> {
      return request<User>(`/api/users/${userId}`);
    },

    async create(data: { email: string; password: string; is_admin?: boolean }): Promise<User> {
      return request<User>('/api/users/', {
        method: 'POST',
        body: JSON.stringify(data),
      });
    },

    async updateGroup(userId: number, userGroup: UserGroup): Promise<User> {
      return request<User>(`/api/users/${userId}/group`, {
        method: 'PATCH',
        body: JSON.stringify({ user_group: userGroup }),
      });
    },

    async impersonate(userId: number): Promise<User> {
      try {
        return await request<User>(`/api/users/${userId}/impersonate`, {
          method: 'POST',
        });
      } catch (error) {
        if (error instanceof ApiError) {
          throw new ApiError(error.message, error.status, error.code ?? getImpersonationErrorCode(error.status, error.message));
        }

        throw error;
      }
    },

    async delete(userId: number): Promise<void> {
      return request<void>(`/api/users/${userId}`, {
        method: 'DELETE',
      });
    },

    async block(userId: number): Promise<User> {
      return request<User>(`/api/users/${userId}/block`, {
        method: 'PATCH',
      });
    },

    async unblock(userId: number): Promise<User> {
      return request<User>(`/api/users/${userId}/unblock`, {
        method: 'PATCH',
      });
    },

    async updatePassword(userId: number, newPassword: string): Promise<User> {
      return request<User>(`/api/users/${userId}/password`, {
        method: 'PATCH',
        body: JSON.stringify({ password: newPassword }),
      });
    },
  },

  adminDashboard: {
    async getSummary(): Promise<AdminDashboardResponse> {
      return request<AdminDashboardResponse>('/api/admin/dashboard/summary');
    },
  },

  settings: {
    async getKPIThresholds(): Promise<KPIThresholds> {
      return request<KPIThresholds>('/api/settings/kpi-thresholds');
    },

    async updateKPIThresholds(data: KPIThresholdsUpdate): Promise<KPIThresholds> {
      return request<KPIThresholds>('/api/settings/kpi-thresholds', {
        method: 'PUT',
        body: JSON.stringify(data),
      });
    },
  },
};
