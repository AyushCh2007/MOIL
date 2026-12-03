"""
SIH26009 — Module A: Data Layer Contracts
SQLAlchemy ORM models implementing the exact data contracts from Build Spec Section A.1.
"""
from datetime import datetime, date, timezone
from sqlalchemy import (
    Column, String, Integer, Float, Date, DateTime, Boolean,
    ForeignKey, JSON, Enum as SQLEnum, CheckConstraint
)
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from app.db.session import Base
import enum


def utcnow():
    """Return timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


# ==================== ENUMS ====================

class MineStatus(str, enum.Enum):
    """Mine operational status."""
    ACTIVE = "active"
    PLANNED = "planned"
    CLOSED = "closed"
    SUSPENDED = "suspended"


class QAStatus(str, enum.Enum):
    """Quality assurance status for measurements."""
    VERIFIED = "verified"
    PENDING = "pending"
    REJECTED = "rejected"
    UNVALIDATED = "unvalidated"


class DataSource(str, enum.Enum):
    """Data source type."""
    REAL = "real"
    PUBLIC = "public"
    SYNTHETIC = "synthetic"


class ApprovalStatus(str, enum.Enum):
    """Recommendation approval status."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class PredictionType(str, enum.Enum):
    """Type of prediction."""
    PROSPECTIVITY = "prospectivity"
    SHORTFALL = "shortfall"


# ==================== CORE MODELS ====================

