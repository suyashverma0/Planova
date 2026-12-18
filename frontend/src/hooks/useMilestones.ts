import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { goalKeys } from "@/hooks/useGoals";
import { milestoneService } from "@/services/milestoneService";
import type { MilestoneCreateRequest, MilestoneUpdateRequest } from "@/types/milestone";

export const milestoneKeys = {
  list: (goalId: string) => ["milestones", "goal", goalId] as const,
};

export function useMilestonesQuery(goalId: string) {
  return useQuery({
    queryKey: milestoneKeys.list(goalId),
    queryFn: () => milestoneService.getMilestones(goalId),
    enabled: Boolean(goalId),
  });
}

export function useCreateMilestoneMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: MilestoneCreateRequest) => milestoneService.createMilestone(goalId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: milestoneKeys.list(goalId) });
      queryClient.invalidateQueries({ queryKey: goalKeys.all });
    },
  });
}

export function useUpdateMilestoneMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ milestoneId, payload }: { milestoneId: string; payload: MilestoneUpdateRequest }) =>
      milestoneService.updateMilestone(milestoneId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: milestoneKeys.list(goalId) });
      queryClient.invalidateQueries({ queryKey: goalKeys.all });
    },
  });
}

export function useDeleteMilestoneMutation(goalId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (milestoneId: string) => milestoneService.deleteMilestone(milestoneId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: milestoneKeys.list(goalId) });
      queryClient.invalidateQueries({ queryKey: goalKeys.all });
    },
  });
}
