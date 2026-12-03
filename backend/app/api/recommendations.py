"""
SIH26009 — Module D: Prescriptive Recommendations & Approval Workflow API Endpoints
Provides endpoints for:
- Retrieving ranked corrective action recommendations for a mine's predicted shortfall
- Human-in-the-loop approval workflow (transitioning pending -> approved / rejected)
- Governance role enforcement (operations_manager, admin)
- Regenerating recommendations upon new forecast cycles
"""
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import Mine, Prediction, Recommendation
from app.services.scenario_simulator import (
    get_recommendations_for_mine,
    update_recommendation_status,
    simulate_scenario,
    rank_scenarios,
    persist_recommendations,
)
from app.services.rules_engine import evaluate_rules
from app.api.auth import get_current_user, require_role, UserProfile

logger = logging.getLogger("sih26009.api.recommendations")

router = APIRouter(prefix="/api/v1/recommendations", tags=["Prescriptive Recommendations"])


# ==================== SCHEMAS ====================

class ApprovalUpdateRequest(BaseModel):
    approval_status: str = Field(..., description="Target approval status: 'pending', 'approved', or 'rejected'")
    reviewer: Optional[str] = Field(None, description="Identifier of the reviewer. Defaults to current user if omitted.")


class RecommendationItemResponse(BaseModel):
    id: int
    prediction_id: int
    scenario_id: str
    action_text: str
    priority: int
    predicted_recovery_tonnes: float
    approval_status: str
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[str] = None


class RecommendationsListResponse(BaseModel):
    mine_id: str
    prediction_id: Optional[int] = None
    risk_tier: Optional[str] = None
    shortfall_tonnes: Optional[float] = None
    status: str
    recommendations_count: int
    recommendations: List[Dict[str, Any]]
    queried_at: str


# ==================== ENDPOINTS ====================

@router.get("/{mine_id}")
async def get_mine_recommendations(
    mine_id: str,
    force_regenerate: bool = Query(False, description="Force re-evaluation of rules engine and overwrite existing recommendations"),
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Retrieve ranked corrective action recommendations for a mine.
    Returns existing recommendations with their approval statuses, or generates fresh ones if none exist.
    """
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found"
        )

    # 1. Fetch latest shortfall prediction for the mine
    pred = (
        db.query(Prediction)
        .filter(
            Prediction.mine_id == mine_id,
            Prediction.prediction_type == "shortfall"
        )
        .order_by(Prediction.timestamp.desc())
        .first()
    )

    if not pred:
        return {
            "mine_id": mine_id,
            "prediction_id": None,
            "status": "NO_FORECAST_FOUND",
            "message": f"No active production shortfall forecast found for mine '{mine_id}'. Run forecasting first.",
            "recommendations_count": 0,
            "recommendations": [],
            "queried_at": datetime.now(timezone.utc).isoformat()
        }

    # 2. Check if recommendations already exist in DB for this prediction
    if not force_regenerate:
        existing_recs = (
            db.query(Recommendation)
            .filter_by(prediction_id=pred.id)
            .order_by(Recommendation.priority.asc())
            .all()
        )
        if existing_recs:
            evidence = pred.evidence or {}
            rec_items = []
            for r in existing_recs:
                rec_items.append({
                    "id": r.id,
                    "prediction_id": r.prediction_id,
                    "scenario_id": r.scenario_id,
                    "action_text": r.action_text,
                    "priority": r.priority,
                    "predicted_recovery_tonnes": r.predicted_recovery_tonnes,
                    "approval_status": r.approval_status.value if hasattr(r.approval_status, "value") else str(r.approval_status),
                    "reviewed_by": r.reviewed_by,
                    "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
                })

            return {
                "mine_id": mine_id,
                "mine_name": mine.name,
                "prediction_id": pred.id,
                "risk_tier": evidence.get("risk_tier", "low"),
                "shortfall_tonnes": evidence.get("shortfall_tonnes", 0.0),
                "status": "ACTIONS_RECOMMENDED" if rec_items else "NO_ACTION_REQUIRED",
                "recommendations_count": len(rec_items),
                "recommendations": rec_items,
                "queried_at": datetime.now(timezone.utc).isoformat()
            }

    # 3. If force_regenerate or no existing recs, evaluate and persist fresh recommendations
    summary = get_recommendations_for_mine(db, mine_id)
    summary["mine_name"] = mine.name
    summary["queried_at"] = datetime.now(timezone.utc).isoformat()
    return summary


@router.post("/generate/{mine_id}", dependencies=[Depends(require_role(["planner", "operations_manager", "admin"]))])
async def generate_recommendations(
    mine_id: str,
    operational_context: Optional[Dict[str, Any]] = None,
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Generate or regenerate prescriptive recommendations for a mine using current forecast and rules.
    Requires role: planner, operations_manager, or admin.
    """
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found"
        )

    summary = get_recommendations_for_mine(db, mine_id, operational_context=operational_context)
    summary["mine_name"] = mine.name
    summary["generated_by"] = current_user.username
    return summary


@router.post("/{recommendation_id}/status", dependencies=[Depends(require_role(["operations_manager", "admin"]))])
async def update_recommendation_approval(
    recommendation_id: int,
    request: ApprovalUpdateRequest,
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Human-in-the-Loop approval state transition: update status to 'approved', 'rejected', or 'pending'.
    Requires role: operations_manager or admin.
    """
    reviewer_name = request.reviewer or current_user.username
    try:
        rec = update_recommendation_status(
            db=db,
            recommendation_id=recommendation_id,
            new_status=request.approval_status,
            reviewer=reviewer_name
        )
        return {
            "status": "SUCCESS",
            "id": rec.id,
            "prediction_id": rec.prediction_id,
            "scenario_id": rec.scenario_id,
            "action_text": rec.action_text,
            "priority": rec.priority,
            "predicted_recovery_tonnes": rec.predicted_recovery_tonnes,
            "approval_status": rec.approval_status.value if hasattr(rec.approval_status, "value") else str(rec.approval_status),
            "reviewed_by": rec.reviewed_by,
            "reviewed_at": rec.reviewed_at.isoformat() if rec.reviewed_at else None,
            "updated": True,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
