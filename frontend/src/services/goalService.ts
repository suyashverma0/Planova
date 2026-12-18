import { apiClient } from "@/services/api";
import type {
  Goal,
  GoalCreateRequest,
  GoalListResponse,
  GoalStatus,
  GoalUpdateRequest,
} from "@/types/goal";

export interface GoalListFilters {
  status?: GoalStatus | "";
  search?: string;
}

export const goalService = {
  async createGoal(payload: GoalCreateRequest): Promise<Goal> {
    const { data } = await apiClient.post<Goal>("/goals", payload);
    return data;
  },

  async getGoals(filters?: GoalListFilters): Promise<GoalListResponse> {
    const params: Record<string, string> = {};
    if (filters?.status) {
      params.status = filters.status;
    }
    if (filters?.search?.trim()) {
      params.search = filters.search.trim();
    }
    const { data } = await apiClient.get<GoalListResponse>("/goals", { params });
    return data;
  },

  async getGoalById(goalId: string): Promise<Goal> {
    const { data } = await apiClient.get<Goal>(`/goals/${goalId}`);
    return data;
  },

  async updateGoal(goalId: string, payload: GoalUpdateRequest): Promise<Goal> {
    const { data } = await apiClient.patch<Goal>(`/goals/${goalId}`, payload);
    return data;
  },

  async deleteGoal(goalId: string): Promise<void> {
    await apiClient.delete(`/goals/${goalId}`);
  },
};
