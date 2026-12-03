"""
SIH26009 — Module D: Prescriptive Engine — What-If Scenario Simulator

Physics-informed What-If scenario simulation, bounded tonnage recovery calculations,
ranking engine, human-in-the-loop approval state transitions, and database persistence.
Enforces hard safety constraints (no blast parameter modification) and recovery caps (<= 105%).
"""
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.models import Recommendation, Prediction, ApprovalStatus
from app.services.rules_engine import evaluate_rules

logger = logging.getLogger(__name__)

# Standard recovery efficiencies (Build Spec Section D.2)
EQUIPMENT_RECOVERY_EFFICIENCY = 0.75   # 75% of downtime-attributed tonnage recoverable
WEATHER_RECOVERY_EFFICIENCY = 0.65     # 65% of monsoon-attributed tonnage recoverable
BLASTING_RECOVERY_EFFICIENCY = 0.80    # 80% of blasting-delay-attributed tonnage recoverable
MULTI_ACTION_SYNERGY_FACTOR = 0.90     # Sub-additive interaction factor for combined plans
MAX_RECOVERY_CAP_MULTIPLIER = 1.05     # Strict recovery cap: <= 105% of base shortfall

# Restricted blast design parameters (Hard Safety Constraint Section D.3)
FORBIDDEN_BLAST_PARAMETERS = {
    "burden",
    "burden_m",
    "spacing",
    "spacing_m",
    "charge_weight",
    "charge_weight_kg",
    "explosive_charge",
    "explosive_type",
    "hole_diameter",
    "subdrill",
    "stemming",
    "stemming_length",
    "blast_pattern",
    "drill_pattern",
    "bench_height",
}


def validate_scenario_safety(custom_params: Optional[Dict[str, Any]] = None) -> None:
    """
    Hard Safety Guardrail (Section D.3):
    Prohibits modifying blast engineering/design parameters.
    Only scheduling/timing parameters are allowed.
    Raises ValueError if forbidden blast design parameters are detected.
    """
    if not custom_params:
        return

    for key in custom_params.keys():
        normalized_key = key.lower().strip()
        if normalized_key in FORBIDDEN_BLAST_PARAMETERS:
            raise ValueError(
                f"SAFETY CONSTRAINT VIOLATION: Modification of blast design parameter '{key}' is strictly prohibited "
                f"by mine safety regulations. Only timing and shift scheduling adjustments are permitted."
            )


