import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";
import { tokenStorage } from "@/services/api";
import { authService } from "@/services/authService";
import { availabilityService } from "@/services/availabilityService";
import { progressService } from "@/services/progressService";
import { scheduleService } from "@/services/scheduleService";
import type { User } from "@/types/auth";
import type { Availability, ScheduleResponse } from "@/types/schedule";

vi.mock("@/services/authService", () => ({
  authService: {
    register: vi.fn(),
    login: vi.fn(),
    getCurrentUser: vi.fn(),
  },
}));

vi.mock("@/services/availabilityService", () => ({
  availabilityService: {
    getAvailabilities: vi.fn(),
    createAvailability: vi.fn(),
    deleteAvailability: vi.fn(),
  },
}));

vi.mock("@/services/scheduleService", () => ({
  scheduleService: {
    getActiveSchedule: vi.fn(),
    generateSchedule: vi.fn(),
    adaptSchedule: vi.fn(),
    getScheduleVersions: vi.fn().mockResolvedValue({
      items: [],
      total: 0,
      active_version_id: null,
    }),
    updateScheduleItem: vi.fn(),
  },
}));

vi.mock("@/services/progressService", () => ({
  progressService: {
    recordProgress: vi.fn(),
    listProgress: vi.fn().mockResolvedValue({ items: [], total: 0 }),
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

const sampleSlot: Availability = {
  id: "avail-1",
  user_id: mockUser.id,
  day_of_week: 0,
  specific_date: null,
  start_time: "09:00:00",
  end_time: "12:00:00",
  is_recurring: true,
  is_blocked: false,
  label: "Morning Study",
  created_at: "2026-12-21T10:00:00Z",
  updated_at: "2026-12-21T10:00:00Z",
};

const generatedSchedule: ScheduleResponse = {
  schedule_id: "sched-1",
  title: "Primary Schedule",
  active_version: {
    id: "ver-1",
    schedule_id: "sched-1",
    version_number: 1,
    trigger_reason: "manual_generate",
    change_summary: "Scheduled 1 task(s) across 14 day(s)",
    diff_payload: { scheduled_count: 1, unscheduled_count: 0 },
    created_at: "2026-12-21T10:00:00Z",
  },
  items: [
    {
      id: "item-1",
      schedule_id: "sched-1",
      version_id: "ver-1",
      task_id: "task-1",
      task_title: "Solve Calculus Problems",
      task_priority: 5,
      task_status: "not_started",
      start_datetime: "2026-12-21T09:00:00Z",
      end_datetime: "2026-12-21T10:00:00Z",
      status: "scheduled",
      is_locked: false,
    },
  ],
  unscheduled: [
    {
      task_id: "task-2",
      title: "Extra Long Mock",
      reason: "Task duration (300m) exceeds daily limit (240m)",
    },
  ],
  solver_status: "optimal",
};

function renderSchedulePage() {
  tokenStorage.setToken("valid-jwt-token");
  vi.mocked(authService.getCurrentUser).mockResolvedValue(mockUser);
  window.history.pushState({}, "", "/schedule");
  return render(<App />);
}

describe("Phase 9 Frontend Schedule & Availability", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.clearAllMocks();
    vi.mocked(scheduleService.getScheduleVersions).mockResolvedValue({
      items: [],
      total: 0,
      active_version_id: null,
    });
  });

  it("renders empty schedule and availability states", async () => {
    vi.mocked(scheduleService.getActiveSchedule).mockResolvedValue({
      schedule_id: null,
      title: "Primary Schedule",
      active_version: null,
      items: [],
      unscheduled: [],
      solver_status: "empty",
    });
    vi.mocked(availabilityService.getAvailabilities).mockResolvedValue({
      items: [],
      total: 0,
    });

    renderSchedulePage();

    expect(
      await screen.findByText(/no scheduled sessions yet/i, {}, { timeout: 3000 })
    ).toBeInTheDocument();
    expect(screen.getByText(/no availability windows defined yet/i)).toBeInTheDocument();
  });

  it("creates and deletes an availability slot", async () => {
    const user = userEvent.setup();
    let slots: Availability[] = [];

    vi.mocked(scheduleService.getActiveSchedule).mockResolvedValue({
      schedule_id: null,
      title: "Primary Schedule",
      active_version: null,
      items: [],
      unscheduled: [],
      solver_status: "empty",
    });
    vi.mocked(availabilityService.getAvailabilities).mockImplementation(async () => ({
      items: slots,
      total: slots.length,
    }));
    vi.mocked(availabilityService.createAvailability).mockImplementation(async () => {
      slots = [sampleSlot];
      return sampleSlot;
    });
    vi.mocked(availabilityService.deleteAvailability).mockImplementation(async () => {
      slots = [];
    });

    renderSchedulePage();
    await screen.findByText(/no availability windows defined yet/i, {}, { timeout: 3000 });

    await user.type(screen.getByLabelText(/label/i), "Morning Study");
    await user.click(screen.getByRole("button", { name: /add slot/i }));

    expect(await screen.findByText(/\(morning study\)/i)).toBeInTheDocument();

    await user.click(screen.getByLabelText(/delete availability morning study/i));
    await waitFor(() => {
      expect(availabilityService.deleteAvailability).toHaveBeenCalledWith("avail-1");
    });
  });

  it("generates schedule, renders FullCalendar events and unscheduled diagnostics", async () => {
    const user = userEvent.setup();
    vi.mocked(scheduleService.getActiveSchedule).mockResolvedValue({
      schedule_id: null,
      title: "Primary Schedule",
      active_version: null,
      items: [],
      unscheduled: [],
      solver_status: "empty",
    });
    vi.mocked(availabilityService.getAvailabilities).mockResolvedValue({
      items: [sampleSlot],
      total: 1,
    });
    vi.mocked(scheduleService.generateSchedule).mockResolvedValue(generatedSchedule);

    renderSchedulePage();
    await screen.findByText(/no scheduled sessions yet/i, {}, { timeout: 3000 });

    await user.click(screen.getByRole("button", { name: /generate schedule/i }));

    expect(await screen.findByText(/version 1/i, {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByText(/unscheduled tasks \(1\)/i)).toBeInTheDocument();
    expect(screen.getByText("Extra Long Mock")).toBeInTheDocument();
    expect(screen.getByText(/task duration \(300m\) exceeds daily limit/i)).toBeInTheDocument();
  });

  it("displays error alert when schedule generation is infeasible", async () => {
    const user = userEvent.setup();
    vi.mocked(scheduleService.getActiveSchedule).mockResolvedValue({
      schedule_id: null,
      title: "Primary Schedule",
      active_version: null,
      items: [],
      unscheduled: [],
      solver_status: "empty",
    });
    vi.mocked(availabilityService.getAvailabilities).mockResolvedValue({
      items: [],
      total: 0,
    });
    vi.mocked(scheduleService.generateSchedule).mockRejectedValue(
      new Error("Unable to generate a feasible schedule with the current constraints")
    );

    renderSchedulePage();
    await screen.findByText(/no scheduled sessions yet/i, {}, { timeout: 3000 });

    await user.click(screen.getByRole("button", { name: /generate schedule/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /unable to generate a feasible schedule/i
    );
  });

  it("triggers adaptive schedule replan and renders version history", async () => {
    const user = userEvent.setup();
    vi.mocked(scheduleService.getActiveSchedule).mockResolvedValue(generatedSchedule);
    vi.mocked(availabilityService.getAvailabilities).mockResolvedValue({
      items: [sampleSlot],
      total: 1,
    });
    vi.mocked(scheduleService.getScheduleVersions).mockResolvedValue({
      items: [
        {
          id: "ver-1",
          schedule_id: "sched-1",
          version_number: 1,
          trigger_reason: "initial_generate",
          change_summary: "Initial schedule generated",
          diff_payload: { preserved_count: 0, moved: [], added: [], removed: [] },
          created_at: "2026-12-21T10:00:00Z",
        },
      ],
      total: 1,
      active_version_id: "ver-1",
    });

    const adaptedResponse: ScheduleResponse = {
      ...generatedSchedule,
      active_version: {
        id: "ver-2",
        schedule_id: "sched-1",
        version_number: 2,
        trigger_reason: "adaptive_replan",
        change_summary: "Replanned 1 missed task and moved 1 session",
        diff_payload: {
          missed_count: 1,
          missed_tasks: [{ task_id: "task-2", title: "Missed Algebra Drill" }],
          moved: [
            {
              task_id: "task-1",
              title: "Solve Calculus Problems",
              from_start: "2026-12-21T09:00:00Z",
              to_start: "2026-12-22T09:00:00Z",
            },
          ],
          added: [],
          removed: [],
          preserved_count: 1,
        },
        created_at: "2026-12-21T11:00:00Z",
      },
    };
    vi.mocked(scheduleService.adaptSchedule).mockResolvedValue(adaptedResponse);

    renderSchedulePage();
    expect(await screen.findByText(/schedule version history/i)).toBeInTheDocument();
    expect(await screen.findByText(/initial schedule generated/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /adapt schedule/i }));

    expect(
      await screen.findByText(/schedule adapted based on your latest task progress/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/missed algebra drill/i)).toBeInTheDocument();
    expect(screen.getByText(/moved sessions:/i)).toBeInTheDocument();
  });

  it("displays error alert when adaptive replan fails", async () => {
    const user = userEvent.setup();
    vi.mocked(scheduleService.getActiveSchedule).mockResolvedValue(generatedSchedule);
    vi.mocked(availabilityService.getAvailabilities).mockResolvedValue({
      items: [sampleSlot],
      total: 1,
    });
    vi.mocked(scheduleService.getScheduleVersions).mockResolvedValue({
      items: [],
      total: 0,
      active_version_id: null,
    });
    vi.mocked(scheduleService.adaptSchedule).mockRejectedValue(
      new Error("Adaptive replan failed due to constraints"),
    );

    renderSchedulePage();
    await screen.findByRole("button", { name: /adapt schedule/i });

    await user.click(screen.getByRole("button", { name: /adapt schedule/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /adaptive replan failed due to constraints/i,
    );
  });

  it("logs a skipped scheduled session via ProgressLogModal", async () => {
    const user = userEvent.setup();
    vi.mocked(scheduleService.getActiveSchedule).mockResolvedValue(generatedSchedule);
    vi.mocked(availabilityService.getAvailabilities).mockResolvedValue({
      items: [sampleSlot],
      total: 1,
    });
    vi.mocked(progressService.recordProgress).mockResolvedValue({
      id: "prog-sched-1",
      user_id: mockUser.id,
      task_id: "task-1",
      schedule_item_id: "item-1",
      event_type: "skipped",
      actual_minutes: 0,
      completion_percentage: 0,
      notes: "Rescheduling due to conflict",
      recorded_at: "2026-12-21T12:00:00Z",
      task_status: "not_started",
    });

    renderSchedulePage();
    const sessionEl = await screen.findByText(/solve calculus problems/i, {}, { timeout: 3000 });
    await user.click(sessionEl);

    await user.click(await screen.findByRole("button", { name: /log progress/i }));

    await user.selectOptions(screen.getByLabelText(/progress outcome/i), "skipped");
    await user.type(screen.getByLabelText(/notes/i), "Rescheduling due to conflict");
    await user.click(screen.getByRole("button", { name: /record progress/i }));

    await waitFor(() => {
      expect(progressService.recordProgress).toHaveBeenCalledWith({
        task_id: "task-1",
        schedule_item_id: "item-1",
        event_type: "skipped",
        actual_minutes: 0,
        completion_percentage: 0,
        notes: "Rescheduling due to conflict",
      });
    });
    expect(
      await screen.findByText(/progress recorded \(skipped, 0m\) for solve calculus problems/i),
    ).toBeInTheDocument();
  });
});
