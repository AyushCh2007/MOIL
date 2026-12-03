"""
SIH26009 — Module A: Pydantic Schemas
Mirrors every SQLAlchemy ORM model for API request/response validation.
"""
from datetime import datetime, date
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, ConfigDict
from app.db.models import (
    MineStatus, QAStatus, DataSource, ApprovalStatus, PredictionType
)


# ==================== MINE SCHEMAS ====================

class MineBase(BaseModel):
    region: str
    name: str
    status: MineStatus = MineStatus.ACTIVE


class MineCreate(MineBase):
    mine_id: str
    geometry: Dict[str, Any]  # GeoJSON Polygon dict


class MineResponse(MineBase):
    mine_id: str
    geometry: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==================== MINE CELL SCHEMAS ====================

class MineCellBase(BaseModel):
    mine_id: str
    centroid_lat: float
    centroid_lon: float


class MineCellCreate(MineCellBase):
    cell_id: str
    geom: Dict[str, Any]  # GeoJSON Polygon dict


class MineCellResponse(MineCellBase):
    cell_id: str
    geom: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)


# ==================== SATELLITE FEATURE SCHEMAS ====================

class SatelliteFeatureBase(BaseModel):
    cell_id: str
    date: date
    source: DataSource = DataSource.PUBLIC
    ndvi: Optional[float] = None
    ndvi_anomaly: Optional[float] = None
    land_surface_temp: Optional[float] = None
    soil_moisture: Optional[float] = None
    rainfall_mm: Optional[float] = None
    cloud_fraction: Optional[float] = None
    is_interpolated: bool = False


class SatelliteFeatureCreate(SatelliteFeatureBase):
    pass


class SatelliteFeatureResponse(SatelliteFeatureBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ==================== GEOLOGY FEATURE SCHEMAS ====================

class GeologyFeatureBase(BaseModel):
    cell_id: str
    lithology: Optional[str] = None
    distance_to_fault_m: Optional[float] = None
    distance_to_known_occurrence_m: Optional[float] = None


class GeologyFeatureCreate(GeologyFeatureBase):
    pass


class GeologyFeatureResponse(GeologyFeatureBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ==================== BOREHOLE SCHEMAS ====================

class BoreholeBase(BaseModel):
    cell_id: str
    depth_m: float
    lithology: Optional[str] = None
    assay_grade_pct: Optional[float] = None
    qa_status: QAStatus = QAStatus.UNVALIDATED


class BoreholeCreate(BoreholeBase):
    pass


class BoreholeResponse(BoreholeBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ==================== PRODUCTION RECORD SCHEMAS ====================

class ProductionRecordBase(BaseModel):
    mine_id: str
    period: date
    planned_tonnes: float
    actual_tonnes: float
    source: DataSource = DataSource.SYNTHETIC


class ProductionRecordCreate(ProductionRecordBase):
    pass


class ProductionRecordResponse(ProductionRecordBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ==================== EQUIPMENT RECORD SCHEMAS ====================

class EquipmentRecordBase(BaseModel):
    mine_id: str
    period: date
    availability_pct: float
    downtime_hrs: float
    utilisation_pct: float


class EquipmentRecordCreate(EquipmentRecordBase):
    pass


class EquipmentRecordResponse(EquipmentRecordBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ==================== BLASTING RECORD SCHEMAS ====================

class BlastingRecordBase(BaseModel):
    mine_id: str
    period: date
    planned_time: datetime
    actual_time: Optional[datetime] = None
    delay_hrs: float = 0.0


class BlastingRecordCreate(BlastingRecordBase):
    pass


class BlastingRecordResponse(BlastingRecordBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ==================== PREDICTION SCHEMAS ====================

class PredictionBase(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    spatial_unit: str  # cell_id or mine_id
    prediction_type: PredictionType
    score: float
    confidence: float
    evidence: Optional[Dict[str, Any]] = None
    model_version: str


class PredictionCreate(PredictionBase):
    cell_id: Optional[str] = None
    mine_id: Optional[str] = None


class PredictionResponse(PredictionBase):
    id: int
    cell_id: Optional[str] = None
    mine_id: Optional[str] = None
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


# ==================== RECOMMENDATION SCHEMAS ====================

class RecommendationBase(BaseModel):
    prediction_id: int
    scenario_id: str
    action_text: str
    priority: int
    predicted_recovery_tonnes: float
    approval_status: ApprovalStatus = ApprovalStatus.PENDING


class RecommendationCreate(RecommendationBase):
    pass


class RecommendationResponse(RecommendationBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


# ==================== REGION REGISTRY SCHEMAS ====================

class RegionInfo(BaseModel):
    """Region registry entry."""
    region_id: str
    name: str
    state: str
    is_primary: bool = False
    has_public_data: bool = False
    has_ground_truth: bool = False
    default_evidence_flag: str = "LOW_EVIDENCE"
    description: str
    bounds: Optional[Dict[str, float]] = None  # {min_lat, max_lat, min_lon, max_lon}
