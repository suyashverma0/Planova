import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { GoalListFilters, goalService } from "@/services/goalService";
import type { GoalCreateRequest, GoalUpdateRequest } from "@/types/goal";

export const goalKeys = {
  all: ["goals"] as const,
  list: (filters?: GoalListFilters) => ["goals", "list", filters ?? {}] as const,
  detail: (goalId: string) => ["goals", "detail", goalId] as const,
};

export function useGoalsQuery(filters?: GoalListFilters) {
  return useQuery({
    queryKey: goalKeys.list(filters),
    queryFn: () => goalService.getGoals(filters),
  });
}

export function useGoalQuery(goalId: string) {
  return useQuery({
    queryKey: goalKeys.detail(goalId),
    queryFn: () => goalService.getGoalById(goalId),
    enabled: Boolean(goalId),
  });
}

export function useCreateGoalMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: GoalCreateRequest) => goalService.createGoal(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: goalKeys.all });
    },
  });
}

export function useUpdateGoalMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: GoalUpdateRequest) => goalService.updateGoal(goalId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(goalKeys.detail(goalId), updated);
      queryClient.invalidateQueries({ queryKey: goalKeys.all });
    },
  });
}

export function useDeleteGoalMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (goalId: string) => goalService.deleteGoal(goalId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: goalKeys.all });
    },
  });
}
