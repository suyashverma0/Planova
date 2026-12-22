import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";
import { tokenStorage } from "@/services/api";
import { authService } from "@/services/authService";
import { goalService } from "@/services/goalService";
import { milestoneService } from "@/services/milestoneService";
import { progressService } from "@/services/progressService";
import { taskService } from "@/services/taskService";
import type { User } from "@/types/auth";
import type { Goal } from "@/types/goal";
import type { Milestone } from "@/types/milestone";
import type { Task, TaskListResponse } from "@/types/task";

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

vi.mock("@/services/progressService", () => ({
  progressService: {
    recordProgress: vi.fn(),
    listProgress: vi.fn(),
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

const sampleGoal: Goal = {
  id: "22222222-2222-2222-2222-222222222222",
  user_id: mockUser.id,
  title: "Prepare for NIMCET",
  description: "Complete Math syllabus",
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
  description: "Limits and Derivatives",
  position: 0,
  status: "in_progress",
  start_date: "2026-12-15",
  target_date: "2027-02-01",
  completed_at: null,
  created_at: "2026-12-08T10:00:00Z",
  updated_at: "2026-12-08T10:00:00Z",
};

const taskA: Task = {
  id: "44444444-4444-4444-4444-444444444444",
  goal_id: sampleGoal.id,
  milestone_id: sampleMilestone.id,
  title: "Read Limits Chapter",
  description: "Textbook chapter 1",
  estimated_minutes: 60,
  priority: 4,
  position: 0,
  status: "not_started",
  start_date: "2026-12-16",
  due_date: "2026-12-20",
  completed_at: null,
  created_at: "2026-12-21T10:00:00Z",
  updated_at: "2026-12-21T10:00:00Z",
  predecessor_ids: [],
  successor_ids: [],
  is_blocked: false,
};

const taskB: Task = {
  ...taskA,
  id: "55555555-5555-5555-5555-555555555555",
  milestone_id: null,
  title: "Solve Limits Practice Set",
  priority: 5,
  position: 1,
  predecessor_ids: [taskA.id],
  is_blocked: true,
};

function renderGoalDetails() {
  tokenStorage.setToken("valid-jwt-token");
  vi.mocked(authService.getCurrentUser).mockResolvedValue(mockUser);
  vi.mocked(goalService.getGoalById).mockResolvedValue(sampleGoal);
  vi.mocked(milestoneService.getMilestones).mockResolvedValue({
    items: [sampleMilestone],
    total: 1,
    active_count: 1,
    completed_count: 0,
    progress_percentage: 0,
  });
  window.history.pushState({}, "", `/goals/${sampleGoal.id}`);
  return render(<App />);
}

describe("Phase 8C Frontend Task Management & Dependencies", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.clearAllMocks();
  });

  it("renders empty task state", async () => {
    vi.mocked(taskService.getTasksByGoal).mockResolvedValue({
      items: [],
      total: 0,
      progress: { total_count: 0, active_count: 0, completed_count: 0, progress_percentage: 0 },
      milestone_progress: [],
    });

    renderGoalDetails();
    expect(await screen.findByText(/no tasks yet/i, {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByText(/0% \(0\/0 tasks\)/i)).toBeInTheDocument();
  });

  it("renders API error state when loading tasks fails", async () => {
    vi.mocked(taskService.getTasksByGoal).mockRejectedValue(
      new Error("Failed to fetch tasks")
    );

    renderGoalDetails();
    expect(await screen.findByRole("alert", {}, { timeout: 3000 })).toHaveTextContent(
      /failed to fetch tasks/i
    );
  });

  it("validates and creates an unassigned task", async () => {
    const user = userEvent.setup();
    let listState: TaskListResponse = {
      items: [],
      total: 0,
      progress: { total_count: 0, active_count: 0, completed_count: 0, progress_percentage: 0 },
      milestone_progress: [],
    };

    vi.mocked(taskService.getTasksByGoal).mockImplementation(async () => listState);
    vi.mocked(taskService.createTask).mockImplementation(async () => {
      listState = {
        items: [{ ...taskB, is_blocked: false, predecessor_ids: [] }],
        total: 1,
        progress: { total_count: 1, active_count: 1, completed_count: 0, progress_percentage: 0 },
        milestone_progress: [],
      };
      return listState.items[0];
    });

    renderGoalDetails();
    await screen.findByText(/no tasks yet/i);

    await user.click(screen.getByRole("button", { name: /add task/i }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: /add task/i }));

    expect(await screen.findByText(/task title is required/i)).toBeInTheDocument();
    expect(taskService.createTask).not.toHaveBeenCalled();

    await user.type(within(dialog).getByLabelText(/task title/i), "Solve Limits Practice Set");
    await user.click(within(dialog).getByRole("button", { name: /add task/i }));

    expect(await screen.findByText("Solve Limits Practice Set")).toBeInTheDocument();
    expect(taskService.createTask).toHaveBeenCalledWith(
      sampleGoal.id,
      expect.objectContaining({ title: "Solve Limits Practice Set", milestone_id: null })
    );
  });

  it("shows blocked indicator, surfaces 409 error, manages dependencies, edits, and deletes", async () => {
    const user = userEvent.setup();
    let currentA = { ...taskA };
    let currentB = { ...taskB };

    const buildResponse = (): TaskListResponse => {
      const items = [currentA, currentB];
      const completed = items.filter((t) => t.status === "completed").length;
      return {
        items,
        total: items.length,
        progress: {
          total_count: items.length,
          active_count: items.length,
          completed_count: completed,
          progress_percentage: Math.round((completed / items.length) * 100),
        },
        milestone_progress: [],
      };
    };

    vi.mocked(taskService.getTasksByGoal).mockImplementation(async () => buildResponse());
    vi.mocked(taskService.updateTask).mockImplementation(async (taskId, payload) => {
      if (taskId === currentB.id && payload.status === "completed" && currentB.is_blocked) {
        throw new Error("Cannot complete task while predecessors are incomplete");
      }
      if (taskId === currentA.id) {
        currentA = { ...currentA, ...payload };
        if (currentA.status === "completed") {
          currentB = { ...currentB, is_blocked: false };
        }
        return currentA;
      }
      currentB = { ...currentB, ...payload };
      return currentB;
    });
    vi.mocked(taskService.removeDependency).mockImplementation(async () => {
      currentB = { ...currentB, predecessor_ids: [], is_blocked: false };
    });
    vi.mocked(taskService.addDependency).mockImplementation(async () => {
      currentB = { ...currentB, predecessor_ids: [currentA.id], is_blocked: true };
      return currentB;
    });
    vi.mocked(taskService.deleteTask).mockResolvedValue(undefined);

    renderGoalDetails();

    expect(await screen.findByText("Read Limits Chapter")).toBeInTheDocument();
    expect(screen.getByText("Solve Limits Practice Set")).toBeInTheDocument();
    expect(screen.getByText("Blocked")).toBeInTheDocument();
    expect(screen.getByText("Unassigned")).toBeInTheDocument();

    // Attempting to complete blocked Task B surfaces error alert
    await user.selectOptions(
      screen.getByLabelText(/change status for task solve limits practice set/i),
      "completed"
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /cannot complete task while predecessors are incomplete/i
    );

    // Complete Task A -> progress becomes 50% (1/2)
    await user.selectOptions(
      screen.getByLabelText(/change status for task read limits chapter/i),
      "completed"
    );
    expect(await screen.findByText(/50% \(1\/2 tasks\)/i)).toBeInTheDocument();

    // Manage dependencies: remove existing prerequisite then re-add
    await user.click(screen.getByLabelText(/dependencies for solve limits practice set/i));
    const depDialog = await screen.findByRole("dialog");
    await user.click(within(depDialog).getByLabelText(/remove dependency read limits chapter/i));
    await waitFor(() => {
      expect(within(depDialog).getByText(/no prerequisites assigned/i)).toBeInTheDocument();
    });
    await user.selectOptions(within(depDialog).getByLabelText(/add prerequisite/i), taskA.id);
    await user.click(within(depDialog).getByRole("button", { name: /^add$/i }));
    expect(await within(depDialog).findByText("Read Limits Chapter")).toBeInTheDocument();
    await user.click(within(depDialog).getByLabelText(/close modal/i));

    // Edit Task B
    await user.click(screen.getByLabelText(/edit task solve limits practice set/i));
    const editDialog = await screen.findByRole("dialog");
    const titleInput = within(editDialog).getByLabelText(/task title/i);
    await user.clear(titleInput);
    await user.type(titleInput, "Solve 50 Limits Problems");
    await user.click(within(editDialog).getByRole("button", { name: /save task/i }));
    expect(await screen.findByText("Solve 50 Limits Problems")).toBeInTheDocument();

    // Delete Task B
    await user.click(screen.getByLabelText(/delete task solve 50 limits problems/i));
    const delDialog = await screen.findByRole("dialog");
    await user.click(within(delDialog).getByRole("button", { name: /delete task/i }));
    await waitFor(() => {
      expect(taskService.deleteTask).toHaveBeenCalledWith(taskB.id);
    });
  });

  it("logs completed and partial progress and surfaces 409 blocked errors", async () => {
    const user = userEvent.setup();
    vi.mocked(goalService.getGoalById).mockResolvedValue(sampleGoal);
    vi.mocked(milestoneService.getMilestones).mockResolvedValue({
      items: [sampleMilestone],
      total: 1,
      active_count: 1,
      completed_count: 0,
      progress_percentage: 0,
    });
    vi.mocked(taskService.getTasksByGoal).mockResolvedValue({
      items: [taskA, taskB],
      total: 2,
      progress: {
        total_count: 2,
        active_count: 2,
        completed_count: 0,
        progress_percentage: 0,
      },
      milestone_progress: [],
    });

    // 1. Blocked task completion returns 409 error in ProgressLogModal
    vi.mocked(progressService.recordProgress).mockRejectedValueOnce({
      isAxiosError: true,
      response: {
        status: 409,
        data: { detail: "Cannot complete task while predecessors are incomplete" },
      },
    });

    renderGoalDetails();
    expect(await screen.findByText("Solve Limits Practice Set")).toBeInTheDocument();

    await user.click(screen.getByLabelText(/log progress for solve limits practice set/i));
    const blockedDialog = await screen.findByRole("dialog");
    await user.click(within(blockedDialog).getByRole("button", { name: /record progress/i }));

    expect(await within(blockedDialog).findByRole("alert")).toHaveTextContent(
      /cannot complete task while predecessors are incomplete/i,
    );
    await user.click(within(blockedDialog).getByLabelText(/close progress modal/i));

    // 2. Partial progress on Task A succeeds
    vi.mocked(progressService.recordProgress).mockResolvedValueOnce({
      id: "prog-partial-1",
      user_id: mockUser.id,
      task_id: taskA.id,
      schedule_item_id: null,
      event_type: "partial",
      actual_minutes: 20,
      completion_percentage: 50,
      notes: "Read sections 1 and 2",
      recorded_at: "2026-12-21T10:00:00Z",
      task_status: "in_progress",
    });

    await user.click(screen.getByLabelText(/log progress for read limits chapter/i));
    const partialDialog = await screen.findByRole("dialog");
    await user.selectOptions(within(partialDialog).getByLabelText(/progress outcome/i), "partial");
    const minutesInput = within(partialDialog).getByLabelText(/actual minutes spent/i);
    await user.clear(minutesInput);
    await user.type(minutesInput, "20");
    await user.type(within(partialDialog).getByLabelText(/notes/i), "Read sections 1 and 2");
    await user.click(within(partialDialog).getByRole("button", { name: /record progress/i }));

    await waitFor(() => {
      expect(progressService.recordProgress).toHaveBeenCalledWith({
        task_id: taskA.id,
        schedule_item_id: undefined,
        event_type: "partial",
        actual_minutes: 20,
        completion_percentage: 50,
        notes: "Read sections 1 and 2",
      });
    });
    expect(await screen.findByText(/progress recorded \(partial, 20m\)/i)).toBeInTheDocument();

    // 3. Completed progress on Task A succeeds
    vi.mocked(progressService.recordProgress).mockResolvedValueOnce({
      id: "prog-complete-1",
      user_id: mockUser.id,
      task_id: taskA.id,
      schedule_item_id: null,
      event_type: "completed",
      actual_minutes: 35,
      completion_percentage: 100,
      notes: "Finished all exercises",
      recorded_at: "2026-12-21T11:00:00Z",
      task_status: "completed",
    });

    await user.click(screen.getByLabelText(/log progress for read limits chapter/i));
    const completeDialog = await screen.findByRole("dialog");
    const completeMinutes = within(completeDialog).getByLabelText(/actual minutes spent/i);
    await user.clear(completeMinutes);
    await user.type(completeMinutes, "35");
    await user.type(within(completeDialog).getByLabelText(/notes/i), "Finished all exercises");
    await user.click(within(completeDialog).getByRole("button", { name: /record progress/i }));

    expect(await screen.findByText(/progress recorded \(completed, 35m\)/i)).toBeInTheDocument();
  });
});
