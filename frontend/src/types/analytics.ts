export type ProgressEventType = "completed" | "skipped" | "partial";

export interface ProgressCreateRequest {
  task_id: string;
  schedule_item_id?: string | null;
  event_type: ProgressEventType;
  actual_minutes: number;
  completion_percentage?: number | null;
  notes?: string | null;
}

export interface ProgressResponse {
  id: string;
  user_id: string;
  task_id: string;
  schedule_item_id: string | null;
  event_type: ProgressEventType;
  actual_minutes: number;
  completion_percentage: number;
  notes: string | null;
  recorded_at: string;
  task_status: string;
}

export interface ProgressListResponse {
  items: ProgressResponse[];
  total: number;
}

export interface GoalSummaryStats {
  total: number;
  not_started: number;
  in_progress: number;
  completed: number;
  cancelled: number;
}

export interface MilestoneSummaryStats {
  total: number;
  active: number;
  completed: number;
  cancelled: number;
  completion_percentage: number;
}

export interface TaskSummaryStats {
  total: number;
  active: number;
  completed: number;
  in_progress: number;
  not_started: number;
  cancelled: number;
  overdue: number;
  completion_percentage: number;
}

export interface OverdueTaskItem {
  id: string;
  goal_id: string;
  goal_title: string;
  title: string;
  priority: string;
  status: string;
  due_date: string;
  days_overdue: number;
}

export interface TodayScheduleSession {
  id: string;
  task_id: string;
  task_title: string;
  task_priority: string;
  start_datetime: string;
  end_datetime: string;
  status: string;
  is_locked: boolean;
}

export interface AnalyticsOverviewResponse {
  goals: GoalSummaryStats;
  milestones: MilestoneSummaryStats;
  tasks: TaskSummaryStats;
  overdue_tasks: OverdueTaskItem[];
  today_sessions: TodayScheduleSession[];
  schedule_adherence_percentage: number;
  total_actual_minutes: number;
  recent_progress_count: number;
}

export interface DailyProductivityPoint {
  date: string;
  planned_minutes: number;
  actual_minutes: number;
  completed_sessions: number;
}

export interface ProductivitySummaryResponse {
  days: number;
  total_planned_minutes: number;
  total_actual_minutes: number;
  adherence_percentage: number;
  series: DailyProductivityPoint[];
}
