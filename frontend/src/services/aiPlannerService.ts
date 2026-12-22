import { apiClient } from "@/services/api";
import type {
  GoalApproveRequest,
  GoalApproveResponse,
  GoalParseRequest,
  GoalParseResponse,
} from "@/types/aiPlanner";

export const aiPlannerService = {
  async parseGoal(payload: GoalParseRequest): Promise<GoalParseResponse> {
    const response = await apiClient.post<GoalParseResponse>("/ai/goals/parse", payload, {
      timeout: 125000,
    });
    return response.data;
  },

  async approvePlan(
    payload: GoalApproveRequest,
    idempotencyKey: string,
  ): Promise<GoalApproveResponse> {
    const response = await apiClient.post<GoalApproveResponse>(
      "/ai/goals/approve",
      {
        ...payload,
        idempotency_key: idempotencyKey,
      },
      {
        headers: {
          "Idempotency-Key": idempotencyKey,
        },
      },
    );
    return response.data;
  },
};
