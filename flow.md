# Code Flow Map

## Entry point
`backend/app/main.py` — FastAPI application, started via:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Execution order (startup)
1. **Load configuration:** `app/config.py` loads environment variables (`DATABASE_URL`, `REDIS_URL`, `USE_SYNTHETIC`, `ENABLE_GEE`).
2. **Instantiate FastAPI app:** `app/main.py` initializes `FastAPI(title="SIH26009 MOIL Intelligence Platform", ...)` with CORS middleware.
3. **Register routes:** Root `/` and health check `/health` endpoints are mounted. (Module routers will be registered in Phases 1–5).
4. **Database connectivity:** `app/db/session.py` initializes the SQLAlchemy engine and session factory on first connection.
5. **Model loading (Phase 5):** Trained ML model artifacts loaded once at `@app.on_event("startup")` into application state.

## Call graph (by feature)

### Exploration prediction flow (Phase 2)
```
[Client] -> GET /api/v1/exploration/map/{mine_id}
  -> api/exploration.py:get_exploration_map()
    -> services/prospectivity_scorer.py:score_cell() [or exploration_model.py:train_primary/predict]
      -> ingestion/feature_extraction.py:get_features()
        -> db/models.py (SatelliteFeature, GeologyFeature, Borehole)
      -> services/explainability.py:shap_breakdown()
    -> Returns GeoJSON FeatureCollection with score, confidence, evidence_flag, breakdown
```

### Production forecast flow (Phase 3)
```
[Client] -> GET /api/v1/production/forecast/{mine_id} (or POST /api/v1/production/forecast)
  -> api/production.py:get_production_forecast() [or services/shortfall_model.py:get_shortfall_forecast_summary()]
    -> services/shortfall_model.py:forecast_mine_production(db, mine_id)
      -> services/shortfall_model.py:build_operational_feature_matrix(db, mine_id)
        -> db/models.py (ProductionRecord, EquipmentRecord, BlastingRecord)
      -> services/shortfall_model.py:chronological_split(df, test_ratio=0.25)
      -> services/shortfall_model.py:train_forecast_model(train_df, test_df) [XGBRegressor vs Naive Baseline]
      -> services/shortfall_model.py:determine_risk_tier(shortfall_pct) [Pure Function]
      -> services/shortfall_model.py:explain_shortfall(model, target_row) [TreeExplainer normalized to 100%]
      -> services/shortfall_model.py:save_shortfall_prediction(db, forecast_result)
        -> db/models.py (Prediction: prediction_type='shortfall')
    -> Returns {mine_id, planned_tonnes, predicted_tonnes, shortfall_tonnes, shortfall_pct, risk_tier, cause_breakdown, confidence, is_cold_start, evidence_flag}
```

### Prescriptive recommendation & what-if flow (Phase 4)
```
[Client] -> GET /api/v1/recommendations/{mine_id}
  -> api/recommendations.py:get_recommendations()
    -> services/rules_engine.py:evaluate_rules(risk_tier, top_factors)
    -> services/scenario_simulator.py:simulate_scenario()
    -> services/scenario_simulator.py:rank_scenarios()
    -> Returns ranked list of feasible corrective actions with predicted recovery tonnes
```

### Data health flow (Phase 7)
```
[Client] -> GET /api/v1/data-health
  -> api/data_health.py:get_data_health()
    -> services/explainability.py:data_health_report()
      -> Aggregates row counts, source breakdown (% real / public / synthetic), and latest dates across all core tables
    -> Returns {tables: {SatelliteFeature, ProductionRecord, EquipmentRecord, BlastingRecord, Borehole}}
```

## This cycle's changes
- **Phase 0 (Scaffold):** Initial repository structure created. Docker Compose defined with PostGIS and Redis. Minimal FastAPI app in `backend/app/main.py` serving root `/` and `/health` endpoints. Initial `decisions.md` (D-1 to D-6) and `flow.md` established.
- **Phase 0 (Verification, cycle 2):** All Phase 0 acceptance criteria verified end-to-end:
  - FastAPI app tested: `/` returns 200 with correct service status, `/health` returns 200 with feature flags, `/docs` returns 200 with Swagger UI HTML
  - Virtual environment reproducibility verified: requirements.txt installs cleanly with pinned versions
  - `.env.example` created for configuration transparency
  - Documentation (README.md, decisions.md, flow.md) verified accurate against actual behavior
  - Decision D-7 logged for `.env.example` addition
