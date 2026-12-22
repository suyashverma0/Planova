import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";
import { tokenStorage } from "@/services/api";
import { aiPlannerService } from "@/services/aiPlannerService";
import { authService } from "@/services/authService";
import { goalService } from "@/services/goalService";
import { milestoneService } from "@/services/milestoneService";
import { taskService } from "@/services/taskService";
import type { GoalApproveResponse, GoalParseResponse } from "@/types/aiPlanner";
import type { User } from "@/types/auth";

vi.mock("@/services/authService", () => ({
  authService: {
    register: vi.fn(),
    login: vi.fn(),
    getCurrentUser: vi.fn(),
  },
}));

vi.mock("@/services/aiPlannerService", () => ({
  aiPlannerService: {
    parseGoal: vi.fn(),
    approvePlan: vi.fn(),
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
    getTasksByGoal: vi.fn(),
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

const parsedDraft: GoalParseResponse = {
  status: "needs_clarification",
  missing_info: ["Confirm your preferred weekly rest day."],
  warnings: [],
  model: "llama3.2:latest",
  goal: {
    title: "Data Analyst Career Prep",
    description: "Learn SQL, Excel, Power BI and Python",
    category: "career",
    priority: "high",
    start_date: "2026-12-22",
    target_deadline: "2027-03-22",
  },
  milestones: [
    {
      client_id: "m1",
      title: "SQL & Excel Foundations",
      description: "Core querying and spreadsheets",
      position: 0,
      start_date: "2026-12-22",
      target_date: "2027-01-31",
    },
  ],
  tasks: [
    {
      client_id: "t1",
      milestone_client_id: "m1",
      title: "Practice SQL Joins",
      description: "Solve 30 join queries",
      estimated_minutes: 90,
      priority: 4,
      position: 0,
      start_date: "2026-12-22",
      due_date: "2027-01-10",
      depends_on_client_ids: [],
    },
  ],
};

function renderAiPlanner() {
  tokenStorage.setToken("valid-jwt");
  vi.mocked(authService.getCurrentUser).mockResolvedValue(mockUser);
  window.history.pushState({}, "", "/ai-planner");
  return render(<App />);
}

describe("Phase 11 Step 3 AI Planner UI", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.clearAllMocks();
  });

  it("validates prompt length and handles Ollama timeout and unavailable errors", async () => {
    const user = userEvent.setup();
    renderAiPlanner();

    const promptBox = await screen.findByLabelText(/goal description/i);
    await user.type(promptBox, "Short");
    await user.click(screen.getByRole("button", { name: /generate plan/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/at least 10 characters/i);
    expect(aiPlannerService.parseGoal).not.toHaveBeenCalled();

    await user.clear(promptBox);
    await user.type(
      promptBox,
      "I want to prepare for a Data Analyst job in 3 months studying 3 hours daily.",
    );

    vi.mocked(aiPlannerService.parseGoal).mockRejectedValueOnce({
      isAxiosError: true,
      response: {
        status: 504,
        data: { detail: "Local Ollama service timed out while generating the goal plan." },
      },
    });
    await user.click(screen.getByRole("button", { name: /generate plan/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/timed out/i);

    vi.mocked(aiPlannerService.parseGoal).mockRejectedValueOnce({
      isAxiosError: true,
      response: {
        status: 503,
        data: { detail: "Local Ollama service is unavailable. Ensure Ollama is running." },
      },
    });
    await user.click(screen.getByRole("button", { name: /generate plan/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/unavailable/i);
  });

  it("parses prompt, allows editing draft, prevents duplicate approve, and navigates on success", async () => {
    const user = userEvent.setup();
    vi.mocked(aiPlannerService.parseGoal).mockResolvedValue(parsedDraft);

    const savedGoalId = "99999999-9999-9999-9999-999999999999";
    const approvedResponse: GoalApproveResponse = {
      goal: {
        id: savedGoalId,
        user_id: mockUser.id,
        title: "Data Analyst Career Prep (Edited)",
        description: "Learn SQL, Excel, Power BI and Python",
        category: "career",
        priority: "high",
        status: "not_started",
        start_date: "2026-12-22",
        target_deadline: "2027-03-22",
        created_at: "2026-12-22T00:00:00Z",
        updated_at: "2026-12-22T00:00:00Z",
      },
      milestones: [],
      tasks: [],
      dependency_count: 0,
      duplicate_prevented: false,
    };

    let resolveApprove!: (value: GoalApproveResponse) => void;
    vi.mocked(aiPlannerService.approvePlan).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveApprove = resolve;
        }),
    );

    vi.mocked(goalService.getGoalById).mockResolvedValue(approvedResponse.goal);
    vi.mocked(milestoneService.getMilestones).mockResolvedValue({
      items: [],
      total: 0,
      active_count: 0,
      completed_count: 0,
      progress_percentage: 0,
    });
    vi.mocked(taskService.getTasksByGoal).mockResolvedValue({
      items: [],
      total: 0,
      progress: {
        total_count: 0,
        active_count: 0,
        completed_count: 0,
        progress_percentage: 0,
      },
      milestone_progress: [],
    });

    renderAiPlanner();

    await user.click(await screen.findByRole("button", { name: /example 1/i }));
    await user.click(screen.getByRole("button", { name: /generate plan/i }));

    expect(await screen.findByText(/ai draft — not saved yet/i)).toBeInTheDocument();
    expect(screen.getByText(/confirm your preferred weekly rest day/i)).toBeInTheDocument();

    // Edit goal title & task title, and add a new milestone
    const goalTitleInput = screen.getByLabelText(/goal title/i);
    await user.clear(goalTitleInput);
    await user.type(goalTitleInput, "Data Analyst Career Prep (Edited)");

    const taskTitleInput = screen.getByLabelText(/task title/i);
    await user.clear(taskTitleInput);
    await user.type(taskTitleInput, "Master SQL Window Functions");

    await user.click(screen.getByRole("button", { name: /add milestone/i }));
    expect(screen.getByText(/2\. milestones \(2\)/i)).toBeInTheDocument();

    // Click Approve Plan twice rapidly -> only 1 API call with Idempotency-Key
    const approveBtn = screen.getByRole("button", { name: /approve plan/i });
    await user.click(approveBtn);
    await user.click(approveBtn);

    expect(aiPlannerService.approvePlan).toHaveBeenCalledTimes(1);
    const [submittedPayload, submittedKey] = vi.mocked(aiPlannerService.approvePlan).mock.calls[0];
    expect(submittedPayload.goal.title).toBe("Data Analyst Career Prep (Edited)");
    expect(submittedPayload.tasks[0].title).toBe("Master SQL Window Functions");
    expect(submittedPayload.milestones).toHaveLength(2);
    expect(submittedKey).toBeTruthy();

    resolveApprove(approvedResponse);

    await waitFor(() => {
      expect(window.location.pathname).toBe(`/goals/${savedGoalId}`);
    });
    expect(await screen.findByText("Data Analyst Career Prep (Edited)")).toBeInTheDocument();
  });

  it("surfaces approval API error without navigating away", async () => {
    const user = userEvent.setup();
    vi.mocked(aiPlannerService.parseGoal).mockResolvedValue(parsedDraft);
    vi.mocked(aiPlannerService.approvePlan).mockRejectedValue({
      isAxiosError: true,
      response: {
        status: 409,
        data: { detail: "Task dependencies contain a circular dependency cycle" },
      },
    });

    renderAiPlanner();

    await user.click(await screen.findByRole("button", { name: /example 1/i }));
    await user.click(screen.getByRole("button", { name: /generate plan/i }));
    await screen.findByText(/ai draft — not saved yet/i);

    await user.click(screen.getByRole("button", { name: /approve plan/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/circular dependency cycle/i);
    expect(window.location.pathname).toBe("/ai-planner");
  });
});
