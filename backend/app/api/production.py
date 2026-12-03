"""
SIH26009 — Module C/E: Production Forecasting & Shortfall Risk API Endpoints
Provides endpoints for:
- XGBoost-powered monthly production tonnage forecasts and shortfall risk estimation
- Dynamic SHAP root-cause attributions for operations bottlenecks
- 15-minute response caching with Redis / in-memory fallback
- Historical production trends, equipment availability, and blasting delay metrics
- Model retraining triggers with RBAC authorization
"""
import logging
from datetime import date, datetime, timezone
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import Mine, ProductionRecord, EquipmentRecord, BlastingRecord
from app.services.cache import get_cache, set_cache, delete_cache, invalidate_pattern
from app.services.shortfall_model import (
    forecast_mine_production,
    build_operational_feature_matrix,
    chronological_split,
    train_forecast_model,
    calculate_forecast_confidence,
    determine_risk_tier,
    explain_shortfall,
)
from app.api.auth import get_current_user, require_role, UserProfile

logger = logging.getLogger("sih26009.api.production")

router = APIRouter(prefix="/api/v1/production", tags=["Production Forecasting & Shortfall Risk"])


# ==================== SCHEMAS ====================

class RetrainRequest(BaseModel):
    mine_id: str = Field(..., description="Target mine ID (e.g. balaghat_mine)")
    test_ratio: float = Field(0.25, ge=0.1, le=0.5, description="Chronological test split ratio")


# ==================== ENDPOINTS ====================

@router.get("/forecast/{mine_id}")
async def get_mine_production_forecast(
    mine_id: str,
    target_period: Optional[date] = Query(None, description="Target forecast period date (YYYY-MM-DD). Defaults to latest period."),
    force_refresh: bool = Query(False, description="Bypass cache and force model re-inference"),
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Retrieve production forecast, shortfall tonnage, risk tier, confidence, and SHAP root causes.
    Caches results in Redis / in-memory cache for 15 minutes (900s).
    """
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found in registry"
        )

    period_str = str(target_period) if target_period else "latest"
    cache_key = f"production:forecast:{mine_id}:{period_str}"

    if not force_refresh:
        cached = get_cache(cache_key)
        if cached is not None:
            return cached

    forecast_data = forecast_mine_production(db, mine_id=mine_id, target_period=target_period)

    # Attach mine display metadata
    forecast_data["mine_name"] = mine.name
    forecast_data["region"] = mine.region

    # Cache response for 15 minutes (900s)
    set_cache(cache_key, forecast_data, ttl_seconds=900)
    return forecast_data


@router.get("/trends/{mine_id}")
async def get_production_trends(
    mine_id: str,
    limit: int = Query(12, ge=1, le=60, description="Number of historical periods to retrieve"),
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Retrieve historical operational trend data across production, equipment availability, and blasting.
    """
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found"
        )

    prods = (
        db.query(ProductionRecord)
        .filter_by(mine_id=mine_id)
        .order_by(ProductionRecord.period.desc())
        .limit(limit)
        .all()
    )

    # Reverse to chronological ascending order
    prods = list(reversed(prods))

    trend_items = []
    for p in prods:
        # Match equipment record for period
        eq = (
            db.query(EquipmentRecord)
            .filter_by(mine_id=mine_id, period=p.period)
            .first()
        )
        # Match blasting record for period
        blast = (
            db.query(BlastingRecord)
            .filter_by(mine_id=mine_id, period=p.period)
            .first()
        )

        planned = p.planned_tonnes
        actual = p.actual_tonnes
        shortfall = max(0.0, planned - actual)
        shortfall_pct = round((shortfall / planned) * 100.0, 2) if planned > 0 else 0.0

        avail_pct = round(eq.availability_pct, 2) if eq else None
        downtime_hrs = eq.downtime_hrs if eq else None
        delay_hrs = blast.delay_hrs if blast else None

        trend_items.append({
            "period": p.period.isoformat(),
            "planned_tonnes": planned,
            "actual_tonnes": actual,
            "shortfall_tonnes": shortfall,
            "shortfall_pct": shortfall_pct,
            "risk_tier": determine_risk_tier(shortfall_pct),
            "equipment_availability_pct": avail_pct,
            "equipment_downtime_hours": downtime_hrs,
            "blasting_delay_hours": delay_hrs,
            "is_monsoon": p.period.month in [6, 7, 8, 9],
        })

    return {
        "status": "SUCCESS",
        "mine_id": mine_id,
        "mine_name": mine.name,
        "total_periods": len(trend_items),
        "trends": trend_items,
    }


@router.post("/train", dependencies=[Depends(require_role(["planner", "admin"]))])
async def trigger_model_retraining(
    request: RetrainRequest,
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Trigger retraining and validation of the XGBoost production shortfall model.
    Requires role: planner or admin.
    Invalidates cached forecasts for the mine.
    """
    mine = db.query(Mine).filter_by(mine_id=request.mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{request.mine_id}' not found"
        )

    df = build_operational_feature_matrix(db, request.mine_id)
    if len(df) < 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient historical data ({len(df)} records). Minimum 4 records required for training."
        )

    train_df, test_df = chronological_split(df, test_ratio=request.test_ratio)
    model, metrics = train_forecast_model(train_df, test_df)

    # Invalidate all forecast caches for this mine
    invalidate_pattern(f"production:forecast:{request.mine_id}:*")

    return {
        "status": "SUCCESS",
        "mine_id": request.mine_id,
        "trained_by": current_user.username,
        "train_samples": len(train_df),
        "test_samples": len(test_df),
        "metrics": metrics,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