- **Phase 1 (Module A, cycle 1):** Data layer, contracts, and adapters implemented:
  - 10 SQLAlchemy ORM models created (Mine, MineCell, SatelliteFeature, GeologyFeature, Borehole, ProductionRecord, EquipmentRecord, BlastingRecord, Prediction, Recommendation) with spatial support via GeoAlchemy2
  - Mirrored Pydantic schemas for API request/response validation
  - Region registry with Balaghat as primary, fully-data-available region (decisions D-8)
  - Balaghat 500m x 500m grid generation (1,849 cells)
  - Synthetic data generators: production, equipment, blasting (deterministic, seeded, with injected outliers) — decision D-9
  - GEE ingestion client with cloud-masking, 16-day fallback, stub mode for offline testing — decision D-10
  - 21 pytest tests passing (region registry, synthetic determinism/outliers, GEE stub, Pydantic validation, raw SQL source casing, data health check)
  - Decisions D-8 through D-12 logged
- **Phase 2 (Module B, cycle 1 & 2):** Exploration Engine & Prospectivity Scoring:
  - Explainable multi-criteria weighted-sum prospectivity baseline scorer (`ProspectivityScorer`) with strict weights validation summing to 1.0 (D-14)
  - Evidence-strength classification distinguishing strong subsurface ground truth (boreholes with assay, geophysics) from weak surface proxies (geological mapping, fault proximity, spectral, environmental) (D-15)
  - Calibrated quantitative confidence formula $\text{Confidence} = \min(1.0, N_{\text{strong}} \times 0.35 + N_{\text{weak}} \times 0.075)$ enforcing `LOW_EVIDENCE` for surface-proxy-only cells
  - Eliminated PostgreSQL custom ENUMs across all tables in favor of constrained VARCHAR columns with literal lowercase strings (`CHECK (prediction_type IN ('prospectivity', 'shortfall'))`) (D-13)
  - Exploration map output contract function `get_exploration_map()` structured for GET `/api/v1/exploration/map/{mine_id}`
  - Balaghat grid scored and 1,849 predictions persisted to PostgreSQL database
  - 39 pytest tests passing (Module A: 21, Module B: 18) with full raw SQL persistence verification
- **Recovery Cycle (PostgreSQL Named Volume Persistence):**
  - Configured named volume `postgres_data:/var/lib/postgresql/data` in `infra/docker-compose.yml` (Decision D-16)
  - Successfully tested full recovery pipeline (`seed_balaghat` -> `seed_geology_balaghat` -> `score_balaghat_grid`)
  - Verified persistence through real `docker compose down` and `docker compose up -d` cycle with 0% data loss across all 1,849 cells, 12 production/equipment/blasting records, 1,849 geology features, and 1,849 predictions
  - 39/39 pytest test suite verified clean and passing with 0 warnings
- **Hardening Cycle (Seeding Idempotency & Pytest Isolation):**
  - Made the entire Balaghat seeding pipeline (`seed_balaghat`, `seed_geology_balaghat`, `score_balaghat_grid`) strictly idempotent with clean overwrite semantics (Decision D-17)
  - Updated `pytest` fixtures in `test_module_b.py` with explicit teardown cleanup to prevent test mine/borehole leakage into persistent database
  - Added `TestSeedingIdempotency.test_seeding_pipeline_idempotent` in `test_module_a.py` verifying back-to-back pipeline execution yields identical row counts and 0 duplicates
  - Database cleaned to exact baseline: 1 mine, 1,849 cells, 12 production, 12 equipment, 12 blasting, 1,849 geology features, 1,849 predictions, 0 boreholes
  - 40/40 pytest test suite passing with 0 warnings and zero leftover test rows
