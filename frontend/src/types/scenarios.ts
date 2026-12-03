export const FORBIDDEN_BLAST_PARAMETERS = [
  'burden',
  'spacing',
  'charge_weight',
  'hole_diameter',
  'stemming',
  'blast_pattern',
  'bench_height',
  'subgrade_drilling',
] as const;

export type ForbiddenBlastParam = typeof FORBIDDEN_BLAST_PARAMETERS[number];

export interface ScenarioItem {
  action_id: string;
  action_name: string;
  category: string; // 'equipment' | 'blasting_logistics' | 'workforce' | 'haulage' | 'drainage'
  description: string;
  estimated_cost_inr: number;
  implementation_days: number;
  tonnes_recovered: number;
  recovery_pct: number;
  roi_score: number;
  feasibility_score: number;
  rank: number;
  safety_validated: boolean;
  parameters?: Record<string, any>;
  constraints_warning?: string | null;
}

export interface CombinedPlan {
  total_tonnes_recovered: number;
  total_cost_inr: number;
  net_recovery_pct: number;
  synergy_factor: number; // e.g. 0.90
  residual_shortfall_tonnes: number;
  actions_included: string[];
}

export interface ScenarioSimulateResponse {
  status: string;
  simulated_by: string;
  base_shortfall_tonnes: number;
  candidate_count: number;
  scenarios: ScenarioItem[];
  combined_plan: CombinedPlan;
  timestamp: string;
}

export interface MineScenarioSimulateResponse extends ScenarioSimulateResponse {
  mine_id: string;
  mine_name: string;
  risk_tier?: string;
  confidence?: number;
  cause_breakdown?: Record<string, number>;
}

export interface ScenarioSimulateRequest {
  base_shortfall_tonnes: number;
  cause_breakdown: Record<string, number>;
  custom_params?: Record<string, any>;
}

export interface MineSimulateRequest {
  mine_id: string;
  custom_params?: Record<string, any>;
}
