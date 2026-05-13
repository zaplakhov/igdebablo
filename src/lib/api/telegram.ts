import type { TelegramBindingCodeResponse, TelegramBindingStatusResponse } from '@/types/api-contract';

import { request } from './client';

export const telegramApi = {
  async generateBindingCode(): Promise<TelegramBindingCodeResponse> {
    return request<TelegramBindingCodeResponse>('/api/telegram/generate-binding-code', {
      method: 'POST',
    });
  },

  async checkBindingCode(code: string): Promise<TelegramBindingStatusResponse> {
    return request<TelegramBindingStatusResponse>(`/api/telegram/check-binding-code/${code}`);
  },
};
