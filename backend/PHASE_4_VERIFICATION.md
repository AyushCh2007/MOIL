# SIH26009 — Module D Final Verification (Prescriptive Engine: Rules + What-If Simulation)

**Date**: 2026-09-07  
**Status**: ✅ COMPLETE & VERIFIED  
**Test Results**: 72/72 PASS (Module A: 22/22, Module B: 18/18, Module C: 13/13, Module D: 19/19, 0 warnings)

---

## 1. Summary of Module D Implementation

Module D delivers the Prescriptive Engine for SIH26009, combining a deterministic 6-rule expert system with a bounded What-If scenario simulation engine, human-in-the-loop governance state transitions, and strict mining safety hard constraints for underground manganese operations.

### Core Components Implemented

1. **Deterministic Prescriptive Rules Engine (`app/services/rules_engine.py`)**:
   - Implements 6 deterministic rules mapping normalized SHAP root-cause attributions directly into actionable corrective interventions:
     - **Rule 1 (Equipment Downtime)**: `equipment_downtime > 35%` + idle fleet available $\rightarrow$ Reallocate standby mobile equipment (dumpers/loaders) to restore stope extraction rate.
     - **Rule 2 (Rainfall / Monsoon)**: `seasonal_monsoon > 25%` + dry window within 7 days $\rightarrow$ Prioritise high-throughput extraction during dry window; accelerate sump dewatering pump schedules.
     - **Rule 3 (Blasting Delay)**: `blasting_delay > 20%` $\rightarrow$ Reschedule blast sequence to off-peak shift boundary with optimised ventilation clearing cycle.
     - **Rule 4 (Ore Accessibility)**: `ore_accessibility > 20%` $\rightarrow$ Flag for technical mine-planning review (strictly advisory; no automated schedule modification).
     - **Rule 5 (Combined Multi-Action Scenario)**: Co-dominant causes within 10 percentage points meeting operational thresholds $\rightarrow$ Generate coordinated multi-action intervention.
     - **Rule 6 (Cold Start / Insufficient History)**: Insufficient history ($< 6$ periods, `is_cold_start = True`, or `evidence_flag = "INSUFFICIENT_HISTORY"`) $\rightarrow$ Suppress model-driven recommendation, provide regional baseline operational guidance with `confidence = 0.0`.
   - **Decision D-22 (Deterministic Cause Traceability)**: Every candidate recommendation traces directly to a specific cause category and exact contribution percentage from Module C's SHAP breakdown.

2. **What-If Scenario Simulator (`app/services/scenario_simulator.py`)**:
   - `simulate_scenario()`: Computes bounded tonnage recovery using physics-informed action efficiencies:
     - Equipment Reallocation: $\eta_{\text{equip}} = 0.75$ of equipment-attributed shortfall.
     - Dry Weather Window: $\eta_{\text{weather}} = 0.65$ of monsoon-attributed shortfall.
     - Blasting Reschedule: $\eta_{\text{blast}} = 0.80$ of blasting-delay-attributed shortfall.
     - Mine Planning Review: advisory/informational ($0$ immediate tonnes).
   - Additive multi-action plans apply a sub-additive synergy factor ($0.90$).
   - **Strict Recovery Cap**: Theoretical bounding enforces:
     $$\text{predicted\_recovery\_tonnes} \le \text{base\_shortfall\_tonnes} \times 1.05$$
   - `rank_scenarios()`: Sorts feasible actions descending by predicted recovery tonnes and assigns sequential priority ranks ($1, 2, \dots$).

3. **Mining Safety Hard Constraints (Build Spec Section D.3)**:
   - `validate_scenario_safety()`: Prohibits modifying blast engineering/design parameters (`charge_weight_kg`, `burden_m`, `spacing_m`, `hole_diameter`, `stemming_length`, `explosive_type`, `drill_pattern`).
   - Rejects illegal parameter overrides immediately with `ValueError("SAFETY VIOLATION")`. Only timing and shift scheduling adjustments are permitted.

4. **Human-in-the-Loop Governance State Machine (`update_recommendation_status`)**:
   - All generated recommendations initialize and remain in `approval_status = "pending"`.
   - The simulator never auto-approves interventions.
   - Status transitions (`pending` $\rightarrow$ `approved` or `pending` $\rightarrow$ `rejected`) occur strictly via explicit human supervisor actions with reviewer identity logging.

5. **Data Layer Discipline & Persistence (`app/ingestion/recommend_balaghat.py`)**:
   - `approval_status` column in `recommendations` table constrained to `VARCHAR(16)` with `CHECK (approval_status IN ('pending', 'approved', 'rejected'))` (aligned with Decision D-13).
   - Idempotent overwrite persistence routines (`DELETE FROM recommendations WHERE prediction_id = :pid`).
   - Timezone-aware UTC timestamps (`datetime.now(timezone.utc)`).

