import type { AuthLogoutResponse, LoginResponse, ProfileUpdateRequest, User } from '@/types/api-contract';

import { apiFetch, request } from './client';

export const authApi = {
  async login(email: string, password: string): Promise<LoginResponse> {
    const formData = new URLSearchParams();
    formData.append('username', email);
    formData.append('password', password);

    const response = await apiFetch('/api/auth/login', {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      throw new Error('Неверный email или пароль');
    }

    return response.json();
  },

  async register(email: string, password: string): Promise<User> {
    return request<User>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },

  async getMe(): Promise<User> {
    return request<User>('/api/auth/me');
  },

  async updateProfile(data: ProfileUpdateRequest): Promise<User> {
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
};
