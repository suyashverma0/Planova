import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

import type { ApiErrorPayload } from "@/types/auth";

const TOKEN_STORAGE_KEY = "planova_access_token";

export const tokenStorage = {
  getToken(): string | null {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  },
  setToken(token: string): void {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  },
  clearToken(): void {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  },
};

let onUnauthorizedCallback: (() => void) | null = null;

export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorizedCallback = handler;
}

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api/v1",
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 15000,
});

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenStorage.getToken();
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorPayload>) => {
    if (error.response?.status === 401) {
      tokenStorage.clearToken();
      if (onUnauthorizedCallback) {
        onUnauthorizedCallback();
      }
    }
    return Promise.reject(error);
  }
);

export function getApiErrorMessage(error: unknown, fallback = "Something went wrong. Please try again."): string {
  if (axios.isAxiosError<ApiErrorPayload>(error)) {
    if (!error.response) {
      return "Unable to reach the server. Please check your connection and try again.";
    }
    const detail = error.response.data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const firstMsg = detail[0]?.msg;
      if (firstMsg) {
        return firstMsg;
      }
    }
    if (error.response.status >= 500) {
      return "Server error. Please try again in a moment.";
    }
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}
