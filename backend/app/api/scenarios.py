"""
SIH26009 — Module D/E: What-If Scenario Simulation Sandbox API
Provides physics-informed What-If scenario simulation, bounded tonnage recovery calculations,
ranking engine, and safety constraint enforcement (prohibiting blast design modifications).
"""
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import Mine
from app.services.scenario_simulator import (
    simulate_scenario,
    simulate_combined_scenarios,
    generate_and_rank_scenarios,
    validate_scenario_safety,
    FORBIDDEN_BLAST_PARAMETERS,
)
from app.services.shortfall_model import forecast_mine_production
from app.services.rules_engine import evaluate_rules
from app.api.auth import get_current_user, require_role, UserProfile

logger = logging.getLogger("sih26009.api.scenarios")

router = APIRouter(prefix="/api/v1/scenarios", tags=["What-If Scenario Simulation"])


# ==================== SCHEMAS ====================

class ScenarioSimulateRequest(BaseModel):
    base_shortfall_tonnes: float = Field(..., ge=0.0, description="Forecasted production shortfall in tonnes")
    cause_breakdown: Dict[str, float] = Field(..., description="Root-cause percentage attributions (summing to 100%)")
    custom_params: Optional[Dict[str, Any]] = Field(
        None,
        description="Optional simulation parameters (e.g. equipment_efficiency, blast_advance_hours). Blast design parameters forbidden."
    )


class MineSimulateRequest(BaseModel):
    mine_id: str = Field(..., description="Target mine ID (e.g. balaghat_mine)")
    custom_params: Optional[Dict[str, Any]] = Field(
        None,
        description="Optional parameter overrides. Modifying blast parameters like burden/spacing is strictly rejected."
    )


# ==================== ENDPOINTS ====================

@router.post("/simulate", dependencies=[Depends(require_role(["planner", "operations_manager", "admin"]))])
async def simulate_custom_scenario(
    payload: ScenarioSimulateRequest,
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Execute physics-informed What-If scenario simulation for candidate corrective actions.
    Enforces mining safety constraints: changes to blast design parameters (burden, spacing, charge weight) are rejected with 422.
    """
    try:
        validate_scenario_safety(payload.custom_params)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )

    # Evaluate rules engine to discover candidate actions
    shortfall_pct = (payload.base_shortfall_tonnes / (payload.base_shortfall_tonnes + 10000.0) * 100.0) if payload.base_shortfall_tonnes > 0 else 0.0
    risk_tier = "high" if payload.base_shortfall_tonnes > 0 else "low"
    forecast_mock = {
        "shortfall_tonnes": payload.base_shortfall_tonnes,
        "shortfall_pct": shortfall_pct if shortfall_pct >= 5.0 else 25.0,
        "risk_tier": risk_tier,
        "cause_breakdown": payload.cause_breakdown,
        "is_cold_start": False,
        "history_periods_count": 12,
        "confidence": 0.85,
    }
    candidate_actions = evaluate_rules(forecast_mock)

    # Simulate and rank each scenario
    ranked = generate_and_rank_scenarios(
        candidate_actions=candidate_actions,
        base_shortfall_tonnes=payload.base_shortfall_tonnes,
        cause_breakdown=payload.cause_breakdown,
        custom_params=payload.custom_params
    )

    # Compute combined plan with synergy factor
    combined_plan = simulate_combined_scenarios(ranked, payload.base_shortfall_tonnes)

    return {
        "status": "SUCCESS",
        "simulated_by": current_user.username,
        "base_shortfall_tonnes": payload.base_shortfall_tonnes,
        "candidate_count": len(ranked),
        "scenarios": ranked,
        "combined_plan": combined_plan,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/simulate-mine/{mine_id}", dependencies=[Depends(require_role(["planner", "operations_manager", "admin"]))])
async def simulate_mine_scenarios(
    mine_id: str,
    payload: Optional[MineSimulateRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Run automated What-If scenario simulation for a mine by extracting its latest forecast and SHAP breakdown.
    Requires role: planner, operations_manager, or admin.
    """
    mine = db.query(Mine).filter_by(mine_id=mine_id).first()
    if not mine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mine with ID '{mine_id}' not found"
        )

    custom_params = payload.custom_params if payload else None
    try:
        validate_scenario_safety(custom_params)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )

    forecast_data = forecast_mine_production(db, mine_id=mine_id)
    base_shortfall = forecast_data.get("shortfall_tonnes", 0.0)
    cause_breakdown = forecast_data.get("cause_breakdown", {})

    candidate_actions = evaluate_rules(forecast_data)

    ranked = generate_and_rank_scenarios(
        candidate_actions=candidate_actions,
        base_shortfall_tonnes=base_shortfall,
        cause_breakdown=cause_breakdown,
        custom_params=custom_params
    )

    combined_plan = simulate_combined_scenarios(ranked, base_shortfall)

    return {
        "status": "SUCCESS",
        "mine_id": mine_id,
        "mine_name": mine.name,
        "simulated_by": current_user.username,
        "base_shortfall_tonnes": base_shortfall,
        "risk_tier": forecast_data.get("risk_tier", "low"),
        "confidence": forecast_data.get("confidence", 0.0),
        "cause_breakdown": cause_breakdown,
        "scenarios": ranked,
        "combined_plan": combined_plan,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
