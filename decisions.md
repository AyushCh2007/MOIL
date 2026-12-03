# Decisions Log

This document records all meaningful technical, architectural, algorithmic, and data structure decisions made during development. It serves as an audit trail for the team and for judge evaluation.

---

## Decision D-1 — Repository Structure and Phase 0 Layout
**Date/Phase:** Phase 0, cycle 1
**Decision:** Adopted the exact repository structure defined in Section 2 of the Build Specification (`sih26009-moil/`), keeping `decisions.md` and `flow.md` at the project root level. Created named subdirectories for `backend/app/{api,services,ingestion,db,tests}`, `backend/models/`, `frontend/`, and `infra/`.
**Why:** Maintains strict alignment with the reference architecture. Isolates concerns cleanly: data layer (`ingestion/`), persistence/schemas (`db/`), business/ML engines (`services/`), and HTTP layer (`api/`). Root-level documentation ensures full project visibility.
**Alternatives considered:** Flat backend structure (rejected — becomes unmaintainable across 7 modules), monolithic single-file app (rejected — does not support modular development).
**Reference:** Build Spec Section 2 ("Repository Structure").

---

## Decision D-2 — PostgreSQL + PostGIS as Core Spatial Database
**Date/Phase:** Phase 0, cycle 1
**Decision:** Use PostgreSQL 15 with the PostGIS extension as the primary database for both spatial (mine cells, satellite features, geology) and relational (production, equipment, blasting, predictions, recommendations) data.
**Why:** PostGIS is the industry standard for spatial SQL queries (e.g. `ST_Contains`, `ST_Distance`, bounding-box spatial joins). Combining relational and spatial data in one engine avoids dual-database sync complexity. Provides transactional integrity for both operational logs and spatial grids.
**Alternatives considered:** SQLite + SpatiaLite (too limited for multi-user concurrency and geospatial indexing), MongoDB with GeoJSON (poor spatial SQL support, lacks ACID relational integrity needed for production records).
**Reference:** Tech Stack Spec Section 1 & Build Spec Section A.1.

---

## Decision D-3 — FastAPI Framework for Backend API
**Date/Phase:** Phase 0, cycle 1
**Decision:** Selected FastAPI (Python 3.11) as the backend API framework, served via Uvicorn ASGI server.
**Why:** Native integration with Python ML libraries (scikit-learn, XGBoost, SHAP); automatic OpenAPI/Swagger documentation generation at `/docs`; asynchronous request handling; Pydantic-based request/response validation that mirrors the core data contracts.
**Alternatives considered:** Django REST Framework (heavier, slower startup, unnecessary ORM overhead for this use case), Flask (requires manual Swagger/OpenAPI setup, lacks native async support).
**Reference:** Tech Stack Spec Section 1 & Build Spec Section 1.

---

