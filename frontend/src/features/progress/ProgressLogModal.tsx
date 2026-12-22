import { FormEvent, useState } from "react";
import { ClipboardCheck, X } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { useRecordProgressMutation } from "@/hooks/useAnalytics";
import { getApiErrorMessage } from "@/services/api";
import type { ProgressEventType, ProgressResponse } from "@/types/analytics";

interface ProgressLogModalProps {
  isOpen: boolean;
  taskId: string;
  taskTitle: string;
  scheduleItemId?: string | null;
  defaultEventType?: ProgressEventType;
  defaultMinutes?: number;
  onSuccess?: (record: ProgressResponse) => void;
  onClose: () => void;
}

const defaultPercentageByEvent: Record<ProgressEventType, number> = {
  completed: 100,
  partial: 50,
  skipped: 0,
};

export function ProgressLogModal({
  isOpen,
  taskId,
  taskTitle,
  scheduleItemId = null,
  defaultEventType = "completed",
  defaultMinutes = 30,
  onSuccess,
  onClose,
}: ProgressLogModalProps) {
  const [eventType, setEventType] = useState<ProgressEventType>(defaultEventType);
  const [actualMinutes, setActualMinutes] = useState<string>(
    String(defaultEventType === "skipped" ? 0 : defaultMinutes),
  );
  const [completionPercentage, setCompletionPercentage] = useState<string>(
    String(defaultPercentageByEvent[defaultEventType]),
  );
  const [notes, setNotes] = useState<string>("");
  const [validationError, setValidationError] = useState<string | null>(null);

  const recordMutation = useRecordProgressMutation();

  if (!isOpen) return null;

  const handleEventTypeChange = (nextType: ProgressEventType) => {
    setEventType(nextType);
    setCompletionPercentage(String(defaultPercentageByEvent[nextType]));
    if (nextType === "skipped") {
      setActualMinutes("0");
    }
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (recordMutation.isPending) return;

    setValidationError(null);
    const parsedMinutes = Number(actualMinutes);
    if (!Number.isInteger(parsedMinutes) || parsedMinutes < 0 || parsedMinutes > 1440) {
      setValidationError("Actual minutes must be a whole number between 0 and 1440.");
      return;
    }

    const parsedPct = Number(completionPercentage);
    if (!Number.isInteger(parsedPct) || parsedPct < 0 || parsedPct > 100) {
      setValidationError("Completion percentage must be a whole number between 0 and 100.");
      return;
    }

    try {
      const created = await recordMutation.mutateAsync({
        task_id: taskId,
        schedule_item_id: scheduleItemId ?? undefined,
        event_type: eventType,
        actual_minutes: parsedMinutes,
        completion_percentage: parsedPct,
        notes: notes.trim() || null,
      });
      onSuccess?.(created);
      onClose();
    } catch {
      // Error surfaced via recordMutation.isError
    }
  };

  const apiError = recordMutation.isError
    ? getApiErrorMessage(recordMutation.error, "Failed to record progress.")
    : null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="progress-log-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <ClipboardCheck className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <h2
                id="progress-log-modal-title"
                className="text-base font-semibold text-slate-900"
              >
                Log Progress
              </h2>
              <p className="text-xs text-slate-500">{taskTitle}</p>
            </div>
          </div>
          <button
            type="button"
            aria-label="Close progress modal"
            onClick={onClose}
            disabled={recordMutation.isPending}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {(validationError || apiError) && (
            <Alert variant="error" message={validationError ?? apiError!} />
          )}

          <div className="space-y-1.5">
            <label
              htmlFor="progress-event-type"
              className="block text-sm font-medium text-slate-700"
            >
              Progress outcome
            </label>
            <select
              id="progress-event-type"
              value={eventType}
              onChange={(e) => handleEventTypeChange(e.target.value as ProgressEventType)}
              className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            >
              <option value="completed">Completed</option>
              <option value="partial">Partial Progress</option>
              <option value="skipped">Skipped</option>
            </select>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor="progress-actual-minutes"
                className="block text-sm font-medium text-slate-700"
              >
                Actual minutes spent
              </label>
              <input
                id="progress-actual-minutes"
                type="number"
                min={0}
                max={1440}
                step={1}
                value={actualMinutes}
                onChange={(e) => setActualMinutes(e.target.value)}
                className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="progress-completion-pct"
                className="block text-sm font-medium text-slate-700"
              >
                Completion (%)
              </label>
              <input
                id="progress-completion-pct"
                type="number"
                min={0}
                max={100}
                step={1}
                value={completionPercentage}
                onChange={(e) => setCompletionPercentage(e.target.value)}
                className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="progress-notes"
              className="block text-sm font-medium text-slate-700"
            >
              Notes (optional)
            </label>
            <textarea
              id="progress-notes"
              rows={3}
              maxLength={2000}
              placeholder="What did you finish or what blocked you?"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            />
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={onClose}
              disabled={recordMutation.isPending}
            >
              Cancel
            </Button>
            <Button type="submit" isLoading={recordMutation.isPending}>
              Record progress
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
