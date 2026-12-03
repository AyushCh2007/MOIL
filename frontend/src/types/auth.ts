export type UserRole =
  | 'viewer'
  | 'geologist'
  | 'planner'
  | 'operations_manager'
  | 'admin';

export interface UserProfile {
  username: string;
  name: string;
  full_name?: string;
  role: UserRole;
  email?: string;
  is_active?: boolean;
  assigned_mines?: string[];
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  role: string;
  expires_in: number;
  user: UserProfile;
}

export interface DemoAccount {
  username: string;
  role: UserRole;
  title: string;
  description: string;
  password: string;
}