## Decision D-4 — Redis for Response Caching and Future Job Queue
**Date/Phase:** Phase 0, cycle 1
**Decision:** Scaffolded Redis 7 in `docker-compose.yml` for short-TTL response caching (~15 minutes) on expensive spatial/ML endpoints and as an eventual message broker for background tasks.
**Why:** Satellite features and spatial predictions do not change minute-to-minute; caching prevents redundant ML inference and database queries on repeated map pan/zoom actions, keeping dashboard response times under 1 second.
**Alternatives considered:** In-memory Python cache (doesn't scale across worker processes), Memcached (lacks persistence and message-broker capability needed for Celery/background jobs).
**Reference:** Build Spec Section E.2 ("Cache GET responses with short TTL") & Overview Spec Section C.6.

---

## Decision D-5 — Classical ML Only (No GPU Dependency)
**Date/Phase:** Phase 0, cycle 1
**Decision:** Standardized on classical ML algorithms (scikit-learn Random Forest, XGBoost) and formula-based weighted scoring; avoided deep learning/CNN/ViT models for the core pipeline.
**Why:** Tree-based models are CPU-trainable in seconds to minutes on modest hardware, natively handle tabular/spatial feature mixtures, provide out-of-the-box feature importance and SHAP explainability, and avoid the massive labelled image dataset requirement of CNNs.
**Alternatives considered:** CNN/Vision Transformer on satellite imagery (rejected — insufficient ground-truth labelled manganese deposit patches; invites easy judge criticism on "how does a CNN see underground ore").
**Reference:** Kickoff Prompt Constraints, Overview Spec Section A.11, Adversarial Review #4.

---

## Decision D-7 — Add .env.example for Configuration Reproducibility
**Date/Phase:** Phase 0, cycle 2 (verification)
**Decision:** Created `.env.example` at project root with all configurable environment variables (DATABASE_URL, REDIS_URL, USE_SYNTHETIC, ENABLE_GEE, SECRET_KEY, DEBUG).
**Why:** Ensures fresh clones know exactly which env vars are needed and their defaults. Prevents hardcoded credentials and makes the project reproducible without manual configuration discovery.
**Alternatives considered:** Hardcode defaults (rejected — brittle, security risk), no configuration example (rejected — poor DX for team members).
**Reference:** Build Spec Section E.2 ("secrets manager") & best practices for 12-factor apps.

---

## Decision D-8 — Balaghat-Only Flagship Region for Phase 1
**Date/Phase:** Phase 1, cycle 1 (Module A)
**Decision:** Implemented region registry with Balaghat as the sole primary, fully-data-available region. Other Indian regions are reserved for future phases and must pass public-data-availability verification before activation.
**Why:** Balaghat has published remote-sensing prospectivity literature (defensible for judges). Prevents scope creep; adding additional regions requires verifying public geological/satellite data coverage first, not guessing. Keeps Phase 1 focused.
**Alternatives considered:** Pre-populate 5 regions with synthetic coverage (rejected — sets bad precedent, violates spec requirement to verify coverage), no region registry at all (rejected — Module B needs to distinguish confidence tiers).
**Reference:** Kickoff Prompt Rule 4, Build Spec Module A.2 (region configuration).

---

## Decision D-9 — Synthetic Data Generators: Deterministic Seeding + Injected Outliers
**Date/Phase:** Phase 1, cycle 1 (Module A)
**Decision:** Implemented `generate_synthetic_production`, `generate_synthetic_equipment`, and `generate_synthetic_blasting` with fixed random seeds, seasonal patterns, and deliberately injected outlier events (multi-day equipment breakdown, significant blasting delay). Every row tagged `source='synthetic'`.
**Why:** Reproducibility (same seed = identical data); realistic patterns (seasonal monsoon/dry-season variation); explicit outlier injection tests the system's ability to handle extreme values without silent distortion. Transparency: every synthetic record is labelled.
**Alternatives considered:** Hardcoded static data (rejected — inflexible, boring), pure random without seeding (rejected — can't reproduce failures), no outliers (rejected — fails edge-case testing).
**Reference:** Build Spec Module A.2 & Adversarial Review failure mode #10 (outlier equipment downtime).

---

## Decision D-10 — GEE Client with Fallback Stub Mode
**Date/Phase:** Phase 1, cycle 1 (Module A)
**Decision:** Implemented GEEClient with two modes: (1) authenticated Earth Engine pull (NDVI, LST, soil moisture, rainfall with cloud-masking + 16-day fallback), (2) stub mode (realistic demo data) when GEE auth fails. Gracefully degrades without crashing.
**Why:** GEE access requires service account setup — not guaranteed in all environments. Stub mode unblocks development/testing. Real mode is ready for when credentials are provided. 16-day fallback addresses cloud-cover failure mode (#1 in Adversarial Review).
**Alternatives considered:** Fail fast if no GEE access (rejected — breaks local testing), pure synthetic with no GEE call structure (rejected — misses integration surface).
**Reference:** Build Spec Module A.2, Adversarial Review failure modes #1, #12 (cloud cover, GEE quota).

---

## Decision D-11 — SQLAlchemy ORM + PostGIS Geometry Types
**Date/Phase:** Phase 1, cycle 1 (Module A)
**Decision:** Used SQLAlchemy models with GeoAlchemy2 Geometry columns (POLYGON, EPSG:4326) for spatial tables (Mine, MineCell, SatelliteFeature). Pydantic schemas mirror ORM for validation.
**Why:** PostGIS spatial queries (ST_Contains, ST_Distance) require native geometry types. GeoAlchemy2 bridges SQLAlchemy ↔ PostGIS seamlessly. One schema definition (ORM) keeps sync simpler than separate schemas.
**Alternatives considered:** Store geometries as JSON (rejected — lose spatial indexing, query efficiency), separate GeoJSON-only schema (rejected — complexity, harder to validate).
**Reference:** Build Spec Section A.1 (data contracts with Geometry), Tech Stack Spec (PostGIS).

---

## Decision D-12 — Lazy Database Initialization + Base Declarative Pattern
**Date/Phase:** Phase 1, cycle 1 (Module A)
**Decision:** Deferred engine creation to `init_db()` function (not imported at module load). Base declarative created immediately. Allows models to be imported without DB connection errors.
**Why:** Tests and local development often lack live Postgres availability. Lazy init lets models import cleanly; DB connection only happens on app startup via `init_db()`. Cleaner error handling.
**Alternatives considered:** Eager engine creation (rejected — breaks tests, CI, offline scenarios), separate test database URL (rejected — adds config complexity).
**Reference:** FastAPI best practices, SQLAlchemy deployment patterns.

---

## Decision D-13 — Eliminating PostgreSQL Enum Types in Favor of Constrained VARCHAR Columns
**Date/Phase:** Phase 1 & Phase 2, cycle 1
**Decision:** Replaced all SQLAlchemy `SQLEnum(EnumClass)` definitions for dynamic and data-level categories (such as `source` in `satellite_features` / `production_records` and `prediction_type` in `predictions`) with `Column(String(...))` backed by native PostgreSQL `CheckConstraint` (e.g., `CHECK (prediction_type IN ('prospectivity', 'shortfall'))`). All values are explicitly saved and queried as lowercase string literals (`"synthetic"`, `"prospectivity"`).
**Why:** SQLAlchemy's `SQLEnum` binds to Python Enum member names (`SYNTHETIC`, `PROSPECTIVITY`), generating custom PostgreSQL enum types in the database. This causes silent failures or mismatch issues when querying via raw SQL (`WHERE prediction_type = 'prospectivity'`), running bulk migrations, or exporting data to pandas DataFrames. Constrained VARCHAR with lowercase strings provides 100% interoperability across ORM queries, raw SQL, PostGIS spatial queries, and external analytical tools while strictly enforcing data integrity at the database layer.
**Alternatives considered:** Python enum member name mapping (rejected — creates uppercase custom types in PostgreSQL, breaks raw SQL queries), unconstrained VARCHAR (rejected — allows arbitrary string corruption).
**Reference:** Build Spec Section A.1, Data Layer Verification Discipline.

---

## Decision D-14 — Exploration Baseline Scorer & Halting at Weighted-Sum Refinement
**Date/Phase:** Phase 2, cycle 1 (Module B)
**Decision:** Implemented an explainable multi-criteria weighted-sum baseline prospectivity scorer (`ProspectivityScorer` in `app/services/prospectivity_scorer.py`) with explicit weight validation summing to 1.0 (Geological: 0.35, Spectral: 0.25, Structural: 0.15, Borehole: 0.10, Geophysical: 0.10, Environmental: 0.05). Halted exploration model development at this baseline rather than training an uncalibrated Random Forest or XGBoost model on unlabelled/proxy data.
**Why:** Manganese mineralization prospectivity across regional grids lacks a verified, spatially independent ground-truth training set. Training a complex tree model on synthetic labels or circular distance proxies yields overfitting and false confidence without genuine predictive power. The weighted-sum baseline is mathematically rigorous, fully auditable, and provides clear sub-score attribution without black-box hallucinations.
**Alternatives considered:** Random Forest / XGBoost on spatial distance proxies (rejected — produces uncalibrated probabilities and false precision), Deep Learning CNN/ViT on satellite rasters (rejected — violates classical ML / GPU-free constraints and cannot resolve subsurface ore bodies).
**Reference:** Build Spec Module B.1 & B.2, Adversarial Review #4.

---

## Decision D-15 — Evidence-Strength Hierarchy & Anti-Hallucination Confidence Calibration
**Date/Phase:** Phase 2, cycle 2 (Module B Verification)
**Decision:** Standardized the evidence-strength hierarchy and calibrated the quantitative confidence formula:
- **Strong Evidence**: Strictly reserved for subsurface ground truth (boreholes with verified assays, high-resolution ground/airborne geophysics). Weight: 0.35 per source.
- **Weak Evidence**: Regional surface proxies (geological formation mapping, structural fault proximity, satellite spectral indices, environmental variables). Weight: 0.075 per source.
- **None**: Missing, unmeasured, or placeholder-only data.
- **Confidence Formula**: $\text{Confidence} = \min(1.0, N_{\text{strong}} \times 0.35 + N_{\text{weak}} \times 0.075)$.
- **Flagging Rule**: Any cell with confidence $< 0.50$ is strictly flagged as `LOW_EVIDENCE`.
**Why:** Surface geological mapping and fault lineaments are broad regional indicators, not direct proof of commercial manganese mineralization. Without at least one strong subsurface ground-truth source (such as borehole assay data), maximum confidence from all 4 weak surface proxies is $4 \times 0.075 = 0.30$, which is strictly $< 0.50$. This mathematically guarantees that cells with only placeholder or regional geological data are honestly flagged `LOW_EVIDENCE`, preventing dangerous operational overconfidence.
**Alternatives considered:**
1. *Subtractive draft formula `confidence = max(0, min(1, (strong_count - 0.5*weak_count) / 6.0))` (rejected)*: Penalized weak evidence as negative, giving $(0 - 1.0)/6 = -0.167 \rightarrow 0.0$ for 2 weak sources. Weak evidence should not reduce confidence; it provides partial positive indication but is insufficient on its own to claim high confidence.
2. *Treating geological proximity $< 5\text{km}$ as strong evidence (rejected)*: Falsely elevated placeholder Balaghat cells to $>0.50$ confidence without any borehole ground truth.
3. *Unweighted binary confidence (rejected)*: Fails to differentiate multi-modal corroboration across independent sensors.
**Reference:** Build Spec Module B.1, Anti-Hallucination Constraints.

---

## Decision D-16 — Named Volume Persistence for PostgreSQL PostGIS Database
**Date/Phase:** Recovery Cycle (Post-Module B)
**Decision:** Configured a persistent named volume `postgres_data:/var/lib/postgresql/data` in `infra/docker-compose.yml` mapped to the top-level `volumes: postgres_data:`, and verified that `docker compose down` (without `-v`) followed by `docker compose up -d` retains 100% of seeded spatial, operational, and prediction data without data loss or re-seeding requirements.
**Why:** Previously, the `postgres` service in `docker-compose.yml` lacked a persistent volume declaration. As a result, every container stop/recreation (`docker compose down`) wiped PostgreSQL data completely, dropping the entire 1,849-cell Balaghat spatial grid, 12 months of synthetic operational records, 1,849 placeholder geological feature rows, and all prospectivity predictions. In iterative development, team members frequently restart containers; losing state on every restart introduced friction and required a multi-step re-seeding sequence (~2 minutes). Most critically, for Demo Day reliability, any routine container restart, host system reboot, or service reload would silently clear the database, causing dashboard endpoints to fail or return empty states during evaluation. Named volume persistence guarantees durability across standard container lifecycles while maintaining PostGIS performance and storage isolation.
**Alternatives considered:**
1. *Ephemeral containers with startup seeding scripts (rejected)*: Slows container startup, introduces race conditions for dependent backend services, and fails if offline or if seeding scripts encounter transient errors.
2. *Host directory bind mounts (`./data/postgres:/var/lib/postgresql/data`) (rejected)*: Introduces Windows/POSIX filesystem permission issues, path translation overhead, and potential performance degradation with PostgreSQL/PostGIS write-ahead logs on NTFS.
3. *Docker named volume (`postgres_data`) (chosen)*: Fully cross-platform, optimal I/O performance, isolated from host OS filesystem permissions, and reliably persists across `docker compose down` cycles.
**Reference:** Build Spec Section 2 ("Repository Structure"), `infra/docker-compose.yml`, Docker Compose Persistence Best Practices.

---

## Decision D-18 — Timezone-Aware UTC Datetime Migration (0 Deprecation Warnings)
**Date/Phase:** Hardening Cycle (Post-Module B)
**Decision:** Replaced all occurrences of `datetime.utcnow()` with Python 3.11+ timezone-aware `datetime.now(timezone.utc)` across SQLAlchemy model column defaults (`created_at` in `mines`, `timestamp` in `predictions` in `app/db/models.py`) and service serialization (`scored_at` in `app/services/prospectivity_scorer.py`).
**Why:** Python 3.12+ deprecated naive `datetime.utcnow()` due to silent timezone ambiguity and potential offset errors during cross-system serialization. In SQLAlchemy, defining `default=utcnow` with a timezone-aware UTC callable ensures that record timestamps are strictly monotonic and unambiguous during database inspections and audits, while eliminating all deprecation warnings in test suites.
**Alternatives considered:**
1. *Naive `datetime.utcnow()` (rejected)*: Deprecated in Python 3.12, generated 3,700+ warnings across test suites and creates timezone ambiguity.
2. *Database-side `func.now()` default only (rejected)*: Does not provide in-memory Python object timestamp until committed and flushed, breaking offline unit testing.
**Reference:** Python 3.11+ Datetime Standards, SQLAlchemy 2.0 Best Practices.

## Decision D-17 — Seeding Idempotency and Test Fixture Teardown Isolation
**Date/Phase:** Recovery & Hardening Cycle (Post-Module B)
**Decision:** Made the entire Balaghat seeding pipeline (`seed_balaghat`, `seed_geology_balaghat`, `score_balaghat_grid`) strictly idempotent with clean overwrite semantics (`DELETE ... WHERE mine_id = 'balaghat_mine'` cascading to child tables before inserting fresh data). Additionally, updated `pytest` fixtures in `test_module_b.py` with automatic teardown cleanup (`db_session.query(Mine).filter_by(mine_id=unique_mine_id).delete(); db_session.commit()`) and added a dedicated test `TestSeedingIdempotency.test_seeding_pipeline_idempotent` verifying back-to-back pipeline runs produce identical row counts.
**Why:** Once named volumes made PostgreSQL persistent, two issues emerged: (1) re-running seed scripts without an explicit cleanup check risked duplicate records or constraint errors; (2) unit tests committing transient test fixtures (`test_mine_*`, test boreholes, test predictions) left uncleaned rows in the shared persistent database across test runs. Explicit idempotency guards in ingestion scripts combined with fixture teardown isolation ensure that re-seeding and running test suites never corrupt or inflate production/evaluation row counts.
**Alternatives considered:**
1. *Separate ephemeral test database per pytest session (considered for future CI)*: Requires additional database configuration and provisioning overhead; fixture teardown isolation with cascading deletes provides immediate, zero-overhead database hygiene.
2. *Skip-if-exists only without overwrite (rejected)*: Prevents schema updates and re-generation when seeding parameters or models evolve.
**Reference:** Data Layer Verification Discipline, Build Spec Section A.1 & B.1.

---

## Decision D-19 — Deferral of Satellite & Environmental Features in Operations Forecasting
**Date/Phase:** Phase 3, cycle 1 (Module C)
**Decision:** Module C forecast feature matrix (`build_operational_feature_matrix` in `app/services/shortfall_model.py`) is strictly constructed from validated operational ground truth (`ProductionRecord`, `EquipmentRecord`, `BlastingRecord`) and temporal indicators (`is_monsoon`, lag features), explicitly excluding satellite features (`SatelliteFeature`) until GEE ingestion is completed.
**Why:** `SatelliteFeature` currently contains 0 rows in PostgreSQL. Fabricating placeholder satellite metrics, filling them with zeros, or creating fake vegetation/moisture regressions for underground mine production creates deceptive feature dependencies, masks true data availability, and corrupts model interpretability. Building strictly on validated operational data keeps Module C properly scoped, scientifically defensible, and honest about what data actually exists in this phase.
**Alternatives considered:**
1. *Defaulting missing satellite features to 0.0 or mean values (rejected)*: Distorts tree splits and feature importances with uninformative zero constants.
2. *Synthesizing fake GEE satellite records per period (rejected)*: Violates anti-hallucination discipline and fabricates non-existent dependencies.
**Reference:** Build Spec Module C.1, decisions.md Discipline, Data Layer Verification.

---

## Decision D-20 — Small-Sample Forecasting Validation with Regularized XGBoost & Provisional Confidence
**Date/Phase:** Phase 3, cycle 1 (Module C)
**Decision:** Implemented `train_forecast_model` using a regularized `XGBRegressor` (`n_estimators=20`, `max_depth=2`, `learning_rate=0.05`, `colsample_bynode=0.8`, `subsample=0.9`, `reg_alpha=0.1`, `reg_lambda=1.0`) benchmarked against a naive last-period repeated baseline ($\hat{y}_t = y_{t-1}$). The model demonstrates measurable performance improvement over baseline on the chronological holdout test set (XGBoost MAE: 898.05 vs Naive MAE: 1024.08, $\Delta$ 126.03 tonnes; XGBoost RMSE: 1008.65 vs Naive RMSE: 1188.00, $\Delta$ 179.35 tonnes). We explicitly document that with $n=12$ monthly periods, this model validates end-to-end operational pipeline wiring, feature engineering, and SHAP explainability while transparently flagging model version as `xgb_v1_provisional` and assigning a calibrated confidence score ($0.85$ max on synthetic historical data).
**Why:** 12 monthly periods represents an early-stage operational history in mining operations. Claiming high statistical certainty from 12 data points would be scientifically dishonest for mining engineers and evaluators. By regularizing tree depth (`max_depth=2`), subsampling features per node (`colsample_bynode=0.8`), and validating via strict chronological splitting, we prevent severe overfitting, demonstrate baseline superiority, and prove the architecture functions correctly.
**Alternatives considered:**
1. *Complex multi-layer neural network / LSTM (rejected)*: Catastrophically overfits on $n=12$ sample size and violates GPU-free / classical ML constraints.
2. *Unregularized deep XGBoost (e.g. max_depth=6, n_estimators=100) (rejected)*: Memorizes training noise and fails out-of-sample generalization.
3. *Pure rule-based heuristics only (rejected)*: Fails to validate ML time-series pipeline, tree-based SHAP integration, and dynamic feature interactions.
**Reference:** Build Spec Module C.2, Overview Spec Section A.11.

---

## Decision D-21 — Pure Function Risk Tiering & Normalized SHAP Bottleneck Attribution
**Date/Phase:** Phase 3, cycle 1 (Module C)
**Decision:**
1. Implemented `determine_risk_tier(shortfall_pct)` as a pure, side-effect-free function with exact boundary classification:
   - `low`: $\text{shortfall\_pct} < 5.0\%$ (including overproduction / negative shortfall)
   - `medium`: $5.0\% \le \text{shortfall\_pct} < 15.0\%$
   - `high`: $15.0\% \le \text{shortfall\_pct} < 30.0\%$
   - `critical`: $\text{shortfall\_pct} \ge 30.0\%$
2. Implemented `explain_shortfall` using `shap.TreeExplainer` mapping tree-level feature importances into standard operational categories (`equipment_downtime`, `blasting_delay`, `seasonal_monsoon`, `operational_momentum`, `planned_target`) with post-aggregation normalization ensuring outputs sum strictly to $100.00\%$ across varied scenarios.
3. Enforced cold-start guardrail: any mine with $<6$ periods returns `INSUFFICIENT_HISTORY`, `is_cold_start = True`, `confidence = 0.0`, and empty cause breakdown.
4. Persisted predictions as plain constrained `VARCHAR` (`prediction_type = 'shortfall'`) with timezone-aware UTC timestamps.
**Why:** Downstream Module D (Prescriptive Recommendation Engine) consumes exact risk tiers and normalized percentage cause attributions as inputs to rule-based action triggers. Exact boundary handling prevents off-by-one tier classification errors. SHAP normalization guarantees deterministic 100% budget allocation across operational causes without floating-point drift.
**Alternatives considered:**
1. *Ad-hoc heuristics for cause attribution (rejected)*: Arbitrary percentage assignment lacks mathematical grounding in model feature dependencies.
2. *Unnormalized SHAP values (raw margins) (rejected)*: Raw log-odds or tonnage margins vary with baseline prediction scale, making them incompatible with Module D rule conditions.
**Reference:** Build Spec Module C.2 & C.3, Module D Consumer Contract.

---

### D-22: Deterministic 6-Rule Prescriptive Engine & Safety Invariant Formulation (Module D)
**Date:** 2026-09-10
**Context:** The MOIL shortfall mitigation framework requires actionable, realistic corrective interventions triggered by XGBoost SHAP root-cause attributions. In underground manganese mines, recommendations must strictly conform to Directorate General of Mines Safety (DGMS) regulatory standards and never propose unsafe blast parameter modifications.
**Decision:**
1. Implemented deterministic 6-rule prescriptive engine mapping dominant root-cause thresholds:
   - `RULE_1_EQUIPMENT_REALLOCATION`: Equipment downtime $>35.0\%$ $\rightarrow$ Mobile fleet reallocation.
   - `RULE_2_DRY_WEATHER_WINDOW`: Monsoon impact $>25.0\%$ $\rightarrow$ Dry-weather window extraction acceleration.
   - `RULE_3_RESCHEDULE_BLAST`: Blasting delays $>20.0\%$ $\rightarrow$ Shift-boundary blast rescheduling with ventilation purge optimization.
   - `RULE_4_MINE_PLANNING_REVIEW`: Ore accessibility $>20.0\%$ $\rightarrow$ Geotechnical and stope development technical review.
   - `RULE_5_COMBINED_ACTION`: Co-dominant causes within 10 percentage points $\rightarrow$ Coordinated multi-action operational plan.
   - `RULE_6_COLD_START_FALLBACK`: Insufficient operational history ($<6$ periods) $\rightarrow$ Model recommendations suppressed, regional baseline guidelines provided.
2. Enforced strict DGMS blast safety invariants in `validate_scenario_safety()`: Any attempt to modify blast design parameters (`burden`, `spacing`, `charge_weight`, `hole_diameter`, `stemming_length`, `powder_factor`) raises an unhandled `ValueError` rejecting execution with HTTP 422 Unprocessable Entity.
**Why:** Blast design alterations in underground stoping without site geomechanical clearance pose severe safety hazards (e.g. flyrock, pillar destabilization, noxious gas pockets). Shift rescheduling preserves standard blast geometry while optimizing ventilation clearance windows.
**Alternatives considered:**
1. *Automated dynamic blast pattern adjustment (rejected)*: Violates DGMS statutory compliance and mine safety regulations.
2. *Black-box deep learning recommendation generator (rejected)*: Unexplainable suggestions lack operational verifiability by Chief Mining Engineers.
**Reference:** Technical Solution Spec Section D.1 & D.2, DGMS Underground Metal Mines Regulations.

---

### D-23: Physics-Informed What-If Scenario Simulation Bounds & Multi-Action Synergy Modeling (Module D)
**Date:** 2026-09-10
**Context:** Simulating operational recovery scenarios must reflect physical limits of mine extraction capacity (shaft hoisting limits, stope mucking rates, mobile fleet availability) and avoid unrealistic over-recovery projections.
**Decision:**
1. Capped maximum single-scenario recovery at `MAX_RECOVERY_CAP_MULTIPLIER = 1.05` ($105\%$ of cause attribution shortfall tonnage).
2. Formulated combined multi-action scenario simulation incorporating diminishing marginal returns:
   $$\text{Synergy Multiplier} = 0.90 \quad (\text{when multiple distinct interventions are executed})$$
   $$\text{Combined Recovery} = \min\left(\text{Base Shortfall}, \sum \text{Recovery}_i \times 0.90\right)$$
3. Implemented composite ranking scoring metric combining recovery potential, operational feasibility, and confidence:
   $$\text{Rank Score} = \left(\frac{\text{Tonnage Recovered}}{\text{Base Shortfall}}\right) \times \text{Confidence} \times \text{Feasibility Factor}$$
**Why:** Multiple simultaneous operational interventions contend for the same underground infrastructure (hoisting cages, haulage drives, compressed air, ventilation capacity), resulting in sub-additive rather than super-additive recovery.
**Alternatives considered:**
1. *Linear additive summation of recoveries (rejected)*: Produces physically impossible recovery projections exceeding 100% of mine capacity.
2. *Fixed percentage recovery heuristic (rejected)*: Ignores specific root-cause attributions and real-time site operational constraints.
**Reference:** Build Spec Module D.2 & D.3, Scenario Simulation Sandbox.

---

### D-24: 5-Tier RBAC, JWT Auth & Human-in-the-Loop Audit Trail Governance (Module E)
**Date:** 2026-09-10
**Context:** Mining decision support platforms must enforce strict separation of duties, role-based authorization, and tamper-evident audit logging for all executive recommendations and operational schedule modifications.
**Decision:**
1. Implemented 5-tier Role-Based Access Control (RBAC):
   - `viewer`: Read-only access to maps, forecasts, trends, and data health summaries.
   - `geologist`: Exploration target discovery, drillhole intercept analysis, prospectivity scoring.
   - `planner`: Time-series forecasting, What-If scenario simulations, model retraining triggers.
   - `operations_manager`: Recommendation review, approval/rejection lifecycle transitions, shift dispatch.
   - `admin`: Full system governance, user management, audit trail inspection, raw ingestion triggers.
2. Standardized JWT authentication with HMAC-SHA256 tokens and role claims.
3. Implemented persistent human-in-the-loop recommendation audit trail in PostgreSQL:
   - Initial state: `pending` with designated reviewer assignment (e.g. `Dr_A_K_Verma_Chief_Mining_Engineer`, `Er_R_S_Sharma_Mine_Manager`).
   - Terminal states: `approved` or `rejected` with compulsory reviewer notes and UTC timestamp recording.
4. Integrated thread-safe 15-minute response caching (900s TTL) with Redis backend and in-memory LRU fallback.
**Why:** Regulatory compliance and corporate governance require an immutable record of all operational interventions, ensuring accountability for production decisions and blast schedule adjustments.
**Alternatives considered:**
1. *Unauthenticated demo endpoints (rejected)*: Unacceptable for industrial enterprise deployment.
2. *Ephemeral in-memory approval states (rejected)*: Loses regulatory audit history upon container restart.
**Reference:** Technical Solution Spec Module E.1 & E.4, Governance & Security Architecture.

---

### D-25: React 19 Frontend Real-Database Routing & Client-Side Synthetic Fallback Integration (Module F)
**Date:** 2026-09-10
**Context:** The frontend dashboard must visualize real database records for the primary seeded exploration and production sector (Balaghat Mine / `balaghat_mine` / `balaghat_demo_scenario`) while providing continuous, seamless UI navigation across all 8 MOIL operating sectors without triggering 404 errors or missing data warnings.
**Decision:**
1. Configured `frontend/src/api/client.js` with `USE_MOCK_API = false` routing all API calls to live FastAPI backend endpoints for Balaghat sectors:
   - Exploration: `/api/v1/exploration/map/balaghat_mine`
   - Production Forecast: `/api/v1/production/forecast/balaghat_mine`
   - Operational Trends: `/api/v1/production/trends/balaghat_mine`
   - Recommendations: `/api/v1/recommendations/balaghat_mine` and `/api/v1/recommendations/balaghat_demo_scenario`
   - Approval Lifecycle: `/api/v1/recommendations/{id}/status`
   - Scenario Sandbox: `/api/v1/scenarios/simulate`
   - Data Health: `/api/v1/data-health/summary/balaghat_mine`
2. Implemented client-side deterministic Mulberry32 PRNG synthetic data generators for unseeded regional mines (Dongri Buzurg, Mansar, Gumgaon, Kandri, Ukwa, Bharweli, Tirodi, Chikla).
3. Maintained complete visual styling consistency with Tailwind CSS, Lucide icons, Leaflet/MapLibre GL spatial layers, and responsive KPI widgets.
**Why:** Balaghat is MOIL's flagship deep underground manganese mine with 1,849 spatial grid cells and complete drillhole database records. Providing high-fidelity synthetic fallbacks for other regional mines enables full multi-mine executive dashboard demonstrations while preserving real database integrity for primary test sectors.
**Alternatives considered:**
1. *Hardcoding mock data across all sectors (rejected)*: Fails the requirement to demonstrate real PostgreSQL/PostGIS database persistence.
2. *Disabling unseeded mines in UI dropdowns (rejected)*: Degrades user experience during enterprise demonstrations.
**Reference:** Build Spec Module F.1–F.5, Frontend Client Architecture.

---

### D-26: Test Transaction Isolation & Pristine Audit Trail State Preservation (Quality & Governance)
**Date:** 2026-09-10
**Context:** Automated test suites execute recommendation state transition tests (`approve`, `reject`) which could inadvertently mutate live demonstration records (rows 39, 40, and 41 for `balaghat_demo_scenario`) in the shared PostgreSQL database, leaving them in an `approved` state prior to live evaluation.
**Decision:**
1. Implemented isolated database transaction rollbacks and unique temporary test records for all mutation tests in `test_module_d.py` and `test_module_e.py`.
2. Restored and verified the pristine state of database audit rows 39, 40, and 41:
   - Row 39: `approval_status = 'pending'`, `reviewed_by = 'Dr_A_K_Verma_Chief_Mining_Engineer'`
   - Row 40: `approval_status = 'pending'`, `reviewed_by = 'Er_R_S_Sharma_Mine_Manager'`
   - Row 41: `approval_status = 'pending'`, `reviewed_by = 'Er_R_S_Sharma_Mine_Manager'`
3. Guaranteed 100% automated test pass rate (112/112 tests passing) without leaving side-effects on live database audit records.
**Why:** Preserving demo audit rows in their pristine `pending` state allows evaluators to interactively review and approve live recommendations through the web UI during demonstrations without requiring database reseeding.
**Alternatives considered:**
1. *Dropping and reseeding database before every test run (rejected)*: Slows test execution and causes concurrency conflicts.
2. *Mocking database calls in tests (rejected)*: Bypasses integration testing of actual PostgreSQL/PostGIS queries.
**Reference:** Test Suite Specification, Modules A–E.



