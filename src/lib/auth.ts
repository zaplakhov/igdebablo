/**
 * Утилиты для работы с аутентификацией
 */
import { api } from './api';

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
  } catch {
    // HttpOnly cookie очищается бэкендом при logout или auth error response.
    // На клиенте достаточно вернуть false и дать роуту отправить пользователя на вход.
    return false;
  }
}
