import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, CheckCircle2 } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import type { OverdueTaskItem } from "@/types/analytics";

interface OverdueTasksListProps {
  tasks: OverdueTaskItem[];
}

const priorityBadge: Record<string, string> = {
  high: "bg-rose-50 text-rose-700 border-rose-200",
  medium: "bg-amber-50 text-amber-700 border-amber-200",
  low: "bg-slate-100 text-slate-700 border-slate-200",
};

export function OverdueTasksList({ tasks }: OverdueTasksListProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-3">
          <div>
            <CardTitle>Overdue Tasks</CardTitle>
            <CardDescription>
              Active tasks past their due date in your local timezone
            </CardDescription>
          </div>
          {tasks.length > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700">
              <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
              {tasks.length} overdue
            </span>
          )}
        </div>
      </CardHeader>
      <CardContent>
        {tasks.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-8 text-center">
            <CheckCircle2 className="h-7 w-7 text-emerald-500" aria-hidden="true" />
            <p className="mt-2 text-sm font-medium text-slate-800">No overdue tasks</p>
            <p className="mt-1 text-xs text-slate-500">
              All active tasks are within their target dates.
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-slate-100">
            {tasks.map((task) => {
              const badgeClass =
                priorityBadge[task.priority] ?? "bg-slate-100 text-slate-700 border-slate-200";
              return (
                <li
                  key={task.id}
                  className="flex flex-col justify-between gap-3 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="truncate text-sm font-medium text-slate-900">
                        {task.title}
                      </p>
                      <span
                        className={`inline-flex rounded-full border px-2 py-0.5 text-xs font-medium capitalize ${badgeClass}`}
                      >
                        {task.priority}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Goal: {task.goal_title} · Due {task.due_date} ·{" "}
                      <span className="font-medium text-rose-600">
                        {task.days_overdue} {task.days_overdue === 1 ? "day" : "days"} overdue
                      </span>
                    </p>
                  </div>
                  <Link
                    to={`/goals/${task.goal_id}`}
                    className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
                  >
                    Open goal
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
