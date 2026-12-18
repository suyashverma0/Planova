import { Calendar, CheckCircle2, Pencil, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { GoalStatusBadge } from "@/features/goals/GoalBadges";
import type { Milestone, MilestoneStatus } from "@/types/milestone";

interface MilestoneCardProps {
  milestone: Milestone;
  isUpdatingStatus: boolean;
  onStatusChange: (milestoneId: string, status: MilestoneStatus) => void;
  onEdit: (milestone: Milestone) => void;
  onDelete: (milestone: Milestone) => void;
}

export function MilestoneCard({
  milestone,
  isUpdatingStatus,
  onStatusChange,
  onEdit,
  onDelete,
}: MilestoneCardProps) {
  return (
    <div className="flex flex-col justify-between gap-4 rounded-lg border border-slate-200 bg-white p-4 sm:flex-row sm:items-center">
      <div className="min-w-0 space-y-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex h-5 min-w-5 items-center justify-center rounded bg-slate-100 px-1.5 text-xs font-semibold text-slate-600">
            #{milestone.position + 1}
          </span>
          <h3 className="text-sm font-semibold text-slate-900">{milestone.title}</h3>
          <GoalStatusBadge status={milestone.status} />
        </div>

        {milestone.description && (
          <p className="text-sm text-slate-600">{milestone.description}</p>
        )}

        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500">
          {(milestone.start_date || milestone.target_date) && (
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
              {milestone.start_date ?? "—"} → {milestone.target_date ?? "—"}
            </span>
          )}
          {milestone.completed_at && (
            <span className="inline-flex items-center gap-1 text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              Completed {new Date(milestone.completed_at).toLocaleDateString()}
            </span>
          )}
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap items-center gap-2">
        <select
          aria-label={`Change status for ${milestone.title}`}
          value={milestone.status}
          disabled={isUpdatingStatus}
          onChange={(e) => onStatusChange(milestone.id, e.target.value as MilestoneStatus)}
          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200 disabled:opacity-60"
        >
          <option value="not_started">Not Started</option>
          <option value="in_progress">In Progress</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
        </select>

        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-label={`Edit ${milestone.title}`}
          onClick={() => onEdit(milestone)}
        >
          <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>

        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-label={`Delete ${milestone.title}`}
          onClick={() => onDelete(milestone)}
          className="text-rose-600 hover:bg-rose-50 hover:text-rose-700"
        >
          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </div>
    </div>
  );
}
