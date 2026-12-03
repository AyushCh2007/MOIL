export type EvidenceFlag =
  | 'OK'
  | 'GROUND_TRUTH_OK'
  | 'GEO_ANOMALY_ONLY'
  | 'PUBLIC_PROXY_ONLY'
  | 'LOW_EVIDENCE'
  | 'NO_GROUND_TRUTH'
  | string;

export interface GeoJSONPolygonGeometry {
  type: 'Polygon';
  coordinates: number[][][];
}

export interface CellProperties {
  cell_id: string;
  centroid_lat: number;
  centroid_lon: number;
  score: number;
  prospectivity_score: number;
  confidence: number;
  evidence_flag: 'GROUND_TRUTH_OK' | 'GEO_ANOMALY_ONLY' | 'PUBLIC_PROXY_ONLY' | 'LOW_EVIDENCE' | string;
  breakdown?: Record<string, number>;
  strong_evidence_count?: number;
  weak_evidence_count?: number;
  evidence_sources?: string[];
  [key: string]: any;
}

export interface GeoJSONFeature {
  type: 'Feature';
  id?: string | number;
  geometry: GeoJSONPolygonGeometry;
  properties: CellProperties;
}

export interface ExplorationMapSummary {
  mean_score: number;
  high_prospectivity_cells: number;
  low_evidence_cells: number;
  ok_evidence_cells: number;
}

export interface ExplorationMapMetadata {
  mine_id: string;
  mine_name: string;
  region?: string;
  model_version?: string;
  total_cells: number;
  scored_at: string;
  summary: ExplorationMapSummary;
}

export interface ExplorationMapGeoJSONResponse {
  type: 'FeatureCollection';
  metadata: ExplorationMapMetadata;
  features: GeoJSONFeature[];
}

export interface ExplorationRegion {
  region_id: string;
  name: string;
  state: string;
  is_primary: boolean;
  has_public_data: boolean;
  has_ground_truth: boolean;
  default_evidence_flag: string;
  description: string;
  bounds: number[]; // [minLon, minLat, maxLon, maxLat]
}

export interface ExplorationRegionsResponse {
  regions: ExplorationRegion[];
}

export interface GeologyEvidence {
  lithology: string | null;
  distance_to_fault_m: number | null;
  distance_to_known_occurrence_m: number | null;
}

export interface SatelliteEvidence {
  date: string | null;
  ndvi: number | null;
  ndvi_anomaly: number | null;
  land_surface_temp: number | null;
  soil_moisture: number | null;
  rainfall_mm: number | null;
  cloud_fraction: number | null;
}

export interface BoreholeEvidence {
  depth_m: number;
  lithology: string;
  assay_grade_pct: number;
  qa_status: string;
}

export interface ProspectivityPrediction {
  score: number | null;
  prospectivity_score: number | null;
  confidence: number | null;
  model_version: string | null;
  evidence: {
    evidence_flag?: string;
    breakdown?: Record<string, number>;
    strong_evidence_count?: number;
    weak_evidence_count?: number;
    evidence_sources?: string[];
    [key: string]: any;
  } | null;
  timestamp: string | null;
}

export interface CellDetailResponse {
  cell_id: string;
  mine_id: string;
  centroid_lat: number;
  centroid_lon: number;
  geology: GeologyEvidence | null;
  satellite: SatelliteEvidence | null;
  borehole_count: number;
  boreholes: BoreholeEvidence[];
  prediction: ProspectivityPrediction | null;
  prospectivity: ProspectivityPrediction | null;
}

export interface ScoreMineResponse {
  status: string;
  mine_id: string;
  cells_scored: number;
  scored_by: string;
  timestamp: string;
}

// Additional legacy/convenience types
export type GeoJSONFeatureCollection = ExplorationMapGeoJSONResponse;
export type CellDetailsResponse = CellDetailResponse;
