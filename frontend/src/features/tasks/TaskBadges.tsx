import { Lock } from "lucide-react";

import type { TaskPriority } from "@/types/task";

const priorityMeta: Record<TaskPriority, { label: string; className: string }> = {
  1: { label: "P1 • Lowest", className: "bg-slate-100 text-slate-600" },
  2: { label: "P2 • Low", className: "bg-slate-100 text-slate-700" },
  3: { label: "P3 • Medium", className: "bg-amber-50 text-amber-700" },
  4: { label: "P4 • High", className: "bg-orange-50 text-orange-700" },
  5: { label: "P5 • Critical", className: "bg-rose-50 text-rose-700" },
};

export function TaskPriorityBadge({ priority }: { priority: TaskPriority }) {
  const meta = priorityMeta[priority] ?? priorityMeta[3];
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${meta.className}`}>
      {meta.label}
    </span>
  );
}

export function TaskBlockedBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
      <Lock className="h-3 w-3" aria-hidden="true" />
      Blocked
    </span>
  );
}
