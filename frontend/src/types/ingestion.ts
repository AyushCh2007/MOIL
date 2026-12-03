export interface SatelliteIngestItem {
  cell_id: string;
  date: string; // YYYY-MM-DD
  source?: string;
  ndvi?: number | null;
  ndvi_anomaly?: number | null;
  land_surface_temp?: number | null;
  soil_moisture?: number | null;
  rainfall_mm?: number | null;
  cloud_fraction?: number | null;
  is_interpolated?: boolean;
}

export interface GeologyIngestItem {
  cell_id: string;
  lithology?: string | null;
  distance_to_fault_m?: number | null;
  distance_to_known_occurrence_m?: number | null;
}

export interface BoreholeIngestItem {
  cell_id: string;
  depth_m: number;
  lithology?: string | null;
  assay_grade_pct?: number | null;
  qa_status?: 'verified' | 'pending' | 'rejected' | 'unvalidated';
}

export interface ProductionRecordItem {
  mine_id: string;
  period: string; // YYYY-MM-01
  planned_tonnes: number;
  actual_tonnes: number;
  source?: string;
}

export interface EquipmentRecordItem {
  mine_id: string;
  period: string; // YYYY-MM-01
  equipment_type: string;
  planned_hours: number;
  actual_hours: number;
  downtime_hours: number;
}

export interface BlastingRecordItem {
  mine_id: string;
  blast_id: string;
  blast_date: string;
  yield_tonnes: number;
  explosives_used_kg: number;
  delay_hours: number;
}

export interface IngestionSummaryResponse {
  status: string;
  mine_id: string;
  mine_name: string;
  region?: string;
  feature_summary: {
    total_cells: number;
    cells_with_satellite: number;
    cells_with_geology: number;
    cells_with_boreholes: number;
    satellite_coverage_pct: number;
    geology_coverage_pct: number;
    avg_ndvi?: number;
    avg_rainfall_mm?: number;
    avg_distance_to_fault_m?: number;
  };
  queried_at: string;
}

export interface CellVectorResponse {
  status: string;
  feature_vector: Record<string, any>;
}

export interface IngestSuccessResponse {
  status: string;
  records_ingested?: number;
  records_processed?: number;
  ingested_by?: string;
  processed_by?: string;
  timestamp: string;
}
