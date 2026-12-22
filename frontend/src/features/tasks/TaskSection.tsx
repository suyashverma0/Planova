import { useState } from "react";
import { CheckSquare, Plus } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { TaskCard } from "@/features/tasks/TaskCard";
import { ProgressLogModal } from "@/features/progress/ProgressLogModal";
import {
  CreateTaskDialog,
  DeleteTaskDialog,
  EditTaskDialog,
  TaskDependencyDialog,
} from "@/features/tasks/TaskDialogs";
import { useMilestonesQuery } from "@/hooks/useMilestones";
import {
  useAddTaskDependencyMutation,
  useCreateTaskMutation,
  useDeleteTaskMutation,
  useGoalTasksQuery,
  useRemoveTaskDependencyMutation,
  useUpdateTaskMutation,
} from "@/hooks/useTasks";
import { getApiErrorMessage } from "@/services/api";
import type { Goal } from "@/types/goal";
import type { Task, TaskCreateRequest, TaskStatus } from "@/types/task";

interface TaskSectionProps {
  goal: Goal;
}

export function TaskSection({ goal }: TaskSectionProps) {
  const [statusFilter, setStatusFilter] = useState<TaskStatus | "">("");
  const [bucketFilter, setBucketFilter] = useState<string>("all"); // "all" | "unassigned" | milestoneId
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  const [deletingTask, setDeletingTask] = useState<Task | null>(null);
  const [loggingTask, setLoggingTask] = useState<Task | null>(null);
  const [dependencyTaskId, setDependencyTaskId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  const { data: milestonesData } = useMilestonesQuery(goal.id);
  const milestones = milestonesData?.items ?? [];
  const milestoneTitleById = new Map(milestones.map((m) => [m.id, m.title]));

  const { data, isLoading, isError, error } = useGoalTasksQuery(goal.id);
  const createMutation = useCreateTaskMutation(goal.id);
  const updateMutation = useUpdateTaskMutation(goal.id);
  const deleteMutation = useDeleteTaskMutation(goal.id);
  const addDepMutation = useAddTaskDependencyMutation(goal.id);
  const removeDepMutation = useRemoveTaskDependencyMutation(goal.id);

  const allTasks = data?.items ?? [];
  const filteredTasks = allTasks.filter((task) => {
    if (statusFilter && task.status !== statusFilter) return false;
    if (bucketFilter === "unassigned" && task.milestone_id !== null) return false;
    if (bucketFilter !== "all" && bucketFilter !== "unassigned" && task.milestone_id !== bucketFilter) {
      return false;
    }
    return true;
  });

  const activeDependencyTask = dependencyTaskId
    ? allTasks.find((t) => t.id === dependencyTaskId) ?? null
    : null;

  const handleCreate = async (values: TaskCreateRequest) => {
    setActionError(null);
    await createMutation.mutateAsync(values);
    setIsCreateOpen(false);
  };

  const handleEdit = async (values: TaskCreateRequest) => {
    if (!editingTask) return;
    setActionError(null);
    await updateMutation.mutateAsync({ taskId: editingTask.id, payload: values });
    setEditingTask(null);
  };

  const handleStatusChange = async (taskId: string, status: TaskStatus) => {
    setActionError(null);
    try {
      await updateMutation.mutateAsync({ taskId, payload: { status } });
    } catch (err) {
      setActionError(getApiErrorMessage(err, "Failed to update task status."));
    }
  };

  const handleDelete = async () => {
    if (!deletingTask) return;
    setActionError(null);
    try {
      await deleteMutation.mutateAsync(deletingTask.id);
      setDeletingTask(null);
    } catch (err) {
      setActionError(getApiErrorMessage(err, "Failed to delete task."));
    }
  };

  const progress = data?.progress;

  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle className="flex items-center gap-2">
            <CheckSquare className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            Tasks
          </CardTitle>
          <CardDescription>
            Manage actionable tasks, milestone assignments, and prerequisite dependencies.
          </CardDescription>
        </div>

        <Button
          type="button"
          size="sm"
          onClick={() => {
            createMutation.reset();
            setIsCreateOpen(true);
          }}
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add task
        </Button>
      </CardHeader>

      <CardContent className="space-y-4">
        {actionError && <Alert variant="error" message={actionError} />}
        {actionSuccess && <Alert variant="success" message={actionSuccess} />}

        {isLoading ? (
          <div className="py-8">
            <Spinner label="Loading tasks..." />
          </div>
        ) : isError ? (
          <Alert
            variant="error"
            message={getApiErrorMessage(error, "Failed to load tasks.")}
          />
        ) : (
          <>
            {progress && (
              <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium text-slate-700">Task Progress</span>
                  <span className="font-semibold text-slate-900">
                    {progress.progress_percentage}% ({progress.completed_count}/
                    {progress.active_count} tasks)
                  </span>
                </div>
                <div
                  role="progressbar"
                  aria-valuenow={progress.progress_percentage}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label="Goal task progress"
                  className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200"
                >
                  <div
                    className="h-full rounded-full bg-indigo-600 transition-all duration-200"
                    style={{ width: `${progress.progress_percentage}%` }}
                  />
                </div>
              </div>
            )}

            <div className="flex flex-col gap-3 sm:flex-row">
              <select
                aria-label="Filter tasks by milestone"
                value={bucketFilter}
                onChange={(e) => setBucketFilter(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              >
                <option value="all">All milestones &amp; unassigned</option>
                <option value="unassigned">Unassigned only</option>
                {milestones.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.title}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter tasks by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as TaskStatus | "")}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              >
                <option value="">All statuses</option>
                <option value="not_started">Not Started</option>
                <option value="in_progress">In Progress</option>
                <option value="completed">Completed</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </div>

            {filteredTasks.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-300 py-8 text-center">
                <p className="text-sm font-medium text-slate-900">
                  {allTasks.length === 0 ? "No tasks yet" : "No matching tasks"}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {allTasks.length === 0
                    ? "Add your first task to start breaking down this goal."
                    : "Try adjusting your milestone or status filters."}
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {filteredTasks.map((task) => (
                  <TaskCard
                    key={task.id}
                    task={task}
                    milestoneTitle={
                      task.milestone_id ? milestoneTitleById.get(task.milestone_id) ?? null : null
                    }
                    isUpdatingStatus={updateMutation.isPending}
                    onStatusChange={handleStatusChange}
                    onLogProgress={(t) => {
                      setActionError(null);
                      setActionSuccess(null);
                      setLoggingTask(t);
                    }}
                    onManageDependencies={(t) => {
                      addDepMutation.reset();
                      removeDepMutation.reset();
                      setDependencyTaskId(t.id);
                    }}
                    onEdit={(t) => {
                      updateMutation.reset();
                      setEditingTask(t);
                    }}
                    onDelete={setDeletingTask}
                  />
                ))}
              </div>
            )}
          </>
        )}
      </CardContent>

      <CreateTaskDialog
        isOpen={isCreateOpen}
        milestones={milestones}
        isSubmitting={createMutation.isPending}
        errorMessage={
          createMutation.isError
            ? getApiErrorMessage(createMutation.error, "Failed to create task.")
            : null
        }
        onSubmit={handleCreate}
        onClose={() => setIsCreateOpen(false)}
      />

      <EditTaskDialog
        task={editingTask}
        milestones={milestones}
        isSubmitting={updateMutation.isPending}
        errorMessage={
          updateMutation.isError
            ? getApiErrorMessage(updateMutation.error, "Failed to update task.")
            : null
        }
        onSubmit={handleEdit}
        onClose={() => setEditingTask(null)}
      />

      <DeleteTaskDialog
        task={deletingTask}
        isDeleting={deleteMutation.isPending}
        onConfirm={handleDelete}
        onClose={() => setDeletingTask(null)}
      />

      {loggingTask && (
        <ProgressLogModal
          key={loggingTask.id}
          isOpen={Boolean(loggingTask)}
          taskId={loggingTask.id}
          taskTitle={loggingTask.title}
          defaultMinutes={loggingTask.estimated_minutes}
          onSuccess={(record) => {
            setActionSuccess(
              `Progress recorded (${record.event_type}, ${record.actual_minutes}m).`,
            );
          }}
          onClose={() => setLoggingTask(null)}
        />
      )}

      <TaskDependencyDialog
        task={activeDependencyTask}
        allGoalTasks={allTasks}
        isMutating={addDepMutation.isPending || removeDepMutation.isPending}
        errorMessage={
          addDepMutation.isError
            ? getApiErrorMessage(addDepMutation.error, "Failed to add dependency.")
            : removeDepMutation.isError
              ? getApiErrorMessage(removeDepMutation.error, "Failed to remove dependency.")
              : null
        }
        onAddDependency={async (predecessorTaskId) => {
          if (!activeDependencyTask) return;
          await addDepMutation.mutateAsync({
            taskId: activeDependencyTask.id,
            payload: { predecessor_task_id: predecessorTaskId },
          });
        }}
        onRemoveDependency={async (predecessorTaskId) => {
          if (!activeDependencyTask) return;
          await removeDepMutation.mutateAsync({
            taskId: activeDependencyTask.id,
            predecessorTaskId,
          });
        }}
        onClose={() => setDependencyTaskId(null)}
      />
    </Card>
  );
}
