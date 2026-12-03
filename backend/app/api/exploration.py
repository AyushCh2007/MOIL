"""
SIH26009 — Module E: Exploration Engine Endpoints & PostGIS GeoJSON Export
Provides RFC 7946 compliant GeoJSON FeatureCollection export, cell-level evidence inspection,
and on-demand prospectivity scoring with 15-minute Redis response caching.
"""
import json
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from geoalchemy2.functions import ST_AsGeoJSON

from app.db.session import get_db
from app.db.models import Mine, MineCell, Prediction, GeologyFeature, SatelliteFeature, Borehole
from app.services.cache import get_cache, set_cache, invalidate_cache, delete_cache
from app.services.prospectivity_scorer import ProspectivityScorer, get_exploration_map
from app.ingestion.region_registry import REGIONS, get_region
from app.api.auth import get_current_user, require_role, UserProfile

logger = logging.getLogger("sih26009.api.exploration")

router = APIRouter(prefix="/api/v1/exploration", tags=["Exploration Prospectivity Engine"])


# ==================== ENDPOINTS ====================

@router.get("/regions")
async def list_exploration_regions(
    current_user: UserProfile = Depends(get_current_user)
):
    """
    List all exploration regions with operational status, bounding boxes, and ground-truth flags.
    """
    return {
        "regions": [
            {
                "region_id": r.region_id,
                "name": r.name,
                "state": r.state,
                "is_primary": r.is_primary,
                "has_public_data": r.has_public_data,
                "has_ground_truth": r.has_ground_truth,
                "default_evidence_flag": r.default_evidence_flag,
                "description": r.description,
                "bounds": r.bounds,
            }
            for r in REGIONS.values()
        ]
    }


