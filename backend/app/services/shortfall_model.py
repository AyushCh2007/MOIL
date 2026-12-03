"""
SIH26009 — Module C: Operations Engine — Production Forecast & Shortfall-Risk Engine

XGBoost regressor predicting monthly production tonnage and shortfall risk.
Includes feature extraction from operational records, strict chronological validation,
pure-function risk tiering, SHAP-based bottleneck attribution, and cold-start handling.
"""
import logging
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional, Any
from datetime import date, datetime, timezone
import numpy as np
import pandas as pd
import xgboost as xgb
import shap
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.models import (
    ProductionRecord, EquipmentRecord, BlastingRecord,
    Prediction, PredictionType
)

logger = logging.getLogger(__name__)

# Minimum historical periods required to train a valid forecast model (cold-start threshold)
MIN_HISTORY_PERIODS = 6

DEFAULT_FEATURE_COLS = [
    "planned_tonnes",
    "availability_pct",
    "downtime_hrs",
    "utilisation_pct",
    "delay_hrs",
    "is_monsoon",
    "effective_capacity",
    "lag1_actual_tonnes",
]

SHAP_CATEGORY_MAP = {
    "availability_pct": "equipment_downtime",
    "downtime_hrs": "equipment_downtime",
    "utilisation_pct": "equipment_downtime",
    "effective_capacity": "equipment_downtime",
    "delay_hrs": "blasting_delay",
    "is_monsoon": "seasonal_monsoon",
    "lag1_actual_tonnes": "operational_momentum",
    "planned_tonnes": "planned_target",
}


# ==================== RISK TIER FUNCTION ====================

def determine_risk_tier(shortfall_pct: float) -> str:
    """
    Pure function: determine shortfall risk tier based on percentage shortfall.

    Exact thresholds (Build Spec Section C.3):
      - LOW: shortfall < 5.0%
      - MEDIUM: 5.0% <= shortfall < 15.0%
      - HIGH: 15.0% <= shortfall < 30.0%
      - CRITICAL: shortfall >= 30.0%

    If actual/predicted production meets or exceeds planned (shortfall <= 0%),
    the risk tier is strictly 'low'.
    """
    if shortfall_pct < 5.0:
        return "low"
    elif shortfall_pct < 15.0:
        return "medium"
    elif shortfall_pct < 30.0:
        return "high"
    else:
        return "critical"


# ==================== CHRONOLOGICAL SPLIT ====================