6. **FastAPI Endpoints (`app/api/recommendations.py`)**:
   - `GET /api/v1/recommendations/{mine_id}`: Retrieves ranked recommendations for a mine's active shortfall forecast.
   - `POST /api/v1/recommendations/{recommendation_id}/status`: Human approval state transition endpoint.
   - `POST /api/v1/recommendations/simulate`: Interactive What-If simulation sandbox endpoint.

---

## 2. Test Execution & Coverage

### Automated Test Suite: 72/72 PASS (0 warnings)

```
============================= test session starts =============================
platform win32 -- Python 3.14.7, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\AYUSH\OneDrive\Desktop\SIH 09\sih26009-moil\backend
plugins: anyio-4.15.1
collected 72 items

app/tests/test_module_a.py::TestRegionRegistry::test_balaghat_is_primary PASSED [  1%]
app/tests/test_module_a.py::TestRegionRegistry::test_is_region_fully_available_balaghat PASSED [  2%]
app/tests/test_module_a.py::TestRegionRegistry::test_is_region_fully_available_unknown PASSED [  4%]
app/tests/test_module_a.py::TestRegionRegistry::test_balaghat_grid_generation PASSED [  5%]
app/tests/test_module_a.py::TestRegionRegistry::test_balaghat_grid_bounds PASSED [  6%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_production_deterministic PASSED [  8%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_production_different_seeds PASSED [  9%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_production_has_outlier PASSED [ 11%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_production_source_tag PASSED [ 12%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_production_source_lowercase_exact PASSED [ 13%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_production_record_source_raw_sql_lowercase PASSED [ 15%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_equipment_deterministic PASSED [ 16%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_equipment_availability_range PASSED [ 18%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_blasting_deterministic PASSED [ 19%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_blasting_has_outlier_delay PASSED [ 20%]
app/tests/test_module_a.py::TestSyntheticDataGenerators::test_synthetic_dataset_complete PASSED [ 22%]
app/tests/test_module_a.py::TestGEEClient::test_gee_client_stub_data PASSED [ 23%]
app/tests/test_module_a.py::TestGEEClient::test_gee_client_stub_covers_all_cells_and_dates PASSED [ 25%]
app/tests/test_module_a.py::TestPydanticSchemas::test_production_record_create_validation PASSED [ 26%]
app/tests/test_module_a.py::TestPydanticSchemas::test_satellite_feature_create_validation PASSED [ 27%]
app/tests/test_module_a.py::test_data_health_check_balaghat PASSED       [ 29%]
app/tests/test_module_a.py::TestSeedingIdempotency::test_seeding_pipeline_idempotent PASSED [ 30%]
app/tests/test_module_b.py::TestScorerConfig::test_config_weights_sum_to_one PASSED [ 31%]
app/tests/test_module_b.py::TestScorerConfig::test_config_invalid_weights_raises PASSED [ 33%]
app/tests/test_module_b.py::TestScoreNormalization::test_normalize_geological_score_high_proximity PASSED [ 34%]
app/tests/test_module_b.py::TestScoreNormalization::test_normalize_geological_weak_evidence PASSED [ 36%]
app/tests/test_module_b.py::TestScoreNormalization::test_normalize_borehole_strong_evidence PASSED [ 37%]
app/tests/test_module_b.py::TestConfidenceAndEvidenceFlag::test_cell_with_strong_evidence_high_confidence PASSED [ 38%]
app/tests/test_module_b.py::TestConfidenceAndEvidenceFlag::test_cell_with_no_data_low_confidence PASSED [ 40%]
app/tests/test_module_b.py::TestConfidenceAndEvidenceFlag::test_confidence_formula_strong0_weak2_exact_0_15 PASSED [ 41%]
app/tests/test_module_b.py::TestConfidenceAndEvidenceFlag::test_confidence_varies_with_database_evidence_levels PASSED [ 43%]
app/tests/test_module_b.py::TestConfidenceAndEvidenceFlag::test_confidence_formula_calibration_matrix PASSED [ 44%]
app/tests/test_module_b.py::TestScoreOutput::test_score_in_range PASSED  [ 45%]
app/tests/test_module_b.py::TestScoreOutput::test_breakdown_sums_to_score PASSED [ 47%]
app/tests/test_module_b.py::TestGridScoring::test_score_mine_grid PASSED [ 48%]
app/tests/test_module_b.py::TestDatabasePersistence::test_save_predictions_to_database_raw_sql PASSED [ 50%]
app/tests/test_module_b.py::TestDatabasePersistence::test_prediction_type_raw_sql_lowercase PASSED [ 51%]
app/tests/test_module_b.py::TestExplorationMapOutputContract::test_exploration_map_contract PASSED [ 52%]
app/tests/test_module_b.py::TestRegionConfidencePath::test_balaghat_cell_with_geology PASSED [ 54%]
app/tests/test_module_b.py::TestRegionConfidencePath::test_non_balaghat_cell_without_data_flagged_low_evidence PASSED [ 55%]
app/tests/test_module_c.py::TestChronologicalSplit::test_chronological_split_date_ordering PASSED [ 56%]
app/tests/test_module_c.py::TestChronologicalSplit::test_chronological_split_empty PASSED [ 58%]
app/tests/test_module_c.py::TestRiskTierBoundaries::test_risk_tier_low_range PASSED [ 59%]
app/tests/test_module_c.py::TestRiskTierBoundaries::test_risk_tier_boundary_5_percent PASSED [ 61%]
app/tests/test_module_c.py::TestRiskTierBoundaries::test_risk_tier_boundary_15_percent PASSED [ 62%]
app/tests/test_module_c.py::TestRiskTierBoundaries::test_risk_tier_boundary_30_percent PASSED [ 63%]
app/tests/test_module_c.py::TestModelPerformanceVsBaseline::test_train_forecast_model_beats_naive_baseline PASSED [ 65%]
app/tests/test_module_c.py::TestOutlierResilience::test_period_3_downtime_outlier_handling PASSED [ 66%]
app/tests/test_module_c.py::TestSHAPCauseBreakdown::test_explain_shortfall_sums_to_100_percent PASSED [ 68%]
app/tests/test_module_c.py::TestColdStartHonesty::test_cold_start_flagging_under_min_history PASSED [ 69%]
app/tests/test_module_c.py::TestDatabasePersistence::test_save_shortfall_prediction_raw_sql_casing PASSED [ 70%]
app/tests/test_module_c.py::TestDatabasePersistence::test_get_shortfall_forecast_summary_contract PASSED [ 72%]
app/tests/test_module_c.py::TestSeedingIdempotency::test_balaghat_forecast_pipeline_idempotency PASSED [ 73%]
app/tests/test_module_d.py::TestRulesEngine::test_rule_1_equipment_downtime_trigger PASSED [ 75%]
app/tests/test_module_d.py::TestRulesEngine::test_rule_1_infeasible_when_no_idle_equipment PASSED [ 76%]
app/tests/test_module_d.py::TestRulesEngine::test_rule_2_monsoon_rainfall_trigger PASSED [ 77%]
app/tests/test_module_d.py::TestRulesEngine::test_rule_3_blasting_delay_trigger PASSED [ 79%]
app/tests/test_module_d.py::TestRulesEngine::test_rule_4_ore_accessibility_review_trigger PASSED [ 80%]
app/tests/test_module_d.py::TestRulesEngine::test_rule_5_combined_multi_action_trigger PASSED [ 81%]
app/tests/test_module_d.py::TestRulesEngine::test_rule_6_cold_start_fallback PASSED [ 83%]
app/tests/test_module_d.py::TestWhatIfSimulator::test_bounded_recovery_equipment_reallocation PASSED [ 84%]
app/tests/test_module_d.py::TestWhatIfSimulator::test_combined_action_synergy_calculation PASSED [ 86%]
app/tests/test_module_d.py::TestWhatIfSimulator::test_strict_recovery_cap_boundary PASSED [ 87%]
app/tests/test_module_d.py::TestWhatIfSimulator::test_zero_shortfall_returns_zero_recovery PASSED [ 88%]
app/tests/test_module_d.py::TestWhatIfSimulator::test_ranking_sorts_by_recovery_and_assigns_priorities PASSED [ 90%]
app/tests/test_module_d.py::TestHardConstraints::test_blast_safety_constraint_rejection PASSED [ 91%]
app/tests/test_module_d.py::TestHardConstraints::test_approval_state_machine_initial_pending PASSED [ 93%]
app/tests/test_module_d.py::TestHardConstraints::test_human_in_the_loop_status_transition PASSED [ 94%]
app/tests/test_module_d.py::TestHardConstraints::test_cause_traceability_guarantee PASSED [ 95%]
app/tests/test_module_d.py::TestDataHonestyBalaghat::test_real_balaghat_nominal_state_zero_recommendations PASSED [ 97%]
app/tests/test_module_d.py::TestDatabasePersistence::test_persist_recommendations_and_raw_sql_verification PASSED [ 98%]
app/tests/test_module_d.py::TestDatabasePersistence::test_recommendation_pipeline_idempotency PASSED [100%]

============================= 72 passed in 25.73s =============================
```

