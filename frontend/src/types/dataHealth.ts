export interface SystemDataHealthResponse {
  status: 'HEALTHY' | 'DEGRADED' | 'UNHEALTHY';
  database: {
    connected: boolean;
    engine: string;
    table_counts: Record<string, number>;
  };
  cache: {
    status: 'connected' | 'in_memory_fallback';
    ttl_seconds: number;
  };
  predictions_summary: Record<string, number>;
  recommendations_summary: Record<string, number>;
  environment: {
    use_synthetic: boolean;
    enable_gee: boolean;
    debug: boolean;
  };
  checked_at: string;
}

export interface MineDataHealthResponse {
  status: 'HEALTHY' | 'DEGRADED' | 'INCOMPLETE';
  mine_id: string;
  mine_name: string;
  region?: string;
  grid: {
    total_cells: number;
    geology_features_count: number;
    geology_coverage_pct: number;
    satellite_observations_count: number;
    satellite_coverage_pct: number;
    boreholes_count: number;
    latest_satellite_date?: string | null;
  };
  operations: {
    production_periods_count: number;
    equipment_records_count: number;
    blasting_records_count: number;
    latest_production_period?: string | null;
    has_12_month_history: boolean;
  };
  checked_at: string;
}

export interface ModelRegistryItem {
  model_id: string;
  task: string;
  algorithm: string;
  version: string;
  status: string;
  input_features?: string[];
  target?: string;
  evidence_flags?: string[];
  risk_tiers?: string[];
  explainer?: string;
  safety_constraints?: {
    forbidden_parameters: string[];
    synergy_factor: number;
    recovery_cap_multiplier: number;
  };
}

export interface ModelRegistryResponse {
  status: string;
  registry: ModelRegistryItem[];
  queried_at: string;
}
