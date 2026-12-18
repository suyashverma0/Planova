import { apiClient } from "@/services/api";
import type {
  Milestone,
  MilestoneCreateRequest,
  MilestoneListResponse,
  MilestoneUpdateRequest,
} from "@/types/milestone";

export const milestoneService = {
  async getMilestones(goalId: string): Promise<MilestoneListResponse> {
    const { data } = await apiClient.get<MilestoneListResponse>(`/goals/${goalId}/milestones`);
    return data;
  },

  async createMilestone(goalId: string, payload: MilestoneCreateRequest): Promise<Milestone> {
    const { data } = await apiClient.post<Milestone>(`/goals/${goalId}/milestones`, payload);
    return data;
  },

  async updateMilestone(milestoneId: string, payload: MilestoneUpdateRequest): Promise<Milestone> {
    const { data } = await apiClient.patch<Milestone>(`/milestones/${milestoneId}`, payload);
    return data;
  },

  async deleteMilestone(milestoneId: string): Promise<void> {
    await apiClient.delete(`/milestones/${milestoneId}`);
  },
};
