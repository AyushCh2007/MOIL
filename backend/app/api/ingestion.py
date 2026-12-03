"""
SIH26009 — Module A/E: Ingestion & Feature Management Endpoints
Provides authenticated endpoints for uploading, updating, and querying:
- Multi-spectral satellite observation records (Sentinel-2, Landsat, SMAP)
- Geological structural metrics and lithology classifications
- Subsurface borehole assays with QA status validation
- Mine operational logs (production, equipment downtime, blasting delays)
"""
import logging
from datetime import date as dt_date, datetime, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import (
    Mine,
    MineCell,
    SatelliteFeature,
    GeologyFeature,
    Borehole,
    ProductionRecord,
    EquipmentRecord,
    BlastingRecord,
    QAStatus,
)
from app.ingestion.feature_extraction import (
    extract_cell_feature_vector,
    extract_mine_feature_summary,
)
from app.services.cache import delete_cache, invalidate_pattern
from app.api.auth import get_current_user, require_role, UserProfile

logger = logging.getLogger("sih26009.api.ingestion")

router = APIRouter(prefix="/api/v1/ingestion", tags=["Data Ingestion & Multi-Modal Features"])


# ==================== SCHEMAS ====================

class SatelliteIngestItem(BaseModel):
    cell_id: str = Field(..., description="Target 500m x 500m cell ID")
    date: dt_date = Field(..., description="Observation date (YYYY-MM-DD)")
    source: str = Field("public", description="Data source: real, public, synthetic")
    ndvi: Optional[float] = Field(None, ge=-1.0, le=1.0, description="Normalized Difference Veg Index")
    ndvi_anomaly: Optional[float] = Field(None, description="NDVI historical baseline deviation")
    land_surface_temp: Optional[float] = Field(None, description="Land surface temperature in Celsius")
    soil_moisture: Optional[float] = Field(None, ge=0.0, le=1.0, description="Volumetric soil moisture")
    rainfall_mm: Optional[float] = Field(None, ge=0.0, description="Daily rainfall accumulation in mm")
    cloud_fraction: Optional[float] = Field(None, ge=0.0, le=1.0, description="Cloud cover percentage")
    is_interpolated: bool = Field(False, description="Whether data was temporally interpolated")


class GeologyIngestItem(BaseModel):
    cell_id: str = Field(..., description="Target 500m x 500m cell ID")
    lithology: Optional[str] = Field(None, description="Primary rock type or formation")
    distance_to_fault_m: Optional[float] = Field(None, ge=0.0, description="Distance to structural fault in meters")
    distance_to_known_occurrence_m: Optional[float] = Field(None, ge=0.0, description="Distance to mineral occurrence")


class BoreholeIngestItem(BaseModel):
    cell_id: str = Field(..., description="Target 500m x 500m cell ID")
    depth_m: float = Field(..., ge=0.0, description="Total borehole depth in meters")
    lithology: Optional[str] = Field(None, description="Core lithology sample")
    assay_grade_pct: Optional[float] = Field(None, ge=0.0, le=100.0, description="Manganese assay grade %")
    qa_status: str = Field("unvalidated", description="QA Status: verified, pending, rejected, unvalidated")


class ProductionRecordItem(BaseModel):
    mine_id: str = Field(..., description="Target mine ID")
    period: dt_date = Field(..., description="Reporting period date (YYYY-MM-01)")
    planned_tonnes: float = Field(..., ge=0.0, description="Planned production tonnage")
    actual_tonnes: float = Field(..., ge=0.0, description="Actual production tonnage")
    source: str = Field("synthetic", description="Data source: real, public, synthetic")


class EquipmentRecordItem(BaseModel):
    mine_id: str = Field(..., description="Target mine ID")
    period: dt_date = Field(..., description="Reporting period date (YYYY-MM-01)")
    equipment_type: str = Field(..., description="Equipment classification (e.g. HEMM, Shovel, Dumper)")
    planned_hours: float = Field(..., ge=0.0, description="Scheduled operating hours")
    actual_hours: float = Field(..., ge=0.0, description="Actual operating hours")
    downtime_hours: float = Field(..., ge=0.0, description="Maintenance or breakdown downtime hours")


class BlastingRecordItem(BaseModel):
    mine_id: str = Field(..., description="Target mine ID")
    blast_id: str = Field(..., description="Unique blast identifier")
    blast_date: dt_date = Field(..., description="Date of blasting operation")
    yield_tonnes: float = Field(..., ge=0.0, description="Estimated blasted tonnage yield")
    explosives_used_kg: float = Field(..., ge=0.0, description="Total explosive mass used in kg")
    delay_hours: float = Field(0.0, ge=0.0, description="Operational delay caused by blasting")


# ==================== ENDPOINTS ====================

