export interface User {
  id: string;
  email: string;
  full_name: string;
  timezone: string;
  daily_max_minutes: number;
  is_active: boolean;
  created_at: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
  timezone: string;
  daily_max_minutes: number;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface ApiErrorPayload {
  detail?: string | Array<{ msg?: string; loc?: Array<string | number> }>;
  code?: string;
}
