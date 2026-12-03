"""
SIH26009 — Demo High-Risk Scenario Seeding & Verification Pipeline

Creates a clearly-labeled synthetic demo mine ('balaghat_demo_scenario') and executes
the complete prescriptive engine (rules_engine -> scenario_simulator -> database persistence)
to verify Module D functionality on real persisted PostgreSQL rows without touching balaghat_mine.
"""
import logging
from datetime import datetime, timezone
from typing import Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import SessionLocal
from app.db.models import Mine, MineStatus, Prediction, Recommendation
from app.services.rules_engine import evaluate_rules
from app.services.scenario_simulator import (
    simulate_scenario,
    rank_scenarios,
    persist_recommendations,
    update_recommendation_status,
    validate_scenario_safety
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

DEMO_MINE_ID = "balaghat_demo_scenario"


def get_all_table_counts(db: Session) -> Dict[str, Dict[str, int]]:
    """Return total row counts and balaghat_mine-scoped row counts for all 9 tables."""
    tables = [
        "mines",
        "mine_cells",
        "production_records",
        "equipment_records",
        "blasting_records",
        "geology_features",
        "boreholes",
        "predictions",
        "recommendations"
    ]
    counts = {}
    for t in tables:
        total = db.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
        if t in ["mines"]:
            balaghat = db.execute(text(f"SELECT COUNT(*) FROM {t} WHERE mine_id = 'balaghat_mine'")).scalar()
            demo = db.execute(text(f"SELECT COUNT(*) FROM {t} WHERE mine_id = '{DEMO_MINE_ID}'")).scalar()
        elif t in ["mine_cells", "production_records", "equipment_records", "blasting_records", "predictions"]:
            balaghat = db.execute(text(f"SELECT COUNT(*) FROM {t} WHERE mine_id = 'balaghat_mine'")).scalar()
            demo = db.execute(text(f"SELECT COUNT(*) FROM {t} WHERE mine_id = '{DEMO_MINE_ID}'")).scalar()
        elif t == "geology_features":
            balaghat = db.execute(text("SELECT COUNT(*) FROM geology_features gf JOIN mine_cells mc ON gf.cell_id = mc.cell_id WHERE mc.mine_id = 'balaghat_mine'")).scalar()
            demo = db.execute(text(f"SELECT COUNT(*) FROM geology_features gf JOIN mine_cells mc ON gf.cell_id = mc.cell_id WHERE mc.mine_id = '{DEMO_MINE_ID}'")).scalar()
        elif t == "recommendations":
            balaghat = db.execute(text("SELECT COUNT(*) FROM recommendations r JOIN predictions p ON r.prediction_id = p.id WHERE p.mine_id = 'balaghat_mine'")).scalar()
            demo = db.execute(text(f"SELECT COUNT(*) FROM recommendations r JOIN predictions p ON r.prediction_id = p.id WHERE p.mine_id = '{DEMO_MINE_ID}'")).scalar()
        else:
            balaghat = 0
            demo = 0

        counts[t] = {"total": total, "balaghat_mine": balaghat, "demo_scenario": demo}
    return counts


def create_and_persist_demo_scenario(db: Session = None) -> Dict[str, Any]:
    """
    Execute real prescriptive engine on a HIGH-risk scenario under 'balaghat_demo_scenario'.
    """
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        # 1. Ensure clean demo mine record
        demo_mine = db.query(Mine).filter(Mine.mine_id == DEMO_MINE_ID).first()
        if not demo_mine:
            demo_mine = Mine(
                mine_id=DEMO_MINE_ID,
                region="balaghat_belt",
                name="Balaghat Synthetic Demo High-Risk Scenario",
                status=MineStatus.ACTIVE,
                geometry="POLYGON((80.50 22.30, 80.55 22.30, 80.55 22.35, 80.50 22.35, 80.50 22.30))"
            )
            db.add(demo_mine)
            db.commit()
            db.refresh(demo_mine)
            logger.info(f"Created demo mine container: '{DEMO_MINE_ID}'")

        # 2. Define High-Risk Shortfall Scenario
        planned_tonnes = 10000.0
        predicted_tonnes = 7500.0
        shortfall_tonnes = planned_tonnes - predicted_tonnes  # 2500.0 tonnes
        shortfall_pct = (shortfall_tonnes / planned_tonnes) * 100.0  # 25.0%

        cause_breakdown = {
            "equipment_downtime": 45.0,   # >35% -> Triggers Rule 1
            "blasting_delay": 40.0,       # >20% -> Triggers Rule 3 (also co-dominant |45-40| <= 10 -> Triggers Rule 5)
            "seasonal_monsoon": 10.0,
            "operational_momentum": 5.0
        }

        operational_context = {
            "idle_equipment_available": True,
            "dry_window_days": 5
        }

        evidence = {
            "planned_tonnes": planned_tonnes,
            "predicted_tonnes": predicted_tonnes,
            "shortfall_tonnes": shortfall_tonnes,
            "shortfall_pct": shortfall_pct,
            "risk_tier": "high",
            "cause_breakdown": cause_breakdown,
            "target_period": "2026-10-01",
            "is_cold_start": False,
            "evidence_flag": "OK",
            "history_periods_count": 12
        }

        # 3. Create or fetch demo prediction record
        demo_pred = db.query(Prediction).filter(
            Prediction.mine_id == DEMO_MINE_ID,
            Prediction.prediction_type == "shortfall"
        ).first()

        if not demo_pred:
            demo_pred = Prediction(
                mine_id=DEMO_MINE_ID,
                spatial_unit=DEMO_MINE_ID,
                prediction_type="shortfall",
                score=shortfall_pct,
                confidence=0.85,
                model_version="xgb_v1_demo_scenario",
                evidence=evidence,
                timestamp=datetime.now(timezone.utc)
            )
            db.add(demo_pred)
            db.commit()
            db.refresh(demo_pred)
        else:
            demo_pred.evidence = evidence
            demo_pred.score = shortfall_pct
            demo_pred.timestamp = datetime.now(timezone.utc)
            db.commit()
            db.refresh(demo_pred)

        # 4. Evaluate Rules Engine (Real Service)
        forecast_input = {
            "mine_id": DEMO_MINE_ID,
            "prediction_id": demo_pred.id,
            "risk_tier": "high",
            "shortfall_tonnes": shortfall_tonnes,
            "shortfall_pct": shortfall_pct,
            "cause_breakdown": cause_breakdown,
            "is_cold_start": False,
            "confidence": 0.85,
            "evidence_flag": "OK",
            "history_periods_count": 12
        }

        candidate_actions = evaluate_rules(forecast_input, operational_context)

        # 5. Simulate Scenarios (Real Service)
        simulated = [
            simulate_scenario(action, shortfall_tonnes, cause_breakdown)
            for action in candidate_actions
        ]

        # 6. Rank Scenarios (Real Service)
        ranked = rank_scenarios(simulated)

        # 7. Persist to PostgreSQL (Real Service)
        persisted = persist_recommendations(db, demo_pred.id, ranked, overwrite=True)

        return {
            "demo_mine_id": DEMO_MINE_ID,
            "demo_prediction_id": demo_pred.id,
            "input_scenario": forecast_input,
            "operational_context": operational_context,
            "candidate_actions": candidate_actions,
            "simulated_scenarios": simulated,
            "ranked_scenarios": ranked,
            "persisted_recommendations": [
                {
                    "id": r.id,
                    "scenario_id": r.scenario_id,
                    "action_text": r.action_text,
                    "priority": r.priority,
                    "predicted_recovery_tonnes": r.predicted_recovery_tonnes,
                    "approval_status": r.approval_status
                }
                for r in persisted
            ]
        }
    finally:
        if close_session:
            db.close()


if __name__ == "__main__":
    result = create_and_persist_demo_scenario()
    print("Demo Scenario Created & Persisted Successfully!")