@router.get("/summary/{mine_id}")
async def get_mine_ingestion_summary(
    mine_id: str,
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Get spatial feature coverage and completeness statistics for a mine grid.
    """
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found"
        )

    summary = extract_mine_feature_summary(db, mine_id)
    return {
        "status": "SUCCESS",
        "mine_id": mine_id,
        "mine_name": mine.name,
        "region": mine.region,
        "feature_summary": summary,
        "queried_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/cell-vector/{cell_id}")
async def get_cell_feature_vector(
    cell_id: str,
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Extract normalized multi-modal feature vector for a specific grid cell.
    """
    vector = extract_cell_feature_vector(db, cell_id)
    if not vector:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cell with ID '{cell_id}' not found"
        )
    return {
        "status": "SUCCESS",
        "feature_vector": vector,
    }


@router.post("/satellite", dependencies=[Depends(require_role(["geologist", "admin"]))])
async def ingest_satellite_features(
    items: List[SatelliteIngestItem],
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Ingest or batch update multi-spectral satellite observations.
    Requires role: geologist or admin.
    """
    if not items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No satellite records provided")

    inserted = 0
    updated_mines = set()

    for item in items:
        cell = db.query(MineCell).filter_by(cell_id=item.cell_id).first()
        if not cell:
            continue

        updated_mines.add(cell.mine_id)
        sat = SatelliteFeature(
            cell_id=item.cell_id,
            date=item.date,
            source=item.source,
            ndvi=item.ndvi,
            ndvi_anomaly=item.ndvi_anomaly,
            land_surface_temp=item.land_surface_temp,
            soil_moisture=item.soil_moisture,
            rainfall_mm=item.rainfall_mm,
            cloud_fraction=item.cloud_fraction,
            is_interpolated=item.is_interpolated,
        )
        db.add(sat)
        inserted += 1

    db.commit()

    # Invalidate cache for affected mines
    for m_id in updated_mines:
        delete_cache(f"exploration:map:{m_id}")

    return {
        "status": "SUCCESS",
        "records_ingested": inserted,
        "ingested_by": current_user.username,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/geology", dependencies=[Depends(require_role(["geologist", "admin"]))])
async def ingest_geology_features(
    items: List[GeologyIngestItem],
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Ingest geological structural metrics.
    Requires role: geologist or admin.
    """
    if not items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No geology records provided")

    inserted = 0
    updated_mines = set()

    for item in items:
        cell = db.query(MineCell).filter_by(cell_id=item.cell_id).first()
        if not cell:
            continue

        updated_mines.add(cell.mine_id)
        existing = db.query(GeologyFeature).filter_by(cell_id=item.cell_id).first()
        if existing:
            existing.lithology = item.lithology
            existing.distance_to_fault_m = item.distance_to_fault_m
            existing.distance_to_known_occurrence_m = item.distance_to_known_occurrence_m
        else:
            geol = GeologyFeature(
                cell_id=item.cell_id,
                lithology=item.lithology,
                distance_to_fault_m=item.distance_to_fault_m,
                distance_to_known_occurrence_m=item.distance_to_known_occurrence_m,
            )
            db.add(geol)
        inserted += 1

    db.commit()

    for m_id in updated_mines:
        delete_cache(f"exploration:map:{m_id}")

    return {
        "status": "SUCCESS",
        "records_processed": inserted,
        "processed_by": current_user.username,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/borehole", dependencies=[Depends(require_role(["geologist", "admin"]))])
async def ingest_borehole_records(
    items: List[BoreholeIngestItem],
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Ingest subsurface borehole drilling and assay records.
    Requires role: geologist or admin.
    """
    if not items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No borehole records provided")

    inserted = 0
    updated_mines = set()

    for item in items:
        cell = db.query(MineCell).filter_by(cell_id=item.cell_id).first()
        if not cell:
            continue

        updated_mines.add(cell.mine_id)
        # Parse QA Status
        try:
            qa_enum = QAStatus(item.qa_status.lower())
        except ValueError:
            qa_enum = QAStatus.UNVALIDATED

        bh = Borehole(
            cell_id=item.cell_id,
            depth_m=item.depth_m,
            lithology=item.lithology,
            assay_grade_pct=item.assay_grade_pct,
            qa_status=qa_enum,
        )
        db.add(bh)
        inserted += 1

    db.commit()

    for m_id in updated_mines:
        delete_cache(f"exploration:map:{m_id}")

    return {
        "status": "SUCCESS",
        "records_ingested": inserted,
        "ingested_by": current_user.username,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/production", dependencies=[Depends(require_role(["planner", "admin"]))])
async def ingest_production_records(
    items: List[ProductionRecordItem],
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Ingest operational mine production tonnage records.
    Requires role: planner or admin.
    """
    if not items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No production records provided")

    inserted = 0
    updated_mines = set()

    for item in items:
        mine = db.query(Mine).filter_by(mine_id=item.mine_id).first()
        if not mine:
            continue

        updated_mines.add(item.mine_id)
        rec = ProductionRecord(
            mine_id=item.mine_id,
            period=item.period,
            planned_tonnes=item.planned_tonnes,
            actual_tonnes=item.actual_tonnes,
            source=item.source,
        )
        db.add(rec)
        inserted += 1

    db.commit()

    for m_id in updated_mines:
        delete_cache(f"production:forecast:{m_id}")

    return {
        "status": "SUCCESS",
        "records_ingested": inserted,
        "ingested_by": current_user.username,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
