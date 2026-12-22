import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { analyticsService } from "@/services/analyticsService";
import { progressService, type ProgressQueryParams } from "@/services/progressService";
import { goalKeys } from "@/hooks/useGoals";
import { scheduleKeys } from "@/hooks/useSchedule";
import type { ProgressCreateRequest } from "@/types/analytics";

export const analyticsKeys = {
  all: ["analytics"] as const,
  overview: ["analytics", "overview"] as const,
  productivity: (days: 7 | 30) => ["analytics", "productivity", days] as const,
  progress: (params?: ProgressQueryParams) =>
    ["progress", params ?? {}] as const,
};

export function useAnalyticsOverviewQuery() {
  return useQuery({
    queryKey: analyticsKeys.overview,
    queryFn: () => analyticsService.getOverview(),
  });
}

export function useProductivityQuery(days: 7 | 30 = 7) {
  return useQuery({
    queryKey: analyticsKeys.productivity(days),
    queryFn: () => analyticsService.getProductivity(days),
  });
}

export function useProgressListQuery(params?: ProgressQueryParams) {
  return useQuery({
    queryKey: analyticsKeys.progress(params),
    queryFn: () => progressService.listProgress(params),
  });
}

export function useRecordProgressMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: ProgressCreateRequest) =>
      progressService.recordProgress(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: analyticsKeys.all });
      queryClient.invalidateQueries({ queryKey: ["progress"] });
      queryClient.invalidateQueries({ queryKey: scheduleKeys.active });
      queryClient.invalidateQueries({ queryKey: goalKeys.all });
      queryClient.invalidateQueries({ queryKey: ["milestones"] });
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
    },
  });
}
