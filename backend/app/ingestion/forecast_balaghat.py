"""
SIH26009 — Forecast Balaghat Production & Shortfall Risk (Module C Pipeline Step)
Trains XGBoost forecasting model on Balaghat operational records, computes SHAP cause attribution,
and persists shortfall prediction.
Run: python -m app.ingestion.forecast_balaghat
"""
import logging
from typing import Optional
from app.db.session import engine, SessionLocal
from app.services.shortfall_model import forecast_mine_production, save_shortfall_prediction
from app.db.models import Prediction

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)


def score_and_save_balaghat_forecast(overwrite: bool = True) -> Optional[Prediction]:
    """Forecast Balaghat production shortfall and persist prediction."""
    logger.info("=" * 70)
    logger.info("Forecasting Balaghat Production & Shortfall Risk (Module C)")
    logger.info("=" * 70)

    if engine is None or SessionLocal is None:
        logger.error("Database not initialized")
        return None

    db = SessionLocal()
    try:
        # Check existing shortfall predictions
        existing = db.query(Prediction).filter_by(
            mine_id="balaghat_mine",
            prediction_type="shortfall"
        ).count()

        if existing > 0 and not overwrite:
            logger.info(f"Found {existing} existing shortfall prediction(s) for balaghat_mine and overwrite=False. Skipping.")
            return db.query(Prediction).filter_by(
                mine_id="balaghat_mine",
                prediction_type="shortfall"
            ).first()

        logger.info("Running forecast pipeline on Balaghat operational history...")
        forecast_result = forecast_mine_production(db, "balaghat_mine")

        logger.info(f"Forecast summary for {forecast_result['mine_id']} ({forecast_result['target_period']}):")
        logger.info(f"  Planned:   {forecast_result['planned_tonnes']:,.2f} tonnes")
        logger.info(f"  Predicted: {forecast_result['predicted_tonnes']:,.2f} tonnes")
        logger.info(f"  Shortfall: {forecast_result['shortfall_tonnes']:,.2f} tonnes ({forecast_result['shortfall_pct']:.2f}%)")
        logger.info(f"  Risk Tier: {forecast_result['risk_tier'].upper()}")
        logger.info(f"  Causes:    {forecast_result['cause_breakdown']}")

        if forecast_result.get("metrics"):
            m = forecast_result["metrics"]
            logger.info(f"Validation Metrics (Test Set n={m.get('test_samples', 0)}):")
            logger.info(f"  XGBoost MAE: {m.get('xgb_mae')} | Baseline MAE: {m.get('naive_mae')} (Δ {m.get('mae_improvement')})")
            logger.info(f"  XGBoost RMSE: {m.get('xgb_rmse')} | Baseline RMSE: {m.get('naive_rmse')} (Δ {m.get('rmse_improvement')})")
            logger.info(f"  Beats Baseline: {m.get('beats_baseline')}")

        pred = save_shortfall_prediction(db, forecast_result, overwrite=overwrite)
        logger.info(f"✓ Saved shortfall prediction (ID: {pred.id}) to database")
        logger.info("=" * 70)
        return pred
    except Exception as e:
        logger.error(f"Forecasting failed: {e}", exc_info=True)
        db.rollback()
        return None
    finally:
        db.close()


if __name__ == "__main__":
    result = score_and_save_balaghat_forecast()
    exit(0 if result is not None else 1)
