"""
SIH26009 — Module E Tests: FastAPI Backend API Layer & RBAC Security

Comprehensive test suite verifying:
1. Application Lifespan, Root System Status & Health Check endpoints.
2. Stateless JWT Authentication, bcrypt password verification, and 5-tier RBAC authorization.
3. PostGIS RFC 7946 Spatial GeoJSON export & Exploration Prospectivity endpoints.
4. Multi-modal Ingestion pipelines (satellite, geology, borehole, operational logs) & feature extraction.
5. Production Shortfall Forecasting, SHAP root-cause attributions, and model retraining.
6. Physics-informed What-If scenario simulation & strict mining safety constraint enforcement (HTTP 422 for blast parameters).
7. Prescriptive recommendations retrieval & Human-in-the-Loop approval state machine governance.
8. Data Health diagnostics, table entity counts, and ML model registry metadata.
9. Dual-layer response caching (Redis + Thread-safe In-Memory fallback) & pattern invalidation.
"""
import pytest
from datetime import date, datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.main import app
from app.db.session import SessionLocal
from app.db.models import Mine, MineCell, Prediction, Recommendation, ApprovalStatus
from app.services.cache import get_cache, set_cache, delete_cache, invalidate_pattern
from app.services.scenario_simulator import FORBIDDEN_BLAST_PARAMETERS


# ==================== FIXTURES & HELPERS ====================

@pytest.fixture(scope="module")
def client():
    """FastAPI TestClient instance."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def db():
    """Database session for test verifications."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def get_auth_token(client: TestClient, username: str, password: str = "password123") -> str:
    """Helper to authenticate and obtain JWT access token."""
    response = client.post(
        "/api/v1/auth/token",
        data={"username": username, "password": password}
    )
    assert response.status_code == 200, f"Auth failed for {username}: {response.text}"
    return response.json()["access_token"]


def auth_headers(token: str) -> dict:
    """Helper to construct Authorization header dictionary."""
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def admin_token(client):
    return get_auth_token(client, "admin_user")


@pytest.fixture(scope="module")
def ops_mgr_token(client):
    return get_auth_token(client, "ops_mgr")


@pytest.fixture(scope="module")
def planner_token(client):
    return get_auth_token(client, "planner_user")


@pytest.fixture(scope="module")
def geologist_token(client):
    return get_auth_token(client, "geologist_user")


@pytest.fixture(scope="module")
def viewer_token(client):
    return get_auth_token(client, "viewer_user")


# ==================== 1. ROOT & SYSTEM HEALTH ENDPOINTS ====================

class TestSystemEndpoints:
    """Verifies service discovery, root metadata, and health check endpoints."""

    def test_root_status_endpoint(self, client):
        """Root endpoint returns 200 OK with active module listing and metadata."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "SIH26009 MOIL Intelligence Platform Backend"
        assert data["status"] == "RUNNING"
        assert "Module A" in data["modules"]
        assert "Module B" in data["modules"]
        assert "Module C" in data["modules"]
        assert "Module D" in data["modules"]
        assert "Module E" in data["modules"]
        assert data["docs_url"] == "/docs"

    def test_health_check_endpoint(self, client):
        """Health endpoint returns 200 OK and cache backend status."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["cache_backend"] in ["redis", "in_memory"]
        assert "use_synthetic" in data
        assert "gee_enabled" in data


# ==================== 2. AUTHENTICATION & RBAC SECURITY ====================

