export type GoalStatus = "not_started" | "in_progress" | "completed" | "cancelled";

export type GoalPriority = "low" | "medium" | "high";

export interface Goal {
  id: string;
  user_id: string;
  title: string;
  description: string | null;
  category: string;
  priority: GoalPriority;
  status: GoalStatus;
  start_date: string | null;
  target_deadline: string | null;
  progress_percentage?: number;
  created_at: string;
  updated_at: string;
}

export interface GoalListResponse {
  items: Goal[];
  total: number;
}

export interface GoalCreateRequest {
  title: string;
  description?: string | null;
  category?: string;
  priority?: GoalPriority;
  status?: GoalStatus;
  start_date?: string | null;
  target_deadline?: string | null;
}

export interface GoalUpdateRequest {
  title?: string;
  description?: string | null;
  category?: string;
  priority?: GoalPriority;
  status?: GoalStatus;
  start_date?: string | null;
  target_deadline?: string | null;
}