def chronological_split(
    df: pd.DataFrame,
    test_ratio: float = 0.25,
    date_col: str = "period"
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Split a time-series DataFrame chronologically.
    Guarantees that every period in the test set is strictly later than every
    period in the train set: min(test_set) > max(train_set).
    """
    if df.empty:
        return df.copy(), df.copy()

    sorted_df = df.sort_values(by=date_col).reset_index(drop=True)
    n = len(sorted_df)
    n_test = max(1, int(n * test_ratio))
    n_train = n - n_test

    train_df = sorted_df.iloc[:n_train].copy().reset_index(drop=True)
    test_df = sorted_df.iloc[n_train:].copy().reset_index(drop=True)

    return train_df, test_df


# ==================== FEATURE EXTRACTION ====================

def build_operational_feature_matrix(db: Session, mine_id: str) -> pd.DataFrame:
    """
    Extract and assemble operational feature matrix for a mine.
    Merges ProductionRecord, EquipmentRecord, and BlastingRecord by period.
    Constructs capacity proxies, lag features, and monsoon seasonality indicators.

    Decision D-19: Environmental/satellite features are deferred pending GEE ingestion;
    operational features strictly use validated ground truth.
    """
    prods = db.query(ProductionRecord).filter_by(mine_id=mine_id).order_by(ProductionRecord.period).all()
    equips = db.query(EquipmentRecord).filter_by(mine_id=mine_id).order_by(EquipmentRecord.period).all()
    blasts = db.query(BlastingRecord).filter_by(mine_id=mine_id).order_by(BlastingRecord.period).all()

    if not prods:
        return pd.DataFrame(columns=[
            "period", "planned_tonnes", "actual_tonnes",
            "availability_pct", "downtime_hrs", "utilisation_pct",
            "delay_hrs", "month", "is_monsoon", "effective_capacity",
            "lag1_actual_tonnes"
        ])

    df_p = pd.DataFrame([{
        "period": p.period,
        "planned_tonnes": float(p.planned_tonnes),
        "actual_tonnes": float(p.actual_tonnes)
    } for p in prods])

    df_e = pd.DataFrame([{
        "period": e.period,
        "availability_pct": float(e.availability_pct),
        "downtime_hrs": float(e.downtime_hrs),
        "utilisation_pct": float(e.utilisation_pct)
    } for e in equips]) if equips else pd.DataFrame(columns=["period", "availability_pct", "downtime_hrs", "utilisation_pct"])

    df_b = pd.DataFrame([{
        "period": b.period,
        "delay_hrs": float(b.delay_hrs)
    } for b in blasts]) if blasts else pd.DataFrame(columns=["period", "delay_hrs"])

    # Merge datasets on period
    df = df_p.merge(df_e, on="period", how="left").merge(df_b, on="period", how="left")

    # Fill missing equipment/blasting if partial
    df["availability_pct"] = df["availability_pct"].fillna(90.0)
    df["downtime_hrs"] = df["downtime_hrs"].fillna(40.0)
    df["utilisation_pct"] = df["utilisation_pct"].fillna(85.0)
    df["delay_hrs"] = df["delay_hrs"].fillna(0.0)

    # Temporal & Seasonal features
    period_dt = pd.to_datetime(df["period"])
    df["month"] = period_dt.dt.month
    # Indian monsoon in Central India (MP / Maharashtra) spans June to September
    df["is_monsoon"] = df["month"].isin([6, 7, 8, 9]).astype(float)

    # Operational capacity proxy
    df["effective_capacity"] = (
        df["planned_tonnes"] * (df["availability_pct"] / 100.0) * (df["utilisation_pct"] / 100.0)
    )

    # Lag 1 actual production feature
    df["lag1_actual_tonnes"] = df["actual_tonnes"].shift(1).bfill()

    return df.sort_values(by="period").reset_index(drop=True)


# ==================== MODEL TRAINING & EVALUATION ====================

def train_forecast_model(
    train_df: pd.DataFrame,
    test_df: Optional[pd.DataFrame] = None,
    feature_cols: Optional[List[str]] = None,
    target_col: str = "actual_tonnes"
) -> Tuple[xgb.XGBRegressor, Dict[str, Any]]:
    """
    Train an XGBoost regressor for monthly production forecasting.
    Compares against a naive last-period baseline on test set and computes MAE/RMSE.

    Hyperparameters regularized for sample size stability (Decision D-20):
      - n_estimators: 20
      - max_depth: 2
      - learning_rate: 0.05
      - colsample_bynode: 0.8
      - subsample: 0.9
      - reg_alpha: 0.1
      - reg_lambda: 1.0
    """
    if feature_cols is None:
        feature_cols = DEFAULT_FEATURE_COLS

    X_train = train_df[feature_cols]
    y_train = train_df[target_col]

    model = xgb.XGBRegressor(
        n_estimators=20,
        max_depth=2,
        learning_rate=0.05,
        colsample_bynode=0.8,
        subsample=0.9,
        reg_alpha=0.1,
        reg_lambda=1.0,
        random_state=42
    )
    model.fit(X_train, y_train)

    metrics: Dict[str, Any] = {
        "train_samples": len(train_df),
        "test_samples": len(test_df) if test_df is not None else 0,
    }

    if test_df is not None and not test_df.empty:
        X_test = test_df[feature_cols]
        y_test = test_df[target_col]

        # XGBoost evaluation
        xgb_preds = model.predict(X_test)
        xgb_mae = float(mean_absolute_error(y_test, xgb_preds))
        xgb_rmse = float(np.sqrt(mean_squared_error(y_test, xgb_preds)))

        # Naive baseline evaluation: repeat prior period actual (lag1_actual_tonnes)
        naive_preds = test_df["lag1_actual_tonnes"].values
        naive_mae = float(mean_absolute_error(y_test, naive_preds))
        naive_rmse = float(np.sqrt(mean_squared_error(y_test, naive_preds)))

        # R2 score evaluation on test split
        y_test_var = float(np.var(y_test))
        r2 = float(r2_score(y_test, xgb_preds)) if y_test_var > 1e-6 and len(y_test) >= 2 else 0.0

        metrics.update({
            "xgb_mae": round(xgb_mae, 2),
            "xgb_rmse": round(xgb_rmse, 2),
            "r2_score": round(r2, 4),
            "naive_mae": round(naive_mae, 2),
            "naive_rmse": round(naive_rmse, 2),
            "mae_improvement": round(naive_mae - xgb_mae, 2),
            "rmse_improvement": round(naive_rmse - xgb_rmse, 2),
            "beats_baseline": bool(xgb_mae < naive_mae and xgb_rmse < naive_rmse)
        })

    return model, metrics


# ==================== DYNAMIC CONFIDENCE CALIBRATION ====================

def calculate_forecast_confidence(
    history_count: int,
    metrics: Dict[str, Any],
    max_cap: float = 0.85
) -> float:
    """
    Dynamically calculate forecast confidence from historical sample volume
    and out-of-sample validation fit quality metrics.

    Components:
      1. Volume Factor (weight: 0.40):
         Scales from 0.40 at MIN_HISTORY_PERIODS (6) to 1.0 at 24+ periods.
      2. Model Fit Quality Factor (weight: 0.60):
         Evaluates test-set R2 score, RMSE vs. naive persistence baseline, and baseline beat.
         - High R2 and beating naive baseline yields fit_factor approaching 1.0.
         - Low or negative R2 and failing baseline scales fit_factor down towards 0.1 - 0.3.
      3. Ceiling & Bounds:
         Result is scaled by max_cap (default 0.85 for provisional/synthetic operational data)
         and bounded to [0.05, max_cap].
    """
    if history_count < MIN_HISTORY_PERIODS:
        return 0.0

    # 1. Volume Factor (0.40 -> 1.0)
    vol_factor = min(1.0, 0.40 + max(0.0, (history_count - MIN_HISTORY_PERIODS) / 18.0) * 0.60)

    # 2. Fit Quality Factor
    fit_factor = 0.50
    if metrics and "xgb_rmse" in metrics:
        xgb_rmse = float(metrics.get("xgb_rmse", 1000.0))
        naive_rmse = float(metrics.get("naive_rmse", xgb_rmse))
        r2 = float(metrics.get("r2_score", 0.0))
        beats_baseline = bool(metrics.get("beats_baseline", False))

        # Clamp R2 to [-1.0, 1.0] and normalize
        r2_clamped = max(-1.0, min(1.0, r2))
        r2_score_norm = max(0.0, (r2_clamped + 0.5) / 1.5)

        # Ratio of XGBoost RMSE to Naive Baseline RMSE
        err_ratio = xgb_rmse / max(1.0, naive_rmse)
        ratio_norm = max(0.0, min(1.0, 1.2 - 0.7 * err_ratio))

        raw_fit = 0.60 * r2_score_norm + 0.40 * ratio_norm
        if beats_baseline:
            fit_factor = min(1.0, raw_fit * 1.1)
        else:
            fit_factor = max(0.1, raw_fit * 0.6)

    # 3. Composite confidence
    composite = (0.40 * vol_factor + 0.60 * fit_factor) * max_cap
    return round(float(max(0.05, min(max_cap, composite))), 2)


# ==================== SHAP CAUSE BREAKDOWN ====================

def explain_shortfall(
    model: xgb.XGBRegressor,
    feature_row: pd.DataFrame,
    feature_cols: Optional[List[str]] = None
) -> Dict[str, float]:
    """
    Compute SHAP-based root-cause breakdown for a given production period.
    Maps feature-level attributions into operational factor categories and
    normalizes output percentages to sum strictly to 100.0%.

    Output format matches Module D consumption contract:
      {
        "equipment_downtime": 55.20,
        "blasting_delay": 27.50,
        "seasonal_monsoon": 17.30
      }
    """
    if feature_cols is None:
        feature_cols = DEFAULT_FEATURE_COLS

    X_sample = feature_row[feature_cols].copy()
    explainer = shap.TreeExplainer(model)
    shap_vals = explainer.shap_values(X_sample)

    # If single row, extract 1D array
    if shap_vals.ndim == 2:
        row_shap = shap_vals[0]
    else:
        row_shap = shap_vals

    # Aggregate attribution per category
    category_weights: Dict[str, float] = {}
    for feat_name, shap_val in zip(feature_cols, row_shap):
        cat = SHAP_CATEGORY_MAP.get(feat_name, "other")
        # Use absolute SHAP attribution magnitude towards deviation
        category_weights[cat] = category_weights.get(cat, 0.0) + abs(float(shap_val))

    total_weight = sum(category_weights.values())
    if total_weight <= 1e-6:
        # Fallback equal distribution if zero attribution
        n_cats = len(category_weights)
        if n_cats == 0:
            return {"operational_factors": 100.0}
        base_pct = round(100.0 / n_cats, 2)
        return {k: base_pct for k in category_weights}

    # Normalize to exact 100.0%
    normalized: Dict[str, float] = {}
    for k, v in category_weights.items():
        normalized[k] = round((v / total_weight) * 100.0, 2)

    # Ensure exact 100.00% sum after rounding
    current_sum = sum(normalized.values())
    diff = round(100.0 - current_sum, 2)
    if diff != 0.0:
        # Adjust the largest category
        max_cat = max(normalized, key=normalized.get)
        normalized[max_cat] = round(normalized[max_cat] + diff, 2)

    return normalized


# ==================== END-TO-END FORECASTING PIPELINE ====================

def forecast_mine_production(
    db: Session,
    mine_id: str,
    target_period: Optional[date] = None
) -> Dict[str, Any]:
    """
    Execute end-to-end production forecast and shortfall diagnosis for a mine.
    Includes cold-start honesty checks, chronological training, risk classification,
    and SHAP cause attribution.
    """
    df = build_operational_feature_matrix(db, mine_id)
    history_count = len(df)

    # Cold-start guard (Evidence Honesty Discipline)
    if history_count < MIN_HISTORY_PERIODS:
        logger.warning(
            f"Mine '{mine_id}' has {history_count} periods (< {MIN_HISTORY_PERIODS} required). "
            f"Flagging as cold-start / low confidence."
        )
        last_planned = float(df["planned_tonnes"].iloc[-1]) if history_count > 0 else 10000.0
        last_actual = float(df["actual_tonnes"].iloc[-1]) if history_count > 0 else 10000.0

        return {
            "mine_id": mine_id,
            "target_period": str(target_period or (df["period"].iloc[-1] if history_count > 0 else date.today())),
            "model_version": "xgb_v1_provisional",
            "is_cold_start": True,
            "evidence_flag": "INSUFFICIENT_HISTORY",
            "confidence": 0.0,
            "planned_tonnes": last_planned,
            "predicted_tonnes": last_actual,
            "shortfall_tonnes": 0.0,
            "shortfall_pct": 0.0,
            "risk_tier": "low",
            "cause_breakdown": {},
            "history_periods_count": history_count,
            "minimum_history_required": MIN_HISTORY_PERIODS,
            "metrics": {},
            "forecasted_at": datetime.now(timezone.utc).isoformat(),
        }

    # Chronological validation split (evaluating model generalization)
    train_df, test_df = chronological_split(df, test_ratio=0.25)
    model, metrics = train_forecast_model(train_df, test_df)

    # Determine target period observation
    if target_period is not None:
        target_rows = df[df["period"] == target_period]
        if not target_rows.empty:
            target_row = target_rows.iloc[-1:]
        else:
            # Extrapolate for upcoming target period from latest record
            latest_row = df.iloc[-1:].copy()
            latest_row["period"] = target_period
            latest_row["month"] = target_period.month
            latest_row["is_monsoon"] = float(target_period.month in [6, 7, 8, 9])
            latest_row["lag1_actual_tonnes"] = df["actual_tonnes"].iloc[-1]
            target_row = latest_row
    else:
        # Default to latest period
        target_row = df.iloc[-1:]
        target_period = target_row["period"].values[0]

    # Model inference
    pred_tonnes = float(model.predict(target_row[DEFAULT_FEATURE_COLS])[0])
    planned_tonnes = float(target_row["planned_tonnes"].values[0])

    # Shortfall calculations
    shortfall_tonnes = max(0.0, planned_tonnes - pred_tonnes)
    shortfall_pct = max(0.0, ((planned_tonnes - pred_tonnes) / planned_tonnes) * 100.0) if planned_tonnes > 0 else 0.0

    # Risk Tier classification
    risk_tier = determine_risk_tier(shortfall_pct)

    # SHAP cause attribution
    cause_breakdown = explain_shortfall(model, target_row, DEFAULT_FEATURE_COLS)

    # Dynamic Confidence Calibration based on sample size and out-of-sample fit metrics
    confidence = calculate_forecast_confidence(history_count, metrics, max_cap=0.85)

    return {
        "mine_id": mine_id,
        "target_period": str(target_period),
        "model_version": "xgb_v1_provisional",
        "is_cold_start": False,
        "evidence_flag": "OK",
        "confidence": confidence,
        "planned_tonnes": round(planned_tonnes, 2),
        "predicted_tonnes": round(pred_tonnes, 2),
        "shortfall_tonnes": round(shortfall_tonnes, 2),
        "shortfall_pct": round(shortfall_pct, 2),
        "risk_tier": risk_tier,
        "cause_breakdown": cause_breakdown,
        "history_periods_count": history_count,
        "minimum_history_required": MIN_HISTORY_PERIODS,
        "metrics": metrics,
        "forecasted_at": datetime.now(timezone.utc).isoformat(),
    }


# ==================== DATABASE PERSISTENCE ====================

def save_shortfall_prediction(
    db: Session,
    forecast_result: Dict[str, Any],
    overwrite: bool = True
) -> Prediction:
    """
    Persist shortfall forecast result to PostgreSQL predictions table.
    Guarantees raw string 'shortfall' (lowercase VARCHAR) and timezone-aware timestamps.
    Idempotent with clean overwrite semantics.
    """
    mine_id = forecast_result["mine_id"]

    if overwrite:
        db.execute(text(
            "DELETE FROM predictions WHERE mine_id = :mid AND prediction_type = 'shortfall'"
        ), {"mid": mine_id})
        db.commit()

    evidence_payload = {
        "planned_tonnes": forecast_result["planned_tonnes"],
        "predicted_tonnes": forecast_result["predicted_tonnes"],
        "shortfall_tonnes": forecast_result["shortfall_tonnes"],
        "shortfall_pct": forecast_result["shortfall_pct"],
        "risk_tier": forecast_result["risk_tier"],
        "cause_breakdown": forecast_result["cause_breakdown"],
        "target_period": forecast_result["target_period"],
        "is_cold_start": forecast_result["is_cold_start"],
        "evidence_flag": forecast_result["evidence_flag"],
        "history_periods_count": forecast_result["history_periods_count"],
        "metrics": forecast_result.get("metrics", {})
    }

    pred = Prediction(
        mine_id=mine_id,
        cell_id=None,
        spatial_unit=mine_id,
        prediction_type="shortfall",  # Lowercase literal string
        score=forecast_result["shortfall_pct"],
        confidence=forecast_result["confidence"],
        model_version=forecast_result["model_version"],
        evidence=evidence_payload,
        timestamp=datetime.now(timezone.utc)
    )

    db.add(pred)
    db.commit()
    db.refresh(pred)
    return pred


# ==================== OUTPUT CONTRACT FOR API ====================

def get_shortfall_forecast_summary(db: Session, mine_id: str) -> Dict[str, Any]:
    """
    Retrieve or compute production shortfall forecast contract for a mine.
    Structures payload for GET /api/v1/production/forecast/{mine_id}.
    """
    # Check if existing prediction exists
    existing = db.query(Prediction).filter_by(
        mine_id=mine_id,
        prediction_type="shortfall"
    ).order_by(Prediction.timestamp.desc()).first()

    if existing and existing.evidence:
        ev = existing.evidence
        return {
            "mine_id": mine_id,
            "target_period": ev.get("target_period"),
            "model_version": existing.model_version,
            "is_cold_start": ev.get("is_cold_start", False),
            "evidence_flag": ev.get("evidence_flag", "OK"),
            "confidence": existing.confidence,
            "planned_tonnes": ev.get("planned_tonnes", 0.0),
            "predicted_tonnes": ev.get("predicted_tonnes", 0.0),
            "shortfall_tonnes": ev.get("shortfall_tonnes", 0.0),
            "shortfall_pct": existing.score,
            "risk_tier": ev.get("risk_tier", "low"),
            "cause_breakdown": ev.get("cause_breakdown", {}),
            "forecasted_at": existing.timestamp.isoformat(),
        }

    # Otherwise generate on the fly
    return forecast_mine_production(db, mine_id)
