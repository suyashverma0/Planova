import { apiClient } from "@/services/api";
import type {
  ScheduleAdaptRequest,
  ScheduleGenerateRequest,
  ScheduleItem,
  ScheduleItemUpdateRequest,
  ScheduleResponse,
  ScheduleVersionListResponse,
} from "@/types/schedule";

export const scheduleService = {
  async getActiveSchedule(): Promise<ScheduleResponse> {
    const { data } = await apiClient.get<ScheduleResponse>("/schedules/active");
    return data;
  },

  async generateSchedule(payload: ScheduleGenerateRequest): Promise<ScheduleResponse> {
    const { data } = await apiClient.post<ScheduleResponse>("/schedules/generate", payload);
    return data;
  },

  async adaptSchedule(payload: ScheduleAdaptRequest = {}): Promise<ScheduleResponse> {
    const { data } = await apiClient.post<ScheduleResponse>("/schedules/adapt", payload);
    return data;
  },

  async getScheduleVersions(): Promise<ScheduleVersionListResponse> {
    const { data } = await apiClient.get<ScheduleVersionListResponse>("/schedules/versions");
    return data;
  },

  async updateScheduleItem(
    itemId: string,
    payload: ScheduleItemUpdateRequest
  ): Promise<ScheduleItem> {
    const { data } = await apiClient.patch<ScheduleItem>(`/schedules/items/${itemId}`, payload);
    return data;
  },
};
