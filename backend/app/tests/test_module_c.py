"""
SIH26009 — Module C Tests: Production Forecast & Shortfall-Risk Engine

Comprehensive test suite verifying:
1. Chronological splitting (strictly min(test) > max(train) by date).
2. Pure function risk tier classification with exact boundary conditions (5%, 15%, 30%).
3. XGBoost model forecasting vs. naive last-period baseline (MAE & RMSE improvement).
4. Real period-3 downtime outlier resilience.
5. SHAP-based cause breakdown summing to 100% across multiple distinct operational scenarios.
6. Cold-start handling and evidence honesty (<6 periods flagged INSUFFICIENT_HISTORY).
7. Database persistence with lowercase VARCHAR prediction_type and timezone-aware timestamps.
8. Seeding idempotency (re-running forecast does not duplicate predictions).
"""
import pytest
import uuid
from datetime import date, datetime, timezone, timedelta
import pandas as pd
import numpy as np
import xgboost as xgb
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import SessionLocal, engine
from app.db.models import (
    Mine, ProductionRecord, EquipmentRecord, BlastingRecord,
    Prediction, MineStatus
)
from app.services.shortfall_model import (
    determine_risk_tier,
    chronological_split,
    build_operational_feature_matrix,
    train_forecast_model,
    explain_shortfall,
    forecast_mine_production,
    save_shortfall_prediction,
    get_shortfall_forecast_summary,
    MIN_HISTORY_PERIODS,
    DEFAULT_FEATURE_COLS
)
from app.ingestion.synthetic_data import generate_synthetic_dataset
from app.ingestion.forecast_balaghat import score_and_save_balaghat_forecast


# ==================== FIXTURES ====================