def simulate_scenario(
    candidate_action: Dict[str, Any],
    base_shortfall_tonnes: float,
    cause_breakdown: Dict[str, float],
    custom_params: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Simulate expected tonnage recovery for a candidate corrective action.

    Parameters:
      - candidate_action: Dict from evaluate_rules() containing action_type, dominant_cause, cause_pct, etc.
      - base_shortfall_tonnes: Total forecasted shortfall tonnes for the period.
      - cause_breakdown: Root-cause percentage attribution dictionary.
      - custom_params: Optional simulation parameter overrides (e.g. equipment efficiency, shift timings).

    Returns:
      Simulated scenario dictionary with predicted recovery tonnes, recovery percentage,
      feasibility status, and 'pending' approval status.
    """
    # 1. Enforce Mining Safety Constraint
    validate_scenario_safety(custom_params)

    action_type = candidate_action.get("action_type", "unknown")
    is_feasible = candidate_action.get("is_feasible", True)
    dominant_cause = candidate_action.get("dominant_cause", "")
    cause_pct = float(candidate_action.get("cause_pct", 0.0))

    if base_shortfall_tonnes <= 0.0 or not is_feasible:
        # Zero shortfall or infeasible scenario yields 0 recovery tonnes
        return {
            "scenario_id": candidate_action.get("scenario_id", "SCENARIO_INACTIVE"),
            "rule_id": candidate_action.get("rule_id", "RULE_NONE"),
            "action_type": action_type,
            "action_text": candidate_action.get("action_text", ""),
            "dominant_cause": dominant_cause,
            "cause_pct": cause_pct,
            "predicted_recovery_tonnes": 0.0,
            "base_shortfall_tonnes": round(base_shortfall_tonnes, 2),
            "recovery_pct_of_shortfall": 0.0,
            "is_feasible": is_feasible,
            "feasibility_note": candidate_action.get("feasibility_note", ""),
            "safety_notes": candidate_action.get("safety_notes", ""),
            "approval_status": "pending",  # Always starts pending
            "is_cold_start": candidate_action.get("is_cold_start", False),
            "confidence": candidate_action.get("confidence", 0.85),
        }

    raw_recovery = 0.0

    # 2. Physics-informed Recovery Calculations
    if action_type == "equipment_reallocation":
        equip_eff = float(custom_params.get("equipment_efficiency", EQUIPMENT_RECOVERY_EFFICIENCY)) if custom_params else EQUIPMENT_RECOVERY_EFFICIENCY
        equip_shortfall_tonnes = base_shortfall_tonnes * (cause_pct / 100.0)
        raw_recovery = equip_shortfall_tonnes * equip_eff

    elif action_type == "dry_weather_window":
        weather_eff = float(custom_params.get("weather_efficiency", WEATHER_RECOVERY_EFFICIENCY)) if custom_params else WEATHER_RECOVERY_EFFICIENCY
        weather_shortfall_tonnes = base_shortfall_tonnes * (cause_pct / 100.0)
        raw_recovery = weather_shortfall_tonnes * weather_eff

    elif action_type == "reschedule_blast":
        blast_eff = float(custom_params.get("blasting_efficiency", BLASTING_RECOVERY_EFFICIENCY)) if custom_params else BLASTING_RECOVERY_EFFICIENCY
        blast_shortfall_tonnes = base_shortfall_tonnes * (cause_pct / 100.0)
        raw_recovery = blast_shortfall_tonnes * blast_eff

    elif action_type == "mine_planning_review":
        # Technical mine planning review is strategic/advisory with 0 immediate recovery tonnes
        raw_recovery = 0.0

    elif action_type == "combined_action":
        # Multi-action combination: sum individual recoveries and apply synergy factor
        sub_actions = candidate_action.get("sub_actions", [])
        sub_recoveries = []
        for sub_cat in sub_actions:
            sub_pct = float(cause_breakdown.get(sub_cat, 0.0))
            if sub_cat == "equipment_downtime":
                sub_recoveries.append(base_shortfall_tonnes * (sub_pct / 100.0) * EQUIPMENT_RECOVERY_EFFICIENCY)
            elif sub_cat == "seasonal_monsoon":
                sub_recoveries.append(base_shortfall_tonnes * (sub_pct / 100.0) * WEATHER_RECOVERY_EFFICIENCY)
            elif sub_cat == "blasting_delay":
                sub_recoveries.append(base_shortfall_tonnes * (sub_pct / 100.0) * BLASTING_RECOVERY_EFFICIENCY)

        combined_raw = sum(sub_recoveries) * MULTI_ACTION_SYNERGY_FACTOR
        raw_recovery = combined_raw

    elif action_type == "regional_fallback":
        # Regional baseline guidance for cold start has 0 calculated model recovery
        raw_recovery = 0.0

    # 3. Strict Recovery Cap Enforcement (<= 105% of base shortfall)
    max_capped_recovery = base_shortfall_tonnes * MAX_RECOVERY_CAP_MULTIPLIER
    predicted_recovery = min(raw_recovery, max_capped_recovery)
    predicted_recovery = max(0.0, round(predicted_recovery, 2))

    recovery_pct = round((predicted_recovery / base_shortfall_tonnes) * 100.0, 2) if base_shortfall_tonnes > 0 else 0.0

    return {
        "scenario_id": candidate_action.get("scenario_id", "SCENARIO_ACTION"),
        "rule_id": candidate_action.get("rule_id", "RULE_NONE"),
        "action_type": action_type,
        "action_text": candidate_action.get("action_text", ""),
        "dominant_cause": dominant_cause,
        "cause_pct": cause_pct,
        "predicted_recovery_tonnes": predicted_recovery,
        "base_shortfall_tonnes": round(base_shortfall_tonnes, 2),
        "recovery_pct_of_shortfall": recovery_pct,
        "is_feasible": is_feasible,
        "feasibility_note": candidate_action.get("feasibility_note", ""),
        "safety_notes": candidate_action.get("safety_notes", ""),
        "approval_status": "pending",  # Governance: Always initialized to 'pending'
        "is_cold_start": candidate_action.get("is_cold_start", False),
        "confidence": candidate_action.get("confidence", 0.85),
    }


def rank_scenarios(scenarios: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Rank simulated scenarios by feasibility and predicted recovery tonnes.

    Sort Order:
      1. Feasibility (feasible scenarios ranked first)
      2. Predicted recovery tonnes (descending)
      3. Confidence (descending)

    Assigns sequential 1-based priority integer ranks (1, 2, 3, ...).
    """
    if not scenarios:
        return []

    # Sort scenarios
    sorted_scenarios = sorted(
        scenarios,
        key=lambda s: (
            1 if s.get("is_feasible", True) else 0,
            float(s.get("predicted_recovery_tonnes", 0.0)),
            float(s.get("confidence", 0.0))
        ),
        reverse=True
    )

    ranked: List[Dict[str, Any]] = []
    for idx, sc in enumerate(sorted_scenarios, start=1):
        item = sc.copy()
        item["priority"] = idx
        ranked.append(item)

    return ranked


def generate_and_rank_scenarios(
    candidate_actions: List[Dict[str, Any]],
    base_shortfall_tonnes: float,
    cause_breakdown: Dict[str, float],
    custom_params: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """
    Simulate and rank all candidate corrective actions generated by rules engine.
    """
    simulated = [
        simulate_scenario(
            candidate_action=action,
            base_shortfall_tonnes=base_shortfall_tonnes,
            cause_breakdown=cause_breakdown,
            custom_params=custom_params
        )
        for action in candidate_actions
    ]
    return rank_scenarios(simulated)


def simulate_combined_scenarios(
    scenarios: List[Dict[str, Any]],
    base_shortfall_tonnes: float
) -> Dict[str, Any]:
    """
    Compute aggregate impact of combining all feasible corrective scenarios.
    Applies multi-action synergy factor (0.90) and bounds at 105% cap.
    """
    feasible_scenarios = [s for s in scenarios if s.get("is_feasible", True) and float(s.get("predicted_recovery_tonnes", 0.0)) > 0]
    raw_total_recovery = sum(float(s.get("predicted_recovery_tonnes", 0.0)) for s in feasible_scenarios)
    synergized_recovery = raw_total_recovery * MULTI_ACTION_SYNERGY_FACTOR if len(feasible_scenarios) > 1 else raw_total_recovery

    max_cap = base_shortfall_tonnes * MAX_RECOVERY_CAP_MULTIPLIER
    capped_recovery = min(synergized_recovery, max_cap)
    capped_recovery = max(0.0, round(capped_recovery, 2))
    recovery_pct = round((capped_recovery / base_shortfall_tonnes) * 100.0, 2) if base_shortfall_tonnes > 0 else 0.0

    return {
        "action_type": "combined_plan",
        "action_text": f"Combined implementation of {len(feasible_scenarios)} feasible action(s) with 0.90 synergy factor",
        "feasible_action_count": len(feasible_scenarios),
        "predicted_recovery_tonnes": capped_recovery,
        "base_shortfall_tonnes": round(base_shortfall_tonnes, 2),
        "recovery_pct_of_shortfall": recovery_pct,
        "synergy_factor_applied": MULTI_ACTION_SYNERGY_FACTOR if len(feasible_scenarios) > 1 else 1.0,
        "is_feasible": True if feasible_scenarios else False,
    }


# ==================== HUMAN-IN-THE-LOOP STATE MACHINE ====================

def update_recommendation_status(
    db: Session,
    recommendation_id: int,
    new_status: str,
    reviewer: Optional[str] = None
) -> Recommendation:
    """
    Human-in-the-Loop Approval State Machine (Section D.3):
    Explicitly transition recommendation approval status between:
      'pending' -> 'approved'
      'pending' -> 'rejected'
      'approved' -> 'pending' / 'rejected'

    Validates status strictly and updates database record.
    """
    normalized_status = str(new_status).lower().strip()
    valid_statuses = {"pending", "approved", "rejected"}

    if normalized_status not in valid_statuses:
        raise ValueError(
            f"Invalid approval status '{new_status}'. Allowed values are: {valid_statuses}"
        )

    rec = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if not rec:
        raise ValueError(f"Recommendation with id={recommendation_id} not found.")

    # Apply transition
    rec.approval_status = normalized_status
    rec.reviewed_by = reviewer or "system"
    rec.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    logger.info(
        f"Recommendation #{recommendation_id} approval status updated to '{normalized_status}' "
        f"by reviewer '{rec.reviewed_by}' at '{rec.reviewed_at.isoformat()}'."
    )
    return rec


# ==================== DATABASE PERSISTENCE ====================

def persist_recommendations(
    db: Session,
    prediction_id: int,
    ranked_scenarios: List[Dict[str, Any]],
    overwrite: bool = True
) -> List[Recommendation]:
    """
    Persist ranked recommendations to PostgreSQL recommendations table.
    Ensures idempotency with clean overwrite semantics for a given prediction_id.
    """
    if overwrite:
        db.execute(text(
            "DELETE FROM recommendations WHERE prediction_id = :pid"
        ), {"pid": prediction_id})
        db.commit()

    created_recs: List[Recommendation] = []
    for sc in ranked_scenarios:
        rec = Recommendation(
            prediction_id=prediction_id,
            scenario_id=sc["scenario_id"],
            action_text=sc["action_text"],
            priority=sc["priority"],
            predicted_recovery_tonnes=sc["predicted_recovery_tonnes"],
            approval_status=str(sc.get("approval_status", "pending")).lower()
        )
        db.add(rec)
        created_recs.append(rec)

    db.commit()
    for r in created_recs:
        db.refresh(r)

    return created_recs


# ==================== API CONTRACT SUMMARY ====================

def get_recommendations_for_mine(
    db: Session,
    mine_id: str,
    operational_context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Retrieve or compute prescriptive recommendations contract for a mine.
    Structures payload for GET /api/v1/recommendations/{mine_id}.
    """
    # 1. Fetch latest shortfall prediction for the mine
    pred = db.query(Prediction).filter(
        Prediction.mine_id == mine_id,
        Prediction.prediction_type == "shortfall"
    ).order_by(Prediction.timestamp.desc()).first()

    if not pred:
        # If no shortfall prediction exists in DB, return empty/unforecasted state
        return {
            "mine_id": mine_id,
            "prediction_id": None,
            "status": "NO_FORECAST_FOUND",
            "message": f"No active production shortfall forecast found for mine '{mine_id}'. Run forecasting first.",
            "recommendations": [],
            "generated_at": datetime.now(timezone.utc).isoformat()
        }

    evidence = pred.evidence or {}
    shortfall_tonnes = float(evidence.get("shortfall_tonnes", 0.0))
    shortfall_pct = float(evidence.get("shortfall_pct", 0.0))
    risk_tier = str(evidence.get("risk_tier", "low"))
    cause_breakdown = evidence.get("cause_breakdown", {})
    is_cold_start = bool(evidence.get("is_cold_start", False))

    forecast_result = {
        "mine_id": mine_id,
        "prediction_id": pred.id,
        "risk_tier": risk_tier,
        "shortfall_tonnes": shortfall_tonnes,
        "shortfall_pct": shortfall_pct,
        "cause_breakdown": cause_breakdown,
        "is_cold_start": is_cold_start,
        "evidence_flag": evidence.get("evidence_flag", "OK"),
        "confidence": pred.confidence,
        "history_periods_count": evidence.get("history_periods_count", 12)
    }

    # 2. Evaluate Rules Engine
    candidate_actions = evaluate_rules(forecast_result, operational_context)

    # 3. Simulate Scenarios
    simulated_scenarios = [
        simulate_scenario(action, shortfall_tonnes, cause_breakdown)
        for action in candidate_actions
    ]

    # 4. Rank Scenarios
    ranked_scenarios = rank_scenarios(simulated_scenarios)

    # 5. Persist to DB
    persisted = persist_recommendations(db, pred.id, ranked_scenarios, overwrite=True)

    return {
        "mine_id": mine_id,
        "prediction_id": pred.id,
        "risk_tier": risk_tier,
        "shortfall_tonnes": round(shortfall_tonnes, 2),
        "shortfall_pct": round(shortfall_pct, 2),
        "status": "ACTIONS_RECOMMENDED" if ranked_scenarios else "NO_ACTION_REQUIRED",
        "recommendations_count": len(ranked_scenarios),
        "recommendations": ranked_scenarios,
        "generated_at": datetime.now(timezone.utc).isoformat()
    }
