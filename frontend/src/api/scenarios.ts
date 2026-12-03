import apiClient from './client';
import {
  ScenarioSimulateRequest,
  ScenarioSimulateResponse,
  MineSimulateRequest,
  MineScenarioSimulateResponse,
} from '../types/scenarios';

export const scenariosApi = {
  simulateCustomScenario: async (
    payload: ScenarioSimulateRequest
  ): Promise<ScenarioSimulateResponse> => {
    const response = await apiClient.post<ScenarioSimulateResponse>(
      '/scenarios/simulate',
      payload
    );
    return response.data;
  },

  simulateMineScenario: async (
    mineId: string,
    payload?: MineSimulateRequest
  ): Promise<MineScenarioSimulateResponse> => {
    const response = await apiClient.post<MineScenarioSimulateResponse>(
      `/scenarios/simulate-mine/${mineId}`,
      payload || { mine_id: mineId }
    );
    return response.data;
  },
};
