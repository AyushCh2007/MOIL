import apiClient from './client';
import {
  ExplorationMapGeoJSONResponse,
  CellDetailResponse,
  ScoreMineResponse,
  ExplorationRegionsResponse,
} from '../types/exploration';

export const explorationApi = {
  getRegions: async (): Promise<ExplorationRegionsResponse> => {
    const response = await apiClient.get<ExplorationRegionsResponse>('/exploration/regions');
    return response.data;
  },

  getExplorationMap: async (
    mineId: string,
    forceRefresh: boolean = false
  ): Promise<ExplorationMapGeoJSONResponse> => {
    const response = await apiClient.get<ExplorationMapGeoJSONResponse>(
      `/exploration/map/${mineId}`,
      {
        params: { force_refresh: forceRefresh },
      }
    );
    return response.data;
  },

  getCellDetails: async (cellId: string): Promise<CellDetailResponse> => {
    const response = await apiClient.get<CellDetailResponse>(`/exploration/cell/${cellId}`);
    return response.data;
  },

  triggerProspectivityScoring: async (mineId: string): Promise<ScoreMineResponse> => {
    const response = await apiClient.post<ScoreMineResponse>(
      '/exploration/score',
      {},
      {
        params: { mine_id: mineId },
      }
    );
    return response.data;
  },
};
