import apiClient from './client';
import {
  SystemDataHealthResponse,
  MineDataHealthResponse,
  ModelRegistryResponse,
} from '../types/dataHealth';

export const dataHealthApi = {
  getSystemSummary: async (): Promise<SystemDataHealthResponse> => {
    const response = await apiClient.get<SystemDataHealthResponse>(
      '/data-health/summary'
    );
    return response.data;
  },

  getMineHealth: async (mineId: string): Promise<MineDataHealthResponse> => {
    const response = await apiClient.get<MineDataHealthResponse>(
      `/data-health/mine/${mineId}`
    );
    return response.data;
  },

  getModelRegistry: async (): Promise<ModelRegistryResponse> => {
    const response = await apiClient.get<ModelRegistryResponse>(
      '/data-health/models'
    );
    return response.data;
  },
};
