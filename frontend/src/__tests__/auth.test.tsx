import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";
import { tokenStorage } from "@/services/api";
import { analyticsService } from "@/services/analyticsService";
import { authService } from "@/services/authService";
import { goalService } from "@/services/goalService";
import type { User } from "@/types/auth";

vi.mock("@/services/authService", () => ({
  authService: {
    register: vi.fn(),
    login: vi.fn(),
    getCurrentUser: vi.fn(),
  },
}));

vi.mock("@/services/goalService", () => ({
  goalService: {
    getGoals: vi.fn().mockResolvedValue({ items: [], total: 0 }),
    createGoal: vi.fn(),
    getGoalById: vi.fn(),
    updateGoal: vi.fn(),
    deleteGoal: vi.fn(),
  },
}));

vi.mock("@/services/analyticsService", () => ({
  analyticsService: {
    getOverview: vi.fn(),
    getProductivity: vi.fn(),
  },
}));

const mockUser: User = {
  id: "11111111-1111-1111-1111-111111111111",
  email: "alex@planova.dev",
  full_name: "Alex Student",
  timezone: "Asia/Kolkata",
  daily_max_minutes: 240,
  is_active: true,
  created_at: "2026-12-01T10:00:00Z",
};

function renderAt(path: string) {
  window.history.pushState({}, "", path);
  return render(<App />);
}

describe("Phase 5 Authentication & Foundation", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.clearAllMocks();
    vi.mocked(goalService.getGoals).mockResolvedValue({ items: [], total: 0 });
    vi.mocked(analyticsService.getOverview).mockResolvedValue({
      goals: { total: 0, not_started: 0, in_progress: 0, completed: 0, cancelled: 0 },
      milestones: { total: 0, active: 0, completed: 0, cancelled: 0, completion_percentage: 0 },
      tasks: {
        total: 0,
        active: 0,
        completed: 0,
        in_progress: 0,
        not_started: 0,
        cancelled: 0,
        overdue: 0,
        completion_percentage: 0,
      },
      overdue_tasks: [],
      today_sessions: [],
      schedule_adherence_percentage: 0,
      total_actual_minutes: 0,
      recent_progress_count: 0,
    });
  });

  it("validates login form fields before calling API", async () => {
    const user = userEvent.setup();
    renderAt("/login");

    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText(/please enter a valid email address/i)).toBeInTheDocument();
    expect(screen.getByText(/password is required/i)).toBeInTheDocument();
    expect(authService.login).not.toHaveBeenCalled();
  });

  it("validates registration form fields before calling API", async () => {
    const user = userEvent.setup();
    renderAt("/register");

    await user.type(screen.getByLabelText(/email address/i), "bad-email");
    await user.type(screen.getByLabelText(/password/i), "short");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(await screen.findByText(/full name is required/i)).toBeInTheDocument();
    expect(screen.getByText(/please enter a valid email address/i)).toBeInTheDocument();
    expect(screen.getByText(/password must be at least 8 characters/i)).toBeInTheDocument();
    expect(authService.register).not.toHaveBeenCalled();
  });

  it("logs in successfully and navigates to dashboard", async () => {
    const user = userEvent.setup();
    vi.mocked(authService.login).mockResolvedValueOnce({
      access_token: "jwt-token-123",
      token_type: "bearer",
    });
    vi.mocked(authService.getCurrentUser).mockResolvedValueOnce(mockUser);

    renderAt("/login");

    await user.type(screen.getByLabelText(/email address/i), "alex@planova.dev");
    await user.type(screen.getByLabelText(/password/i), "SecurePassword123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText(/welcome, alex student/i)).toBeInTheDocument();
    expect(tokenStorage.getToken()).toBe("jwt-token-123");
    expect(window.location.pathname).toBe("/dashboard");
  });

  it("displays an error when login fails", async () => {
    const user = userEvent.setup();
    vi.mocked(authService.login).mockRejectedValueOnce(new Error("Invalid email or password"));

    renderAt("/login");

    await user.type(screen.getByLabelText(/email address/i), "alex@planova.dev");
    await user.type(screen.getByLabelText(/password/i), "WrongPass!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/invalid email or password/i);
    expect(tokenStorage.getToken()).toBeNull();
    expect(window.location.pathname).toBe("/login");
  });

  it("redirects unauthenticated users from protected dashboard to login", async () => {
    renderAt("/dashboard");

    expect(await screen.findByRole("heading", { name: /sign in to your account/i })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/login");
  });

  it("renders dashboard for authenticated user", async () => {
    tokenStorage.setToken("valid-jwt-token");
    vi.mocked(authService.getCurrentUser).mockResolvedValueOnce(mockUser);

    renderAt("/dashboard");

    expect(await screen.findByText(/welcome, alex student/i)).toBeInTheDocument();
    expect(screen.getAllByText("alex@planova.dev").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Asia/Kolkata")).toBeInTheDocument();
    expect(screen.getByText("4h / day")).toBeInTheDocument();
  });

  it("logs out, clears token, and redirects to login", async () => {
    const user = userEvent.setup();
    tokenStorage.setToken("valid-jwt-token");
    vi.mocked(authService.getCurrentUser).mockResolvedValueOnce(mockUser);

    renderAt("/dashboard");
    await screen.findByText(/welcome, alex student/i);

    await user.click(screen.getByRole("button", { name: /sign out/i }));

    await waitFor(() => {
      expect(window.location.pathname).toBe("/login");
    });
    expect(tokenStorage.getToken()).toBeNull();
  });
});
