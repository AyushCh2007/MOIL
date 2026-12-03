"""
SIH26009 — Module D: Prescriptive Engine — Rules Engine Core

Deterministic 6-rule expert system mapping root causes and operational context to
actionable, feasible corrective interventions for underground manganese mining.
Includes cold-start fallback handling, multi-action coordination, and safety guardrails.
"""
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)

# Standard threshold constants (Technical Build Specification Section D.1)
EQUIPMENT_DOWNTIME_THRESHOLD_PCT = 35.0  # Rule 1
MONSOON_THRESHOLD_PCT = 25.0             # Rule 2
BLASTING_DELAY_THRESHOLD_PCT = 20.0       # Rule 3
ORE_ACCESSIBILITY_THRESHOLD_PCT = 20.0   # Rule 4
COMBINED_DELTA_MAX_PP = 10.0             # Rule 5 (causes within 10 percentage points)
COLD_START_MIN_PERIODS = 6               # Rule 6


@dataclass
class RuleDefinition:
    """Definition of a prescriptive operational rule."""
    rule_id: str
    name: str
    dominant_cause: str
    threshold_pct: float
    action_type: str
    description: str
    action_template: str
    safety_constraint: Optional[str] = None


EVALUATED_RULES: Dict[str, RuleDefinition] = {
    "RULE_1_EQUIPMENT_REALLOCATION": RuleDefinition(
        rule_id="RULE_1_EQUIPMENT_REALLOCATION",
        name="Mobile Fleet Reallocation",
        dominant_cause="equipment_downtime",
        threshold_pct=EQUIPMENT_DOWNTIME_THRESHOLD_PCT,
        action_type="equipment_reallocation",
        description="Reallocate standby mobile equipment to restore stope extraction rate when downtime exceeds threshold.",
        action_template="Reallocate standby mobile equipment (dumpers/loaders) from auxiliary haulage to active manganese stopes to recover lost equipment capacity."
    ),
    "RULE_2_DRY_WEATHER_WINDOW": RuleDefinition(
        rule_id="RULE_2_DRY_WEATHER_WINDOW",
        name="Dry-Weather Window Extraction Prioritisation",
        dominant_cause="seasonal_monsoon",
        threshold_pct=MONSOON_THRESHOLD_PCT,
        action_type="dry_weather_window",
        description="Prioritise high-throughput extraction during forecasted dry intervals during monsoon periods.",
        action_template="Prioritise high-throughput extraction during upcoming dry weather window; accelerate sump dewatering pump schedules."
    ),
    "RULE_3_RESCHEDULE_BLAST": RuleDefinition(
        rule_id="RULE_3_RESCHEDULE_BLAST",
        name="Off-Shift Blast Rescheduling",
        dominant_cause="blasting_delay",
        threshold_pct=BLASTING_DELAY_THRESHOLD_PCT,
        action_type="reschedule_blast",
        description="Reschedule blast sequence to off-peak shift boundary with optimised ventilation clearing cycle.",
        action_template="Reschedule blast sequence to off-peak shift boundary with optimised ventilation purge to prevent stope re-entry delays.",
        safety_constraint="SAFETY COMPLIANT: Blast design parameters (charge weight, burden, spacing, pattern) unchanged. Timing and shift boundary re-sequenced only."
    ),
    "RULE_4_MINE_PLANNING_REVIEW": RuleDefinition(
        rule_id="RULE_4_MINE_PLANNING_REVIEW",
        name="Mine Planning Technical Review",
        dominant_cause="ore_accessibility",
        threshold_pct=ORE_ACCESSIBILITY_THRESHOLD_PCT,
        action_type="mine_planning_review",
        description="Flag stope development and level access for technical mine-planning review.",
        action_template="Flag stope development and level access for technical mine-planning review. No automated schedule modification permitted.",
        safety_constraint="GOVERNANCE ENFORCED: Stope access requires geomechanical assessment. Automated schedule changes suppressed."
    ),
    "RULE_5_COMBINED_ACTION": RuleDefinition(
        rule_id="RULE_5_COMBINED_ACTION",
        name="Coordinated Multi-Action Plan",
        dominant_cause="combined_operational_factors",
        threshold_pct=15.0,
        action_type="combined_action",
        description="Generate combined multi-action scenario fusing top relevant interventions when multiple causes are co-dominant.",
        action_template="Execute coordinated multi-action plan: Reallocate available mobile fleet while synchronising stope blast window."
    ),
    "RULE_6_COLD_START_FALLBACK": RuleDefinition(
        rule_id="RULE_6_COLD_START_FALLBACK",
        name="Regional Baseline Operational Protocol",
        dominant_cause="insufficient_history",
        threshold_pct=0.0,
        action_type="regional_fallback",
        description="Supply standard regional-average operational fallback guidance when history is insufficient.",
        action_template="Cold start / insufficient historical operational data (<6 periods). Model recommendations suppressed. Standard regional operational maintenance protocol provided as fallback."
    )
}


