import apiClient from './client';
import {
  RecommendationListResponse,
  ApprovalUpdateRequest,
  ApprovalUpdateResponse,
} from '../types/recommendations';

export const recommendationsApi = {
  getRecommendations: async (
    mineId: string,
    forceRegenerate: boolean = false
  ): Promise<RecommendationListResponse> => {
    const response = await apiClient.get<RecommendationListResponse>(
      `/recommendations/${mineId}`,
      {
        params: { force_regenerate: forceRegenerate },
      }
    );
    return response.data;
  },

  generateRecommendations: async (
    mineId: string,
    operationalContext?: Record<string, any>
  ): Promise<RecommendationListResponse> => {
    const response = await apiClient.post<RecommendationListResponse>(
      `/recommendations/generate/${mineId}`,
      operationalContext
    );
    return response.data;
  },

  updateStatus: async (
    recommendationId: number,
    request: ApprovalUpdateRequest
  ): Promise<ApprovalUpdateResponse> => {
    const response = await apiClient.post<ApprovalUpdateResponse>(
      `/recommendations/${recommendationId}/status`,
      request
    );
    return response.data;
  },
};
