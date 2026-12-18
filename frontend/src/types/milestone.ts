export type MilestoneStatus = "not_started" | "in_progress" | "completed" | "cancelled";

export interface Milestone {
  id: string;
  goal_id: string;
  title: string;
  description: string | null;
  position: number;
  status: MilestoneStatus;
  start_date: string | null;
  target_date: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MilestoneListResponse {
  items: Milestone[];
  total: number;
  active_count: number;
  completed_count: number;
  progress_percentage: number;
}

export interface MilestoneCreateRequest {
  title: string;
  description?: string | null;
  position?: number;
  status?: MilestoneStatus;
  start_date?: string | null;
  target_date?: string | null;
}

export interface MilestoneUpdateRequest {
  title?: string;
  description?: string | null;
  position?: number;
  status?: MilestoneStatus;
  start_date?: string | null;
  target_date?: string | null;
}
