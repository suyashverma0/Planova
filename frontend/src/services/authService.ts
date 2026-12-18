import { apiClient } from "@/services/api";
import type { LoginRequest, RegisterRequest, TokenResponse, User } from "@/types/auth";

export const authService = {
  async register(payload: RegisterRequest): Promise<User> {
    const { data } = await apiClient.post<User>("/auth/register", payload);
    return data;
  },

  async login(payload: LoginRequest): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>("/auth/login", payload);
    return data;
  },

  async getCurrentUser(): Promise<User> {
    const { data } = await apiClient.get<User>("/users/me");
    return data;
  },
};