- **Phase 3 (Module C, cycle 1):** Operations Engine — Production Forecast & Shortfall-Risk Engine:
  - Feature extraction across `ProductionRecord`, `EquipmentRecord`, `BlastingRecord` with temporal/seasonal flags (`is_monsoon`), operational momentum (`lag1_actual_tonnes`), and proxy capacity (`effective_capacity`) (Decision D-19)
  - Strict chronological splitting `chronological_split(df, test_ratio=0.25)` guaranteeing $\min(\text{test}) > \max(\text{train})$ on actual dates
  - Regularized `XGBRegressor` training (`train_forecast_model`) beating naive last-period baseline on holdout test set (XGBoost MAE: 900.93 vs Naive MAE: 1024.08, $\Delta$ 123.15; RMSE: 1035.39 vs 1188.00, $\Delta$ 152.61) with sample size transparency (Decision D-20)
  - Pure function risk tier classification `determine_risk_tier(shortfall_pct)` with exact boundary handling (5%, 15%, 30%)
  - SHAP `TreeExplainer` bottleneck attribution `explain_shortfall` normalized strictly to 100.00% across multi-scenario operations
  - Cold-start guardrail enforcing $N_{\text{min}} = 6$ periods returning `INSUFFICIENT_HISTORY` and confidence 0.0
  - Plain constrained VARCHAR persistence (`prediction_type = 'shortfall'`) and idempotent pipeline execution `forecast_balaghat.py`
  - 53/53 pytest test suite passing with 0 warnings (Module A: 22, Module B: 18, Module C: 13)
- **Phase 4 (Module D, cycle 1):** Prescriptive Engine & What-If Simulator:
  - Deterministic 6-rule expert system (`RULE_1_EQUIPMENT_REALLOCATION` to `RULE_6_COLD_START_FALLBACK`) mapping operational root causes to feasible corrective actions (Decision D-22)
  - Hard safety constraints enforcing DGMS compliance: blast design modifications (burden, spacing, charge weight) strictly rejected with HTTP 422
  - Physics-informed What-If scenario simulation enforcing strict maximum recovery cap `MAX_RECOVERY_CAP_MULTIPLIER = 1.05` ($105\%$ of cause attribution shortfall) and multi-action synergy factor $0.90$ (Decision D-23)
  - Composite scenario ranking metric combining recovery tonnage, operational feasibility, and confidence
  - Human-in-the-loop recommendation governance with state transition lifecycle (`pending` $\rightarrow$ `approved` | `rejected`) and reviewer audit trail
  - 72/72 pytest test suite passing with 0 warnings (Module A: 22, Module B: 18, Module C: 13, Module D: 19)
- **Phase 5 (Module E, cycle 1):** FastAPI Endpoints, 5-Tier RBAC, & Audit Trail Governance:
  - FastAPI REST API routing across auth, exploration, production, scenarios, recommendations, and data-health modules (Decision D-24)
  - 5-Tier Role-Based Access Control (`viewer`, `geologist`, `planner`, `operations_manager`, `admin`) with HMAC-SHA256 JWT bearer authentication
  - 15-minute response caching layer (900s TTL) with Redis backend and in-memory LRU fallback
  - Human-in-the-loop recommendation approval state machine with PostgreSQL audit trail preservation
  - 112/112 pytest test suite passing with 0 warnings across all Modules A–E in 34.75s (Decision D-26)
- **Phase 6 (Module F, cycle 1):** React 19 Frontend Dashboard & Live API Integration:
  - Connected React 19 frontend directly to live FastAPI backend endpoints for Balaghat sector (`balaghat`, `balaghat_mine`, `balaghat_demo_scenario`) visualizing real PostgreSQL 16 / PostGIS records (Decision D-25)
  - Implemented client-side deterministic Mulberry32 PRNG synthetic data generators for unseeded regional mines (Dongri Buzurg, Mansar, Gumgaon, Kandri, Ukwa, Bharweli, Tirodi, Chikla) ensuring seamless navigation without 404 regressions
  - Visualized interactive 1,849-cell spatial prospectivity maps, SHAP root-cause breakdown charts, What-If scenario sandbox, and live recommendation approval workflow
  - Production build compiled with Vite in 27.01s with 0 errors and full mobile responsiveness



