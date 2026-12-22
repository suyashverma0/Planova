import { FormEvent, useState } from "react";
import { ClipboardCheck, Lock, Unlock, X } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { TaskPriorityBadge } from "@/features/tasks/TaskBadges";
import type { ScheduleItem, ScheduleItemStatus, ScheduleItemUpdateRequest } from "@/types/schedule";

interface ScheduleItemModalProps {
  item: ScheduleItem | null;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onUpdate: (itemId: string, payload: ScheduleItemUpdateRequest) => Promise<void>;
  onLogProgress?: (item: ScheduleItem) => void;
  onClose: () => void;
}

function toDatetimeLocalValue(isoString: string): string {
  const dt = new Date(isoString);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

export function ScheduleItemModal({
  item,
  isSubmitting,
  errorMessage,
  onUpdate,
  onLogProgress,
  onClose,
}: ScheduleItemModalProps) {
  const [status, setStatus] = useState<ScheduleItemStatus>(item?.status ?? "scheduled");
  const [isLocked, setIsLocked] = useState<boolean>(item?.is_locked ?? false);
  const [startLocal, setStartLocal] = useState<string>(
    item ? toDatetimeLocalValue(item.start_datetime) : ""
  );
  const [endLocal, setEndLocal] = useState<string>(
    item ? toDatetimeLocalValue(item.end_datetime) : ""
  );

  if (!item) return null;

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    await onUpdate(item.id, {
      status,
      is_locked: isLocked,
      start_datetime: new Date(startLocal).toISOString(),
      end_datetime: new Date(endLocal).toISOString(),
    });
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="schedule-item-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <TaskPriorityBadge priority={item.task_priority} />
            </div>
            <h2 id="schedule-item-modal-title" className="mt-1.5 text-base font-semibold text-slate-900">
              {item.task_title}
            </h2>
          </div>
          <button
            type="button"
            aria-label="Close modal"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {errorMessage && <Alert variant="error" message={errorMessage} />}

          <div className="space-y-1.5">
            <label htmlFor="sched-item-status" className="block text-sm font-medium text-slate-700">
              Session status
            </label>
            <select
              id="sched-item-status"
              value={status}
              onChange={(e) => setStatus(e.target.value as ScheduleItemStatus)}
              className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            >
              <option value="scheduled">Scheduled</option>
              <option value="completed">Completed</option>
              <option value="skipped">Skipped</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="sched-item-start" className="block text-sm font-medium text-slate-700">
                Start
              </label>
              <input
                id="sched-item-start"
                type="datetime-local"
                value={startLocal}
                onChange={(e) => setStartLocal(e.target.value)}
                className="block w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="sched-item-end" className="block text-sm font-medium text-slate-700">
                End
              </label>
              <input
                id="sched-item-end"
                type="datetime-local"
                value={endLocal}
                onChange={(e) => setEndLocal(e.target.value)}
                className="block w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900"
              />
            </div>
          </div>

          <button
            type="button"
            onClick={() => setIsLocked((prev) => !prev)}
            className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium ${
              isLocked
                ? "border-indigo-300 bg-indigo-50 text-indigo-700"
                : "border-slate-300 bg-white text-slate-700"
            }`}
          >
            {isLocked ? <Lock className="h-3.5 w-3.5" /> : <Unlock className="h-3.5 w-3.5" />}
            {isLocked ? "Slot locked (preserved on regenerate)" : "Lock this time slot"}
          </button>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            {onLogProgress ? (
              <Button
                type="button"
                variant="secondary"
                onClick={() => onLogProgress(item)}
                disabled={isSubmitting || item.status === "cancelled"}
              >
                <ClipboardCheck className="h-4 w-4" aria-hidden="true" />
                Log progress
              </Button>
            ) : (
              <span />
            )}

            <div className="flex items-center gap-3">
              <Button type="button" variant="secondary" onClick={onClose} disabled={isSubmitting}>
                Cancel
              </Button>
              <Button type="submit" isLoading={isSubmitting}>
                Save changes
              </Button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
