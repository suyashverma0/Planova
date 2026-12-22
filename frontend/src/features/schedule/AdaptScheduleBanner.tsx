import { RefreshCw, Sparkles } from "lucide-react";
import { Card, CardContent } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Alert";
import type { ScheduleDiffPayload, ScheduleVersion } from "@/types/schedule";

interface AdaptScheduleBannerProps {
  activeVersion: ScheduleVersion | null;
  isAdapting: boolean;
  errorMessage?: string | null;
  successMessage?: string | null;
  onAdapt: () => void;
}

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

function DiffBreakdown({ diff }: { diff: ScheduleDiffPayload }) {
  const missed = diff.missed_tasks ?? [];
  const moved = diff.moved ?? [];
  const added = diff.added ?? [];
  const removed = diff.removed ?? [];
  const preservedCount = diff.preserved_count ?? 0;

  return (
    <div className="mt-3 space-y-2 rounded-lg border border-indigo-100 bg-indigo-50/50 p-3 text-xs text-slate-700">
      <div className="flex flex-wrap gap-3 font-medium text-slate-800">
        <span>Preserved: {preservedCount}</span>
        <span>Moved: {moved.length}</span>
        <span>Added: {added.length}</span>
        <span>Removed: {removed.length}</span>
        {typeof diff.missed_count === "number" && (
          <span>Missed detected: {diff.missed_count}</span>
        )}
      </div>

      {missed.length > 0 && (
        <div>
          <p className="font-medium text-amber-800">Missed tasks replanned:</p>
          <ul className="mt-1 list-disc pl-4 text-slate-600">
            {missed.map((item) => (
              <li key={item.task_id}>{item.title}</li>
            ))}
          </ul>
        </div>
      )}

      {moved.length > 0 && (
        <div>
          <p className="font-medium text-indigo-800">Moved sessions:</p>
          <ul className="mt-1 list-disc pl-4 text-slate-600">
            {moved.map((item) => (
              <li key={`${item.task_id}-${item.to_start}`}>
                {item.title}: {formatDateTime(item.from_start)} → {formatDateTime(item.to_start)}
              </li>
            ))}
          </ul>
        </div>
      )}

      {added.length > 0 && (
        <div>
          <p className="font-medium text-emerald-800">Added sessions:</p>
          <ul className="mt-1 list-disc pl-4 text-slate-600">
            {added.map((item) => (
              <li key={`${item.task_id}-${item.start_datetime}`}>
                {item.title} at {formatDateTime(item.start_datetime)}
              </li>
            ))}
          </ul>
        </div>
      )}

      {removed.length > 0 && (
        <div>
          <p className="font-medium text-rose-800">Removed sessions:</p>
          <ul className="mt-1 list-disc pl-4 text-slate-600">
            {removed.map((item) => (
              <li key={item.task_id}>{item.title}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function AdaptScheduleBanner({
  activeVersion,
  isAdapting,
  errorMessage,
  successMessage,
  onAdapt,
}: AdaptScheduleBannerProps) {
  const showAdaptiveDiff =
    activeVersion?.trigger_reason === "adaptive_replan" && activeVersion.diff_payload;

  return (
    <Card className="border-indigo-100 bg-white">
      <CardContent className="space-y-3 p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <span className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Adaptive Schedule Replanning
              </h3>
              <p className="text-xs text-slate-500">
                Automatically detect missed or overdue tasks and reschedule remaining work
                while preserving locked sessions.
              </p>
            </div>
          </div>

          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={onAdapt}
            isLoading={isAdapting}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Adapt Schedule
          </Button>
        </div>

        {errorMessage && <Alert variant="error" message={errorMessage} />}
        {successMessage && <Alert variant="success" message={successMessage} />}

        {activeVersion?.change_summary && (
          <p className="text-xs text-slate-600">
            <span className="font-medium text-slate-800">Latest update:</span>{" "}
            {activeVersion.change_summary}
          </p>
        )}

        {showAdaptiveDiff && activeVersion.diff_payload && (
          <DiffBreakdown diff={activeVersion.diff_payload} />
        )}
      </CardContent>
    </Card>
  );
}
