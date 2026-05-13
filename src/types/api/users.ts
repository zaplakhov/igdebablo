import type { User, UserGroup } from './auth';

export interface UserListResponse {
  users: User[];
  total: number;
}

export interface UserCreateRequest {
  email: string;
  password: string;
  is_admin?: boolean;
}

export interface UserGroupUpdateRequest {
  user_group: UserGroup;
}

export interface UserPasswordUpdateRequest {
  password: string;
}
