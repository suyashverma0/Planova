import { History } from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import type { ProgressEventType, ProgressResponse } from "@/types/analytics";

interface ProgressHistoryPanelProps {
  records: ProgressResponse[];
  taskTitleById?: Record<string, string>;
  isLoading: boolean;
  errorMessage?: string | null;
}

const eventStyles: Record<ProgressEventType, { label: string; badgeClass: string }> = {
  completed: {
    label: "Completed",
    badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
  },
  partial: {
    label: "Partial",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
  },
  skipped: {
    label: "Skipped",
    badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
  },
};

function formatRecordedAt(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function ProgressHistoryPanel({
  records,
  taskTitleById = {},
  isLoading,
  errorMessage,
}: ProgressHistoryPanelProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2.5">
          <History className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          <div>
            <CardTitle>Progress History</CardTitle>
            <CardDescription>
              Historical log of completed, partial, and skipped progress events
            </CardDescription>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="flex justify-center py-6">
            <Spinner label="Loading progress history..." />
          </div>
        ) : errorMessage ? (
          <Alert variant="error" message={errorMessage} />
        ) : records.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">
            No progress events recorded yet. Log progress on a task or scheduled session to
            build your history.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {records.map((record) => {
              const badge = eventStyles[record.event_type] ?? {
                label: record.event_type,
                badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
              };
              const taskName =
                taskTitleById[record.task_id] ?? `Task ${record.task_id.slice(0, 8)}`;

              return (
                <li key={record.id} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-medium text-slate-900">
                        {taskName}
                      </span>
                      <span
                        className={`inline-flex rounded-full border px-2 py-0.5 text-xs font-medium ${badge.badgeClass}`}
                      >
                        {badge.label}
                      </span>
                    </div>
                    <span className="text-xs text-slate-500">
                      {formatRecordedAt(record.recorded_at)}
                    </span>
                  </div>

                  <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-600">
                    <span>Actual: {record.actual_minutes}m</span>
                    <span>Completion: {record.completion_percentage}%</span>
                    <span className="capitalize">
                      Task status: {record.task_status.replace(/_/g, " ")}
                    </span>
                  </div>

                  {record.notes && (
                    <p className="mt-1 text-xs text-slate-500">{record.notes}</p>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
