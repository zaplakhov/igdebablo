export type UserGroup = 'admin' | 'moderator' | 'subscription' | 'free';

export interface User {
  id: number;
  email: string;
  nickname: string | null;
  telegram_id: string | null;
  telegram_connected: boolean;
  tax_accounting: string | null;
  is_active: boolean;
  is_admin: boolean;
  user_group: UserGroup;
  is_superadmin: boolean;
  can_manage_users: boolean;
  can_change_user_groups: boolean;
  is_impersonating: boolean;
  impersonator_user_id: number | null;
  impersonator_email: string | null;
  can_return_to_impersonator: boolean;
  onboarding_completed: boolean;
  created_at: string;
}

export interface LoginResponse {
  message: string;
  user_id: number;
}

export interface ProfileUpdateRequest {
  email?: string;
  nickname?: string;
  password?: string;
  telegram_id?: string | null;
  tax_accounting?: string | null;
}

export type AuthLogoutMode = 'logged_out' | 'restored_admin';

export interface AuthLogoutResponse {
  mode: AuthLogoutMode;
  user: User | null;
  message: string;
}
