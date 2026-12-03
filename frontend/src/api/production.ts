import apiClient from './client';
import {
  ProductionForecastResponse,
  ProductionTrendsResponse,
  RetrainModelRequest,
  RetrainModelResponse,
} from '../types/production';

export const productionApi = {
  getForecast: async (
    mineId: string,
    targetPeriod?: string,
    forceRefresh: boolean = false
  ): Promise<ProductionForecastResponse> => {
    const response = await apiClient.get<ProductionForecastResponse>(
      `/production/forecast/${mineId}`,
      {
        params: {
          target_period: targetPeriod,
          force_refresh: forceRefresh,
        },
      }
    );
    return response.data;
  },

  getTrends: async (
    mineId: string,
    limit: number = 12
  ): Promise<ProductionTrendsResponse> => {
    const response = await apiClient.get<ProductionTrendsResponse>(
      `/production/trends/${mineId}`,
      {
        params: { limit },
      }
    );
    return response.data;
  },

  triggerRetraining: async (
    request: RetrainModelRequest
  ): Promise<RetrainModelResponse> => {
    const response = await apiClient.post<RetrainModelResponse>(
      '/production/train',
      request
    );
    return response.data;
  },
};
