import type { User, UserCreateRequest, UserGroup, UserListResponse } from '@/types/api-contract';

import { ApiError, request } from './client';

export type ImpersonationErrorCode =
  | 'missing_admin_session'
  | 'self_impersonation'
  | 'nested_impersonation'
  | 'inactive_target'
  | 'user_not_found';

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

export const usersApi = {
  async getAll(skip = 0, limit = 100): Promise<UserListResponse> {
    return request<UserListResponse>(`/api/users/?skip=${skip}&limit=${limit}`);
  },

  async getById(userId: number): Promise<User> {
    return request<User>(`/api/users/${userId}`);
  },

  async create(data: UserCreateRequest): Promise<User> {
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
};
