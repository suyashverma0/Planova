import { FormEvent, useState } from "react";
import { AlertTriangle, CheckCircle2, Plus, Trash2 } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import type {
  GoalApproveRequest,
  GoalParseResponse,
  ParsedGoalDraft,
  ParsedMilestoneDraft,
  ParsedTaskDraft,
} from "@/types/aiPlanner";
import type { GoalPriority } from "@/types/goal";

interface PlanPreviewEditorProps {
  draft: GoalParseResponse;
  isApproving: boolean;
  errorMessage?: string | null;
  onApprove: (payload: GoalApproveRequest) => void;
  onDiscard: () => void;
}

export function PlanPreviewEditor({
  draft,
  isApproving,
  errorMessage,
  onApprove,
  onDiscard,
}: PlanPreviewEditorProps) {
  const [goal, setGoal] = useState<ParsedGoalDraft>(draft.goal);
  const [milestones, setMilestones] = useState<ParsedMilestoneDraft[]>(draft.milestones);
  const [tasks, setTasks] = useState<ParsedTaskDraft[]>(draft.tasks);
  const [validationError, setValidationError] = useState<string | null>(null);

  const handleAddMilestone = () => {
    const nextIdx = milestones.length + 1;
    const cid = `m_${Date.now()}_${nextIdx}`;
    setMilestones((prev) => [
      ...prev,
      {
        client_id: cid,
        title: `Milestone ${nextIdx}`,
        description: null,
        position: prev.length,
        start_date: null,
        target_date: null,
      },
    ]);
  };

  const handleRemoveMilestone = (clientId: string) => {
    setMilestones((prev) =>
      prev
        .filter((m) => m.client_id !== clientId)
        .map((m, idx) => ({ ...m, position: idx })),
    );
    setTasks((prev) =>
      prev.map((t) =>
        t.milestone_client_id === clientId ? { ...t, milestone_client_id: null } : t,
      ),
    );
  };

  const handleAddTask = () => {
    const nextIdx = tasks.length + 1;
    const cid = `t_${Date.now()}_${nextIdx}`;
    setTasks((prev) => [
      ...prev,
      {
        client_id: cid,
        milestone_client_id: milestones[0]?.client_id ?? null,
        title: `New Task ${nextIdx}`,
        description: null,
        estimated_minutes: 60,
        priority: 3,
        position: prev.length,
        start_date: null,
        due_date: null,
        depends_on_client_ids: [],
      },
    ]);
  };

  const handleRemoveTask = (clientId: string) => {
    setTasks((prev) =>
      prev
        .filter((t) => t.client_id !== clientId)
        .map((t, idx) => ({
          ...t,
          position: idx,
          depends_on_client_ids: t.depends_on_client_ids.filter((id) => id !== clientId),
        })),
    );
  };

  const handleToggleDependency = (taskClientId: string, predClientId: string) => {
    setTasks((prev) =>
      prev.map((t) => {
        if (t.client_id !== taskClientId) return t;
        const exists = t.depends_on_client_ids.includes(predClientId);
        return {
          ...t,
          depends_on_client_ids: exists
            ? t.depends_on_client_ids.filter((id) => id !== predClientId)
            : [...t.depends_on_client_ids, predClientId],
        };
      }),
    );
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (isApproving) return;

    if (!goal.title.trim()) {
      setValidationError("Goal title is required.");
      return;
    }
    if (goal.start_date && goal.target_deadline && goal.start_date > goal.target_deadline) {
      setValidationError("Goal target deadline must be on or after start date.");
      return;
    }

    for (const m of milestones) {
      if (!m.title.trim()) {
        setValidationError("Every milestone must have a title.");
        return;
      }
      if (m.start_date && m.target_date && m.start_date > m.target_date) {
        setValidationError(`Milestone "${m.title}" target date cannot precede start date.`);
        return;
      }
    }

    if (tasks.length === 0) {
      setValidationError("Include at least one task before approving the plan.");
      return;
    }

    for (const t of tasks) {
      if (!t.title.trim()) {
        setValidationError("Every task must have a title.");
        return;
      }
      if (t.estimated_minutes < 1 || t.estimated_minutes > 1440) {
        setValidationError(`Task "${t.title}" duration must be between 1 and 1440 minutes.`);
        return;
      }
      if (t.priority < 1 || t.priority > 5) {
        setValidationError(`Task "${t.title}" priority must be between 1 and 5.`);
        return;
      }
      if (t.start_date && t.due_date && t.start_date > t.due_date) {
        setValidationError(`Task "${t.title}" due date cannot precede start date.`);
        return;
      }
    }

    setValidationError(null);
    onApprove({
      goal: {
        ...goal,
        title: goal.title.trim(),
        category: goal.category.trim() || "general",
        description: goal.description?.trim() || null,
      },
      milestones: milestones.map((m, idx) => ({
        ...m,
        title: m.title.trim(),
        description: m.description?.trim() || null,
        position: idx,
      })),
      tasks: tasks.map((t, idx) => ({
        ...t,
        title: t.title.trim(),
        description: t.description?.trim() || null,
        position: idx,
      })),
    });
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-6 rounded-2xl border border-slate-800 bg-slate-950 p-6 text-slate-100 shadow-lg"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center rounded-full bg-amber-500/20 px-2.5 py-0.5 text-xs font-medium text-amber-300 ring-1 ring-amber-500/40">
              AI Draft — Not Saved Yet
            </span>
            <span className="text-xs text-slate-400">Model: {draft.model}</span>
          </div>
          <h2 className="mt-2 text-lg font-semibold text-white">Review &amp; Edit Generated Plan</h2>
        </div>

        <Button type="button" variant="secondary" size="sm" onClick={onDiscard} disabled={isApproving}>
          Discard Draft
        </Button>
      </div>

      {draft.missing_info.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">
          <div className="flex items-center gap-2 font-medium text-amber-300">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Missing information noticed by AI</span>
          </div>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs text-amber-100/90">
            {draft.missing_info.map((info) => (
              <li key={info}>{info}</li>
            ))}
          </ul>
        </div>
      )}

      {draft.warnings.length > 0 && (
        <Alert variant="info" message={draft.warnings.join(" ")} />
      )}

      {(validationError || errorMessage) && (
        <Alert variant="error" message={validationError ?? errorMessage!} />
      )}

      {/* Goal Section */}
      <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-indigo-300">
          1. Goal Details
        </h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1 sm:col-span-2">
            <label htmlFor="draft-goal-title" className="block text-xs font-medium text-slate-300">
              Goal Title
            </label>
            <input
              id="draft-goal-title"
              type="text"
              value={goal.title}
              onChange={(e) => setGoal({ ...goal, title: e.target.value })}
              className="block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-400 focus:outline-none"
            />
          </div>

          <div className="space-y-1 sm:col-span-2">
            <label
              htmlFor="draft-goal-description"
              className="block text-xs font-medium text-slate-300"
            >
              Goal Description
            </label>
            <textarea
              id="draft-goal-description"
              rows={2}
              value={goal.description ?? ""}
              onChange={(e) => setGoal({ ...goal, description: e.target.value || null })}
              className="block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-400 focus:outline-none"
            />
          </div>

          <div className="space-y-1">
            <label
              htmlFor="draft-goal-priority"
              className="block text-xs font-medium text-slate-300"
            >
              Priority
            </label>
            <select
              id="draft-goal-priority"
              value={goal.priority}
              onChange={(e) => setGoal({ ...goal, priority: e.target.value as GoalPriority })}
              className="block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-400 focus:outline-none"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
            </select>
          </div>

          <div className="space-y-1">
            <label
              htmlFor="draft-goal-category"
              className="block text-xs font-medium text-slate-300"
            >
              Category
            </label>
            <input
              id="draft-goal-category"
              type="text"
              value={goal.category}
              onChange={(e) => setGoal({ ...goal, category: e.target.value })}
              className="block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-400 focus:outline-none"
            />
          </div>

          <div className="space-y-1">
            <label
              htmlFor="draft-goal-start"
              className="block text-xs font-medium text-slate-300"
            >
              Start Date
            </label>
            <input
              id="draft-goal-start"
              type="date"
              value={goal.start_date ?? ""}
              onChange={(e) => setGoal({ ...goal, start_date: e.target.value || null })}
              className="block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-400 focus:outline-none"
            />
          </div>

          <div className="space-y-1">
            <label
              htmlFor="draft-goal-deadline"
              className="block text-xs font-medium text-slate-300"
            >
              Target Date
            </label>
            <input
              id="draft-goal-deadline"
              type="date"
              value={goal.target_deadline ?? ""}
              onChange={(e) => setGoal({ ...goal, target_deadline: e.target.value || null })}
              className="block w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-400 focus:outline-none"
            />
          </div>
        </div>
      </div>

      {/* Milestones Section */}
      <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold uppercase tracking-wider text-indigo-300">
            2. Milestones ({milestones.length})
          </h3>
          <Button type="button" variant="secondary" size="sm" onClick={handleAddMilestone}>
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add Milestone
          </Button>
        </div>

        {milestones.length === 0 ? (
          <p className="text-xs text-slate-400">
            No milestones yet. Tasks will be created directly under the goal.
          </p>
        ) : (
          <div className="space-y-3">
            {milestones.map((milestone, idx) => (
              <div
                key={milestone.client_id}
                className="space-y-3 rounded-lg border border-slate-800 bg-slate-950/90 p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-400">
                    Milestone #{idx + 1}
                  </span>
                  <button
                    type="button"
                    aria-label={`Remove milestone ${milestone.title}`}
                    onClick={() => handleRemoveMilestone(milestone.client_id)}
                    className="rounded p-1 text-rose-400 hover:bg-rose-500/10 hover:text-rose-300"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="sm:col-span-2">
                    <label
                      htmlFor={`m-title-${milestone.client_id}`}
                      className="block text-xs text-slate-400"
                    >
                      Title
                    </label>
                    <input
                      id={`m-title-${milestone.client_id}`}
                      type="text"
                      value={milestone.title}
                      onChange={(e) =>
                        setMilestones((prev) =>
                          prev.map((m) =>
                            m.client_id === milestone.client_id
                              ? { ...m, title: e.target.value }
                              : m,
                          ),
                        )
                      }
                      className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor={`m-target-${milestone.client_id}`}
                      className="block text-xs text-slate-400"
                    >
                      Target Date
                    </label>
                    <input
                      id={`m-target-${milestone.client_id}`}
                      type="date"
                      value={milestone.target_date ?? ""}
                      onChange={(e) =>
                        setMilestones((prev) =>
                          prev.map((m) =>
                            m.client_id === milestone.client_id
                              ? { ...m, target_date: e.target.value || null }
                              : m,
                          ),
                        )
                      }
                      className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor={`m-desc-${milestone.client_id}`}
                    className="block text-xs text-slate-400"
                  >
                    Description
                  </label>
                  <input
                    id={`m-desc-${milestone.client_id}`}
                    type="text"
                    value={milestone.description ?? ""}
                    onChange={(e) =>
                      setMilestones((prev) =>
                        prev.map((m) =>
                          m.client_id === milestone.client_id
                            ? { ...m, description: e.target.value || null }
                            : m,
                        ),
                      )
                    }
                    className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Tasks Section */}
      <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold uppercase tracking-wider text-indigo-300">
            3. Tasks ({tasks.length})
          </h3>
          <Button type="button" variant="secondary" size="sm" onClick={handleAddTask}>
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add Task
          </Button>
        </div>

        <div className="space-y-3">
          {tasks.map((task, idx) => (
            <div
              key={task.client_id}
              className="space-y-3 rounded-lg border border-slate-800 bg-slate-950/90 p-3.5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-400">Task #{idx + 1}</span>
                <button
                  type="button"
                  aria-label={`Remove task ${task.title}`}
                  onClick={() => handleRemoveTask(task.client_id)}
                  className="rounded p-1 text-rose-400 hover:bg-rose-500/10 hover:text-rose-300"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor={`t-title-${task.client_id}`}
                    className="block text-xs text-slate-400"
                  >
                    Task Title
                  </label>
                  <input
                    id={`t-title-${task.client_id}`}
                    type="text"
                    value={task.title}
                    onChange={(e) =>
                      setTasks((prev) =>
                        prev.map((t) =>
                          t.client_id === task.client_id ? { ...t, title: e.target.value } : t,
                        ),
                      )
                    }
                    className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                  />
                </div>

                <div>
                  <label
                    htmlFor={`t-milestone-${task.client_id}`}
                    className="block text-xs text-slate-400"
                  >
                    Milestone
                  </label>
                  <select
                    id={`t-milestone-${task.client_id}`}
                    value={task.milestone_client_id ?? ""}
                    onChange={(e) =>
                      setTasks((prev) =>
                        prev.map((t) =>
                          t.client_id === task.client_id
                            ? { ...t, milestone_client_id: e.target.value || null }
                            : t,
                        ),
                      )
                    }
                    className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                  >
                    <option value="">Unassigned</option>
                    {milestones.map((m) => (
                      <option key={m.client_id} value={m.client_id}>
                        {m.title}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label
                  htmlFor={`t-desc-${task.client_id}`}
                  className="block text-xs text-slate-400"
                >
                  Description
                </label>
                <input
                  id={`t-desc-${task.client_id}`}
                  type="text"
                  value={task.description ?? ""}
                  onChange={(e) =>
                    setTasks((prev) =>
                      prev.map((t) =>
                        t.client_id === task.client_id
                          ? { ...t, description: e.target.value || null }
                          : t,
                      ),
                    )
                  }
                  className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label
                    htmlFor={`t-minutes-${task.client_id}`}
                    className="block text-xs text-slate-400"
                  >
                    Duration (min)
                  </label>
                  <input
                    id={`t-minutes-${task.client_id}`}
                    type="number"
                    min={1}
                    max={1440}
                    value={task.estimated_minutes}
                    onChange={(e) =>
                      setTasks((prev) =>
                        prev.map((t) =>
                          t.client_id === task.client_id
                            ? { ...t, estimated_minutes: Number(e.target.value) || 1 }
                            : t,
                        ),
                      )
                    }
                    className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                  />
                </div>

                <div>
                  <label
                    htmlFor={`t-priority-${task.client_id}`}
                    className="block text-xs text-slate-400"
                  >
                    Priority (1-5)
                  </label>
                  <input
                    id={`t-priority-${task.client_id}`}
                    type="number"
                    min={1}
                    max={5}
                    value={task.priority}
                    onChange={(e) =>
                      setTasks((prev) =>
                        prev.map((t) =>
                          t.client_id === task.client_id
                            ? { ...t, priority: Number(e.target.value) || 3 }
                            : t,
                        ),
                      )
                    }
                    className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                  />
                </div>

                <div>
                  <label
                    htmlFor={`t-due-${task.client_id}`}
                    className="block text-xs text-slate-400"
                  >
                    Due Date
                  </label>
                  <input
                    id={`t-due-${task.client_id}`}
                    type="date"
                    value={task.due_date ?? ""}
                    onChange={(e) =>
                      setTasks((prev) =>
                        prev.map((t) =>
                          t.client_id === task.client_id
                            ? { ...t, due_date: e.target.value || null }
                            : t,
                        ),
                      )
                    }
                    className="mt-1 block w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
                  />
                </div>
              </div>

              {tasks.length > 1 && (
                <div>
                  <p className="text-xs text-slate-400">Depends on:</p>
                  <div className="mt-1.5 flex flex-wrap gap-2">
                    {tasks
                      .filter((other) => other.client_id !== task.client_id)
                      .map((other) => {
                        const checked = task.depends_on_client_ids.includes(other.client_id);
                        return (
                          <label
                            key={other.client_id}
                            className={`inline-flex cursor-pointer items-center gap-1.5 rounded-md border px-2 py-1 text-xs ${
                              checked
                                ? "border-indigo-500/60 bg-indigo-500/20 text-indigo-200"
                                : "border-slate-700 bg-slate-900 text-slate-300"
                            }`}
                          >
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() =>
                                handleToggleDependency(task.client_id, other.client_id)
                              }
                              className="h-3 w-3 rounded border-slate-600"
                            />
                            <span>{other.title}</span>
                          </label>
                        );
                      })}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-3 border-t border-slate-800 pt-4">
        <Button type="button" variant="secondary" onClick={onDiscard} disabled={isApproving}>
          Discard Draft
        </Button>
        <Button type="submit" isLoading={isApproving} disabled={isApproving}>
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
          {isApproving ? "Saving Plan..." : "Approve Plan"}
        </Button>
      </div>
    </form>
  );
}
