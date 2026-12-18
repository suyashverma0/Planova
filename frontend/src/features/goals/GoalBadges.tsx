import type { GoalPriority, GoalStatus } from "@/types/goal";

const statusStyles: Record<GoalStatus, { label: string; className: string }> = {
  not_started: { label: "Not Started", className: "bg-slate-100 text-slate-700" },
  in_progress: { label: "In Progress", className: "bg-indigo-50 text-indigo-700" },
  completed: { label: "Completed", className: "bg-emerald-50 text-emerald-700" },
  cancelled: { label: "Cancelled", className: "bg-rose-50 text-rose-700" },
};

const priorityStyles: Record<GoalPriority, { label: string; className: string }> = {
  low: { label: "Low", className: "bg-slate-100 text-slate-600" },
  medium: { label: "Medium", className: "bg-amber-50 text-amber-700" },
  high: { label: "High", className: "bg-rose-50 text-rose-700" },
};

export function GoalStatusBadge({ status }: { status: GoalStatus }) {
  const style = statusStyles[status];
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${style.className}`}>
      {style.label}
    </span>
  );
}

export function GoalPriorityBadge({ priority }: { priority: GoalPriority }) {
  const style = priorityStyles[priority];
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${style.className}`}>
      {style.label}
    </span>
  );
}
