import { apiClient } from "@/services/api";
import type {
  AnalyticsOverviewResponse,
  ProductivitySummaryResponse,
} from "@/types/analytics";

export const analyticsService = {
  async getOverview(): Promise<AnalyticsOverviewResponse> {
    const response = await apiClient.get<AnalyticsOverviewResponse>(
      "/analytics/overview",
    );
    return response.data;
  },

  async getProductivity(days: 7 | 30 = 7): Promise<ProductivitySummaryResponse> {
    const response = await apiClient.get<ProductivitySummaryResponse>(
      "/analytics/productivity",
      {
        params: { days },
      },
    );
    return response.data;
  },
};
