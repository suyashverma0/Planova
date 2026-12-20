import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { GoalTaskFilters, taskService } from "@/services/taskService";
import type {
  TaskCreateRequest,
  TaskDependencyCreateRequest,
  TaskUpdateRequest,
} from "@/types/task";

export const taskKeys = {
  all: ["tasks"] as const,
  byGoal: (goalId: string) => ["tasks", "goal", goalId] as const,
  list: (goalId: string, filters?: GoalTaskFilters) =>
    ["tasks", "goal", goalId, filters ?? {}] as const,
};

export function useGoalTasksQuery(goalId: string, filters?: GoalTaskFilters) {
  return useQuery({
    queryKey: taskKeys.list(goalId, filters),
    queryFn: () => taskService.getTasksByGoal(goalId, filters),
    enabled: Boolean(goalId),
  });
}

export function useCreateTaskMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: TaskCreateRequest) => taskService.createTask(goalId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.byGoal(goalId) });
    },
  });
}

export function useUpdateTaskMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ taskId, payload }: { taskId: string; payload: TaskUpdateRequest }) =>
      taskService.updateTask(taskId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.byGoal(goalId) });
    },
  });
}

export function useDeleteTaskMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (taskId: string) => taskService.deleteTask(taskId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.byGoal(goalId) });
    },
  });
}

export function useAddTaskDependencyMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      taskId,
      payload,
    }: {
      taskId: string;
      payload: TaskDependencyCreateRequest;
    }) => taskService.addDependency(taskId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.byGoal(goalId) });
    },
  });
}

export function useRemoveTaskDependencyMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      taskId,
      predecessorTaskId,
    }: {
      taskId: string;
      predecessorTaskId: string;
    }) => taskService.removeDependency(taskId, predecessorTaskId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: taskKeys.byGoal(goalId) });
    },
  });
}