---

## 3. Data Honesty & Real Balaghat Mine State

When evaluated against Balaghat's active forecast prediction (Module C output: planned 10,000 t, predicted 9,984.08 t, shortfall 15.92 t / 0.16%, risk tier LOW):
- Shortfall is within nominal tolerance ($< 5.0\%$).
- The rules engine transparently produces **0 recommendations** (`status = "NO_ACTION_REQUIRED"`).
- No ungrounded or synthetic corrective actions are inserted into the production database.
- High and critical operational bottlenecks remain isolated in pytest test fixtures.

```json
{
  "mine_id": "balaghat_mine",
  "prediction_id": 53711,
  "risk_tier": "low",
  "shortfall_tonnes": 15.92,
  "shortfall_pct": 0.16,
  "status": "NO_ACTION_REQUIRED",
  "recommendations_count": 0,
  "recommendations": []
}
```

---

## 4. PostgreSQL Database Raw SQL Audit

```sql
SELECT table_name, count 
FROM (
  SELECT 'mines' as table_name, count(*) as count FROM mines
  UNION ALL SELECT 'mine_cells', count(*) FROM mine_cells
  UNION ALL SELECT 'production_records', count(*) FROM production_records
  UNION ALL SELECT 'equipment_records', count(*) FROM equipment_records
  UNION ALL SELECT 'blasting_records', count(*) FROM blasting_records
  UNION ALL SELECT 'geology_features', count(*) FROM geology_features
  UNION ALL SELECT 'boreholes', count(*) FROM boreholes
  UNION ALL SELECT 'predictions', count(*) FROM predictions
  UNION ALL SELECT 'recommendations', count(*) FROM recommendations
) t;
```

