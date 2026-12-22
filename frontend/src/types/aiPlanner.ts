import type { Goal, GoalPriority } from "@/types/goal";
import type { Milestone } from "@/types/milestone";
import type { Task } from "@/types/task";

export interface GoalParseRequest {
  prompt: string;
  availability_hint?: string | null;
  preferred_start_date?: string | null;
}

export interface ParsedGoalDraft {
  title: string;
  description: string | null;
  category: string;
  priority: GoalPriority;
  start_date: string | null;
  target_deadline: string | null;
}

export interface ParsedMilestoneDraft {
  client_id: string;
  title: string;
  description: string | null;
  position: number;
  start_date: string | null;
  target_date: string | null;
}

export interface ParsedTaskDraft {
  client_id: string;
  milestone_client_id: string | null;
  title: string;
  description: string | null;
  estimated_minutes: number;
  priority: number;
  position: number;
  start_date: string | null;
  due_date: string | null;
  depends_on_client_ids: string[];
}

export type GoalParseStatus = "ready" | "needs_clarification";

export interface GoalParseResponse {
  status: GoalParseStatus;
  missing_info: string[];
  warnings: string[];
  model: string;
  goal: ParsedGoalDraft;
  milestones: ParsedMilestoneDraft[];
  tasks: ParsedTaskDraft[];
}

export interface GoalApproveRequest {
  goal: ParsedGoalDraft;
  milestones: ParsedMilestoneDraft[];
  tasks: ParsedTaskDraft[];
  idempotency_key?: string | null;
}

export interface GoalApproveResponse {
  goal: Goal;
  milestones: Milestone[];
  tasks: Task[];
  dependency_count: number;
  duplicate_prevented: boolean;
}
