import type { TaskPriority } from "@/types/task";

export interface Availability {
  id: string;
  user_id: string;
  day_of_week: number | null;
  specific_date: string | null;
  start_time: string;
  end_time: string;
  is_recurring: boolean;
  is_blocked: boolean;
  label: string | null;
  created_at: string;
  updated_at: string;
}

export interface AvailabilityCreateRequest {
  day_of_week?: number | null;
  specific_date?: string | null;
  start_time: string;
  end_time: string;
  is_recurring: boolean;
  is_blocked: boolean;
  label?: string | null;
}

export interface AvailabilityListResponse {
  items: Availability[];
  total: number;
}

export type ScheduleItemStatus = "scheduled" | "completed" | "skipped" | "cancelled";

export interface ScheduleItem {
  id: string;
  schedule_id: string;
  version_id: string;
  task_id: string;
  task_title: string;
  task_priority: TaskPriority;
  task_status: string;
  start_datetime: string;
  end_datetime: string;
  status: ScheduleItemStatus;
  is_locked: boolean;
}

export interface ScheduleDiffMissedTask {
  task_id: string;
  title: string;
}

export interface ScheduleDiffMovedItem {
  task_id: string;
  title: string;
  from_start: string;
  to_start: string;
}

export interface ScheduleDiffAddedItem {
  task_id: string;
  title: string;
  start_datetime: string;
}

export interface ScheduleDiffRemovedItem {
  task_id: string;
  title: string;
}

export interface ScheduleDiffPayload {
  missed_count?: number;
  missed_tasks?: ScheduleDiffMissedTask[];
  moved?: ScheduleDiffMovedItem[];
  added?: ScheduleDiffAddedItem[];
  removed?: ScheduleDiffRemovedItem[];
  preserved_count?: number;
  [key: string]: unknown;
}

export interface ScheduleVersion {
  id: string;
  schedule_id: string;
  version_number: number;
  trigger_reason: string;
  change_summary: string | null;
  diff_payload: ScheduleDiffPayload | null;
  created_at: string;
}

export interface ScheduleVersionListResponse {
  items: ScheduleVersion[];
  total: number;
  active_version_id: string | null;
}

export interface UnscheduledTaskDiagnostic {
  task_id: string;
  title: string;
  reason: string;
}

export interface ScheduleResponse {
  schedule_id: string | null;
  title: string;
  active_version: ScheduleVersion | null;
  items: ScheduleItem[];
  unscheduled: UnscheduledTaskDiagnostic[];
  solver_status: string;
}

export interface ScheduleGenerateRequest {
  horizon_days?: number;
  start_date?: string;
  goal_ids?: string[];
  require_all_tasks?: boolean;
}

export interface ScheduleAdaptRequest {
  horizon_days?: number;
  start_date?: string;
  require_all_tasks?: boolean;
}

export interface ScheduleItemUpdateRequest {
  start_datetime?: string;
  end_datetime?: string;
  is_locked?: boolean;
  status?: ScheduleItemStatus;
}
