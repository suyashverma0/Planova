import { FormEvent, useState } from "react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import type { Goal, GoalCreateRequest, GoalPriority, GoalStatus } from "@/types/goal";

interface GoalFormProps {
  initialValues?: Partial<Goal>;
  submitLabel: string;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onSubmit: (values: GoalCreateRequest) => Promise<void> | void;
  onCancel?: () => void;
}

interface FieldErrors {
  title?: string;
  category?: string;
  target_deadline?: string;
}

export function GoalForm({
  initialValues,
  submitLabel,
  isSubmitting,
  errorMessage,
  onSubmit,
  onCancel,
}: GoalFormProps) {
  const [title, setTitle] = useState(initialValues?.title ?? "");
  const [description, setDescription] = useState(initialValues?.description ?? "");
  const [category, setCategory] = useState(initialValues?.category ?? "general");
  const [priority, setPriority] = useState<GoalPriority>(initialValues?.priority ?? "medium");
  const [status, setStatus] = useState<GoalStatus>(initialValues?.status ?? "not_started");
  const [startDate, setStartDate] = useState(initialValues?.start_date ?? "");
  const [targetDeadline, setTargetDeadline] = useState(initialValues?.target_deadline ?? "");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

  const validate = (): boolean => {
    const errors: FieldErrors = {};
    if (!title.trim()) {
      errors.title = "Goal title is required.";
    }
    if (!category.trim()) {
      errors.category = "Category is required.";
    }
    if (startDate && targetDeadline && startDate > targetDeadline) {
      errors.target_deadline = "Target date must be on or after the start date.";
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!validate()) return;

    await onSubmit({
      title: title.trim(),
      description: description.trim() ? description.trim() : null,
      category: category.trim(),
      priority,
      status,
      start_date: startDate || null,
      target_deadline: targetDeadline || null,
    });
  };

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      {errorMessage && <Alert variant="error" message={errorMessage} />}

      <Input
        label="Goal title"
        name="title"
        placeholder="e.g., Prepare for NIMCET Mathematics"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        error={fieldErrors.title}
        required
      />

      <div className="space-y-1.5">
        <label htmlFor="goal-description" className="block text-sm font-medium text-slate-700">
          Description
        </label>
        <textarea
          id="goal-description"
          name="description"
          rows={3}
          placeholder="What does completing this goal look like?"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Input
          label="Category"
          name="category"
          placeholder="academic, career, personal"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          error={fieldErrors.category}
          required
        />

        <div className="space-y-1.5">
          <label htmlFor="goal-priority" className="block text-sm font-medium text-slate-700">
            Priority
          </label>
          <select
            id="goal-priority"
            name="priority"
            value={priority}
            onChange={(e) => setPriority(e.target.value as GoalPriority)}
            className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          >
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
          </select>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="goal-status" className="block text-sm font-medium text-slate-700">
            Status
          </label>
          <select
            id="goal-status"
            name="status"
            value={status}
            onChange={(e) => setStatus(e.target.value as GoalStatus)}
            className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          >
            <option value="not_started">Not Started</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label="Start date"
          name="start_date"
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
        />

        <Input
          label="Target date"
          name="target_deadline"
          type="date"
          value={targetDeadline}
          onChange={(e) => setTargetDeadline(e.target.value)}
          error={fieldErrors.target_deadline}
        />
      </div>

      <div className="flex items-center justify-end gap-3 pt-2">
        {onCancel && (
          <Button type="button" variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
        )}
        <Button type="submit" isLoading={isSubmitting}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}

export function CreateGoalForm(props: Omit<GoalFormProps, "initialValues" | "submitLabel">) {
  return <GoalForm {...props} submitLabel="Create goal" />;
}

export function EditGoalForm({
  goal,
  ...props
}: Omit<GoalFormProps, "initialValues" | "submitLabel"> & { goal: Goal }) {
  return <GoalForm {...props} initialValues={goal} submitLabel="Save changes" />;
}