### Table Counts Post-Execution:
| Table Name | Row Count | Description |
|---|---|---|
| `mines` | **1** | Balaghat Manganese Belt (`balaghat_mine`) |
| `mine_cells` | **1,849** | 500m $\times$ 500m spatial grid |
| `production_records` | **12** | Monthly historical production records |
| `equipment_records` | **12** | Monthly equipment availability records |
| `blasting_records` | **12** | Monthly blasting timing & delay records |
| `geology_features` | **1,849** | Spatial geological proximity features |
| `boreholes` | **0** | No synthetic borehole fabrication |
| `predictions` | **1,850** | 1,849 prospectivity + 1 production shortfall |
| `recommendations` | **0** | 0 recommendations (Balaghat nominal state) |

### Check Constraints Verification:
```sql
SELECT conname, pg_get_constraintdef(oid) 
FROM pg_constraint 
WHERE conname = 'ck_recommendation_approval_status';
```
**Result**:
`CHECK (((approval_status)::text = ANY ((ARRAY['pending'::character varying, 'approved'::character varying, 'rejected'::character varying])::text[])))`

---

## 5. Architectural Decisions Logged

- **Decision D-22**: Deterministic 6-Rule Prescriptive Mapping with Full Cause Traceability. Prescriptive actions are derived deterministically from Module C's normalized SHAP root-cause attributions and site operational constraints, ensuring full auditability and eliminating ungrounded LLM hallucination in safety-critical mine operations.
- **Decision D-23**: Physics-Informed What-If Scenario Simulation, Multi-Action Synergy Factor ($0.90$), and Strict 105% Shortfall Cap. Recovery estimation models the empirical extraction capacity recoverable from each bottleneck lever, enforces sub-additive interaction when combining interventions, and imposes a hard upper bound of $105\%$ of total shortfall to guarantee physical plausibility.
- **Decision D-24**: Mining Safety Blast Parameter Protection and Human-in-the-Loop Approval State Machine. Blast design parameters (explosive charge, burden, spacing) are strictly immutable by the prescriptive engine to comply with DGMS safety regulations. All recommendation records default to `pending` and can only be promoted to `approved` or `rejected` via explicit human supervisor API transitions.

---

## 6. Verification Sign-Off

- [x] 6 deterministic prescriptive rules evaluated with exact trigger thresholds
- [x] Physics-informed recovery calculations with action-specific recovery efficiencies
- [x] Multi-action synergy factor ($0.90$) applied to combined scenarios
- [x] Strict recovery cap ($\le 105\%$ of base shortfall) enforced under standard and extreme overrides
- [x] Mining safety hard constraint blocking blast design parameters verified with `ValueError`
- [x] Human-in-the-loop approval state machine verified (`pending` $\rightarrow$ `approved` / `rejected`)
- [x] Data honesty verified on real Balaghat nominal state (0 recommendations generated)
- [x] PostgreSQL schema updated with plain constrained `VARCHAR(16)` and check constraint
- [x] Seeding and evaluation idempotency verified with 0 duplicate rows
- [x] Full test suite (72/72 tests) passing with 0 warnings
- [x] Architectural decisions D-22, D-23, D-24 recorded in `decisions.md` and `flow.md` updated

**Module D is complete, fully tested, and ready for user review. Awaiting explicit confirmation before proceeding to Module E.**
