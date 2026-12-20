import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";
import { tokenStorage } from "@/services/api";
import { authService } from "@/services/authService";
import { goalService } from "@/services/goalService";
import { milestoneService } from "@/services/milestoneService";
import type { User } from "@/types/auth";
import type { Goal } from "@/types/goal";
import type { Milestone, MilestoneListResponse } from "@/types/milestone";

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
    getMilestones: vi.fn(),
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
  progress_percentage: 0,
  created_at: "2026-12-08T10:00:00Z",
  updated_at: "2026-12-08T10:00:00Z",
};

const sampleMilestone: Milestone = {
  id: "33333333-3333-3333-3333-333333333333",
  goal_id: sampleGoal.id,
  title: "Calculus Foundations",
  description: "Limits, derivatives, and integration",
  position: 0,
  status: "not_started",
  start_date: "2026-12-15",
  target_date: "2027-01-30",
  completed_at: null,
  created_at: "2026-12-08T10:00:00Z",
  updated_at: "2026-12-08T10:00:00Z",
};

function renderGoalDetails() {
  tokenStorage.setToken("valid-jwt-token");
  vi.mocked(authService.getCurrentUser).mockResolvedValue(mockUser);
  vi.mocked(goalService.getGoalById).mockResolvedValue(sampleGoal);
  window.history.pushState({}, "", `/goals/${sampleGoal.id}`);
  return render(<App />);
}

describe("Phase 7 Milestone Management", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.clearAllMocks();
  });

  it("renders empty milestone state", async () => {
    vi.mocked(milestoneService.getMilestones).mockResolvedValue({
      items: [],
      total: 0,
      active_count: 0,
      completed_count: 0,
      progress_percentage: 0,
    });

    renderGoalDetails();

    expect(await screen.findByText(/no milestones yet/i)).toBeInTheDocument();
    expect(screen.getByText(/0% \(0\/0 milestones\)/i)).toBeInTheDocument();
  });

  it("renders milestone list and API error state", async () => {
    vi.mocked(milestoneService.getMilestones).mockRejectedValue(
      new Error("Failed to fetch milestones")
    );

    renderGoalDetails();

    expect(await screen.findByRole("alert", {}, { timeout: 3000 })).toHaveTextContent(
      /failed to fetch milestones/i
    );
  });

  it("validates and creates a milestone", async () => {
    const user = userEvent.setup();
    let listState: MilestoneListResponse = {
      items: [],
      total: 0,
      active_count: 0,
      completed_count: 0,
      progress_percentage: 0,
    };

    vi.mocked(milestoneService.getMilestones).mockImplementation(async () => listState);
    vi.mocked(milestoneService.createMilestone).mockImplementation(async () => {
      listState = {
        items: [sampleMilestone],
        total: 1,
        active_count: 1,
        completed_count: 0,
        progress_percentage: 0,
      };
      return sampleMilestone;
    });

    renderGoalDetails();
    await screen.findByText(/no milestones yet/i);

    await user.click(screen.getByRole("button", { name: /add milestone/i }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: /add milestone/i }));

    expect(await screen.findByText(/milestone title is required/i)).toBeInTheDocument();
    expect(milestoneService.createMilestone).not.toHaveBeenCalled();

    await user.type(within(dialog).getByLabelText(/milestone title/i), "Calculus Foundations");
    await user.click(within(dialog).getByRole("button", { name: /add milestone/i }));

    expect(await screen.findByRole("heading", { name: "Calculus Foundations" })).toBeInTheDocument();
  });

  it("updates milestone status, edits title, updates progress, and deletes milestone", async () => {
    const user = userEvent.setup();
    let current = { ...sampleMilestone };
    let listState: MilestoneListResponse = {
      items: [current],
      total: 1,
      active_count: 1,
      completed_count: 0,
      progress_percentage: 0,
    };

    vi.mocked(milestoneService.getMilestones).mockImplementation(async () => listState);
    vi.mocked(milestoneService.updateMilestone).mockImplementation(async (_id, payload) => {
      current = { ...current, ...payload };
      const completedCount = current.status === "completed" ? 1 : 0;
      listState = {
        items: [current],
        total: 1,
        active_count: 1,
        completed_count: completedCount,
        progress_percentage: completedCount * 100,
      };
      return current;
    });
    vi.mocked(milestoneService.deleteMilestone).mockImplementation(async () => {
      listState = {
        items: [],
        total: 0,
        active_count: 0,
        completed_count: 0,
        progress_percentage: 0,
      };
    });

    renderGoalDetails();
    expect(await screen.findByRole("heading", { name: "Calculus Foundations" })).toBeInTheDocument();

    // Update status to completed -> progress becomes 100%
    await user.selectOptions(
      screen.getByLabelText(/change status for calculus foundations/i),
      "completed"
    );
    expect(await screen.findByText(/100% \(1\/1 milestones\)/i)).toBeInTheDocument();

    // Edit milestone title
    await user.click(screen.getByLabelText(/edit calculus foundations/i));
    const titleInput = screen.getByLabelText(/milestone title/i);
    await user.clear(titleInput);
    await user.type(titleInput, "Calculus & Vectors");
    await user.click(screen.getByRole("button", { name: /save milestone/i }));

    expect(await screen.findByRole("heading", { name: "Calculus & Vectors" })).toBeInTheDocument();

    // Delete milestone
    await user.click(screen.getByLabelText(/delete calculus & vectors/i));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /delete milestone/i }));

    await waitFor(() => {
      expect(screen.getByText(/no milestones yet/i)).toBeInTheDocument();
    });
  });
});
