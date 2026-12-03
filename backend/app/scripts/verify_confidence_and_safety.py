import os
import sys
import numpy as np
import pandas as pd
from app.services.shortfall_model import calculate_forecast_confidence, MIN_HISTORY_PERIODS
from app.services.scenario_simulator import simulate_scenario

def run_tests():
    print("=" * 80)
    print("VERIFICATION 1: BLAST PARAMETER SAFETY GUARDRAIL (REAL EXCEPTION OUTPUT)")
    print("=" * 80)
    try:
        simulate_scenario(
            candidate_action={"action_type": "reschedule_blast", "cause_pct": 40.0, "is_feasible": True},
            base_shortfall_tonnes=2500.0,
            cause_breakdown={"equipment_downtime": 45.0, "blasting_delay": 40.0, "seasonal_monsoon": 10.0, "operational_momentum": 5.0},
            custom_params={"charge_weight_kg": 250.0}
        )
        print("ERROR: Safety violation was not raised!")
    except ValueError as e:
        print(f"Caught Exception Class : {type(e).__name__}")
        print(f"Exception Message      : {str(e)}")

    print("\nAttempting with another forbidden parameter ('burden_m': 3.5)...")
    try:
        simulate_scenario(
            candidate_action={"action_type": "reschedule_blast", "cause_pct": 40.0, "is_feasible": True},
            base_shortfall_tonnes=2500.0,
            cause_breakdown={"equipment_downtime": 45.0, "blasting_delay": 40.0, "seasonal_monsoon": 10.0, "operational_momentum": 5.0},
            custom_params={"burden_m": 3.5}
        )
        print("ERROR: Safety violation was not raised!")
    except ValueError as e:
        print(f"Caught Exception Class : {type(e).__name__}")
        print(f"Exception Message      : {str(e)}")

    print("\n" + "=" * 80)
    print("VERIFICATION 2: DYNAMIC FORECAST CONFIDENCE CALIBRATION")
    print("=" * 80)

    # Test 1: Historical Sample Volume Sensitivity (varying periods)
    print("--- Test 2A: Sensitivity to Historical Period Count (Fixed Good Metrics) ---")
    good_metrics = {
        "xgb_rmse": 120.0,
        "naive_rmse": 250.0,
        "r2_score": 0.82,
        "beats_baseline": True
    }
    for periods in [3, 5, 6, 8, 12, 18, 24, 36]:
        conf = calculate_forecast_confidence(periods, good_metrics, max_cap=0.85)
        status = "Cold-Start (<6)" if periods < MIN_HISTORY_PERIODS else f"Dynamic Score: {conf}"
        print(f"  Periods = {periods:2d} -> Confidence: {conf:.2f} ({status})")

    # Test 2: Model Fit Quality Sensitivity (Fixed 12 Periods)
    print("\n--- Test 2B: Sensitivity to Model Fit Quality (Fixed 12 Periods) ---")
    metric_scenarios = [
        ("Excellent Fit (R2=0.90, Beats Baseline 2x)", {
            "xgb_rmse": 80.0, "naive_rmse": 280.0, "r2_score": 0.90, "beats_baseline": True
        }),
        ("Moderate Fit (R2=0.55, Beats Baseline)", {
            "xgb_rmse": 180.0, "naive_rmse": 240.0, "r2_score": 0.55, "beats_baseline": True
        }),
        ("Marginal Fit (R2=0.15, Barely Beats Baseline)", {
            "xgb_rmse": 230.0, "naive_rmse": 240.0, "r2_score": 0.15, "beats_baseline": True
        }),
        ("Poor Fit (R2=-0.20, Loses to Naive Baseline)", {
            "xgb_rmse": 320.0, "naive_rmse": 240.0, "r2_score": -0.20, "beats_baseline": False
        }),
        ("Catastrophic Fit (R2=-0.85, High Error)", {
            "xgb_rmse": 550.0, "naive_rmse": 200.0, "r2_score": -0.85, "beats_baseline": False
        }),
    ]

    for label, met in metric_scenarios:
        conf = calculate_forecast_confidence(12, met, max_cap=0.85)
        print(f"  {label:<45} -> Confidence: {conf:.2f}")

    # Test 3: Joint Matrix (Periods x Fit Quality)
    print("\n--- Test 2C: Joint Matrix (Periods x Model Quality) ---")
    print(f"{'Periods':<10} | {'Excellent':<12} | {'Moderate':<12} | {'Marginal':<12} | {'Poor':<12}")
    print("-" * 65)
    for p in [6, 9, 12, 18, 24]:
        c_exc = calculate_forecast_confidence(p, metric_scenarios[0][1])
        c_mod = calculate_forecast_confidence(p, metric_scenarios[1][1])
        c_mar = calculate_forecast_confidence(p, metric_scenarios[2][1])
        c_poor = calculate_forecast_confidence(p, metric_scenarios[3][1])
        print(f"{p:<10} | {c_exc:<12.2f} | {c_mod:<12.2f} | {c_mar:<12.2f} | {c_poor:<12.2f}")

if __name__ == "__main__":
    run_tests()
