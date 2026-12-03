"""
SIH26009 — Module D Tests: Prescriptive Engine (Rules + What-If Simulation)

Comprehensive test suite verifying:
1. Deterministic rules evaluation (Rules 1 to 6) with trigger thresholds and contextual guards.
2. What-If scenario simulation physics, bounded recovery calculations, and multi-action synergy.
3. Strict recovery cap enforcement: predicted_recovery_tonnes <= base_shortfall * 1.05.
4. Hard safety constraints: rejection of blast parameter design modifications.
5. Human-in-the-loop approval state machine: initialization to 'pending' and explicit state transitions.
6. Cause traceability guarantee: every recommendation tied to specific cause attribution.
7. Data honesty: real Balaghat nominal state (0.16% shortfall) generates 0 recommendations.
8. Database persistence and double-run idempotency.
"""
import pytest
import uuid
from datetime import datetime, timezone, date
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import SessionLocal
from app.db.models import (
    Mine, MineStatus, Prediction, Recommendation, ApprovalStatus
)
from app.services.rules_engine import (
    evaluate_rules,
    EVALUATED_RULES,
    EQUIPMENT_DOWNTIME_THRESHOLD_PCT,
    MONSOON_THRESHOLD_PCT,
    BLASTING_DELAY_THRESHOLD_PCT,
    ORE_ACCESSIBILITY_THRESHOLD_PCT,
    COMBINED_DELTA_MAX_PP
)
from app.services.scenario_simulator import (
    simulate_scenario,
    rank_scenarios,
    update_recommendation_status,
    persist_recommendations,
    get_recommendations_for_mine,
    validate_scenario_safety,
    EQUIPMENT_RECOVERY_EFFICIENCY,
    WEATHER_RECOVERY_EFFICIENCY,
    BLASTING_RECOVERY_EFFICIENCY,
    MAX_RECOVERY_CAP_MULTIPLIER
)


# ==================== FIXTURES ====================

