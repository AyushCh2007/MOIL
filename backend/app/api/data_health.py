"""
SIH26009 — Module E: Data Health Diagnostics & Model Registry API Endpoints
Provides system diagnostics, database integrity metrics, multi-source data completeness,
and ML model registry metadata.
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import text, func

from app.db.session import get_db, engine
from app.db.models import (
    Mine,
    MineCell,
    SatelliteFeature,
    GeologyFeature,
    Borehole,
    ProductionRecord,
    EquipmentRecord,
    BlastingRecord,
    Prediction,
    Recommendation,
)
from app.services.cache import get_redis_client, get_cache, set_cache
from app.api.auth import get_current_user, require_role, UserProfile
from app import config

logger = logging.getLogger("sih26009.api.data_health")

router = APIRouter(prefix="/api/v1/data-health", tags=["Data Health & Diagnostics"])


@router.get("/summary")
async def get_system_data_health(
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Get comprehensive system-wide data health, table row counts, and database status.
    Accessible to all authenticated users.
    """
    db_connected = False
    try:
        db.execute(text("SELECT 1"))
        db_connected = True
    except Exception as e:
        logger.error(f"Database health check failed: {e}")

    redis_status = "connected" if get_redis_client() is not None else "in_memory_fallback"

    # Query table row counts
    table_names = [
        "mines",
        "mine_cells",
        "satellite_features",
        "geology_features",
        "boreholes",
        "production_records",
        "equipment_records",
        "blasting_records",
        "predictions",
        "recommendations",
    ]

    table_counts = {}
    for t in table_names:
        try:
            cnt = db.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
            table_counts[t] = cnt or 0
        except Exception:
            table_counts[t] = 0

    # Predictions breakdown
    pred_breakdown = {}
    try:
        preds = db.query(Prediction.prediction_type, func.count(Prediction.id)).group_by(Prediction.prediction_type).all()
        for ptype, cnt in preds:
            pred_breakdown[ptype] = cnt
    except Exception:
        pass

    # Recommendations breakdown
    rec_breakdown = {}
    try:
        recs = db.query(Recommendation.approval_status, func.count(Recommendation.id)).group_by(Recommendation.approval_status).all()
        for status_val, cnt in recs:
            rec_breakdown[status_val] = cnt
    except Exception:
        pass

    return {
        "status": "HEALTHY" if db_connected else "DEGRADED",
        "database": {
            "connected": db_connected,
            "engine": "PostgreSQL 16 + PostGIS",
            "table_counts": table_counts,
        },
        "cache": {
            "status": redis_status,
            "ttl_seconds": 900,
        },
        "predictions_summary": pred_breakdown,
        "recommendations_summary": rec_breakdown,
        "environment": {
            "use_synthetic": config.USE_SYNTHETIC,
            "enable_gee": config.ENABLE_GEE,
            "debug": config.DEBUG,
        },
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/mine/{mine_id}")
async def get_mine_data_health(
    mine_id: str,
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Get detailed data health, coverage, and continuity diagnostics for a specific mine.
    """
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found"
        )

    cell_count = db.query(MineCell).filter_by(mine_id=mine_id).count()

    geol_count = (
        db.query(GeologyFeature)
        .join(MineCell, GeologyFeature.cell_id == MineCell.cell_id)
        .filter(MineCell.mine_id == mine_id)
        .count()
    )

    sat_count = (
        db.query(SatelliteFeature)
        .join(MineCell, SatelliteFeature.cell_id == MineCell.cell_id)
        .filter(MineCell.mine_id == mine_id)
        .count()
    )

    bh_count = (
        db.query(Borehole)
        .join(MineCell, Borehole.cell_id == MineCell.cell_id)
        .filter(MineCell.mine_id == mine_id)
        .count()
    )

    prod_count = db.query(ProductionRecord).filter_by(mine_id=mine_id).count()
    eq_count = db.query(EquipmentRecord).filter_by(mine_id=mine_id).count()
    blast_count = db.query(BlastingRecord).filter_by(mine_id=mine_id).count()

    # Latest dates
    latest_sat = (
        db.query(SatelliteFeature.date)
        .join(MineCell, SatelliteFeature.cell_id == MineCell.cell_id)
        .filter(MineCell.mine_id == mine_id)
        .order_by(SatelliteFeature.date.desc())
        .first()
    )

    latest_prod = (
        db.query(ProductionRecord.period)
        .filter_by(mine_id=mine_id)
        .order_by(ProductionRecord.period.desc())
        .first()
    )

    geol_pct = round((geol_count / cell_count) * 100.0, 2) if cell_count > 0 else 0.0
    sat_pct = round((sat_count / cell_count) * 100.0, 2) if cell_count > 0 else 0.0

    # Determine overall status
    if cell_count > 0 and geol_pct >= 90.0 and prod_count >= 12:
        mine_status = "HEALTHY"
    elif cell_count > 0 and (geol_pct > 0 or prod_count > 0):
        mine_status = "DEGRADED"
    else:
        mine_status = "INCOMPLETE"

    return {
        "status": mine_status,
        "mine_id": mine_id,
        "mine_name": mine.name,
        "region": mine.region,
        "grid": {
            "total_cells": cell_count,
            "geology_features_count": geol_count,
            "geology_coverage_pct": geol_pct,
            "satellite_observations_count": sat_count,
            "satellite_coverage_pct": sat_pct,
            "boreholes_count": bh_count,
            "latest_satellite_date": latest_sat[0].isoformat() if latest_sat else None,
        },
        "operations": {
            "production_periods_count": prod_count,
            "equipment_records_count": eq_count,
            "blasting_records_count": blast_count,
            "latest_production_period": latest_prod[0].isoformat() if latest_prod else None,
            "has_12_month_history": prod_count >= 12,
        },
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/models")
async def get_model_registry_info(
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Get ML Model Registry metadata, active model architectures, feature sets, and metrics.
    """
    return {
        "status": "SUCCESS",
        "registry": [
            {
                "model_id": "prospectivity_random_forest_v1",
                "task": "Exploration Prospectivity Scoring (Module B)",
                "algorithm": "RandomForestRegressor / Spatial Multi-Modal Ensemble",
                "version": "1.2.0",
                "status": "DEPLOYED",
                "input_features": [
                    "ndvi", "ndvi_anomaly", "land_surface_temp", "soil_moisture",
                    "distance_to_fault_m", "distance_to_known_occurrence_m",
                    "lithology_encoded", "borehole_assay_grade_pct", "borehole_depth_m"
                ],
                "target": "prospectivity_score [0.0 - 1.0]",
                "evidence_flags": ["OK", "LOW_EVIDENCE", "NO_GROUND_TRUTH"],
            },
            {
                "model_id": "shortfall_xgboost_regressor_v2",
                "task": "Monthly Production Shortfall Forecasting & Risk Classification (Module C)",
                "algorithm": "XGBoostRegressor + SHAP TreeExplainer",
                "version": "2.1.0",
                "status": "DEPLOYED",
                "input_features": [
                    "planned_tonnes", "shortfall_lag_1", "shortfall_lag_2", "shortfall_lag_3",
                    "shortfall_roll_mean_3", "shortfall_roll_std_3", "actual_tonnes_lag_1",
                    "equipment_availability_pct", "equipment_downtime_hours", "blasting_delay_hours",
                    "monsoon_flag", "month", "quarter"
                ],
                "target": "shortfall_tonnes",
                "risk_tiers": ["low", "medium", "high", "critical"],
                "explainer": "SHAP TreeExplainer (feature attributions summing to 100%)",
            },
            {
                "model_id": "prescriptive_rules_simulator_v1",
                "task": "Physics-Informed What-If Simulation Sandbox & Corrective Actions (Module D)",
                "algorithm": "Domain Rules Engine + Physics Recovery Model",
                "version": "1.0.0",
                "status": "DEPLOYED",
                "safety_constraints": {
                    "forbidden_parameters": ["burden", "spacing", "charge_weight", "hole_diameter", "subdrill", "stemming", "blast_pattern", "bench_height"],
                    "synergy_factor": 0.90,
                    "recovery_cap_multiplier": 1.05,
                }
            }
        ],
        "queried_at": datetime.now(timezone.utc).isoformat(),
    }
