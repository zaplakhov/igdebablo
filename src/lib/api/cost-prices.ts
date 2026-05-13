import type {
  CostPriceLastUploadResponse,
  CostPriceRecalculateResponse,
  CostPriceRow,
  CostPriceUploadResponse,
} from '@/types/api-contract';

import { apiFetch, readJson, request } from './client';

export const costPricesApi = {
  async getAll(): Promise<CostPriceRow[]> {
    return request<CostPriceRow[]>('/api/cost-prices/');
  },

  async uploadCSV(file: File): Promise<CostPriceUploadResponse> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await apiFetch('/api/cost-prices/upload-csv', {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      throw new Error('Ошибка загрузки файла');
    }

    return readJson<CostPriceUploadResponse>(response);
  },

  async getLastUploadDate(): Promise<CostPriceLastUploadResponse> {
    return request<CostPriceLastUploadResponse>('/api/cost-prices/last-upload-date');
  },

  async recalculateSales(): Promise<CostPriceRecalculateResponse> {
    return request<CostPriceRecalculateResponse>('/api/cost-prices/recalculate-sales', {
      method: 'POST',
    });
  },
};