@pytest.fixture
def db_session():
    """Database session with clean teardown."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture
def synthetic_high_risk_forecast():
    """Synthetic high-risk forecast scenario with equipment bottleneck."""
    return {
        "mine_id": "synthetic_test_mine",
        "risk_tier": "high",
        "shortfall_pct": 22.50,
        "shortfall_tonnes": 2250.0,
        "planned_tonnes": 10000.0,
        "predicted_tonnes": 7750.0,
        "cause_breakdown": {
            "equipment_downtime": 55.0,
            "blasting_delay": 15.0,
            "seasonal_monsoon": 10.0,
            "operational_momentum": 20.0
        },
        "is_cold_start": False,
        "confidence": 0.85,
        "history_periods_count": 12,
        "evidence_flag": "OK"
    }


@pytest.fixture
def synthetic_combined_risk_forecast():
    """Synthetic high-risk forecast where equipment downtime and blasting delay are within 10 pp."""
    return {
        "mine_id": "synthetic_combined_mine",
        "risk_tier": "critical",
        "shortfall_pct": 32.0,
        "shortfall_tonnes": 3200.0,
        "planned_tonnes": 10000.0,
        "predicted_tonnes": 6800.0,
        "cause_breakdown": {
            "equipment_downtime": 42.0,
            "blasting_delay": 38.0,
            "seasonal_monsoon": 10.0,
            "operational_momentum": 10.0
        },
        "is_cold_start": False,
        "confidence": 0.85,
        "history_periods_count": 12,
        "evidence_flag": "OK"
    }


# ==================== 1. RULES ENGINE TESTS ====================

class TestRulesEngine:
    """Test suite for deterministic rules mapping and triggering."""

    def test_rule_1_equipment_downtime_trigger(self, synthetic_high_risk_forecast):
        """Rule 1: equipment_downtime > 35% triggers equipment reallocation."""
        actions = evaluate_rules(synthetic_high_risk_forecast)
        rule_ids = [a["rule_id"] for a in actions]
        assert "RULE_1_EQUIPMENT_REALLOCATION" in rule_ids

        equip_action = next(a for a in actions if a["rule_id"] == "RULE_1_EQUIPMENT_REALLOCATION")
        assert equip_action["dominant_cause"] == "equipment_downtime"
        assert equip_action["cause_pct"] == 55.0
        assert equip_action["action_type"] == "equipment_reallocation"
        assert equip_action["is_feasible"] is True

    def test_rule_1_infeasible_when_no_idle_equipment(self, synthetic_high_risk_forecast):
        """Rule 1: when operational context indicates no idle units, action is marked infeasible."""
        context = {"idle_equipment_available": False}
        actions = evaluate_rules(synthetic_high_risk_forecast, operational_context=context)
        equip_action = next(a for a in actions if a["rule_id"] == "RULE_1_EQUIPMENT_REALLOCATION")
        assert equip_action["is_feasible"] is False
        assert "Infeasible" in equip_action["feasibility_note"]

    def test_rule_2_monsoon_rainfall_trigger(self):
        """Rule 2: seasonal_monsoon > 25% triggers dry-weather prioritisation."""
        forecast = {
            "risk_tier": "medium",
            "shortfall_pct": 12.0,
            "shortfall_tonnes": 1200.0,
            "cause_breakdown": {
                "seasonal_monsoon": 60.0,
                "equipment_downtime": 20.0,
                "blasting_delay": 10.0,
                "operational_momentum": 10.0
            },
            "is_cold_start": False,
            "history_periods_count": 12,
            "evidence_flag": "OK"
        }
        actions = evaluate_rules(forecast, operational_context={"dry_window_available": True, "dry_window_days": 5})
        rule_ids = [a["rule_id"] for a in actions]
        assert "RULE_2_DRY_WEATHER_WINDOW" in rule_ids

        monsoon_action = next(a for a in actions if a["rule_id"] == "RULE_2_DRY_WEATHER_WINDOW")
        assert monsoon_action["dominant_cause"] == "seasonal_monsoon"
        assert monsoon_action["cause_pct"] == 60.0
        assert monsoon_action["is_feasible"] is True

    def test_rule_3_blasting_delay_trigger(self):
        """Rule 3: blasting_delay > 20% triggers blast rescheduling."""
        forecast = {
            "risk_tier": "medium",
            "shortfall_pct": 14.0,
            "shortfall_tonnes": 1400.0,
            "cause_breakdown": {
                "blasting_delay": 50.0,
                "equipment_downtime": 20.0,
                "seasonal_monsoon": 15.0,
                "operational_momentum": 15.0
            },
            "is_cold_start": False,
            "history_periods_count": 12,
            "evidence_flag": "OK"
        }
        actions = evaluate_rules(forecast)
        rule_ids = [a["rule_id"] for a in actions]
        assert "RULE_3_RESCHEDULE_BLAST" in rule_ids

        blast_action = next(a for a in actions if a["rule_id"] == "RULE_3_RESCHEDULE_BLAST")
        assert blast_action["dominant_cause"] == "blasting_delay"
        assert blast_action["cause_pct"] == 50.0
        assert "SAFETY COMPLIANT" in blast_action["safety_notes"]

    def test_rule_4_ore_accessibility_review_trigger(self):
        """Rule 4: ore_accessibility > 20% triggers mine-planning review (no auto schedule change)."""
        forecast = {
            "risk_tier": "high",
            "shortfall_pct": 18.0,
            "shortfall_tonnes": 1800.0,
            "cause_breakdown": {
                "ore_accessibility": 45.0,
                "equipment_downtime": 25.0,
                "blasting_delay": 15.0,
                "seasonal_monsoon": 15.0
            },
            "is_cold_start": False,
            "history_periods_count": 12,
            "evidence_flag": "OK"
        }
        actions = evaluate_rules(forecast)
        rule_ids = [a["rule_id"] for a in actions]
        assert "RULE_4_MINE_PLANNING_REVIEW" in rule_ids

        review_action = next(a for a in actions if a["rule_id"] == "RULE_4_MINE_PLANNING_REVIEW")
        assert review_action["dominant_cause"] == "ore_accessibility"
        assert "GOVERNANCE ENFORCED" in review_action["safety_notes"]

    def test_rule_5_combined_multi_action_trigger(self, synthetic_combined_risk_forecast):
        """Rule 5: multiple causes within 10 percentage points trigger combined multi-action scenario."""
        actions = evaluate_rules(synthetic_combined_risk_forecast)
        rule_ids = [a["rule_id"] for a in actions]
        assert "RULE_5_COMBINED_ACTION" in rule_ids

        combined_action = next(a for a in actions if a["rule_id"] == "RULE_5_COMBINED_ACTION")
        assert "equipment_downtime" in combined_action["dominant_cause"]
        assert "blasting_delay" in combined_action["dominant_cause"]
        assert combined_action["action_type"] == "combined_action"

    def test_rule_6_cold_start_fallback(self):
        """Rule 6: cold start (<6 periods) suppresses ML recommendations and supplies regional fallback."""
        cold_start_forecast = {
            "mine_id": "new_mine",
            "risk_tier": "low",
            "shortfall_pct": 0.0,
            "shortfall_tonnes": 0.0,
            "cause_breakdown": {},
            "is_cold_start": True,
            "history_periods_count": 3,
            "evidence_flag": "INSUFFICIENT_HISTORY",
            "confidence": 0.0
        }
        actions = evaluate_rules(cold_start_forecast)
        assert len(actions) == 1
        assert actions[0]["rule_id"] == "RULE_6_COLD_START_FALLBACK"
        assert actions[0]["confidence"] == 0.0
        assert actions[0]["is_cold_start"] is True


# ==================== 2. WHAT-IF SIMULATOR TESTS ====================

class TestWhatIfSimulator:
    """Test suite for physics-informed recovery estimation and ranking."""

    def test_bounded_recovery_equipment_reallocation(self, synthetic_high_risk_forecast):
        """Equipment recovery = base_shortfall * (cause_pct / 100) * 0.75."""
        actions = evaluate_rules(synthetic_high_risk_forecast)
        equip_action = next(a for a in actions if a["rule_id"] == "RULE_1_EQUIPMENT_REALLOCATION")

        sim = simulate_scenario(
            equip_action,
            synthetic_high_risk_forecast["shortfall_tonnes"],
            synthetic_high_risk_forecast["cause_breakdown"]
        )

        expected_recovery = 2250.0 * (55.0 / 100.0) * EQUIPMENT_RECOVERY_EFFICIENCY
        assert abs(sim["predicted_recovery_tonnes"] - round(expected_recovery, 2)) < 0.05
        assert sim["approval_status"] == "pending"

    def test_combined_action_synergy_calculation(self, synthetic_combined_risk_forecast):
        """Combined action recovery = (sum of sub-recoveries) * synergy_factor (0.90)."""
        actions = evaluate_rules(synthetic_combined_risk_forecast)
        combined_action = next(a for a in actions if a["rule_id"] == "RULE_5_COMBINED_ACTION")

        sim = simulate_scenario(
            combined_action,
            synthetic_combined_risk_forecast["shortfall_tonnes"],
            synthetic_combined_risk_forecast["cause_breakdown"]
        )

        equip_part = 3200.0 * 0.42 * EQUIPMENT_RECOVERY_EFFICIENCY
        blast_part = 3200.0 * 0.38 * BLASTING_RECOVERY_EFFICIENCY
        expected_combined = (equip_part + blast_part) * 0.90
        assert abs(sim["predicted_recovery_tonnes"] - round(expected_combined, 2)) < 0.1

    def test_strict_recovery_cap_boundary(self):
        """Predicted recovery tonnes is strictly capped at base_shortfall * 1.05 even under extreme efficiency."""
        base_shortfall = 1000.0
        action = {
            "scenario_id": "SCENARIO_EXTREME",
            "rule_id": "RULE_1_EQUIPMENT_REALLOCATION",
            "action_type": "equipment_reallocation",
            "dominant_cause": "equipment_downtime",
            "cause_pct": 100.0,
            "is_feasible": True,
            "action_text": "Extreme test action"
        }
        # Pass custom_params with 5.0 (500% efficiency) to test cap
        sim = simulate_scenario(
            action,
            base_shortfall_tonnes=base_shortfall,
            cause_breakdown={"equipment_downtime": 100.0},
            custom_params={"equipment_efficiency": 5.0}
        )

        # Must NOT exceed 1050.0 (1000.0 * 1.05)
        max_allowed = base_shortfall * MAX_RECOVERY_CAP_MULTIPLIER
        assert sim["predicted_recovery_tonnes"] == max_allowed
        assert sim["predicted_recovery_tonnes"] <= base_shortfall * 1.05

    def test_zero_shortfall_returns_zero_recovery(self):
        """Zero shortfall produces exactly 0.0 recovery tonnes."""
        action = {
            "scenario_id": "SCENARIO_ZERO",
            "rule_id": "RULE_1_EQUIPMENT_REALLOCATION",
            "action_type": "equipment_reallocation",
            "dominant_cause": "equipment_downtime",
            "cause_pct": 50.0,
            "is_feasible": True
        }
        sim = simulate_scenario(action, base_shortfall_tonnes=0.0, cause_breakdown={"equipment_downtime": 50.0})
        assert sim["predicted_recovery_tonnes"] == 0.0
        assert sim["recovery_pct_of_shortfall"] == 0.0

    def test_ranking_sorts_by_recovery_and_assigns_priorities(self, synthetic_combined_risk_forecast):
        """rank_scenarios() assigns sequential priority ranks sorted by predicted recovery tonnes."""
        actions = evaluate_rules(synthetic_combined_risk_forecast)
        simulated = [
            simulate_scenario(a, synthetic_combined_risk_forecast["shortfall_tonnes"], synthetic_combined_risk_forecast["cause_breakdown"])
            for a in actions
        ]
        ranked = rank_scenarios(simulated)
        assert len(ranked) >= 2
        assert ranked[0]["priority"] == 1
        assert ranked[1]["priority"] == 2
        assert ranked[0]["predicted_recovery_tonnes"] >= ranked[1]["predicted_recovery_tonnes"]


# ==================== 3. HARD CONSTRAINTS & GOVERNANCE TESTS ====================

class TestHardConstraints:
    """Test suite for mining safety guardrails, governance state machine, and traceability."""

    def test_blast_safety_constraint_rejection(self):
        """Hard constraint: Attempting to modify blast design parameters raises safety ValueError."""
        action = {
            "scenario_id": "SCENARIO_BLAST_MOD",
            "rule_id": "RULE_3_RESCHEDULE_BLAST",
            "action_type": "reschedule_blast",
            "dominant_cause": "blasting_delay",
            "cause_pct": 50.0,
            "is_feasible": True
        }

        # Illegal attempt to modify explosive charge weight
        with pytest.raises(ValueError, match=r"SAFETY.*VIOLATION"):
            simulate_scenario(
                action,
                base_shortfall_tonnes=1000.0,
                cause_breakdown={"blasting_delay": 50.0},
                custom_params={"charge_weight_kg": 150.0}
            )

        # Illegal attempt to modify burden
        with pytest.raises(ValueError, match=r"SAFETY.*VIOLATION"):
            simulate_scenario(
                action,
                base_shortfall_tonnes=1000.0,
                cause_breakdown={"blasting_delay": 50.0},
                custom_params={"burden_m": 2.5}
            )

    def test_approval_state_machine_initial_pending(self, synthetic_high_risk_forecast):
        """Hard governance constraint: every recommendation starts and stays 'pending' in the simulator."""
        actions = evaluate_rules(synthetic_high_risk_forecast)
        for act in actions:
            sim = simulate_scenario(act, synthetic_high_risk_forecast["shortfall_tonnes"], synthetic_high_risk_forecast["cause_breakdown"])
            assert sim["approval_status"] == "pending"

    def test_human_in_the_loop_status_transition(self, db_session):
        """Human approval state machine transitions 'pending' -> 'approved' and 'pending' -> 'rejected'."""
        test_mine_id = f"test_mine_gov_{uuid.uuid4().hex[:6]}"
        mine = Mine(
            mine_id=test_mine_id,
            region="balaghat_belt",
            name="Governance Mine",
            status=MineStatus.ACTIVE,
            geometry="POLYGON((80.5 22.3, 80.7 22.3, 80.7 22.5, 80.5 22.5, 80.5 22.3))"
        )
        db_session.add(mine)
        db_session.commit()

        try:
            pred = Prediction(
                mine_id=test_mine_id,
                spatial_unit=test_mine_id,
                prediction_type="shortfall",
                score=20.0,
                confidence=0.85,
                model_version="xgb_v1_provisional",
                timestamp=datetime.now(timezone.utc)
            )
            db_session.add(pred)
            db_session.commit()

            rec = Recommendation(
                prediction_id=pred.id,
                scenario_id="SCENARIO_EQUIPMENT_REALLOCATION",
                action_text="Reallocate standby mobile fleet",
                priority=1,
                predicted_recovery_tonnes=500.0,
                approval_status="pending"
            )
            db_session.add(rec)
            db_session.commit()

            # 1. Transition pending -> approved
            updated_rec = update_recommendation_status(db_session, rec.id, "approved", reviewer="MineManager_1")
            assert updated_rec.approval_status == "approved"

            # 2. Transition approved -> rejected
            updated_rec2 = update_recommendation_status(db_session, rec.id, "rejected", reviewer="SafetyOfficer_2")
            assert updated_rec2.approval_status == "rejected"

            # 3. Invalid status raises ValueError
            with pytest.raises(ValueError, match="Invalid approval status"):
                update_recommendation_status(db_session, rec.id, "auto_approved")
        finally:
            # Teardown
            db_session.delete(mine)
            db_session.commit()

    def test_cause_traceability_guarantee(self, synthetic_high_risk_forecast):
        """Traceability guarantee: every recommendation contains exact dominant_cause and cause_pct."""
        actions = evaluate_rules(synthetic_high_risk_forecast)
        for act in actions:
            assert "dominant_cause" in act
            assert "cause_pct" in act
            assert act["cause_pct"] > 0.0


# ==================== 4. DATA HONESTY BALAGHAT TEST ====================

class TestDataHonestyBalaghat:
    """Test data honesty against real Balaghat nominal state."""

    def test_real_balaghat_nominal_state_zero_recommendations(self, db_session):
        """Real Balaghat forecast (shortfall=0.16%, risk_tier='low') generates exactly 0 recommendations."""
        summary = get_recommendations_for_mine(db_session, "balaghat_mine")
        assert summary["risk_tier"] == "low"
        assert summary["shortfall_pct"] < 5.0
        assert summary["status"] == "NO_ACTION_REQUIRED"
        assert summary["recommendations_count"] == 0
        assert len(summary["recommendations"]) == 0


# ==================== 5. DATABASE PERSISTENCE TESTS ====================

class TestDatabasePersistence:
    """Test database persistence, raw SQL casing, and idempotency."""

    def test_persist_recommendations_and_raw_sql_verification(self, db_session):
        """Persist recommendations to PostgreSQL and verify columns with raw SQL."""
        test_mine_id = f"test_mine_p_{uuid.uuid4().hex[:6]}"
        mine = Mine(
            mine_id=test_mine_id,
            region="balaghat_belt",
            name="Persistence Mine",
            status=MineStatus.ACTIVE,
            geometry="POLYGON((80.5 22.3, 80.7 22.3, 80.7 22.5, 80.5 22.5, 80.5 22.3))"
        )
        db_session.add(mine)
        db_session.commit()

        try:
            pred = Prediction(
                mine_id=test_mine_id,
                spatial_unit=test_mine_id,
                prediction_type="shortfall",
                score=25.0,
                confidence=0.85,
                model_version="xgb_v1_provisional",
                timestamp=datetime.now(timezone.utc)
            )
            db_session.add(pred)
            db_session.commit()

            test_scenarios = [
                {
                    "scenario_id": "SCENARIO_EQUIPMENT_REALLOCATION",
                    "action_text": "Reallocate standby dumpers to main level",
                    "priority": 1,
                    "predicted_recovery_tonnes": 850.0,
                    "approval_status": "pending"
                },
                {
                    "scenario_id": "SCENARIO_RESCHEDULE_BLAST",
                    "action_text": "Reschedule stope blast to shift boundary",
                    "priority": 2,
                    "predicted_recovery_tonnes": 420.0,
                    "approval_status": "pending"
                }
            ]

            recs = persist_recommendations(db_session, pred.id, test_scenarios, overwrite=True)
            assert len(recs) == 2

            # Raw SQL query verification
            raw_result = db_session.execute(text(
                "SELECT id, prediction_id, scenario_id, action_text, priority, predicted_recovery_tonnes, approval_status "
                "FROM recommendations WHERE prediction_id = :pid ORDER BY priority ASC"
            ), {"pid": pred.id}).fetchall()

            assert len(raw_result) == 2
            r1 = raw_result[0]
            assert r1[2] == "SCENARIO_EQUIPMENT_REALLOCATION"
            assert r1[4] == 1
            assert r1[5] == 850.0
            assert r1[6] == "pending"
        finally:
            # Teardown
            db_session.delete(mine)
            db_session.commit()

    def test_recommendation_pipeline_idempotency(self, db_session):
        """Running persist_recommendations twice with overwrite=True does not create duplicate rows."""
        test_mine_id = f"test_mine_idem_{uuid.uuid4().hex[:6]}"
        mine = Mine(
            mine_id=test_mine_id,
            region="balaghat_belt",
            name="Idempotency Mine",
            status=MineStatus.ACTIVE,
            geometry="POLYGON((80.5 22.3, 80.7 22.3, 80.7 22.5, 80.5 22.5, 80.5 22.3))"
        )
        db_session.add(mine)
        db_session.commit()

        try:
            pred = Prediction(
                mine_id=test_mine_id,
                spatial_unit=test_mine_id,
                prediction_type="shortfall",
                score=25.0,
                confidence=0.85,
                model_version="xgb_v1_provisional",
                timestamp=datetime.now(timezone.utc)
            )
            db_session.add(pred)
            db_session.commit()

            test_scenarios = [
                {
                    "scenario_id": "SCENARIO_EQUIPMENT_REALLOCATION",
                    "action_text": "Reallocate standby fleet",
                    "priority": 1,
                    "predicted_recovery_tonnes": 600.0,
                    "approval_status": "pending"
                }
            ]

            # Run 1
            persist_recommendations(db_session, pred.id, test_scenarios, overwrite=True)
            count_1 = db_session.execute(text("SELECT COUNT(*) FROM recommendations WHERE prediction_id = :pid"), {"pid": pred.id}).scalar()
            assert count_1 == 1

            # Run 2
            persist_recommendations(db_session, pred.id, test_scenarios, overwrite=True)
            count_2 = db_session.execute(text("SELECT COUNT(*) FROM recommendations WHERE prediction_id = :pid"), {"pid": pred.id}).scalar()
            assert count_2 == 1
        finally:
            # Teardown
            db_session.delete(mine)
            db_session.commit()
