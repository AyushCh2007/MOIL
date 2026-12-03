export type RiskTier = 'low' | 'medium' | 'high' | 'critical';

export interface ProductionForecastResponse {
  status: string;
  mine_id: string;
  mine_name?: string;
  region?: string;
  target_period: string;
  predicted_tonnes: number;
  planned_tonnes: number;
  shortfall_tonnes: number;
  shortfall_pct: number;
  risk_tier: RiskTier;
  confidence: number;
  is_cold_start?: boolean;
  history_periods_count?: number;
  cause_breakdown: Record<string, number>; // Percentage attribution e.g. { "equipment_breakdown": 45.2, ... }
  shap_values?: Record<string, number>;
  generated_at?: string;
  cached?: boolean;
}

export interface ProductionTrendItem {
  period: string;
  planned_tonnes: number;
  actual_tonnes: number;
  shortfall_tonnes: number;
  shortfall_pct: number;
  risk_tier: RiskTier;
  equipment_availability_pct?: number | null;
  equipment_downtime_hours?: number | null;
  blasting_delay_hours?: number | null;
  is_monsoon?: boolean;
}

export interface ProductionTrendsResponse {
  status: string;
  mine_id: string;
  mine_name: string;
  total_periods: number;
  trends: ProductionTrendItem[];
}

export interface RetrainModelRequest {
  mine_id: string;
  test_ratio?: number;
}

export interface RetrainModelResponse {
  status: string;
  mine_id: string;
  trained_by: string;
  train_samples: number;
  test_samples: number;
  metrics: {
    mae?: number;
    rmse?: number;
    r2?: number;
    mape?: number;
    [key: string]: any;
  };
  timestamp: string;
}
