import { apiClient } from "@/services/api";
import type {
  Availability,
  AvailabilityCreateRequest,
  AvailabilityListResponse,
} from "@/types/schedule";

export const availabilityService = {
  async getAvailabilities(): Promise<AvailabilityListResponse> {
    const { data } = await apiClient.get<AvailabilityListResponse>("/availability");
    return data;
  },

  async createAvailability(payload: AvailabilityCreateRequest): Promise<Availability> {
    const { data } = await apiClient.post<Availability>("/availability", payload);
    return data;
  },

  async deleteAvailability(availabilityId: string): Promise<void> {
    await apiClient.delete(`/availability/${availabilityId}`);
  },
};
