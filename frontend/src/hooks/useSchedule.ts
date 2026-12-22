import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { availabilityService } from "@/services/availabilityService";
import { scheduleService } from "@/services/scheduleService";
import type {
  AvailabilityCreateRequest,
  ScheduleAdaptRequest,
  ScheduleGenerateRequest,
  ScheduleItemUpdateRequest,
} from "@/types/schedule";

export const availabilityKeys = {
  all: ["availability"] as const,
};

export const scheduleKeys = {
  active: ["schedule", "active"] as const,
  versions: ["schedule", "versions"] as const,
};

export function useAvailabilitiesQuery() {
  return useQuery({
    queryKey: availabilityKeys.all,
    queryFn: availabilityService.getAvailabilities,
  });
}

export function useCreateAvailabilityMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: AvailabilityCreateRequest) =>
      availabilityService.createAvailability(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: availabilityKeys.all });
    },
  });
}

export function useDeleteAvailabilityMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (availabilityId: string) =>
      availabilityService.deleteAvailability(availabilityId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: availabilityKeys.all });
    },
  });
}

export function useActiveScheduleQuery() {
  return useQuery({
    queryKey: scheduleKeys.active,
    queryFn: scheduleService.getActiveSchedule,
  });
}

export function useScheduleVersionsQuery() {
  return useQuery({
    queryKey: scheduleKeys.versions,
    queryFn: scheduleService.getScheduleVersions,
  });
}

export function useGenerateScheduleMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ScheduleGenerateRequest) =>
      scheduleService.generateSchedule(payload),
    onSuccess: (data) => {
      queryClient.setQueryData(scheduleKeys.active, data);
      queryClient.invalidateQueries({ queryKey: scheduleKeys.versions });
      queryClient.invalidateQueries({ queryKey: ["analytics"] });
    },
  });
}

export function useAdaptScheduleMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ScheduleAdaptRequest = {}) =>
      scheduleService.adaptSchedule(payload),
    onSuccess: (data) => {
      queryClient.setQueryData(scheduleKeys.active, data);
      queryClient.invalidateQueries({ queryKey: scheduleKeys.versions });
      queryClient.invalidateQueries({ queryKey: ["analytics"] });
    },
  });
}

export function useUpdateScheduleItemMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      itemId,
      payload,
    }: {
      itemId: string;
      payload: ScheduleItemUpdateRequest;
    }) => scheduleService.updateScheduleItem(itemId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: scheduleKeys.active });
      queryClient.invalidateQueries({ queryKey: ["analytics"] });
    },
  });
}
