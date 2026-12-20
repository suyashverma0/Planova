import { useState } from "react";
import { AlertTriangle, Plus, Trash2, X } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { GoalStatusBadge } from "@/features/goals/GoalBadges";
import { TaskForm } from "@/features/tasks/TaskForm";
import type { Milestone } from "@/types/milestone";
import type { Task, TaskCreateRequest } from "@/types/task";

interface CreateTaskDialogProps {
  isOpen: boolean;
  milestones: Milestone[];
  isSubmitting: boolean;
  errorMessage?: string | null;
  onSubmit: (values: TaskCreateRequest) => Promise<void>;
  onClose: () => void;
}

export function CreateTaskDialog({
  isOpen,
  milestones,
  isSubmitting,
  errorMessage,
  onSubmit,
  onClose,
}: CreateTaskDialogProps) {
  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-task-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="mb-4 flex items-center justify-between">
          <h2 id="create-task-title" className="text-base font-semibold text-slate-900">
            Add task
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

        <TaskForm
          milestones={milestones}
          submitLabel="Add task"
          isSubmitting={isSubmitting}
          errorMessage={errorMessage}
          onSubmit={onSubmit}
          onCancel={onClose}
        />
      </div>
    </div>
  );
}

interface EditTaskDialogProps {
  task: Task | null;
  milestones: Milestone[];
  isSubmitting: boolean;
  errorMessage?: string | null;
  onSubmit: (values: TaskCreateRequest) => Promise<void>;
  onClose: () => void;
}

export function EditTaskDialog({
  task,
  milestones,
  isSubmitting,
  errorMessage,
  onSubmit,
  onClose,
}: EditTaskDialogProps) {
  if (!task) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-task-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="mb-4 flex items-center justify-between">
          <h2 id="edit-task-title" className="text-base font-semibold text-slate-900">
            Edit task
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

        <TaskForm
          key={task.id}
          initialValues={task}
          milestones={milestones}
          submitLabel="Save task"
          isSubmitting={isSubmitting}
          errorMessage={errorMessage}
          onSubmit={onSubmit}
          onCancel={onClose}
        />
      </div>
    </div>
  );
}

interface DeleteTaskDialogProps {
  task: Task | null;
  isDeleting: boolean;
  onConfirm: () => Promise<void>;
  onClose: () => void;
}

export function DeleteTaskDialog({
  task,
  isDeleting,
  onConfirm,
  onClose,
}: DeleteTaskDialogProps) {
  if (!task) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-task-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-50 text-rose-600">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h2 id="delete-task-title" className="text-base font-semibold text-slate-900">
              Delete task?
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Are you sure you want to delete{" "}
              <span className="font-medium text-slate-900">{task.title}</span>?
            </p>
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-3">
          <Button type="button" variant="secondary" onClick={onClose} disabled={isDeleting}>
            Cancel
          </Button>
          <Button type="button" variant="danger" isLoading={isDeleting} onClick={onConfirm}>
            Delete task
          </Button>
        </div>
      </div>
    </div>
  );
}

interface TaskDependencyDialogProps {
  task: Task | null;
  allGoalTasks: Task[];
  isMutating: boolean;
  errorMessage?: string | null;
  onAddDependency: (predecessorTaskId: string) => Promise<void>;
  onRemoveDependency: (predecessorTaskId: string) => Promise<void>;
  onClose: () => void;
}

export function TaskDependencyDialog({
  task,
  allGoalTasks,
  isMutating,
  errorMessage,
  onAddDependency,
  onRemoveDependency,
  onClose,
}: TaskDependencyDialogProps) {
  const [selectedPredecessorId, setSelectedPredecessorId] = useState("");

  if (!task) return null;

  const taskById = new Map(allGoalTasks.map((t) => [t.id, t]));
  const existingPredIds = new Set(task.predecessor_ids);
  const candidates = allGoalTasks.filter(
    (candidate) => candidate.id !== task.id && !existingPredIds.has(candidate.id)
  );

  const handleAdd = async () => {
    if (!selectedPredecessorId) return;
    await onAddDependency(selectedPredecessorId);
    setSelectedPredecessorId("");
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="deps-task-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
    >
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-lg">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 id="deps-task-title" className="text-base font-semibold text-slate-900">
              Dependencies for {task.title}
            </h2>
            <p className="text-xs text-slate-500">
              Prerequisites must be completed or cancelled before this task can be completed.
            </p>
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

        <div className="space-y-4">
          {errorMessage && <Alert variant="error" message={errorMessage} />}

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Current Prerequisites
            </h3>
            {task.predecessor_ids.length === 0 ? (
              <p className="mt-1.5 text-sm text-slate-500">No prerequisites assigned.</p>
            ) : (
              <ul className="mt-2 space-y-2">
                {task.predecessor_ids.map((predId) => {
                  const predTask = taskById.get(predId);
                  const predTitle = predTask?.title ?? predId;
                  return (
                    <li
                      key={predId}
                      className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm"
                    >
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-slate-900">{predTitle}</span>
                        {predTask && <GoalStatusBadge status={predTask.status} />}
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        disabled={isMutating}
                        aria-label={`Remove dependency ${predTitle}`}
                        onClick={() => onRemoveDependency(predId)}
                        className="text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          <div className="border-t border-slate-100 pt-4">
            <label
              htmlFor="add-predecessor-select"
              className="block text-xs font-semibold uppercase tracking-wider text-slate-500"
            >
              Add Prerequisite
            </label>
            <div className="mt-2 flex gap-2">
              <select
                id="add-predecessor-select"
                value={selectedPredecessorId}
                onChange={(e) => setSelectedPredecessorId(e.target.value)}
                className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              >
                <option value="">Select a task...</option>
                {candidates.map((candidate) => (
                  <option key={candidate.id} value={candidate.id}>
                    {candidate.title}
                  </option>
                ))}
              </select>
              <Button
                type="button"
                size="md"
                disabled={!selectedPredecessorId}
                isLoading={isMutating}
                onClick={handleAdd}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
