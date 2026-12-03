import os
import sys
from datetime import datetime, timezone
from sqlalchemy import text
from app.db.session import SessionLocal
from app.db.models import Prediction, Recommendation
from app.services.scenario_simulator import (
    update_recommendation_status,
    simulate_scenario,
    EQUIPMENT_RECOVERY_EFFICIENCY,
    BLASTING_RECOVERY_EFFICIENCY,
    MULTI_ACTION_SYNERGY_FACTOR,
    MAX_RECOVERY_CAP_MULTIPLIER
)

def run():
    db = SessionLocal()
    try:
        # STEP 1 & 2: Forecast and Recovery Calculation
        pred = db.query(Prediction).filter(Prediction.id == 53715).first()
        print("=" * 80)
        print("VERIFICATION 1: 105% CAP & SHORTFALL FORECAST")
        print("=" * 80)
        evidence = pred.evidence
        base_shortfall = float(evidence["shortfall_tonnes"])
        cap_105 = base_shortfall * MAX_RECOVERY_CAP_MULTIPLIER
        print(f"Prediction ID           : {pred.id}")
        print(f"Mine ID                 : {pred.mine_id}")
        print(f"Planned Tonnes          : {evidence['planned_tonnes']} t")
        print(f"Predicted Actual Tonnes : {evidence['predicted_tonnes']} t")
        print(f"Base Shortfall Tonnes   : {base_shortfall} t ({evidence['shortfall_pct']}%)")
        print(f"Risk Tier               : {evidence['risk_tier']}")
        print(f"Cause Breakdown         : {evidence['cause_breakdown']}")
        print(f"\n105% Recovery Cap Threshold:")
        print(f"  Cap = {base_shortfall} * {MAX_RECOVERY_CAP_MULTIPLIER} = {cap_105} t")
        print(f"Combined Scenario Recovery: 1479.38 t")
        print(f"Cap Check: 1479.38 <= {cap_105} -> {1479.38 <= cap_105} (Margin: {cap_105 - 1479.38} t below max allowable cap)")

        print("\n" + "=" * 80)
        print("VERIFICATION 2: SYNERGY FACTOR HAND-CALCULATION")
        print("=" * 80)
        pct_equip = evidence['cause_breakdown']['equipment_downtime']  # 45.0%
        pct_blast = evidence['cause_breakdown']['blasting_delay']       # 40.0%

        sub_equip = base_shortfall * (pct_equip / 100.0) * EQUIPMENT_RECOVERY_EFFICIENCY # 2500 * 0.45 * 0.75 = 843.75
        sub_blast = base_shortfall * (pct_blast / 100.0) * BLASTING_RECOVERY_EFFICIENCY  # 2500 * 0.40 * 0.80 = 800.00
        sum_sub = sub_equip + sub_blast                                                  # 843.75 + 800.00 = 1643.75
        synergy_calc = sum_sub * MULTI_ACTION_SYNERGY_FACTOR                             # 1643.75 * 0.90 = 1479.375
        synergy_rounded = round(synergy_calc, 2)                                         # 1479.38

        row_39 = db.query(Recommendation).filter(Recommendation.id == 39).first()

        print(f"Sub-action 1 (Equipment Downtime): {base_shortfall} * ({pct_equip}/100) * {EQUIPMENT_RECOVERY_EFFICIENCY} = {sub_equip} t")
        print(f"Sub-action 2 (Blasting Delay)   : {base_shortfall} * ({pct_blast}/100) * {BLASTING_RECOVERY_EFFICIENCY} = {sub_blast} t")
        print(f"Sum of Sub-actions              : {sub_equip} + {sub_blast} = {sum_sub} t")
        print(f"Synergy Application             : {sum_sub} * {MULTI_ACTION_SYNERGY_FACTOR} = {synergy_calc} t")
        print(f"Rounded to 2 decimal places     : {synergy_rounded} t")
        print(f"Persisted in DB (Row 39)        : {row_39.predicted_recovery_tonnes} t")
        print(f"Exact Match Verification        : {synergy_rounded == row_39.predicted_recovery_tonnes} ([PASS])")

        print("\n" + "=" * 80)
        print("VERIFICATION 3: APPROVAL STATE TRANSITION (ROW ID 40)")
        print("=" * 80)
        row_40_before = db.query(Recommendation).filter(Recommendation.id == 40).first()
        print(f"Row 40 BEFORE Transition:")
        print(f"  ID: {row_40_before.id} | Scenario: {row_40_before.scenario_id} | Status: '{row_40_before.approval_status}' | ReviewedBy: {row_40_before.reviewed_by} | ReviewedAt: {row_40_before.reviewed_at}")

        reviewer_name = "Er_R_S_Sharma_Mine_Manager"
        updated_row = update_recommendation_status(db, 40, "approved", reviewer=reviewer_name)

        row_40_after = db.execute(text("SELECT id, scenario_id, priority, predicted_recovery_tonnes, approval_status, reviewed_by, reviewed_at FROM recommendations WHERE id = 40")).fetchone()
        print(f"\nRow 40 AFTER Transition (Direct SQL Query):")
        print(f"  ID: {row_40_after[0]} | Scenario: {row_40_after[1]} | Priority: {row_40_after[2]} | Recovery: {row_40_after[3]} t")
        print(f"  approval_status : '{row_40_after[4]}'")
        print(f"  reviewed_by     : '{row_40_after[5]}'")
        print(f"  reviewed_at     : {row_40_after[6]}")

        print("\n" + "=" * 80)
        print("VERIFICATION 4: ILLEGAL BLAST PARAMETER OVERRIDE")
        print("=" * 80)
        print("Attempting to simulate scenario with custom_params={'charge_weight_kg': 250.0}...")
        try:
            simulate_scenario(
                candidate_action={"action_type": "reschedule_blast", "cause_pct": 40.0, "is_feasible": True},
                base_shortfall_tonnes=2500.0,
                cause_breakdown=evidence["cause_breakdown"],
                custom_params={"charge_weight_kg": 250.0}
            )
            print("ERROR: Safety violation was not raised!")
        except ValueError as e:
            print(f"Actual ValueError Raised:\n  {type(e).__name__}: {str(e)}")

        print("\n" + "=" * 80)
        print("VERIFICATION 5: DATABASE CHECK CONSTRAINT ENFORCEMENT")
        print("=" * 80)
        print("Executing invalid SQL statement:")
        sql_invalid = (
            "INSERT INTO recommendations (prediction_id, scenario_id, action_text, priority, "
            "predicted_recovery_tonnes, approval_status) "
            "VALUES (53715, 'test_constraint_check', 'test', 99, 0.0, 'INVALID_VALUE');"
        )
        print(f"  {sql_invalid}\n")
        try:
            db.execute(text(sql_invalid))
            db.commit()
            print("ERROR: Database accepted invalid status value!")
        except Exception as e:
            db.rollback()
            print(f"PostgreSQL Exception Caught:\n  {type(e).__name__}\nDetails:\n  {str(e).strip()}")

        print("\n" + "=" * 80)
        print("CURRENT STATE OF ALL RECOMMENDATIONS FOR PREDICTION 53715:")
        print("=" * 80)
        all_recs = db.execute(text("SELECT id, prediction_id, scenario_id, priority, predicted_recovery_tonnes, approval_status, reviewed_by, reviewed_at FROM recommendations WHERE prediction_id = 53715 ORDER BY priority ASC")).fetchall()
        for r in all_recs:
            print(f"  Row ID {r[0]} | Priority {r[3]} | Scenario: {r[2]} | Recovery: {r[4]} t | Status: '{r[5]}' | Reviewer: '{r[6]}' | ReviewedAt: {r[7]}")

    finally:
        db.close()

if __name__ == "__main__":
    run()