def evaluate_rules(
    forecast_result: Dict[str, Any],
    operational_context: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """
    Evaluate deterministic prescriptive rules against a production forecast result and context.

    Parameters:
      - forecast_result: Output from forecast_mine_production() containing shortfall metrics,
                         risk_tier, cause_breakdown, confidence, and cold_start flags.
      - operational_context: Optional real-time site parameters:
          - idle_equipment_available: bool (default True)
          - dry_window_days: int (default 7)
          - dry_window_available: bool (default True)
          - modify_blast_parameters: bool (default False - must remain False!)

    Returns:
      List of candidate action dictionaries with rule_id, cause attribution, feasibility,
      and action definitions.
    """
    if operational_context is None:
        operational_context = {}

    candidate_actions: List[Dict[str, Any]] = []

    # -------------------------------------------------------------
    # 1. Cold-Start Check (Rule 6) — Highest Precedence Guard
    # -------------------------------------------------------------
    is_cold_start = bool(forecast_result.get("is_cold_start", False))
    history_count = int(forecast_result.get("history_periods_count", 0))
    evidence_flag = str(forecast_result.get("evidence_flag", "OK"))

    if is_cold_start or history_count < COLD_START_MIN_PERIODS or evidence_flag == "INSUFFICIENT_HISTORY":
        logger.info(
            f"Cold start detected ({history_count} periods, evidence_flag={evidence_flag}). "
            f"Suppressing ML recommendations and returning Rule 6 regional fallback."
        )
        rule_6 = EVALUATED_RULES["RULE_6_COLD_START_FALLBACK"]
        candidate_actions.append({
            "rule_id": rule_6.rule_id,
            "scenario_id": "SCENARIO_COLD_START_FALLBACK",
            "name": rule_6.name,
            "dominant_cause": "insufficient_history",
            "cause_pct": 100.0,
            "action_type": rule_6.action_type,
            "action_text": rule_6.action_template,
            "is_feasible": True,
            "feasibility_note": "Feasible: Standard Central India manganese operational baseline guidelines apply.",
            "safety_notes": "Low-confidence regional advisory.",
            "is_cold_start": True,
            "confidence": 0.0,
            "sub_actions": []
        })
        return candidate_actions

    # -------------------------------------------------------------
    # 2. Data Honesty & Nominal Risk Tier Check
    # -------------------------------------------------------------
    risk_tier = str(forecast_result.get("risk_tier", "low")).lower()
    shortfall_pct = float(forecast_result.get("shortfall_pct", 0.0))

    # If shortfall is nominal / low risk (<5%), operations are on target; no corrective actions needed
    if risk_tier == "low" or shortfall_pct < 5.0:
        logger.info(
            f"Nominal operations: risk_tier='{risk_tier}', shortfall_pct={shortfall_pct:.2f}%. "
            f"No corrective action thresholds triggered. Returning 0 recommendations."
        )
        return []

    # Extract cause breakdown
    cause_breakdown: Dict[str, float] = forecast_result.get("cause_breakdown", {})
    if not cause_breakdown:
        logger.warning("No cause breakdown provided in forecast result; cannot evaluate root-cause rules.")
        return []

    equip_downtime = float(cause_breakdown.get("equipment_downtime", 0.0))
    monsoon_impact = float(cause_breakdown.get("seasonal_monsoon", cause_breakdown.get("monsoon_weather", 0.0)))
    blasting_delay = float(cause_breakdown.get("blasting_delay", 0.0))
    ore_access = float(cause_breakdown.get("ore_accessibility", cause_breakdown.get("operational_momentum", 0.0)))

    triggered_causes: List[Tuple[str, float]] = []

    # -------------------------------------------------------------
    # 3. Rule 1: Equipment Downtime Reallocation
    # -------------------------------------------------------------
    if equip_downtime > EQUIPMENT_DOWNTIME_THRESHOLD_PCT:
        idle_available = bool(operational_context.get("idle_equipment_available", True))
        rule_1 = EVALUATED_RULES["RULE_1_EQUIPMENT_REALLOCATION"]
        candidate_actions.append({
            "rule_id": rule_1.rule_id,
            "scenario_id": "SCENARIO_EQUIPMENT_REALLOCATION",
            "name": rule_1.name,
            "dominant_cause": "equipment_downtime",
            "cause_pct": equip_downtime,
            "action_type": rule_1.action_type,
            "action_text": rule_1.action_template,
            "is_feasible": idle_available,
            "feasibility_note": "Feasible: Idle mobile units available in auxiliary pool." if idle_available else "Infeasible: No idle mobile units currently available in fleet inventory.",
            "safety_notes": "Equipment reallocation adheres to standard underground load-haul-dump (LHD) safety clearances.",
            "is_cold_start": False,
            "confidence": float(forecast_result.get("confidence", 0.85)),
            "sub_actions": ["equipment_reallocation"]
        })
        triggered_causes.append(("equipment_downtime", equip_downtime))

    # -------------------------------------------------------------
    # 4. Rule 2: Monsoon / Rainfall Dry Weather Prioritisation
    # -------------------------------------------------------------
    if monsoon_impact > MONSOON_THRESHOLD_PCT:
        dry_window_available = bool(operational_context.get("dry_window_available", True))
        dry_window_days = int(operational_context.get("dry_window_days", 7))
        rule_2 = EVALUATED_RULES["RULE_2_DRY_WEATHER_WINDOW"]
        is_feasible = dry_window_available and (dry_window_days <= 7)
        candidate_actions.append({
            "rule_id": rule_2.rule_id,
            "scenario_id": "SCENARIO_DRY_WEATHER_WINDOW",
            "name": rule_2.name,
            "dominant_cause": "seasonal_monsoon",
            "cause_pct": monsoon_impact,
            "action_type": rule_2.action_type,
            "action_text": rule_2.action_template,
            "is_feasible": is_feasible,
            "feasibility_note": f"Feasible: Meteorological dry interval of {dry_window_days} days identified." if is_feasible else "Infeasible: Continuous heavy rainfall forecasted across next 14 days.",
            "safety_notes": "Ensure sump water level monitoring sensors remain active during peak hauling.",
            "is_cold_start": False,
            "confidence": float(forecast_result.get("confidence", 0.85)),
            "sub_actions": ["dry_weather_window"]
        })
        triggered_causes.append(("seasonal_monsoon", monsoon_impact))

    # -------------------------------------------------------------
    # 5. Rule 3: Blasting Delay Rescheduling
    # -------------------------------------------------------------
    if blasting_delay > BLASTING_DELAY_THRESHOLD_PCT:
        rule_3 = EVALUATED_RULES["RULE_3_RESCHEDULE_BLAST"]
        candidate_actions.append({
            "rule_id": rule_3.rule_id,
            "scenario_id": "SCENARIO_RESCHEDULE_BLAST",
            "name": rule_3.name,
            "dominant_cause": "blasting_delay",
            "cause_pct": blasting_delay,
            "action_type": rule_3.action_type,
            "action_text": rule_3.action_template,
            "is_feasible": True,
            "feasibility_note": "Feasible: Off-shift boundary window available between shift 2 and shift 3.",
            "safety_notes": rule_3.safety_constraint,
            "is_cold_start": False,
            "confidence": float(forecast_result.get("confidence", 0.85)),
            "sub_actions": ["reschedule_blast"]
        })
        triggered_causes.append(("blasting_delay", blasting_delay))

    # -------------------------------------------------------------
    # 6. Rule 4: Ore Accessibility / Mine Planning Technical Review
    # -------------------------------------------------------------
    if ore_access > ORE_ACCESSIBILITY_THRESHOLD_PCT:
        rule_4 = EVALUATED_RULES["RULE_4_MINE_PLANNING_REVIEW"]
        candidate_actions.append({
            "rule_id": rule_4.rule_id,
            "scenario_id": "SCENARIO_MINE_PLANNING_REVIEW",
            "name": rule_4.name,
            "dominant_cause": "ore_accessibility",
            "cause_pct": ore_access,
            "action_type": rule_4.action_type,
            "action_text": rule_4.action_template,
            "is_feasible": True,
            "feasibility_note": "Feasible: Stope development documentation queued for monthly technical review.",
            "safety_notes": rule_4.safety_constraint,
            "is_cold_start": False,
            "confidence": float(forecast_result.get("confidence", 0.85)),
            "sub_actions": ["mine_planning_review"]
        })
        triggered_causes.append(("ore_accessibility", ore_access))

    # -------------------------------------------------------------
    # 7. Rule 5: Combined Scenario (Co-Dominant Causes within 10 pp)
    # -------------------------------------------------------------
    # Check if multiple causes are within 10 percentage points of each other
    if len(triggered_causes) >= 2:
        # Sort triggered causes by percentage descending
        sorted_causes = sorted(triggered_causes, key=lambda x: x[1], reverse=True)
        top1_cause, top1_pct = sorted_causes[0]
        top2_cause, top2_pct = sorted_causes[1]

        if abs(top1_pct - top2_pct) <= COMBINED_DELTA_MAX_PP:
            rule_5 = EVALUATED_RULES["RULE_5_COMBINED_ACTION"]
            fused_action_text = (
                f"Execute coordinated dual-action plan: Address primary bottleneck ({top1_cause.replace('_', ' ')}: {top1_pct:.1f}%) "
                f"while simultaneously mitigating co-dominant factor ({top2_cause.replace('_', ' ')}: {top2_pct:.1f}%)."
            )
            candidate_actions.append({
                "rule_id": rule_5.rule_id,
                "scenario_id": "SCENARIO_COMBINED_ACTION",
                "name": rule_5.name,
                "dominant_cause": f"{top1_cause}+{top2_cause}",
                "cause_pct": round(top1_pct + top2_pct, 2),
                "action_type": rule_5.action_type,
                "action_text": fused_action_text,
                "is_feasible": True,
                "feasibility_note": f"Feasible: Dual-action operational plan coordinating {top1_cause} and {top2_cause} mitigation.",
                "safety_notes": "Requires cross-departmental coordination between mine maintenance, operations, and technical planning.",
                "is_cold_start": False,
                "confidence": float(forecast_result.get("confidence", 0.85)),
                "sub_actions": [top1_cause, top2_cause]
            })

    return candidate_actions
