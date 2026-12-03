import apiClient from './client';
import {
  SatelliteIngestItem,
  GeologyIngestItem,
  BoreholeIngestItem,
  ProductionRecordItem,
  IngestionSummaryResponse,
  CellVectorResponse,
  IngestSuccessResponse,
} from '../types/ingestion';

export const ingestionApi = {
  getSummary: async (mineId: string): Promise<IngestionSummaryResponse> => {
    const response = await apiClient.get<IngestionSummaryResponse>(
      `/ingestion/summary/${mineId}`
    );
    return response.data;
  },

  getCellVector: async (cellId: string): Promise<CellVectorResponse> => {
    const response = await apiClient.get<CellVectorResponse>(
      `/ingestion/cell-vector/${cellId}`
    );
    return response.data;
  },

  ingestSatellite: async (
    items: SatelliteIngestItem[]
  ): Promise<IngestSuccessResponse> => {
    const response = await apiClient.post<IngestSuccessResponse>(
      '/ingestion/satellite',
      items
    );
    return response.data;
  },

  ingestGeology: async (
    items: GeologyIngestItem[]
  ): Promise<IngestSuccessResponse> => {
    const response = await apiClient.post<IngestSuccessResponse>(
      '/ingestion/geology',
      items
    );
    return response.data;
  },

  ingestBorehole: async (
    items: BoreholeIngestItem[]
  ): Promise<IngestSuccessResponse> => {
    const response = await apiClient.post<IngestSuccessResponse>(
      '/ingestion/borehole',
      items
    );
    return response.data;
  },

  ingestProduction: async (
    items: ProductionRecordItem[]
  ): Promise<IngestSuccessResponse> => {
    const response = await apiClient.post<IngestSuccessResponse>(
      '/ingestion/production',
      items
    );
    return response.data;
  },
};