class Mine(Base):
    """
    Mine entity — top-level container for a mining operation.
    Geometry: Polygon representing the mine boundary in EPSG:4326 (WGS84).
    """
    __tablename__ = "mines"

    mine_id = Column(String(64), primary_key=True, index=True)
    region = Column(String(128), nullable=False, index=True)
    name = Column(String(256), nullable=False)
    status = Column(SQLEnum(MineStatus), nullable=False, default=MineStatus.ACTIVE)
    geometry = Column(Geometry(geometry_type='POLYGON', srid=4326), nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    # Relationships
    cells = relationship("MineCell", back_populates="mine", cascade="all, delete-orphan")
    production_records = relationship("ProductionRecord", back_populates="mine", cascade="all, delete-orphan")
    equipment_records = relationship("EquipmentRecord", back_populates="mine", cascade="all, delete-orphan")
    blasting_records = relationship("BlastingRecord", back_populates="mine", cascade="all, delete-orphan")


class MineCell(Base):
    """
    Fixed 500m x 500m grid cell — the spatial prediction unit.
    All sources (satellite, geology, borehole) snap to this grid.
    Geometry: Polygon in EPSG:4326.
    """
    __tablename__ = "mine_cells"

    cell_id = Column(String(64), primary_key=True, index=True)
    mine_id = Column(String(64), ForeignKey("mines.mine_id", ondelete="CASCADE"), nullable=False, index=True)
    centroid_lat = Column(Float, nullable=False)
    centroid_lon = Column(Float, nullable=False)
    geom = Column(Geometry(geometry_type='POLYGON', srid=4326), nullable=False)

    # Relationships
    mine = relationship("Mine", back_populates="cells")
    satellite_features = relationship("SatelliteFeature", back_populates="cell", cascade="all, delete-orphan")
    geology_features = relationship("GeologyFeature", back_populates="cell", cascade="all, delete-orphan")
    boreholes = relationship("Borehole", back_populates="cell", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="cell", cascade="all, delete-orphan")


class SatelliteFeature(Base):
    """
    Satellite-derived features per cell and date.
    Source: Sentinel-2, Landsat, SMAP, rainfall.
    """
    __tablename__ = "satellite_features"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cell_id = Column(String(64), ForeignKey("mine_cells.cell_id", ondelete="CASCADE"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    source = Column(String(16), nullable=False, default="public")

    # Spectral indices
    ndvi = Column(Float, nullable=True)
    ndvi_anomaly = Column(Float, nullable=True)
    land_surface_temp = Column(Float, nullable=True)

    # Environmental
    soil_moisture = Column(Float, nullable=True)
    rainfall_mm = Column(Float, nullable=True)

    # Quality
    cloud_fraction = Column(Float, nullable=True)
    is_interpolated = Column(Boolean, default=False, nullable=False)

    __table_args__ = (
        CheckConstraint("source IN ('real', 'public', 'synthetic')", name="ck_satellite_source"),
    )

    # Relationships
    cell = relationship("MineCell", back_populates="satellite_features")


class GeologyFeature(Base):
    """
    Geological context per cell.
    Source: GSI, IBM, Bhuvan, published studies.
    """
    __tablename__ = "geology_features"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cell_id = Column(String(64), ForeignKey("mine_cells.cell_id", ondelete="CASCADE"), nullable=False, index=True)

    lithology = Column(String(128), nullable=True)
    distance_to_fault_m = Column(Float, nullable=True)
    distance_to_known_occurrence_m = Column(Float, nullable=True)

    # Relationships
    cell = relationship("MineCell", back_populates="geology_features")


class Borehole(Base):
    """
    Borehole / drilling evidence — strongest subsurface evidence, often restricted.
    """
    __tablename__ = "boreholes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cell_id = Column(String(64), ForeignKey("mine_cells.cell_id", ondelete="CASCADE"), nullable=False, index=True)

    depth_m = Column(Float, nullable=False)
    lithology = Column(String(128), nullable=True)
    assay_grade_pct = Column(Float, nullable=True)
    qa_status = Column(SQLEnum(QAStatus), nullable=False, default=QAStatus.UNVALIDATED)

    # Relationships
    cell = relationship("MineCell", back_populates="boreholes")


class ProductionRecord(Base):
    """
    Planned vs. actual production tonnage per mine and period.
    """
    __tablename__ = "production_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    mine_id = Column(String(64), ForeignKey("mines.mine_id", ondelete="CASCADE"), nullable=False, index=True)
    period = Column(Date, nullable=False, index=True)

    planned_tonnes = Column(Float, nullable=False)
    actual_tonnes = Column(Float, nullable=False)
    source = Column(String(16), nullable=False, default="synthetic")

    __table_args__ = (
        CheckConstraint("source IN ('real', 'public', 'synthetic')", name="ck_production_source"),
    )

    # Relationships
    mine = relationship("Mine", back_populates="production_records")


class EquipmentRecord(Base):
    """
    Equipment availability, downtime, and utilization per mine and period.
    """
    __tablename__ = "equipment_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    mine_id = Column(String(64), ForeignKey("mines.mine_id", ondelete="CASCADE"), nullable=False, index=True)
    period = Column(Date, nullable=False, index=True)

    availability_pct = Column(Float, nullable=False)
    downtime_hrs = Column(Float, nullable=False)
    utilisation_pct = Column(Float, nullable=False)

    # Relationships
    mine = relationship("Mine", back_populates="equipment_records")


class BlastingRecord(Base):
    """
    Planned vs. actual blasting timing and delays per mine and period.
    """
    __tablename__ = "blasting_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    mine_id = Column(String(64), ForeignKey("mines.mine_id", ondelete="CASCADE"), nullable=False, index=True)
    period = Column(Date, nullable=False, index=True)

    planned_time = Column(DateTime, nullable=False)
    actual_time = Column(DateTime, nullable=True)
    delay_hrs = Column(Float, nullable=False, default=0.0)

    # Relationships
    mine = relationship("Mine", back_populates="blasting_records")


class Prediction(Base):
    """
    Model prediction output — prospectivity score or shortfall forecast.
    """
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cell_id = Column(String(64), ForeignKey("mine_cells.cell_id", ondelete="CASCADE"), nullable=True, index=True)
    mine_id = Column(String(64), ForeignKey("mines.mine_id", ondelete="CASCADE"), nullable=True, index=True)

    timestamp = Column(DateTime, default=utcnow, nullable=False, index=True)
    model_version = Column(String(64), nullable=False)
    spatial_unit = Column(String(64), nullable=False)  # cell_id or mine_id
    prediction_type = Column(String(32), nullable=False, default="prospectivity", index=True)

    score = Column(Float, nullable=False)
    confidence = Column(Float, nullable=False)
    evidence = Column(JSON, nullable=True)

    __table_args__ = (
        CheckConstraint("prediction_type IN ('prospectivity', 'shortfall')", name="ck_prediction_type"),
    )

    # Relationships
    cell = relationship("MineCell", back_populates="predictions")
    recommendations = relationship("Recommendation", back_populates="prediction", cascade="all, delete-orphan")


class Recommendation(Base):
    """
    Corrective action recommendation generated by the rules engine.
    """
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False, index=True)

    scenario_id = Column(String(64), nullable=False, index=True)
    action_text = Column(String(512), nullable=False)
    priority = Column(Integer, nullable=False)
    predicted_recovery_tonnes = Column(Float, nullable=False)
    approval_status = Column(String(16), nullable=False, default="pending")
    reviewed_by = Column(String(64), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

    __table_args__ = (
        CheckConstraint("approval_status IN ('pending', 'approved', 'rejected')", name="ck_recommendation_approval_status"),
    )

    # Relationships
    prediction = relationship("Prediction", back_populates="recommendations")
