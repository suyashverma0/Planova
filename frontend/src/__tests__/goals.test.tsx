import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";
import { tokenStorage } from "@/services/api";
import { authService } from "@/services/authService";
import { goalService } from "@/services/goalService";
import type { User } from "@/types/auth";
import type { Goal } from "@/types/goal";

vi.mock("@/services/authService", () => ({
  authService: {
    register: vi.fn(),
    login: vi.fn(),
    getCurrentUser: vi.fn(),
  },
}));

vi.mock("@/services/goalService", () => ({
  goalService: {
    getGoals: vi.fn(),
    createGoal: vi.fn(),
    getGoalById: vi.fn(),
    updateGoal: vi.fn(),
    deleteGoal: vi.fn(),
  },
}));

vi.mock("@/services/milestoneService", () => ({
  milestoneService: {
    getMilestones: vi.fn().mockResolvedValue({
      items: [],
      total: 0,
      active_count: 0,
      completed_count: 0,
      progress_percentage: 0,
    }),
    createMilestone: vi.fn(),
    updateMilestone: vi.fn(),
    deleteMilestone: vi.fn(),
  },
}));

vi.mock("@/services/taskService", () => ({
  taskService: {
    getTasksByGoal: vi.fn().mockResolvedValue({
      items: [],
      total: 0,
      progress: { total_count: 0, active_count: 0, completed_count: 0, progress_percentage: 0 },
      milestone_progress: [],
    }),
    createTask: vi.fn(),
    getTaskById: vi.fn(),
    updateTask: vi.fn(),
    deleteTask: vi.fn(),
    addDependency: vi.fn(),
    removeDependency: vi.fn(),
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

const sampleGoal: Goal = {
  id: "22222222-2222-2222-2222-222222222222",
  user_id: mockUser.id,
  title: "Prepare for NIMCET",
  description: "Complete Math and Reasoning syllabus.",
  category: "academic",
  priority: "high",
  status: "in_progress",
  start_date: "2026-12-10",
  target_deadline: "2027-05-01",
  created_at: "2026-12-08T10:00:00Z",
  updated_at: "2026-12-08T10:00:00Z",
};

function renderAuthenticatedAt(path: string) {
  tokenStorage.setToken("valid-jwt-token");
  vi.mocked(authService.getCurrentUser).mockResolvedValue(mockUser);
  window.history.pushState({}, "", path);
  return render(<App />);
}

describe("Phase 6 Goal Management", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.clearAllMocks();
  });

  it("displays empty state when user has no goals", async () => {
    vi.mocked(goalService.getGoals).mockResolvedValue({ items: [], total: 0 });
    renderAuthenticatedAt("/goals");

    expect(await screen.findByText(/no goals yet/i)).toBeInTheDocument();
  });

  it("lists goals and passes search/status filters", async () => {
    const user = userEvent.setup();
    vi.mocked(goalService.getGoals).mockResolvedValue({ items: [sampleGoal], total: 1 });

    renderAuthenticatedAt("/goals");

    expect(await screen.findByText("Prepare for NIMCET")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/filter goals by status/i), "in_progress");
    await waitFor(() => {
      expect(goalService.getGoals).toHaveBeenCalledWith(
        expect.objectContaining({ status: "in_progress" })
      );
    });
  });

  it("validates create goal form and submits valid goal", async () => {
    const user = userEvent.setup();
    vi.mocked(goalService.createGoal).mockResolvedValue(sampleGoal);
    vi.mocked(goalService.getGoalById).mockResolvedValue(sampleGoal);

    renderAuthenticatedAt("/goals/new");

    await screen.findByRole("heading", { name: /create a new goal/i });
    await user.click(screen.getByRole("button", { name: /create goal/i }));

    expect(await screen.findByText(/goal title is required/i)).toBeInTheDocument();
    expect(goalService.createGoal).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText(/goal title/i), "Prepare for NIMCET");
    await user.type(screen.getByLabelText(/start date/i), "2027-06-01");
    await user.type(screen.getByLabelText(/target date/i), "2027-05-01");
    await user.click(screen.getByRole("button", { name: /create goal/i }));

    expect(await screen.findByText(/target date must be on or after the start date/i)).toBeInTheDocument();
    expect(goalService.createGoal).not.toHaveBeenCalled();

    await user.clear(screen.getByLabelText(/start date/i));
    await user.type(screen.getByLabelText(/start date/i), "2026-12-10");
    await user.click(screen.getByRole("button", { name: /create goal/i }));

    await waitFor(() => {
      expect(goalService.createGoal).toHaveBeenCalledWith(
        expect.objectContaining({ title: "Prepare for NIMCET" })
      );
    });
  });

  it("edits and deletes a goal from goal details page", async () => {
    const user = userEvent.setup();
    const updatedGoal: Goal = { ...sampleGoal, title: "Updated NIMCET Plan" };

    let currentGoal: Goal = sampleGoal;
    vi.mocked(goalService.getGoalById).mockImplementation(async () => currentGoal);
    vi.mocked(goalService.updateGoal).mockImplementation(async () => {
      currentGoal = updatedGoal;
      return updatedGoal;
    });
    vi.mocked(goalService.deleteGoal).mockResolvedValue(undefined);
    vi.mocked(goalService.getGoals).mockResolvedValue({ items: [], total: 0 });

    renderAuthenticatedAt(`/goals/${sampleGoal.id}`);

    expect(await screen.findByText("Prepare for NIMCET")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /edit/i }));
    const titleInput = screen.getByLabelText(/goal title/i);
    await user.clear(titleInput);
    await user.type(titleInput, "Updated NIMCET Plan");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    expect(await screen.findByText("Updated NIMCET Plan")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /delete/i }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /delete goal/i }));

    await waitFor(() => {
      expect(goalService.deleteGoal).toHaveBeenCalledWith(sampleGoal.id);
    });
  });
});
