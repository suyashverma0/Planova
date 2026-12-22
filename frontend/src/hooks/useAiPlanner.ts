import { useMutation, useQueryClient } from "@tanstack/react-query";
import { aiPlannerService } from "@/services/aiPlannerService";
import { goalKeys } from "@/hooks/useGoals";
import { analyticsKeys } from "@/hooks/useAnalytics";
import type { GoalApproveRequest, GoalParseRequest } from "@/types/aiPlanner";

export function useParseGoalMutation() {
  return useMutation({
    mutationFn: (payload: GoalParseRequest) => aiPlannerService.parseGoal(payload),
  });
}

export function useApprovePlanMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      payload,
      idempotencyKey,
    }: {
      payload: GoalApproveRequest;
      idempotencyKey: string;
    }) => aiPlannerService.approvePlan(payload, idempotencyKey),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: goalKeys.all });
      queryClient.invalidateQueries({ queryKey: analyticsKeys.all });
      queryClient.invalidateQueries({ queryKey: ["milestones"] });
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
    },
  });
}
