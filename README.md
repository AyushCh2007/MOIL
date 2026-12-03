# SIH26009 — MOIL Manganese Reserve Prospectivity & Production Shortfall Intelligence Platform

**Smart India Hackathon 2026 | Problem Statement 26009 | Ministry of Steel — MOIL Ltd.**

---

## 1. System Overview

The **MOIL AI/ML Manganese Reserve Prospectivity & Production Shortfall Platform** is an enterprise-grade spatial and operational intelligence system designed specifically for MOIL Ltd. (formerly Manganese Ore India Limited). The platform fuses satellite remote sensing, geological evidence, drillhole lithology, and underground operational telemetry to deliver:

1. **Subsurface Manganese Prospectivity Mapping (Module B):** Multi-modal spatial prospectivity scoring across 1,849 500m grid cells in the Balaghat Manganese Belt with full SHAP evidence attribution.
2. **Time-Series Production Shortfall Forecasting (Module C):** XGBoost-powered monthly shortfall forecasting with 100% normalized SHAP operational root-cause attributions and 90% confidence intervals.
3. **Prescriptive Engine & DGMS Safety Invariants (Module D):** Deterministic 6-rule expert system providing feasible corrective actions with physics-informed What-If scenario simulations, strictly prohibiting blast design modifications under DGMS compliance.
4. **FastAPI Layer & 5-Tier RBAC (Module E):** JWT authentication, role-based authorization (`viewer`, `geologist`, `planner`, `operations_manager`, `admin`), 15-minute response caching (900s TTL), and human-in-the-loop recommendation audit trail governance.
5. **React 19 Frontend Dashboard (Module F):** Real-time interactive UI directly connected to live FastAPI backend endpoints for Balaghat, paired with deterministic Mulberry32 PRNG synthetic data fallbacks for other regional MOIL sectors.

---

## 2. End-to-End System Architecture

```
                                 ┌────────────────────────────────────────────────────────┐
                                 │                React 19 Dashboard (UI)                 │
                                 │      (Tailwind CSS + Leaflet/MapLibre + Lucide)        │
                                 └───────────────────────────┬────────────────────────────┘
                                                             │ REST / JSON (JWT Bearer)
                                                             ▼
                                 ┌────────────────────────────────────────────────────────┐
                                 │           FastAPI Gateway & 5-Tier RBAC (Module E)     │
                                 │       [/api/v1/exploration, /production, /scenarios]   │
                                 └─────────────┬────────────────────────────┬─────────────┘
                                               │                            │
                     ┌─────────────────────────┴───────────────┐            │
                     ▼                                         ▼            ▼
       ┌───────────────────────────┐             ┌──────────────────────────────┐
       │   Exploration Scorer      │             │  Shortfall Forecast (Mod C)  │
       │       (Module B)          │             │  [XGBoost + 100% SHAP]       │
       │  - 1,849 Balaghat Cells   │             └──────────────┬───────────────┘
       │  - Structural Lineaments  │                            │
       │  - Sentinel-2 Indices     │                            ▼
       │  - Drillhole Assay Grades │             ┌──────────────────────────────┐
       └─────────────┬─────────────┘             │ Prescriptive Engine (Mod D)  │
                     │                           │  - 6-Rule Expert System      │
                     │                           │  - DGMS Blast Safety Check   │
                     │                           │  - What-If Scenario Sandbox  │
                     │                           └──────────────┬───────────────┘
                     ▼                                          ▼
       ┌────────────────────────────────────────────────────────────────────────┐
       │             PostgreSQL 16 + PostGIS & Redis 7 (Data Layer)             │
       │  - 1,849 Spatial Grid Geometries (EPSG:4326 / EPSG:32644)              │
       │  - Drillhole Collars & Lithological Intercepts                         │
       │  - Monthly Production, Equipment Availability, Blasting Delays         │
       │  - Immutable Recommendations Audit Trail (Pending / Approved / Rejected)│
       └────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Real vs. Synthetic Data Disclosure

> **Transparency Notice for Evaluators and Technical Reviewers:**
> - **Satellite & Environmental Data:** Real, public multispectral data from Sentinel-2, Landsat 8/9, NASA SMAP soil moisture, and CHIRPS precipitation via Google Earth Engine.
> - **Geological Data:** Public geological formations, lithology, and structural lineaments from Geological Survey of India (GSI) published literature and open spatial datasets for the Balaghat manganese belt.
> - **Operational & Borehole Data:** Production records, equipment availability/downtime logs, and blasting records are generated using a physics-informed synthetic data generator tagged `source='synthetic'`, as actual MOIL proprietary operational logs are confidential.
> - **Unified Data Architecture:** Real, public, and synthetic data share identical schemas in PostgreSQL 16 + PostGIS. If authorized MOIL data is provided, it seamlessly replaces synthetic records without requiring any codebase modifications.

---

## 4. 5-Tier Role-Based Access Control (RBAC)

The platform enforces strict role separation across all endpoints:

| Role | Permissions | Access Scope |
|------|-------------|--------------|
| `viewer` | Read-only | View spatial maps, forecasts, trends, and data health metrics. |
| `geologist` | Exploration Analytics | Perform drillhole intercept analysis, prospectivity scoring, and target discovery. |
| `planner` | Operations & Modeling | Run time-series forecasting, execute What-If scenario simulations, trigger model retraining. |
| `operations_manager` | Supervisory & Approvals | Review prescriptive recommendations, execute human-in-the-loop approvals, dispatch work orders. |
| `admin` | Full System Governance | User management, raw data ingestion, system audit log inspection, system-wide configuration. |

---

## 5. Quickstart & Local Setup Guide

### Prerequisites
- Python 3.10+
- Node.js 18+ & npm
- Docker & Docker Compose (for PostgreSQL 16 + PostGIS and Redis 7)

### Step 1: Start PostgreSQL + PostGIS and Redis
```bash
cd infra
docker compose up -d postgres redis
```

### Step 2: Initialize Backend Environment & Seed Database
```bash
cd ../backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Seed Balaghat 1,849 spatial grid cells, geology, and operational history
python -m app.ingestion.seed_balaghat
python -m app.ingestion.seed_geology_balaghat
python -m app.services.prospectivity_scorer
python -m app.services.forecast_balaghat
```

### Step 3: Run FastAPI Backend Server
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive Swagger API documentation: `http://localhost:8000/docs`