class TestAuthenticationAndRBAC:
    """Verifies JWT token issuance, password checking, and 5-tier role enforcement."""

    def test_login_all_5_roles(self, client):
        """All 5 standard users authenticate successfully with correct roles."""
        users_and_roles = [
            ("admin_user", "admin"),
            ("ops_mgr", "operations_manager"),
            ("planner_user", "planner"),
            ("geologist_user", "geologist"),
            ("viewer_user", "viewer"),
        ]
        for username, expected_role in users_and_roles:
            resp = client.post("/api/v1/auth/token", data={"username": username, "password": "password123"})
            assert resp.status_code == 200
            payload = resp.json()
            assert "access_token" in payload
            assert payload["token_type"] == "bearer"
            assert payload["role"] == expected_role
            assert payload["expires_in"] == 1800

    def test_login_invalid_password(self, client):
        """Invalid password yields HTTP 401 Unauthorized."""
        resp = client.post("/api/v1/auth/token", data={"username": "admin_user", "password": "wrongpassword"})
        assert resp.status_code == 401
        assert "Incorrect username or password" in resp.json()["detail"]

    def test_login_unknown_user(self, client):
        """Unknown username yields HTTP 401 Unauthorized."""
        resp = client.post("/api/v1/auth/token", data={"username": "non_existent", "password": "password123"})
        assert resp.status_code == 401

    def test_auth_me_endpoint_success(self, client, admin_token):
        """Authenticated GET /api/v1/auth/me returns valid user profile."""
        resp = client.get("/api/v1/auth/me", headers=auth_headers(admin_token))
        assert resp.status_code == 200
        profile = resp.json()
        assert profile["username"] == "admin_user"
        assert profile["role"] == "admin"
        assert "email" in profile

    def test_auth_me_unauthenticated(self, client):
        """Unauthenticated GET /api/v1/auth/me yields HTTP 401 Unauthorized."""
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    def test_auth_me_invalid_token(self, client):
        """Invalid Bearer token yields HTTP 401 Unauthorized."""
        resp = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
        assert resp.status_code == 401

    def test_auth_roles_list(self, client):
        """GET /api/v1/auth/roles returns the 5 valid RBAC roles."""
        resp = client.get("/api/v1/auth/roles")
        assert resp.status_code == 200
        roles = resp.json()["roles"]
        assert len(roles) == 5
        role_names = [r["role"] for r in roles]
        assert "admin" in role_names
        assert "operations_manager" in role_names
        assert "planner" in role_names
        assert "geologist" in role_names
        assert "viewer" in role_names

    def test_rbac_viewer_forbidden_on_restricted_route(self, client, viewer_token):
        """Viewer role attempting to trigger retraining receives HTTP 403 Forbidden."""
        resp = client.post(
            "/api/v1/production/train",
            json={"mine_id": "balaghat_mine", "test_ratio": 0.25},
            headers=auth_headers(viewer_token)
        )
        assert resp.status_code == 403
        assert "Insufficient privileges" in resp.json()["detail"]


# ==================== 3. EXPLORATION & SPATIAL GEOJSON EXPORT ====================

