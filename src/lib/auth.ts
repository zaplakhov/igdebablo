/**
 * Утилиты для работы с аутентификацией
 */
import { api, getToken } from './api';
import { useRouter } from 'next/navigation';

export function isAuthenticated(): boolean {
  return getToken() !== null;
}

export function requireAuth(): boolean {
  if (typeof window === 'undefined') return false;
  
  if (!isAuthenticated()) {
    window.location.href = '/';
    return false;
  }
  return true;
}

export async function checkAuth(): Promise<boolean> {
  if (!isAuthenticated()) {
    return false;
  }

  try {
    await api.auth.getMe();
    return true;
  } catch (error: any) {
    // Удаляем токен только если это ошибка 401 (Unauthorized)
    // Для других ошибок (сеть, сервер и т.д.) не удаляем токен
    if (error?.message?.includes('401') || error?.message?.includes('Unauthorized')) {
      if (typeof window !== 'undefined') {
        localStorage.removeItem('token');
      }
    }
    return false;
  }
}