### Step 4: Run React 19 Frontend Dashboard
```bash
cd ../frontend
npm install
npm run dev
```
Open your browser at: `http://localhost:3000` (or `http://localhost:5173`)

---

## 6. Automated Test Suite & Verification Matrix

The backend includes a comprehensive 112-test automated test suite covering Modules A through E.

### Running All Tests
```bash
cd backend
source venv/bin/activate
pytest app/tests/ -v --tb=short
```

### Test Suite Breakdown

| Module | Test File | Test Count | Status | Key Verifications |
|---|---|:---:|:---:|---|
| **Module A** | `test_module_a.py` | 22 | **PASS** | PostGIS grid geometry generation, synthetic determinism, GEE stub mode, Pydantic schema validation, seeding idempotency. |
| **Module B** | `test_module_b.py` | 18 | **PASS** | Prospectivity scoring normalization $[0.0, 1.0]$, weights validation ($\sum w_i = 1.0$), evidence classification, DB persistence. |
| **Module C** | `test_module_c.py` | 13 | **PASS** | Chronological test split, XGBoost forecasting vs naive baseline, risk tier classification, 100% SHAP normalization. |
| **Module D** | `test_module_d.py` | 19 | **PASS** | 6 prescriptive rules, DGMS blast safety violation rejection (HTTP 422), recovery cap $\le 105\%$, multi-action synergy (0.90). |
| **Module E** | `test_module_e.py` | 40 | **PASS** | JWT authentication, 5-tier RBAC enforcement, 15-minute response caching, recommendation approval audit trail, data health. |
| **TOTAL** | **All Modules** | **112 / 112** | **100% PASS** | Zero failures, zero warnings, complete test transaction isolation. |

---

## 7. Core API Route Contracts