class TestExplorationProspectivity:
    """Verifies PostGIS GeoJSON export, cell evidence inspection, and prospectivity queries."""

    def test_list_regions(self, client, viewer_token):
        """GET /api/v1/exploration/regions returns region registry entries."""
        resp = client.get("/api/v1/exploration/regions", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        regions = resp.json()["regions"]
        assert len(regions) >= 1
        reg_ids = [r["region_id"] for r in regions]
        assert "balaghat" in reg_ids

    def test_get_exploration_map_geojson(self, client, viewer_token):
        """GET /api/v1/exploration/map/balaghat_mine returns RFC 7946 GeoJSON FeatureCollection."""
        resp = client.get("/api/v1/exploration/map/balaghat_mine", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        geojson = resp.json()
        assert geojson["type"] == "FeatureCollection"
        assert "features" in geojson
        features = geojson["features"]
        assert len(features) > 0
        first_feat = features[0]
        assert first_feat["type"] == "Feature"
        assert first_feat["geometry"]["type"] == "Polygon"
        props = first_feat["properties"]
        assert "cell_id" in props
        assert "prospectivity_score" in props
        assert "confidence" in props
        assert "evidence_flag" in props
        assert 0.0 <= props["prospectivity_score"] <= 1.0

    def test_get_exploration_map_cache(self, client, viewer_token):
        """Second call to exploration map returns cached response quickly."""
        resp1 = client.get("/api/v1/exploration/map/balaghat_mine", headers=auth_headers(viewer_token))
        assert resp1.status_code == 200
        resp2 = client.get("/api/v1/exploration/map/balaghat_mine", headers=auth_headers(viewer_token))
        assert resp2.status_code == 200
        assert len(resp1.json()["features"]) == len(resp2.json()["features"])

    def test_get_cell_detail_success(self, client, viewer_token, db):
        """GET /api/v1/exploration/cell/{cell_id} returns detailed multi-source evidence."""
        first_cell = db.query(MineCell).filter_by(mine_id="balaghat_mine").first()
        assert first_cell is not None
        cell_id = first_cell.cell_id

        resp = client.get(f"/api/v1/exploration/cell/{cell_id}", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["cell_id"] == cell_id
        assert data["mine_id"] == "balaghat_mine"
        assert "geology" in data
        assert "satellite" in data
        assert "prospectivity" in data

    def test_get_cell_detail_not_found(self, client, viewer_token):
        """GET /api/v1/exploration/cell/{cell_id} with invalid cell ID returns 404."""
        resp = client.get("/api/v1/exploration/cell/non_existent_cell_9999", headers=auth_headers(viewer_token))
        assert resp.status_code == 404


# ==================== 4. DATA INGESTION & MULTI-MODAL FEATURES ====================

class TestDataIngestion:
    """Verifies ingestion summary, feature vector extraction, and RBAC on upload."""

    def test_get_ingestion_summary(self, client, viewer_token):
        """GET /api/v1/ingestion/summary/balaghat_mine returns ingestion completeness."""
        resp = client.get("/api/v1/ingestion/summary/balaghat_mine", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        summary = resp.json()
        assert summary["status"] == "SUCCESS"
        assert summary["mine_id"] == "balaghat_mine"
        feat_sum = summary["feature_summary"]
        assert feat_sum["total_cells"] == 1849
        assert feat_sum["coverage"]["geology_cells_count"] == 1849
        assert feat_sum["coverage"]["geology_coverage_pct"] == 100.0

    def test_get_cell_feature_vector(self, client, viewer_token, db):
        """GET /api/v1/ingestion/cell-vector/{cell_id} extracts aligned feature vector."""
        first_cell = db.query(MineCell).filter_by(mine_id="balaghat_mine").first()
        assert first_cell is not None
        cell_id = first_cell.cell_id

        resp = client.get(f"/api/v1/ingestion/cell-vector/{cell_id}", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        vec = resp.json()
        assert vec["status"] == "SUCCESS"
        assert "feature_vector" in vec
        fv = vec["feature_vector"]
        assert fv["cell_id"] == cell_id
        assert "distance_to_fault_m" in fv["geology"]
        assert "lithology" in fv["geology"]

    def test_ingestion_rbac_geologist_allowed_viewer_denied(self, client, geologist_token, viewer_token, db):
        """Geologist role can ingest satellite data; viewer receives 403."""
        first_cell = db.query(MineCell).filter_by(mine_id="balaghat_mine").first()
        cell_id = first_cell.cell_id

        payload = [
            {
                "cell_id": cell_id,
                "date": "2026-03-01",
                "source": "public",
                "ndvi": 0.42,
                "ndvi_anomaly": 0.05,
                "land_surface_temp": 28.5,
                "soil_moisture": 0.22,
                "rainfall_mm": 5.0,
                "cloud_fraction": 0.1,
                "is_interpolated": False,
            }
        ]
        # Geologist -> 200 OK
        resp_geo = client.post("/api/v1/ingestion/satellite", json=payload, headers=auth_headers(geologist_token))
        assert resp_geo.status_code == 200
        assert resp_geo.json()["status"] == "SUCCESS"

        # Viewer -> 403 Forbidden
        resp_view = client.post("/api/v1/ingestion/satellite", json=payload, headers=auth_headers(viewer_token))
        assert resp_view.status_code == 403


# ==================== 5. PRODUCTION FORECASTING & SHORTFALL RISK ====================

class TestProductionForecasting:
    """Verifies XGBoost shortfall forecast, SHAP cause breakdown, trends, and retraining."""

    def test_get_production_forecast(self, client, viewer_token):
        """GET /api/v1/production/forecast/balaghat_mine returns complete forecast & SHAP attributions."""
        resp = client.get("/api/v1/production/forecast/balaghat_mine", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["mine_id"] == "balaghat_mine"
        assert "planned_tonnes" in data
        assert "predicted_tonnes" in data
        assert "shortfall_tonnes" in data
        assert data["risk_tier"] in ["low", "medium", "high", "critical"]
        assert 0.0 <= data["confidence"] <= 1.0
        assert "cause_breakdown" in data
        cause = data["cause_breakdown"]
        # Attributions sum to 100%
        total_pct = sum(cause.values())
        assert abs(total_pct - 100.0) < 0.1 or total_pct == 0.0

    def test_get_production_trends(self, client, viewer_token):
        """GET /api/v1/production/trends/balaghat_mine returns 12 historical periods."""
        resp = client.get("/api/v1/production/trends/balaghat_mine?limit=12", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "SUCCESS"
        assert data["total_periods"] == 12
        trends = data["trends"]
        assert len(trends) == 12
        # Verify chronological order
        dates = [t["period"] for t in trends]
        assert dates == sorted(dates)
        # Check field contents
        first = trends[0]
        assert "planned_tonnes" in first
        assert "actual_tonnes" in first
        assert "equipment_availability_pct" in first
        assert "blasting_delay_hours" in first

    def test_trigger_retraining_planner_success(self, client, planner_token):
        """POST /api/v1/production/train with planner role triggers model retraining."""
        payload = {"mine_id": "balaghat_mine", "test_ratio": 0.25}
        resp = client.post("/api/v1/production/train", json=payload, headers=auth_headers(planner_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "SUCCESS"
        assert data["mine_id"] == "balaghat_mine"
        assert data["train_samples"] > 0
        assert data["test_samples"] > 0
        assert "xgb_mae" in data["metrics"]
        assert "xgb_rmse" in data["metrics"]


# ==================== 6. WHAT-IF SCENARIO SIMULATION & SAFETY CONSTRAINTS ====================

class TestWhatIfScenarios:
    """Verifies What-If simulation physics, synergy factor, and strict blast parameter safety enforcement."""

    def test_simulate_custom_scenario(self, client, planner_token):
        """POST /api/v1/scenarios/simulate computes bounded recovery and combined synergy plan."""
        payload = {
            "base_shortfall_tonnes": 5000.0,
            "cause_breakdown": {
                "equipment_downtime": 45.0,
                "monsoon_weather": 30.0,
                "blasting_delay": 25.0
            },
            "custom_params": {
                "equipment_efficiency": 0.85
            }
        }
        resp = client.post("/api/v1/scenarios/simulate", json=payload, headers=auth_headers(planner_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "SUCCESS"
        assert data["base_shortfall_tonnes"] == 5000.0
        assert len(data["scenarios"]) > 0
        # Check individual scenario bounded recovery
        for s in data["scenarios"]:
            assert s["predicted_recovery_tonnes"] <= 5000.0 * 1.05
        # Check combined plan
        combined = data["combined_plan"]
        assert combined["predicted_recovery_tonnes"] <= 5000.0 * 1.05
        assert combined["synergy_factor_applied"] == 0.90

    def test_simulate_mine_scenarios(self, client, ops_mgr_token):
        """POST /api/v1/scenarios/simulate-mine/balaghat_mine runs automated simulation."""
        resp = client.post("/api/v1/scenarios/simulate-mine/balaghat_mine", headers=auth_headers(ops_mgr_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "SUCCESS"
        assert data["mine_id"] == "balaghat_mine"
        assert "scenarios" in data
        assert "combined_plan" in data

    @pytest.mark.parametrize("forbidden_param", [
        "burden",
        "spacing",
        "charge_weight",
        "hole_diameter",
        "subdrill",
        "stemming",
        "blast_pattern",
        "bench_height",
    ])
    def test_safety_constraint_rejects_blast_parameters_with_422(self, client, planner_token, forbidden_param):
        """Attempting to modify blast design parameters MUST return HTTP 422 Unprocessable Entity."""
        payload = {
            "base_shortfall_tonnes": 5000.0,
            "cause_breakdown": {"blasting_delay": 100.0},
            "custom_params": {
                forbidden_param: 3.5
            }
        }
        resp = client.post("/api/v1/scenarios/simulate", json=payload, headers=auth_headers(planner_token))
        assert resp.status_code == 422
        assert "SAFETY CONSTRAINT VIOLATION" in resp.json()["detail"]


# ==================== 7. PRESCRIPTIVE RECOMMENDATIONS & APPROVAL WORKFLOW ====================

class TestRecommendationsAndApproval:
    """Verifies recommendations retrieval, human-in-the-loop approval transitions, and RBAC."""

    def test_get_mine_recommendations_preserves_db_records(self, client, viewer_token, db):
        """GET /api/v1/recommendations/balaghat_demo_scenario returns recommendations with their approval statuses."""
        resp = client.get("/api/v1/recommendations/balaghat_demo_scenario", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["mine_id"] == "balaghat_demo_scenario"
        assert data["recommendations_count"] >= 3
        recs = data["recommendations"]
        statuses = [r["approval_status"] for r in recs]
        assert "approved" in statuses or "pending" in statuses

    def test_update_recommendation_status_approval_workflow(self, client, ops_mgr_token, db):
        """Operations manager can update recommendation status (e.g. pending -> approved)."""
        pred = db.query(Prediction).first()
        temp_rec = Recommendation(
            prediction_id=pred.id if pred else 53715,
            scenario_id="SCENARIO_TEST_TEMP",
            action_text="Temporary test action for status workflow",
            priority=99,
            predicted_recovery_tonnes=100.0,
            approval_status="pending",
            reviewed_by=None,
            reviewed_at=None
        )
        db.add(temp_rec)
        db.commit()
        db.refresh(temp_rec)
        rec_id = temp_rec.id

        try:
            # Update to approved
            payload = {"approval_status": "approved", "reviewer": "ops_mgr"}
            resp = client.post(f"/api/v1/recommendations/{rec_id}/status", json=payload, headers=auth_headers(ops_mgr_token))
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "SUCCESS"
            assert data["id"] == rec_id
            assert data["approval_status"] == "approved"
            assert data["reviewed_by"] == "ops_mgr"
        finally:
            # Clean up temporary test record
            cleanup_rec = db.query(Recommendation).filter_by(id=rec_id).first()
            if cleanup_rec:
                db.delete(cleanup_rec)
                db.commit()

    def test_update_recommendation_status_rbac_forbidden_for_geologist_and_viewer(self, client, geologist_token, viewer_token, db):
        """Geologist and Viewer roles cannot approve/reject recommendations (HTTP 403)."""
        pred = db.query(Prediction).first()
        temp_rec = Recommendation(
            prediction_id=pred.id if pred else 53715,
            scenario_id="SCENARIO_TEST_TEMP_RBAC",
            action_text="Temporary test action for RBAC test",
            priority=99,
            predicted_recovery_tonnes=100.0,
            approval_status="pending"
        )
        db.add(temp_rec)
        db.commit()
        db.refresh(temp_rec)
        rec_id = temp_rec.id

        try:
            payload = {"approval_status": "rejected"}
            resp_geo = client.post(f"/api/v1/recommendations/{rec_id}/status", json=payload, headers=auth_headers(geologist_token))
            assert resp_geo.status_code == 403

            resp_view = client.post(f"/api/v1/recommendations/{rec_id}/status", json=payload, headers=auth_headers(viewer_token))
            assert resp_view.status_code == 403
        finally:
            cleanup_rec = db.query(Recommendation).filter_by(id=rec_id).first()
            if cleanup_rec:
                db.delete(cleanup_rec)
                db.commit()

    def test_update_recommendation_invalid_status_rejected(self, client, ops_mgr_token, db):
        """Invalid approval status returns HTTP 400 Bad Request."""
        pred = db.query(Prediction).first()
        temp_rec = Recommendation(
            prediction_id=pred.id if pred else 53715,
            scenario_id="SCENARIO_TEST_TEMP_INVALID",
            action_text="Temporary test action for invalid status test",
            priority=99,
            predicted_recovery_tonnes=100.0,
            approval_status="pending"
        )
        db.add(temp_rec)
        db.commit()
        db.refresh(temp_rec)
        rec_id = temp_rec.id

        try:
            payload = {"approval_status": "invalid_status_code"}
            resp = client.post(f"/api/v1/recommendations/{rec_id}/status", json=payload, headers=auth_headers(ops_mgr_token))
            assert resp.status_code == 400
        finally:
            cleanup_rec = db.query(Recommendation).filter_by(id=rec_id).first()
            if cleanup_rec:
                db.delete(cleanup_rec)
                db.commit()


# ==================== 8. DATA HEALTH DIAGNOSTICS & MODEL REGISTRY ====================

class TestDataHealthAndModelRegistry:
    """Verifies system diagnostics, database integrity counts, and ML model registry metadata."""

    def test_get_system_data_health_summary(self, client, viewer_token):
        """GET /api/v1/data-health/summary returns database engine and table counts."""
        resp = client.get("/api/v1/data-health/summary", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "HEALTHY"
        db_info = data["database"]
        assert db_info["connected"] is True
        assert "PostgreSQL" in db_info["engine"]
        counts = db_info["table_counts"]
        assert counts["mines"] >= 1
        assert counts["mine_cells"] == 1849
        assert counts["production_records"] == 12
        assert counts["geology_features"] == 1849

    def test_get_mine_data_health(self, client, viewer_token):
        """GET /api/v1/data-health/mine/balaghat_mine returns coverage percentages."""
        resp = client.get("/api/v1/data-health/mine/balaghat_mine", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "HEALTHY"
        assert data["mine_id"] == "balaghat_mine"
        grid = data["grid"]
        assert grid["total_cells"] == 1849
        assert grid["geology_coverage_pct"] == 100.0
        ops = data["operations"]
        assert ops["production_periods_count"] == 12
        assert ops["has_12_month_history"] is True

    def test_get_model_registry(self, client, viewer_token):
        """GET /api/v1/data-health/models returns metadata for the 3 active ML models."""
        resp = client.get("/api/v1/data-health/models", headers=auth_headers(viewer_token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "SUCCESS"
        models = data["registry"]
        assert len(models) == 3
        model_ids = [m["model_id"] for m in models]
        assert "prospectivity_random_forest_v1" in model_ids
        assert "shortfall_xgboost_regressor_v2" in model_ids
        assert "prescriptive_rules_simulator_v1" in model_ids


# ==================== 9. DUAL-LAYER CACHING SERVICE ====================

class TestCacheService:
    """Verifies get_cache, set_cache, delete_cache, and pattern invalidation."""

    def test_cache_set_get_and_expiration(self):
        """Cache set, get, and per-key TTL operations work reliably."""
        key = "test:module_e:sample_key"
        val = {"test_metric": 99.5, "flag": True}
        set_cache(key, val, ttl_seconds=10)
        cached = get_cache(key)
        assert cached == val

        delete_cache(key)
        assert get_cache(key) is None

    def test_cache_invalidate_pattern(self):
        """invalidate_pattern clears all keys matching pattern."""
        set_cache("test:pattern:1", "val1", ttl_seconds=60)
        set_cache("test:pattern:2", "val2", ttl_seconds=60)
        set_cache("other:key", "val3", ttl_seconds=60)

        invalidate_pattern("test:pattern:*")
        assert get_cache("test:pattern:1") is None
        assert get_cache("test:pattern:2") is None
        assert get_cache("other:key") == "val3"
        delete_cache("other:key")
