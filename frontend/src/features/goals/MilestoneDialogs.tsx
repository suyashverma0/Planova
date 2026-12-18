import { AlertTriangle, X } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { MilestoneForm } from "@/features/goals/MilestoneForm";
import type { Milestone, MilestoneCreateRequest } from "@/types/milestone";

interface CreateMilestoneDialogProps {
  isOpen: boolean;
  goalStartDate?: string | null;
  goalTargetDeadline?: string | null;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onSubmit: (values: MilestoneCreateRequest) => Promise<void>;
  onClose: () => void;
}

export function CreateMilestoneDialog({
  isOpen,
  goalStartDate,
  goalTargetDeadline,
  isSubmitting,
  errorMessage,
  onSubmit,
  onClose,
}: CreateMilestoneDialogProps) {
  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-milestone-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="mb-4 flex items-center justify-between">
          <h2 id="create-milestone-title" className="text-base font-semibold text-slate-900">
            Add milestone
          </h2>
          <button
            type="button"
            aria-label="Close modal"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <MilestoneForm
          goalStartDate={goalStartDate}
          goalTargetDeadline={goalTargetDeadline}
          submitLabel="Add milestone"
          isSubmitting={isSubmitting}
          errorMessage={errorMessage}
          onSubmit={onSubmit}
          onCancel={onClose}
        />
      </div>
    </div>
  );
}

interface EditMilestoneDialogProps {
  milestone: Milestone | null;
  goalStartDate?: string | null;
  goalTargetDeadline?: string | null;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onSubmit: (values: MilestoneCreateRequest) => Promise<void>;
  onClose: () => void;
}

export function EditMilestoneDialog({
  milestone,
  goalStartDate,
  goalTargetDeadline,
  isSubmitting,
  errorMessage,
  onSubmit,
  onClose,
}: EditMilestoneDialogProps) {
  if (!milestone) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-milestone-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="mb-4 flex items-center justify-between">
          <h2 id="edit-milestone-title" className="text-base font-semibold text-slate-900">
            Edit milestone
          </h2>
          <button
            type="button"
            aria-label="Close modal"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <MilestoneForm
          key={milestone.id}
          initialValues={milestone}
          goalStartDate={goalStartDate}
          goalTargetDeadline={goalTargetDeadline}
          submitLabel="Save milestone"
          isSubmitting={isSubmitting}
          errorMessage={errorMessage}
          onSubmit={onSubmit}
          onCancel={onClose}
        />
      </div>
    </div>
  );
}

interface DeleteMilestoneDialogProps {
  milestone: Milestone | null;
  isDeleting: boolean;
  onConfirm: () => Promise<void>;
  onClose: () => void;
}

export function DeleteMilestoneDialog({
  milestone,
  isDeleting,
  onConfirm,
  onClose,
}: DeleteMilestoneDialogProps) {
  if (!milestone) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-milestone-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-50 text-rose-600">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h2 id="delete-milestone-title" className="text-base font-semibold text-slate-900">
              Delete milestone?
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Are you sure you want to delete{" "}
              <span className="font-medium text-slate-900">{milestone.title}</span>?
            </p>
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-3">
          <Button type="button" variant="secondary" onClick={onClose} disabled={isDeleting}>
            Cancel
          </Button>
          <Button type="button" variant="danger" isLoading={isDeleting} onClick={onConfirm}>
            Delete milestone
          </Button>
        </div>
      </div>
    </div>
  );
}
