import { Calendar, ClipboardCheck, Clock, Flag, GitBranch, Pencil, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { GoalStatusBadge } from "@/features/goals/GoalBadges";
import { TaskBlockedBadge, TaskPriorityBadge } from "@/features/tasks/TaskBadges";
import type { Task, TaskStatus } from "@/types/task";

interface TaskCardProps {
  task: Task;
  milestoneTitle: string | null;
  isUpdatingStatus: boolean;
  onStatusChange: (taskId: string, status: TaskStatus) => void;
  onLogProgress?: (task: Task) => void;
  onManageDependencies: (task: Task) => void;
  onEdit: (task: Task) => void;
  onDelete: (task: Task) => void;
}

export function TaskCard({
  task,
  milestoneTitle,
  isUpdatingStatus,
  onStatusChange,
  onLogProgress,
  onManageDependencies,
  onEdit,
  onDelete,
}: TaskCardProps) {
  return (
    <div className="flex flex-col justify-between gap-4 rounded-lg border border-slate-200 bg-white p-4 sm:flex-row sm:items-center">
      <div className="min-w-0 space-y-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex h-5 min-w-5 items-center justify-center rounded bg-slate-100 px-1.5 text-xs font-semibold text-slate-600">
            #{task.position + 1}
          </span>
          <h3 className="text-sm font-semibold text-slate-900">{task.title}</h3>
          <TaskPriorityBadge priority={task.priority} />
          <GoalStatusBadge status={task.status} />
          {task.is_blocked && <TaskBlockedBadge />}
        </div>

        {task.description && (
          <p className="text-sm text-slate-600">{task.description}</p>
        )}

        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500">
          <span className="inline-flex items-center gap-1">
            <Flag className="h-3.5 w-3.5" aria-hidden="true" />
            {milestoneTitle ?? "Unassigned"}
          </span>

          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            {task.estimated_minutes}m
          </span>

          {(task.start_date || task.due_date) && (
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
              {task.start_date ?? "—"} → {task.due_date ?? "—"}
            </span>
          )}

          {task.predecessor_ids.length > 0 && (
            <span className="inline-flex items-center gap-1 font-medium text-slate-600">
              <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
              {task.predecessor_ids.length} prerequisite{task.predecessor_ids.length > 1 ? "s" : ""}
            </span>
          )}
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap items-center gap-1.5">
        <select
          aria-label={`Change status for task ${task.title}`}
          value={task.status}
          disabled={isUpdatingStatus}
          onChange={(e) => onStatusChange(task.id, e.target.value as TaskStatus)}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200 disabled:opacity-60"
        >
          <option value="not_started">Not Started</option>
          <option value="in_progress">In Progress</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
        </select>

        {onLogProgress && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={`Log progress for ${task.title}`}
            onClick={() => onLogProgress(task)}
          >
            <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        )}

        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-label={`Dependencies for ${task.title}`}
          onClick={() => onManageDependencies(task)}
        >
          <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>

        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-label={`Edit task ${task.title}`}
          onClick={() => onEdit(task)}
        >
          <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>

        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-label={`Delete task ${task.title}`}
          onClick={() => onDelete(task)}
          className="text-rose-600 hover:bg-rose-50 hover:text-rose-700"
        >
          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </div>
    </div>
  );
}
