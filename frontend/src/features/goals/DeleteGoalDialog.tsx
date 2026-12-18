import { AlertTriangle } from "lucide-react";

import { Button } from "@/components/ui/Button";

interface DeleteGoalDialogProps {
  goalTitle: string;
  isOpen: boolean;
  isDeleting: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function DeleteGoalDialog({
  goalTitle,
  isOpen,
  isDeleting,
  onConfirm,
  onCancel,
}: DeleteGoalDialogProps) {
  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-goal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-50 text-rose-600">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h2 id="delete-goal-title" className="text-base font-semibold text-slate-900">
              Delete goal?
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Are you sure you want to delete <span className="font-medium text-slate-900">{goalTitle}</span>?
              This action cannot be undone.
            </p>
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-3">
          <Button type="button" variant="secondary" onClick={onCancel} disabled={isDeleting}>
            Cancel
          </Button>
          <Button type="button" variant="danger" isLoading={isDeleting} onClick={onConfirm}>
            Delete goal
          </Button>
        </div>
      </div>
    </div>
  );
}
