"""
SIH26009 — Module A/B/E: Multi-Modal Feature Extraction Engine
Extracts, aligns, and standardizes spatial and temporal feature vectors across:
- Satellite imagery spectral indices (NDVI, LST, Soil Moisture)
- Geological structural metrics (Lithology category, Distance to fault, Distance to known occurrences)
- Borehole assay metrics (Depth, Assay Grade %, QA Status)
- Mine-level operational metrics (Production, Equipment Availability, Blasting Delays, Monsoon flags)
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import date
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.models import (
    MineCell,
    GeologyFeature,
    SatelliteFeature,
    Borehole,
    ProductionRecord,
    EquipmentRecord,
    BlastingRecord,
)

logger = logging.getLogger("sih26009.ingestion.features")


def extract_cell_feature_vector(db: Session, cell_id: str) -> Dict[str, Any]:
    """
    Extract a normalized multi-modal feature vector for a single 500m x 500m cell.
    Combines geological proximity, latest satellite observation, and borehole statistics.
    """
    cell = db.query(MineCell).filter_by(cell_id=cell_id).first()
    if not cell:
        return {}

    # Geological features
    geol = db.query(GeologyFeature).filter_by(cell_id=cell_id).first()
    lithology = geol.lithology if geol else None
    dist_fault = geol.distance_to_fault_m if geol else None
    dist_occurrence = geol.distance_to_known_occurrence_m if geol else None

    # Latest satellite observation
    sat = (
        db.query(SatelliteFeature)
        .filter_by(cell_id=cell_id)
        .order_by(SatelliteFeature.date.desc())
        .first()
    )
    ndvi = sat.ndvi if sat else None
    ndvi_anomaly = sat.ndvi_anomaly if sat else None
    lst = sat.land_surface_temp if sat else None
    soil_moisture = sat.soil_moisture if sat else None

    # Borehole statistics
    boreholes = db.query(Borehole).filter_by(cell_id=cell_id).all()
    borehole_count = len(boreholes)
    max_grade = max([b.assay_grade_pct for b in boreholes if b.assay_grade_pct is not None], default=None) if borehole_count > 0 else None
    avg_grade = (
        sum([b.assay_grade_pct for b in boreholes if b.assay_grade_pct is not None]) / len([b for b in boreholes if b.assay_grade_pct is not None])
        if any(b.assay_grade_pct is not None for b in boreholes)
        else None
    )

    return {
        "cell_id": cell_id,
        "mine_id": cell.mine_id,
        "centroid_lat": cell.centroid_lat,
        "centroid_lon": cell.centroid_lon,
        "geology": {
            "lithology": lithology,
            "distance_to_fault_m": dist_fault,
            "distance_to_known_occurrence_m": dist_occurrence,
            "is_manganese_bearing": bool(lithology and "Manganese" in lithology),
        },
        "satellite": {
            "ndvi": ndvi,
            "ndvi_anomaly": ndvi_anomaly,
            "land_surface_temp": lst,
            "soil_moisture": soil_moisture,
            "date": sat.date.isoformat() if sat else None,
        },
        "borehole": {
            "count": borehole_count,
            "max_grade_pct": max_grade,
            "avg_grade_pct": avg_grade,
        }
    }


def extract_mine_feature_summary(db: Session, mine_id: str) -> Dict[str, Any]:
    """
    Extract aggregated spatial feature coverage and data completeness for a mine grid.
    """
    cell_count = db.query(MineCell).filter_by(mine_id=mine_id).count()
    if cell_count == 0:
        return {"mine_id": mine_id, "total_cells": 0, "coverage": {}}

    geology_count = (
        db.query(GeologyFeature)
        .join(MineCell, GeologyFeature.cell_id == MineCell.cell_id)
        .filter(MineCell.mine_id == mine_id)
        .count()
    )

    satellite_count = (
        db.query(SatelliteFeature)
        .join(MineCell, SatelliteFeature.cell_id == MineCell.cell_id)
        .filter(MineCell.mine_id == mine_id)
        .count()
    )

    borehole_count = (
        db.query(Borehole)
        .join(MineCell, Borehole.cell_id == MineCell.cell_id)
        .filter(MineCell.mine_id == mine_id)
        .count()
    )

    return {
        "mine_id": mine_id,
        "total_cells": cell_count,
        "coverage": {
            "geology_coverage_pct": round((geology_count / cell_count) * 100.0, 2) if cell_count > 0 else 0.0,
            "satellite_coverage_pct": round((satellite_count / cell_count) * 100.0, 2) if cell_count > 0 else 0.0,
            "borehole_coverage_pct": round((borehole_count / cell_count) * 100.0, 2) if cell_count > 0 else 0.0,
            "geology_cells_count": geology_count,
            "satellite_observations_count": satellite_count,
            "borehole_records_count": borehole_count,
        }
    }
