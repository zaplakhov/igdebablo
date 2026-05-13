import type {
  SyncTask,
  WBAccount,
  WBAccountCreateResponse,
  WBClassificationAuditParams,
  WBClassificationAuditResponse,
} from '@/types/api-contract';

import { request } from './client';

export const wildberriesApi = {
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

  async getClassificationAudit(params: WBClassificationAuditParams): Promise<WBClassificationAuditResponse> {
    const queryParams = new URLSearchParams();
    const dateFrom = params.date_from || params.dateFrom;
    const dateTo = params.date_to || params.dateTo;
    const accountId = params.wb_account_id || params.accountId;

    if (dateFrom) queryParams.append('date_from', dateFrom);
    if (dateTo) queryParams.append('date_to', dateTo);
    if (accountId) queryParams.append('wb_account_id', accountId.toString());

    return request<WBClassificationAuditResponse>(`/api/v1/wb/classification-audit?${queryParams.toString()}`);
  },

  async getSyncTasks(): Promise<SyncTask[]> {
    return request<SyncTask[]>('/api/wb/sync-tasks');
  },

  async getSyncTask(taskId: number): Promise<SyncTask> {
    return request<SyncTask>(`/api/wb/sync-tasks/${taskId}`);
  },
};
