export type RecommendationStatus = 'pending' | 'approved' | 'rejected';

export interface BackendRecommendationItem {
  id: number;
  prediction_id: number;
  scenario_id: string;
  action_text: string;
  priority: number; // 1 (highest) to 4
  predicted_recovery_tonnes: number;
  approval_status: RecommendationStatus;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  // Optional enriched fields
  action_name?: string;
  category?: string;
  estimated_cost_inr?: number;
  implementation_days?: number;
  roi_score?: number;
  feasibility_score?: number;
}

export interface RecommendationListResponse {
  status: string;
  mine_id: string;
  mine_name?: string;
  prediction_id?: number | null;
  risk_tier?: string;
  shortfall_tonnes?: number;
  recommendations_count: number;
  recommendations: BackendRecommendationItem[];
  queried_at: string;
  message?: string;
  generated_by?: string;
}

export interface ApprovalUpdateRequest {
  approval_status: RecommendationStatus;
  reviewer?: string;
}

export interface ApprovalUpdateResponse {
  status: string;
  id: number;
  prediction_id: number;
  scenario_id: string;
  action_text: string;
  priority: number;
  predicted_recovery_tonnes: number;
  approval_status: RecommendationStatus;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  updated: boolean;
}