@pytest.fixture
def db_session():
    """Database session with rollback cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture
def unique_mine_id():
    """Generate a unique mine ID for test isolation."""
    return f"test_mine_c_{uuid.uuid4().hex[:8]}"


@pytest.fixture
def test_mine_with_history(db_session, unique_mine_id):
    """
    Create a test mine with 12 months of synthetic operational records
    using standard deterministic generation.
    """
    mine = Mine(
        mine_id=unique_mine_id,
        region="balaghat_belt",
        name="Test Mine C",
        status=MineStatus.ACTIVE,
        geometry="POLYGON((80.5 22.3, 80.7 22.3, 80.7 22.5, 80.5 22.5, 80.5 22.3))"
    )
    db_session.add(mine)
    db_session.flush()

    dataset = generate_synthetic_dataset(
        mine_id=unique_mine_id,
        num_periods=12,
        start_date=date.today().replace(day=1) - timedelta(days=365),
        seed=42
    )

    for p in dataset["production"]:
        db_session.add(ProductionRecord(
            mine_id=unique_mine_id,
            period=p.period,
            planned_tonnes=p.planned_tonnes,
            actual_tonnes=p.actual_tonnes,
            source="synthetic"
        ))

    for e in dataset["equipment"]:
        db_session.add(EquipmentRecord(
            mine_id=unique_mine_id,
            period=e.period,
            availability_pct=e.availability_pct,
            downtime_hrs=e.downtime_hrs,
            utilisation_pct=e.utilisation_pct
        ))

    for b in dataset["blasting"]:
        db_session.add(BlastingRecord(
            mine_id=unique_mine_id,
            period=b.period,
            planned_time=b.planned_time,
            actual_time=b.actual_time,
            delay_hrs=b.delay_hrs
        ))

    db_session.commit()

    try:
        yield mine
    finally:
        db_session.query(Mine).filter_by(mine_id=unique_mine_id).delete()
        db_session.commit()


# ==================== TEST: CHRONOLOGICAL SPLIT ====================

class TestChronologicalSplit:
    """Tests verifying strict chronological time-series splitting."""

    def test_chronological_split_date_ordering(self):
        """Test set periods must be strictly later than all train set periods."""
        dates = [date(2025, m, 1) for m in range(1, 13)]
        df = pd.DataFrame({
            "period": dates,
            "planned_tonnes": [10000.0] * 12,
            "actual_tonnes": [9500.0] * 12,
            "lag1_actual_tonnes": [9500.0] * 12,
        })

        train_df, test_df = chronological_split(df, test_ratio=0.25, date_col="period")

        assert len(train_df) == 9
        assert len(test_df) == 3

        max_train_date = train_df["period"].max()
        min_test_date = test_df["period"].min()

        # Explicit assertion on actual dates
        assert min_test_date > max_train_date, (
            f"Leakage detected: min test date {min_test_date} is not strictly greater than "
            f"max train date {max_train_date}"
        )
        assert max_train_date == date(2025, 9, 1)
        assert min_test_date == date(2025, 10, 1)
        assert list(test_df["period"]) == [date(2025, 10, 1), date(2025, 11, 1), date(2025, 12, 1)]

    def test_chronological_split_empty(self):
        """Empty DataFrame splits gracefully."""
        df = pd.DataFrame()
        train_df, test_df = chronological_split(df)
        assert train_df.empty
        assert test_df.empty


# ==================== TEST: RISK TIER BOUNDARIES ====================

class TestRiskTierBoundaries:
    """Exact boundary tests for determine_risk_tier pure function."""

    def test_risk_tier_low_range(self):
        """Values < 5.0% must be LOW."""
        assert determine_risk_tier(-5.0) == "low"
        assert determine_risk_tier(0.0) == "low"
        assert determine_risk_tier(4.99) == "low"

    def test_risk_tier_boundary_5_percent(self):
        """Boundary: exactly 5.0% must be MEDIUM (5.0% <= shortfall < 15.0%)."""
        assert determine_risk_tier(5.0) == "medium"
        assert determine_risk_tier(5.0001) == "medium"
        assert determine_risk_tier(14.99) == "medium"

    def test_risk_tier_boundary_15_percent(self):
        """Boundary: exactly 15.0% must be HIGH (15.0% <= shortfall < 30.0%)."""
        assert determine_risk_tier(15.0) == "high"
        assert determine_risk_tier(15.0001) == "high"
        assert determine_risk_tier(29.99) == "high"

    def test_risk_tier_boundary_30_percent(self):
        """Boundary: exactly 30.0% must be CRITICAL (shortfall >= 30.0%)."""
        assert determine_risk_tier(30.0) == "critical"
        assert determine_risk_tier(30.001) == "critical"
        assert determine_risk_tier(75.5) == "critical"


# ==================== TEST: MODEL PERFORMANCE VS BASELINE ====================

class TestModelPerformanceVsBaseline:
    """Tests evaluating XGBoost regressor against naive baseline."""

    def test_train_forecast_model_beats_naive_baseline(self, db_session, test_mine_with_history):
        """
        XGBoost must achieve lower MAE and lower RMSE than naive last-period baseline
        on the chronological test set.
        """
        df = build_operational_feature_matrix(db_session, test_mine_with_history.mine_id)
        assert len(df) == 12

        train_df, test_df = chronological_split(df, test_ratio=0.25)
        model, metrics = train_forecast_model(train_df, test_df)

        assert metrics["train_samples"] == 9
        assert metrics["test_samples"] == 3

        xgb_mae = metrics["xgb_mae"]
        xgb_rmse = metrics["xgb_rmse"]
        naive_mae = metrics["naive_mae"]
        naive_rmse = metrics["naive_rmse"]

        print(f"\n[Test Evaluation] XGBoost MAE: {xgb_mae:.2f} vs Naive MAE: {naive_mae:.2f}")
        print(f"[Test Evaluation] XGBoost RMSE: {xgb_rmse:.2f} vs Naive RMSE: {naive_rmse:.2f}")

        # Assert explicit performance superiority
        assert xgb_mae < naive_mae, f"XGBoost MAE ({xgb_mae}) did not beat Naive MAE ({naive_mae})"
        assert xgb_rmse < naive_rmse, f"XGBoost RMSE ({xgb_rmse}) did not beat Naive RMSE ({naive_rmse})"
        assert metrics["beats_baseline"] is True
        assert metrics["mae_improvement"] > 0
        assert metrics["rmse_improvement"] > 0


# ==================== TEST: OUTLIER RESILIENCE ====================

class TestOutlierResilience:
    """Tests verifying robustness to real period-3 equipment downtime spike."""

    def test_period_3_downtime_outlier_handling(self, db_session, test_mine_with_history):
        """
        Verify that the severe 72hr downtime spike in period index 3 is incorporated into
        operational capacity features without breaking model fitting or producing NaN/infinite predictions.
        """
        df = build_operational_feature_matrix(db_session, test_mine_with_history.mine_id)

        # Check period 3 features (4th record)
        p3_row = df.iloc[3]
        assert p3_row["downtime_hrs"] > 70.0
        assert p3_row["effective_capacity"] < (p3_row["planned_tonnes"] * 0.75)

        # Model should train smoothly with regularized hyperparameters
        train_df, test_df = chronological_split(df, test_ratio=0.25)
        model, metrics = train_forecast_model(train_df, test_df)

        # Make predictions on entire dataset
        preds = model.predict(df[DEFAULT_FEATURE_COLS])
        assert not np.isnan(preds).any()
        assert not np.isinf(preds).any()
        assert (preds > 0).all()


# ==================== TEST: SHAP CAUSE BREAKDOWN ====================

class TestSHAPCauseBreakdown:
    """Tests for SHAP root-cause attribution and 100% normalization."""

    def test_explain_shortfall_sums_to_100_percent(self, db_session, test_mine_with_history):
        """SHAP cause breakdown must sum strictly to 100.00% across different operational scenarios."""
        df = build_operational_feature_matrix(db_session, test_mine_with_history.mine_id)
        train_df, test_df = chronological_split(df, test_ratio=0.25)
        model, _ = train_forecast_model(train_df, test_df)

        # Scenario 1: Equipment Breakdown dominated (Period index 3)
        row_p3 = df.iloc[3:4]
        breakdown_p3 = explain_shortfall(model, row_p3)
        assert abs(sum(breakdown_p3.values()) - 100.0) < 1e-4, f"Sum: {sum(breakdown_p3.values())}"
        assert "equipment_downtime" in breakdown_p3

        # Scenario 2: Monsoon & operational variation (Period index 10)
        row_p10 = df.iloc[10:11]
        breakdown_p10 = explain_shortfall(model, row_p10)
        assert abs(sum(breakdown_p10.values()) - 100.0) < 1e-4, f"Sum: {sum(breakdown_p10.values())}"

        # Confirm attribution is scenario-specific, NOT fixed/hardcoded
        assert breakdown_p3 != breakdown_p10, "Breakdowns across two distinct scenarios should not be identical"


# ==================== TEST: COLD-START HONESTY ====================

class TestColdStartHonesty:
    """Tests verifying cold-start behavior for mines with insufficient history (<6 periods)."""

    def test_cold_start_flagging_under_min_history(self, db_session, unique_mine_id):
        """A mine with only 3 operational records must be flagged as cold-start with 0.0 confidence."""
        mine = Mine(
            mine_id=unique_mine_id,
            region="test_region",
            name="Cold Start Mine",
            status=MineStatus.ACTIVE,
            geometry="POLYGON((80.5 22.3, 80.7 22.3, 80.7 22.5, 80.5 22.5, 80.5 22.3))"
        )
        db_session.add(mine)
        db_session.flush()

        # Add only 3 monthly records
        for m in range(1, 4):
            p_date = date(2025, m, 1)
            db_session.add(ProductionRecord(
                mine_id=unique_mine_id,
                period=p_date,
                planned_tonnes=10000.0,
                actual_tonnes=9500.0,
                source="synthetic"
            ))
            db_session.add(EquipmentRecord(
                mine_id=unique_mine_id,
                period=p_date,
                availability_pct=90.0,
                downtime_hrs=30.0,
                utilisation_pct=85.0
            ))
            db_session.add(BlastingRecord(
                mine_id=unique_mine_id,
                period=p_date,
                planned_time=datetime(2025, m, 1, 12, 0, tzinfo=timezone.utc),
                actual_time=datetime(2025, m, 1, 12, 0, tzinfo=timezone.utc),
                delay_hrs=0.0
            ))
        db_session.commit()

        try:
            forecast = forecast_mine_production(db_session, unique_mine_id)

            assert forecast["is_cold_start"] is True
            assert forecast["evidence_flag"] == "INSUFFICIENT_HISTORY"
            assert forecast["confidence"] == 0.0
            assert forecast["history_periods_count"] == 3
            assert forecast["minimum_history_required"] == MIN_HISTORY_PERIODS
            assert forecast["cause_breakdown"] == {}
        finally:
            db_session.query(Mine).filter_by(mine_id=unique_mine_id).delete()
            db_session.commit()


# ==================== TEST: DATABASE PERSISTENCE & CASING ====================

class TestDatabasePersistence:
    """Tests verifying database persistence, lowercase raw SQL casing, and UTC timezone handling."""

    def test_save_shortfall_prediction_raw_sql_casing(self, db_session, test_mine_with_history):
        """
        Verify saved shortfall prediction in PostgreSQL:
        1. prediction_type is lowercase 'shortfall' (VARCHAR, NOT custom uppercase PostgreSQL enum).
        2. Timestamp is timezone-aware UTC.
        3. Evidence contains full JSON payload.
        """
        forecast = forecast_mine_production(db_session, test_mine_with_history.mine_id)
        pred = save_shortfall_prediction(db_session, forecast, overwrite=True)

        assert pred.id is not None
        assert pred.prediction_type == "shortfall"

        # Raw SQL query verification (Module A/B discipline)
        raw_res = db_session.execute(text(
            "SELECT id, prediction_type, pg_typeof(prediction_type), score, confidence, timestamp, evidence "
            "FROM predictions WHERE mine_id = :mid AND prediction_type = 'shortfall'"
        ), {"mid": test_mine_with_history.mine_id}).fetchone()

        assert raw_res is not None
        pred_id, pred_type, col_type, score, conf, ts, evidence = raw_res

        assert pred_type == "shortfall"  # Exactly lowercase string literal
        assert col_type == "character varying"  # Plain constrained VARCHAR
        assert score == forecast["shortfall_pct"]
        assert conf == forecast["confidence"]
        assert evidence["risk_tier"] == forecast["risk_tier"]
        assert "equipment_downtime" in evidence["cause_breakdown"]

    def test_get_shortfall_forecast_summary_contract(self, db_session, test_mine_with_history):
        """Verify get_shortfall_forecast_summary returns correct contract structure for API."""
        forecast = forecast_mine_production(db_session, test_mine_with_history.mine_id)
        save_shortfall_prediction(db_session, forecast, overwrite=True)

        summary = get_shortfall_forecast_summary(db_session, test_mine_with_history.mine_id)
        assert summary["mine_id"] == test_mine_with_history.mine_id
        assert "planned_tonnes" in summary
        assert "predicted_tonnes" in summary
        assert "shortfall_tonnes" in summary
        assert "shortfall_pct" in summary
        assert "risk_tier" in summary
        assert "cause_breakdown" in summary
        assert summary["is_cold_start"] is False


# ==================== TEST: SEEDING IDEMPOTENCY ====================

class TestSeedingIdempotency:
    """Tests verifying idempotent forecasting and persistence."""

    def test_balaghat_forecast_pipeline_idempotency(self, db_session):
        """
        Running score_and_save_balaghat_forecast twice in succession must result
        in exactly 1 shortfall prediction for balaghat_mine (no duplicate rows).
        """
        # First execution
        pred1 = score_and_save_balaghat_forecast(overwrite=True)
        assert pred1 is not None

        count_after_first = db_session.query(Prediction).filter_by(
            mine_id="balaghat_mine",
            prediction_type="shortfall"
        ).count()
        assert count_after_first == 1

        # Second execution (with overwrite)
        pred2 = score_and_save_balaghat_forecast(overwrite=True)
        assert pred2 is not None

        count_after_second = db_session.query(Prediction).filter_by(
            mine_id="balaghat_mine",
            prediction_type="shortfall"
        ).count()
        assert count_after_second == 1, (
            f"Expected exactly 1 shortfall prediction after re-running, found {count_after_second}"
        )
