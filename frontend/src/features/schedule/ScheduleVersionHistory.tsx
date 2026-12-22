import { History } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { Alert } from "@/components/ui/Alert";
import type { ScheduleVersion } from "@/types/schedule";

interface ScheduleVersionHistoryProps {
  versions: ScheduleVersion[];
  activeVersionId: string | null;
  isLoading: boolean;
  errorMessage?: string | null;
}

const triggerLabels: Record<string, string> = {
  initial_generate: "Initial Generation",
  adaptive_replan: "Adaptive Replan",
  manual_edit: "Manual Edit",
};

function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function ScheduleVersionHistory({
  versions,
  activeVersionId,
  isLoading,
  errorMessage,
}: ScheduleVersionHistoryProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2.5">
          <History className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          <div>
            <CardTitle>Schedule Version History</CardTitle>
            <CardDescription>
              Audit trail of generated and adapted schedule revisions
            </CardDescription>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="flex justify-center py-6">
            <Spinner label="Loading version history..." />
          </div>
        ) : errorMessage ? (
          <Alert variant="error" message={errorMessage} />
        ) : versions.length === 0 ? (
          <p className="py-4 text-center text-sm text-slate-500">
            No schedule versions recorded yet. Generate a schedule to get started.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {versions.map((version) => {
              const isActive = version.id === activeVersionId;
              const label =
                triggerLabels[version.trigger_reason] ?? version.trigger_reason;
              const diff = version.diff_payload;

              return (
                <li key={version.id} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">
                        v{version.version_number}
                      </span>
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                        {label}
                      </span>
                      {isActive && (
                        <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
                          Active
                        </span>
                      )}
                    </div>
                    <span className="text-xs text-slate-500">
                      {formatDateTime(version.created_at)}
                    </span>
                  </div>

                  {version.change_summary && (
                    <p className="mt-1 text-xs text-slate-600">{version.change_summary}</p>
                  )}

                  {diff && (
                    <div className="mt-1.5 flex flex-wrap gap-2 text-[11px] text-slate-500">
                      {typeof diff.preserved_count === "number" && (
                        <span>Preserved: {diff.preserved_count}</span>
                      )}
                      {Array.isArray(diff.moved) && (
                        <span>Moved: {diff.moved.length}</span>
                      )}
                      {Array.isArray(diff.added) && (
                        <span>Added: {diff.added.length}</span>
                      )}
                      {Array.isArray(diff.removed) && (
                        <span>Removed: {diff.removed.length}</span>
                      )}
                    </div>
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
