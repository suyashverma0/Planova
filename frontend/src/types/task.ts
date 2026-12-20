export type TaskStatus = "not_started" | "in_progress" | "completed" | "cancelled";

export type TaskPriority = 1 | 2 | 3 | 4 | 5;

export interface Task {
  id: string;
  goal_id: string;
  milestone_id: string | null;
  title: string;
  description: string | null;
  estimated_minutes: number;
  priority: TaskPriority;
  position: number;
  status: TaskStatus;
  start_date: string | null;
  due_date: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  predecessor_ids: string[];
  successor_ids: string[];
  is_blocked: boolean;
}

export interface TaskProgress {
  total_count: number;
  active_count: number;
  completed_count: number;
  progress_percentage: number;
}

export interface MilestoneTaskProgress extends TaskProgress {
  milestone_id: string | null;
}

export interface TaskListResponse {
  items: Task[];
  total: number;
  progress: TaskProgress;
  milestone_progress: MilestoneTaskProgress[];
}

export interface TaskCreateRequest {
  title: string;
  description?: string | null;
  milestone_id?: string | null;
  estimated_minutes?: number;
  priority?: TaskPriority;
  position?: number;
  status?: TaskStatus;
  start_date?: string | null;
  due_date?: string | null;
}

export interface TaskUpdateRequest {
  title?: string;
  description?: string | null;
  milestone_id?: string | null;
  estimated_minutes?: number;
  priority?: TaskPriority;
  position?: number;
  status?: TaskStatus;
  start_date?: string | null;
  due_date?: string | null;
}

export interface TaskDependencyCreateRequest {
  predecessor_task_id: string;
}
