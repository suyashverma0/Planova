import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { setUnauthorizedHandler, tokenStorage } from "@/services/api";
import { authService } from "@/services/authService";
import type { LoginRequest, RegisterRequest, User } from "@/types/auth";

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (payload: LoginRequest) => Promise<void>;
  register: (payload: RegisterRequest) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const CURRENT_USER_QUERY_KEY = ["auth", "currentUser"] as const;

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [hasToken, setHasToken] = useState<boolean>(() => Boolean(tokenStorage.getToken()));

  const logout = useCallback(() => {
    tokenStorage.clearToken();
    setHasToken(false);
    queryClient.removeQueries({ queryKey: CURRENT_USER_QUERY_KEY });
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    setUnauthorizedHandler(logout);
  }, [logout]);

  const { data: user, isLoading } = useQuery<User>({
    queryKey: CURRENT_USER_QUERY_KEY,
    queryFn: authService.getCurrentUser,
    enabled: hasToken,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });

  const login = useCallback(
    async (payload: LoginRequest) => {
      const tokenResponse = await authService.login(payload);
      tokenStorage.setToken(tokenResponse.access_token);
      setHasToken(true);
      const currentUser = await authService.getCurrentUser();
      queryClient.setQueryData(CURRENT_USER_QUERY_KEY, currentUser);
    },
    [queryClient]
  );

  const register = useCallback(
    async (payload: RegisterRequest) => {
      await authService.register(payload);
      await login({ email: payload.email, password: payload.password });
    },
    [login]
  );

  return (
    <AuthContext.Provider
      value={{
        user: user ?? null,
        isAuthenticated: Boolean(hasToken && user),
        isLoading: hasToken && isLoading,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
