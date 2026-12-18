import { FormEvent, useState } from "react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import type { Milestone, MilestoneCreateRequest, MilestoneStatus } from "@/types/milestone";

interface MilestoneFormProps {
  initialValues?: Partial<Milestone>;
  goalStartDate?: string | null;
  goalTargetDeadline?: string | null;
  submitLabel: string;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onSubmit: (values: MilestoneCreateRequest) => Promise<void> | void;
  onCancel: () => void;
}

interface FieldErrors {
  title?: string;
  position?: string;
  start_date?: string;
  target_date?: string;
}

export function MilestoneForm({
  initialValues,
  goalStartDate,
  goalTargetDeadline,
  submitLabel,
  isSubmitting,
  errorMessage,
  onSubmit,
  onCancel,
}: MilestoneFormProps) {
  const [title, setTitle] = useState(initialValues?.title ?? "");
  const [description, setDescription] = useState(initialValues?.description ?? "");
  const [status, setStatus] = useState<MilestoneStatus>(initialValues?.status ?? "not_started");
  const [position, setPosition] = useState(
    initialValues?.position !== undefined ? String(initialValues.position) : ""
  );
  const [startDate, setStartDate] = useState(initialValues?.start_date ?? "");
  const [targetDate, setTargetDate] = useState(initialValues?.target_date ?? "");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

  const validate = (): boolean => {
    const errors: FieldErrors = {};
    if (!title.trim()) {
      errors.title = "Milestone title is required.";
    }
    if (position.trim() !== "") {
      const posNum = Number(position);
      if (!Number.isInteger(posNum) || posNum < 0) {
        errors.position = "Order position must be 0 or greater.";
      }
    }
    if (startDate && targetDate && startDate > targetDate) {
      errors.target_date = "Target date must be on or after start date.";
    }
    if (goalStartDate && startDate && startDate < goalStartDate) {
      errors.start_date = `Start date cannot be before goal start date (${goalStartDate}).`;
    }
    if (goalTargetDeadline && targetDate && targetDate > goalTargetDeadline) {
      errors.target_date = `Target date cannot be after goal target date (${goalTargetDeadline}).`;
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
      status,
      ...(position.trim() !== "" ? { position: Number(position) } : {}),
      start_date: startDate || null,
      target_date: targetDate || null,
    });
  };

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      {errorMessage && <Alert variant="error" message={errorMessage} />}

      <Input
        label="Milestone title"
        name="milestone_title"
        placeholder="e.g., Complete Calculus & Matrices"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        error={fieldErrors.title}
        required
      />

      <div className="space-y-1.5">
        <label htmlFor="milestone-description" className="block text-sm font-medium text-slate-700">
          Description
        </label>
        <textarea
          id="milestone-description"
          name="milestone_description"
          rows={2}
          placeholder="Optional details or completion criteria..."
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <label htmlFor="milestone-status" className="block text-sm font-medium text-slate-700">
            Status
          </label>
          <select
            id="milestone-status"
            name="milestone_status"
            value={status}
            onChange={(e) => setStatus(e.target.value as MilestoneStatus)}
            className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          >
            <option value="not_started">Not Started</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>

        <Input
          label="Order position"
          name="milestone_position"
          type="number"
          min="0"
          placeholder="Auto"
          value={position}
          onChange={(e) => setPosition(e.target.value)}
          error={fieldErrors.position}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Input
          label="Start date"
          name="milestone_start_date"
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          error={fieldErrors.start_date}
        />

        <Input
          label="Target date"
          name="milestone_target_date"
          type="date"
          value={targetDate}
          onChange={(e) => setTargetDate(e.target.value)}
          error={fieldErrors.target_date}
        />
      </div>

      <div className="flex justify-end gap-3 pt-2">
        <Button type="button" variant="secondary" onClick={onCancel} disabled={isSubmitting}>
          Cancel
        </Button>
        <Button type="submit" isLoading={isSubmitting}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}
