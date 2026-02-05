/**
 * API клиент для взаимодействия с бэкендом
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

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
    throw new Error(error.detail || `HTTP error! status: ${response.status}`);
  }

  return response.json();
}

// Типы
export interface User {
  id: number;
  email: string;
  nickname: string | null;
  is_admin: boolean;
  is_active: boolean;
  telegram_id: string | null;
  tax_accounting: string | null;
  onboarding_completed: boolean;
  created_at: string;
  updated_at: string;
}

export interface WBAccount {
  id: number;
  user_id: number;
  seller_id: string | null;
  is_active: boolean;
  created_at: string;
  last_sync_at: string | null;
  is_fully_synced: boolean;
  first_sync_task_id: number | null;
}

export interface SalesData {
  id: number;
  nm_id: string;
  sku: string | null;
  sale_dt: string;
  price: number;
  quantity: number;
  commission: number;
  logistics: number;
  delivery_rub: number;
  storage_fee?: number;
  penalty?: number;
  acquiring_fee?: number;
  advertising?: number;
  cost_price: number | null;
  profit: number | null;
  roi: number | null;
  margin: number | null;
  category: string | null;
  brand: string | null;
  delivery_type: string | null;
  operation_type?: string;
  payment_reason?: string;
  document_type?: string;
  srid?: string;
  for_pay_amount?: number;
  cashback_commission_change?: number;
}

export interface DashboardKPIs {
  sales: number;
  revenue: number;
  cost: number;
  expenses: number;
  gross_profit: number;
  net_profit: number;
  returns: number;
  returns_percent: number;
  advertising?: number;
  returns_quantity?: number;
  ordered?: number;
  ordered_quantity?: number;
}

export interface UnitEconomics {
  sku?: string;
  category?: string;
  total_sales: number;
  total_revenue: number;
  total_cost: number;
  total_profit: number;
  avg_roi: number;
  avg_margin: number;
  items_count: number;
}

export interface SyncTask {
  id: number;
  wb_account_id: number;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  message: string | null;
  date_from: string | null;
  date_to: string | null;
  records_imported: number;
  total_records: number;
  error_message: string | null;
}

export interface WBAccountCreateResponse {
  account: WBAccount;
  sync_task_id: number;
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
      nickname?: string;
      password?: string;
      telegram_id?: string | null;
      tax_accounting?: string | null;
    }): Promise<User> {
      return request<User>('/api/auth/update-profile', {
        method: 'PATCH',
        body: JSON.stringify(data),
      });
    },

    async logout(): Promise<void> {
      await request('/api/auth/logout', { method: 'POST' });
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

    async getUnitEconomics(params: {
      date_from?: string;
      date_to?: string;
      group_by?: 'sku' | 'category';
      category?: string;
      sku?: string;
      dateFrom?: string;
      dateTo?: string;
      groupBy?: 'sku' | 'category';
      accountId?: number;
    }): Promise<UnitEconomics[]> {
      const queryParams = new URLSearchParams();
      const dateFrom = params.date_from || params.dateFrom;
      const dateTo = params.date_to || params.dateTo;
      const groupBy = params.group_by || params.groupBy;

      if (dateFrom) queryParams.append('date_from', dateFrom);
      if (dateTo) queryParams.append('date_to', dateTo);
      if (groupBy) queryParams.append('group_by', groupBy);
      if (params.category) queryParams.append('category', params.category);
      if (params.sku) queryParams.append('sku', params.sku);
      if (params.accountId) queryParams.append('wb_account_id', params.accountId.toString());

      return request<UnitEconomics[]>(`/api/wb/unit-economics?${queryParams.toString()}`);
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
      return request<{ status: string; telegram_id?: string; valid?: boolean }>('/api/telegram/bind-telegram', {
        method: 'POST',
        body: JSON.stringify({ code }),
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
};
