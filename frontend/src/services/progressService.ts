import { apiClient } from "@/services/api";
import type {
  ProgressCreateRequest,
  ProgressListResponse,
  ProgressResponse,
} from "@/types/analytics";

export interface ProgressQueryParams {
  task_id?: string;
  goal_id?: string;
  limit?: number;
}

export const progressService = {
  async recordProgress(payload: ProgressCreateRequest): Promise<ProgressResponse> {
    const response = await apiClient.post<ProgressResponse>("/progress", payload);
    return response.data;
  },

  async listProgress(params?: ProgressQueryParams): Promise<ProgressListResponse> {
    const response = await apiClient.get<ProgressListResponse>("/progress", {
      params,
    });
    return response.data;
  },
};
