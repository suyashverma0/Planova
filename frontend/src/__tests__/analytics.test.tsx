import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";
import { tokenStorage } from "@/services/api";
import { analyticsService } from "@/services/analyticsService";
import { authService } from "@/services/authService";
import { progressService } from "@/services/progressService";
import type { AnalyticsOverviewResponse, ProductivitySummaryResponse } from "@/types/analytics";
import type { User } from "@/types/auth";

if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

vi.mock("@/services/authService", () => ({
  authService: {
    register: vi.fn(),
    login: vi.fn(),
    getCurrentUser: vi.fn(),
  },
}));

vi.mock("@/services/analyticsService", () => ({
  analyticsService: {
    getOverview: vi.fn(),
    getProductivity: vi.fn(),
  },
}));

vi.mock("@/services/progressService", () => ({
  progressService: {
    recordProgress: vi.fn(),
    listProgress: vi.fn(),
  },
}));

const mockUser: User = {
  id: "11111111-1111-1111-1111-111111111111",
  email: "alex@planova.dev",
  full_name: "Alex Student",
  timezone: "UTC",
  daily_max_minutes: 240,
  is_active: true,
  created_at: "2026-12-01T10:00:00Z",
};

const overviewData: AnalyticsOverviewResponse = {
  goals: {
    total: 3,
    not_started: 1,
    in_progress: 1,
    completed: 1,
    cancelled: 0,
  },
  milestones: {
    total: 6,
    active: 5,
    completed: 3,
    cancelled: 1,
    completion_percentage: 60,
  },
  tasks: {
    total: 10,
    active: 8,
    completed: 4,
    in_progress: 2,
    not_started: 2,
    cancelled: 2,
    overdue: 1,
    completion_percentage: 50,
  },
  overdue_tasks: [
    {
      id: "task-overdue-1",
      goal_id: "goal-1",
      goal_title: "NIMCET Prep",
      title: "Revise Trigonometry Formulas",
      priority: "high",
      status: "in_progress",
      due_date: "2026-12-18",
      days_overdue: 3,
    },
  ],
  today_sessions: [
    {
      id: "sess-1",
      task_id: "task-2",
      task_title: "Practice Mock Set 1",
      task_priority: "high",
      start_datetime: "2026-12-21T09:00:00Z",
      end_datetime: "2026-12-21T10:00:00Z",
      status: "scheduled",
      is_locked: false,
    },
  ],
  schedule_adherence_percentage: 85.5,
  total_actual_minutes: 180,
  recent_progress_count: 4,
};

const productivity7d: ProductivitySummaryResponse = {
  days: 7,
  total_planned_minutes: 240,
  total_actual_minutes: 180,
  adherence_percentage: 75,
  series: [
    {
      date: "2026-12-20",
      planned_minutes: 120,
      actual_minutes: 90,
      completed_sessions: 1,
    },
    {
      date: "2026-12-21",
      planned_minutes: 120,
      actual_minutes: 90,
      completed_sessions: 1,
    },
  ],
};

const productivity30d: ProductivitySummaryResponse = {
  days: 30,
  total_planned_minutes: 600,
  total_actual_minutes: 510,
  adherence_percentage: 85,
  series: [
    {
      date: "2026-12-21",
      planned_minutes: 600,
      actual_minutes: 510,
      completed_sessions: 5,
    },
  ],
};

function renderAnalyticsPage() {
  tokenStorage.setToken("valid-jwt");
  vi.mocked(authService.getCurrentUser).mockResolvedValue(mockUser);
  window.history.pushState({}, "", "/analytics");
  return render(<App />);
}

describe("Phase 10 Step 4 Analytics & Adaptive UI", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.clearAllMocks();
  });

  it("renders analytics overview, adherence, overdue tasks, and productivity summary", async () => {
    const user = userEvent.setup();
    vi.mocked(analyticsService.getOverview).mockResolvedValue(overviewData);
    vi.mocked(analyticsService.getProductivity).mockImplementation(async (days = 7) =>
      days === 30 ? productivity30d : productivity7d,
    );
    vi.mocked(progressService.listProgress).mockResolvedValue({
      items: [
        {
          id: "prog-1",
          user_id: mockUser.id,
          task_id: "task-2",
          schedule_item_id: "sess-1",
          event_type: "completed",
          actual_minutes: 55,
          completion_percentage: 100,
          notes: "Finished full mock test",
          recorded_at: "2026-12-21T10:30:00Z",
          task_status: "completed",
        },
        {
          id: "prog-2",
          user_id: mockUser.id,
          task_id: "task-overdue-1",
          schedule_item_id: null,
          event_type: "partial",
          actual_minutes: 25,
          completion_percentage: 50,
          notes: "Reviewed half of formulas",
          recorded_at: "2026-12-21T08:00:00Z",
          task_status: "in_progress",
        },
      ],
      total: 2,
    });

    renderAnalyticsPage();

    expect(await screen.findByText(/progress & analytics/i)).toBeInTheDocument();
    expect(await screen.findByText("1 / 3")).toBeInTheDocument();
    expect(screen.getByText("60.0%")).toBeInTheDocument();
    expect(screen.getByText("50.0%")).toBeInTheDocument();
    expect(screen.getByText("85.5%")).toBeInTheDocument();
    expect(screen.getByText("3h")).toBeInTheDocument();

    expect(screen.getAllByText("Revise Trigonometry Formulas").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/3 days overdue/i)).toBeInTheDocument();
    expect(screen.getAllByText("Practice Mock Set 1").length).toBeGreaterThanOrEqual(1);

    expect(screen.getByText("240m")).toBeInTheDocument();
    expect(screen.getByText("180m")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /30 days/i }));
    expect(await screen.findByText("600m")).toBeInTheDocument();
    expect(screen.getByText("510m")).toBeInTheDocument();

    expect(screen.getByText(/progress history/i)).toBeInTheDocument();
    expect(screen.getByText("Finished full mock test")).toBeInTheDocument();
    expect(screen.getByText(/Actual: 55m/i)).toBeInTheDocument();
    expect(screen.getByText(/Completion: 100%/i)).toBeInTheDocument();
    expect(screen.getByText("Reviewed half of formulas")).toBeInTheDocument();
    expect(screen.getByText(/Actual: 25m/i)).toBeInTheDocument();
  });

  it("renders empty states when no overdue tasks, sessions, or productivity exist", async () => {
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
    vi.mocked(analyticsService.getProductivity).mockResolvedValue({
      days: 7,
      total_planned_minutes: 0,
      total_actual_minutes: 0,
      adherence_percentage: 0,
      series: [],
    });
    vi.mocked(progressService.listProgress).mockResolvedValue({
      items: [],
      total: 0,
    });

    renderAnalyticsPage();

    expect(await screen.findByText(/no overdue tasks/i)).toBeInTheDocument();
    expect(screen.getByText(/no sessions scheduled for today/i)).toBeInTheDocument();
    expect(
      screen.getByText(/no productivity activity recorded in the last 7 days/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/no progress events recorded yet/i),
    ).toBeInTheDocument();
  });

  it("renders error alert when analytics overview fails to load", async () => {
    vi.mocked(analyticsService.getOverview).mockRejectedValue(
      new Error("Analytics service unavailable"),
    );
    vi.mocked(analyticsService.getProductivity).mockResolvedValue(productivity7d);

    renderAnalyticsPage();

    expect(await screen.findByRole("alert", {}, { timeout: 3000 })).toHaveTextContent(
      /analytics service unavailable/i,
    );
  });
});