@router.get("/map/{mine_id}")
async def get_exploration_map_geojson(
    mine_id: str,
    db: Session = Depends(get_db),
    force_refresh: bool = Query(False, description="Bypass cache and force recomputation"),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Export 500m x 500m mine grid as an RFC 7946 compliant GeoJSON FeatureCollection.
    Optimized for zero-overhead rendering in MapLibre GL and Leaflet.
    Caches responses in Redis / in-memory cache for 15 minutes (900s).
    """
    cache_key = f"exploration:map:{mine_id}"
    if not force_refresh:
        cached_data = get_cache(cache_key)
        if cached_data is not None:
            return cached_data

    # Verify mine exists
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found in registry"
        )

    # Fetch cells with GeoJSON geometries and latest prospectivity predictions in one batch
    results = (
        db.query(
            MineCell.cell_id,
            MineCell.centroid_lat,
            MineCell.centroid_lon,
            ST_AsGeoJSON(MineCell.geom).label("geojson_geom"),
            Prediction.score,
            Prediction.confidence,
            Prediction.model_version,
            Prediction.evidence,
        )
        .outerjoin(
            Prediction,
            (Prediction.cell_id == MineCell.cell_id) & (Prediction.prediction_type == "prospectivity")
        )
        .filter(MineCell.mine_id == mine_id)
        .all()
    )

    if not results:
        empty_fc = {
            "type": "FeatureCollection",
            "metadata": {
                "mine_id": mine_id,
                "mine_name": mine.name,
                "region": mine.region,
                "total_cells": 0,
                "scored_at": datetime.now(timezone.utc).isoformat(),
                "summary": {
                    "mean_score": 0.0,
                    "high_prospectivity_cells": 0,
                    "low_evidence_cells": 0,
                    "ok_evidence_cells": 0,
                }
            },
            "features": []
        }
        return empty_fc

    features = []
    total_score = 0.0
    high_prospectivity_count = 0
    low_evidence_count = 0
    ok_evidence_count = 0
    model_version = "baseline_v1"

    for r in results:
        geom_dict = json.loads(r.geojson_geom) if r.geojson_geom else None
        score_val = round(r.score, 4) if r.score is not None else 0.0
        conf_val = round(r.confidence, 4) if r.confidence is not None else 0.15
        evidence = r.evidence or {}
        evidence_flag = evidence.get("evidence_flag", "LOW_EVIDENCE")
        if r.model_version:
            model_version = r.model_version

        total_score += score_val
        if score_val >= 0.7:
            high_prospectivity_count += 1
        if evidence_flag == "LOW_EVIDENCE":
            low_evidence_count += 1
        else:
            ok_evidence_count += 1

        features.append({
            "type": "Feature",
            "id": r.cell_id,
            "geometry": geom_dict,
            "properties": {
                "cell_id": r.cell_id,
                "centroid_lat": r.centroid_lat,
                "centroid_lon": r.centroid_lon,
                "score": score_val,
                "prospectivity_score": score_val,
                "confidence": conf_val,
                "evidence_flag": evidence_flag,
                "breakdown": evidence.get("breakdown", {}),
                "strong_evidence_count": evidence.get("strong_evidence_count", 0),
                "weak_evidence_count": evidence.get("weak_evidence_count", 0),
                "evidence_sources": evidence.get("evidence_sources", []),
            }
        })

    n = len(features)
    mean_score = round(total_score / n, 4) if n > 0 else 0.0

    geojson_response = {
        "type": "FeatureCollection",
        "metadata": {
            "mine_id": mine_id,
            "mine_name": mine.name,
            "region": mine.region,
            "model_version": model_version,
            "total_cells": n,
            "scored_at": datetime.now(timezone.utc).isoformat(),
            "summary": {
                "mean_score": mean_score,
                "high_prospectivity_cells": high_prospectivity_count,
                "low_evidence_cells": low_evidence_count,
                "ok_evidence_cells": ok_evidence_count,
            }
        },
        "features": features
    }

    # Store in cache with 15-min (900s) TTL
    set_cache(cache_key, geojson_response, ttl_seconds=900)
    return geojson_response


@router.get("/cell/{cell_id}")
async def get_cell_details(
    cell_id: str,
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Retrieve full multi-source evidence details for a specific 500m x 500m cell.
    """
    cell = db.query(MineCell).filter_by(cell_id=cell_id).first()
    if not cell:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cell with ID '{cell_id}' not found"
        )

    geology = db.query(GeologyFeature).filter_by(cell_id=cell_id).first()
    satellite = db.query(SatelliteFeature).filter_by(cell_id=cell_id).order_by(SatelliteFeature.date.desc()).first()
    boreholes = db.query(Borehole).filter_by(cell_id=cell_id).all()
    prediction = (
        db.query(Prediction)
        .filter_by(cell_id=cell_id, prediction_type="prospectivity")
        .order_by(Prediction.timestamp.desc())
        .first()
    )

    return {
        "cell_id": cell.cell_id,
        "mine_id": cell.mine_id,
        "centroid_lat": cell.centroid_lat,
        "centroid_lon": cell.centroid_lon,
        "geology": {
            "lithology": geology.lithology if geology else None,
            "distance_to_fault_m": geology.distance_to_fault_m if geology else None,
            "distance_to_known_occurrence_m": geology.distance_to_known_occurrence_m if geology else None,
        } if geology else None,
        "satellite": {
            "date": satellite.date.isoformat() if satellite else None,
            "ndvi": satellite.ndvi if satellite else None,
            "ndvi_anomaly": satellite.ndvi_anomaly if satellite else None,
            "land_surface_temp": satellite.land_surface_temp if satellite else None,
            "soil_moisture": satellite.soil_moisture if satellite else None,
            "rainfall_mm": satellite.rainfall_mm if satellite else None,
            "cloud_fraction": satellite.cloud_fraction if satellite else None,
        } if satellite else None,
        "borehole_count": len(boreholes),
        "boreholes": [
            {
                "depth_m": b.depth_m,
                "lithology": b.lithology,
                "assay_grade_pct": b.assay_grade_pct,
                "qa_status": b.qa_status.value if hasattr(b.qa_status, "value") else str(b.qa_status),
            }
            for b in boreholes
        ],
        "prediction": {
            "score": prediction.score if prediction else None,
            "prospectivity_score": prediction.score if prediction else None,
            "confidence": prediction.confidence if prediction else None,
            "model_version": prediction.model_version if prediction else None,
            "evidence": prediction.evidence if prediction else None,
            "timestamp": prediction.timestamp.isoformat() if prediction else None,
        } if prediction else None,
        "prospectivity": {
            "score": prediction.score if prediction else None,
            "prospectivity_score": prediction.score if prediction else None,
            "confidence": prediction.confidence if prediction else None,
            "model_version": prediction.model_version if prediction else None,
            "evidence": prediction.evidence if prediction else None,
            "timestamp": prediction.timestamp.isoformat() if prediction else None,
        } if prediction else None,
    }


@router.post("/score", dependencies=[Depends(require_role(["geologist", "admin"]))])
async def trigger_prospectivity_scoring(
    mine_id: str = Query(..., description="Target mine ID (e.g. balaghat_mine)"),
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Trigger Prospectivity Scoring pipeline for a mine grid.
    Requires role: geologist or admin.
    Invalidates cached GeoJSON map upon completion.
    """
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found"
        )

    # Delete existing prospectivity predictions for clean idempotent refresh
    db.query(Prediction).filter_by(mine_id=mine_id, prediction_type="prospectivity").delete()
    db.commit()

    scorer = ProspectivityScorer()
    scores = scorer.score_mine_grid(db, mine_id=mine_id, save_predictions=True)

    # Invalidate cached map
    delete_cache(f"exploration:map:{mine_id}")

    return {
        "status": "SUCCESS",
        "mine_id": mine_id,
        "cells_scored": len(scores),
        "scored_by": current_user.username,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
