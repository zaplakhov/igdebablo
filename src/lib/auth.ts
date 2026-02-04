/**
 * Утилиты для работы с аутентификацией
 */
import { api } from './api';
import { useRouter } from 'next/navigation';

// С HttpOnly cookies мы не можем проверить токен на клиенте синхронно.
// Мы предполагаем, что пользователь авторизован, если не доказано обратное (401 от API).
// Реальная проверка происходит через checkAuth() который делает запрос /api/auth/me
export function isAuthenticated(): boolean {
  if (typeof window === 'undefined') return false;
  // Просто возвращаем true, чтобы не ломать логику рендеринга.
  // Если токена нет, запрос к API вернет 401 и пользователя перекинет на логин.
  return true;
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

