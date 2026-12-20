import { FormEvent, useState } from "react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import type { Milestone } from "@/types/milestone";
import type { Task, TaskCreateRequest, TaskPriority, TaskStatus } from "@/types/task";

interface TaskFormProps {
  initialValues?: Partial<Task>;
  milestones: Milestone[];
  submitLabel: string;
  isSubmitting: boolean;
  errorMessage?: string | null;
  onSubmit: (values: TaskCreateRequest) => Promise<void> | void;
  onCancel: () => void;
}

interface FieldErrors {
  title?: string;
  estimated_minutes?: string;
  position?: string;
  due_date?: string;
}

export function TaskForm({
  initialValues,
  milestones,
  submitLabel,
  isSubmitting,
  errorMessage,
  onSubmit,
  onCancel,
}: TaskFormProps) {
  const [title, setTitle] = useState(initialValues?.title ?? "");
  const [description, setDescription] = useState(initialValues?.description ?? "");
  const [milestoneId, setMilestoneId] = useState<string>(initialValues?.milestone_id ?? "");
  const [priority, setPriority] = useState<TaskPriority>(initialValues?.priority ?? 3);
  const [status, setStatus] = useState<TaskStatus>(initialValues?.status ?? "not_started");
  const [estimatedMinutes, setEstimatedMinutes] = useState(
    String(initialValues?.estimated_minutes ?? 60)
  );
  const [position, setPosition] = useState(
    initialValues?.position !== undefined ? String(initialValues.position) : ""
  );
  const [startDate, setStartDate] = useState(initialValues?.start_date ?? "");
  const [dueDate, setDueDate] = useState(initialValues?.due_date ?? "");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

  const validate = (): boolean => {
    const errors: FieldErrors = {};
    if (!title.trim()) {
      errors.title = "Task title is required.";
    }
    const mins = Number(estimatedMinutes);
    if (!Number.isInteger(mins) || mins < 1 || mins > 1440) {
      errors.estimated_minutes = "Estimated duration must be between 1 and 1440 minutes.";
    }
    if (position.trim() !== "") {
      const posNum = Number(position);
      if (!Number.isInteger(posNum) || posNum < 0) {
        errors.position = "Order position must be 0 or greater.";
      }
    }
    if (startDate && dueDate && startDate > dueDate) {
      errors.due_date = "Due date must be on or after start date.";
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
      milestone_id: milestoneId || null,
      priority,
      status,
      estimated_minutes: Number(estimatedMinutes),
      ...(position.trim() !== "" ? { position: Number(position) } : {}),
      start_date: startDate || null,
      due_date: dueDate || null,
    });
  };

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      {errorMessage && <Alert variant="error" message={errorMessage} />}

      <Input
        label="Task title"
        name="task_title"
        placeholder="e.g., Solve 30 calculus practice problems"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        error={fieldErrors.title}
        required
      />

      <div className="space-y-1.5">
        <label htmlFor="task-description" className="block text-sm font-medium text-slate-700">
          Description
        </label>
        <textarea
          id="task-description"
          name="task_description"
          rows={2}
          placeholder="Optional details or completion notes..."
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="space-y-1.5">
          <label htmlFor="task-milestone" className="block text-sm font-medium text-slate-700">
            Milestone
          </label>
          <select
            id="task-milestone"
            name="task_milestone"
            value={milestoneId}
            onChange={(e) => setMilestoneId(e.target.value)}
            className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          >
            <option value="">Unassigned</option>
            {milestones.map((m) => (
              <option key={m.id} value={m.id}>
                {m.title}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="task-priority" className="block text-sm font-medium text-slate-700">
            Priority
          </label>
          <select
            id="task-priority"
            name="task_priority"
            value={priority}
            onChange={(e) => setPriority(Number(e.target.value) as TaskPriority)}
            className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          >
            <option value={1}>1 - Lowest</option>
            <option value={2}>2 - Low</option>
            <option value={3}>3 - Medium</option>
            <option value={4}>4 - High</option>
            <option value={5}>5 - Critical</option>
          </select>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="task-status" className="block text-sm font-medium text-slate-700">
            Status
          </label>
          <select
            id="task-status"
            name="task_status"
            value={status}
            onChange={(e) => setStatus(e.target.value as TaskStatus)}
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
          label="Estimated minutes"
          name="task_estimated_minutes"
          type="number"
          min="1"
          max="1440"
          value={estimatedMinutes}
          onChange={(e) => setEstimatedMinutes(e.target.value)}
          error={fieldErrors.estimated_minutes}
        />

        <Input
          label="Order position"
          name="task_position"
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
          name="task_start_date"
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
        />

        <Input
          label="Due date"
          name="task_due_date"
          type="date"
          value={dueDate}
          onChange={(e) => setDueDate(e.target.value)}
          error={fieldErrors.due_date}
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