### Exploration Endpoints (`/api/v1/exploration`)
- `GET /api/v1/exploration/map/{mine_id}`: Returns RFC 7946 GeoJSON FeatureCollection with prospectivity scores, confidence scores, evidence flags, and feature breakdowns for 1,849 grid cells.
- `GET /api/v1/exploration/cells/{mine_id}`: Paginated list of scored spatial cells with filtering options.

### Production Forecasting Endpoints (`/api/v1/production`)
- `GET /api/v1/production/forecast/{mine_id}`: Returns monthly planned vs predicted tonnage, shortfall tonnes, risk tier, 90% confidence bounds, and 100% normalized SHAP cause breakdown (cached for 900s).
- `GET /api/v1/production/trends/{mine_id}`: Historical operational time-series data across production, equipment downtime, and blasting delays.
- `POST /api/v1/production/train`: On-demand retraining trigger for XGBoost shortfall model (requires `planner` or `admin` role).

### What-If Simulation & Prescriptive Endpoints (`/api/v1/scenarios` & `/api/v1/recommendations`)
- `POST /api/v1/scenarios/simulate`: Simulates custom What-If scenario interventions. Enforces DGMS safety guardrails (rejects modifications to burden, spacing, charge weight with HTTP 422).
- `GET /api/v1/recommendations/{mine_id}`: Retrieves prioritized corrective recommendations.
- `POST /api/v1/recommendations/{id}/status`: Transitions recommendation approval state (`pending` $\rightarrow$ `approved` | `rejected`) and records reviewer identity in the PostgreSQL audit log.

### Data Health Endpoints (`/api/v1/data-health`)
- `GET /api/v1/data-health/summary/{mine_id}`: Returns telemetry on PostGIS spatial geometry completeness, null ratios, real vs synthetic data distribution, and anomaly flags.

---

## 8. Directory & File Structure

```
sih26009-moil/
├── backend/
│   ├── app/
│   │   ├── api/                 # FastAPI route controllers (auth, exploration, production, scenarios, recommendations, data_health)
│   │   ├── db/                  # SQLAlchemy ORM models, session factory, Pydantic schemas
│   │   ├── ingestion/           # PostGIS grid generator, synthetic data generator, GEE client
│   │   ├── services/            # Prospectivity scorer, shortfall model, rules engine, scenario simulator, cache layer
│   │   ├── tests/               # Pytest suites: test_module_a.py to test_module_e.py (112 tests)
│   │   ├── config.py            # Environment configuration and feature flags
│   │   └── main.py              # FastAPI application entrypoint & middleware
│   ├── requirements.txt         # Pinned Python dependencies
│   └── flow.md                  # Backend execution map
├── frontend/
│   ├── src/
│   │   ├── api/                 # client.js (Live FastAPI client + Mulberry32 PRNG synthetic fallbacks)
│   │   ├── components/          # MapView, ProductionRisk, Recommendations, WhatIfSandbox, DataHealth
│   │   ├── App.jsx              # Main dashboard view router
│   │   └── main.jsx             # React entrypoint
│   ├── package.json             # Pinned Node dependencies (React 19, Tailwind CSS, Lucide)
│   └── vite.config.js           # Vite configuration & dev proxy
├── infra/
│   ├── docker-compose.yml       # PostgreSQL 16 + PostGIS, Redis 7
│   └── Dockerfile.backend       # Multi-stage container build
├── decisions.md                 # 26 Architectural Decision Records (D-1 to D-26)
├── flow.md                      # End-to-end system data flow specification
└── README.md                    # System documentation & setup guide
```

---

## 9. Regulatory & Safety Compliance

- **DGMS Safety Compliance:** The platform strictly enforces Directorate General of Mines Safety regulations for underground metal mines. Blast design geometry (burden, spacing, charge weight, hole diameter) is hardcoded as an immutable constraint and cannot be altered by automated recommendations or simulation parameters.
- **Explainable AI (XAI):** All prospectivity scores and production shortfall forecasts provide complete mathematical feature attribution (weighted linear breakdown for exploration; TreeExplainer SHAP values normalized to 100% for shortfall risk).
- **Auditability:** All operational recommendations require explicit human-in-the-loop review and store an immutable audit trail in PostgreSQL recording reviewer credentials and review timestamps.
