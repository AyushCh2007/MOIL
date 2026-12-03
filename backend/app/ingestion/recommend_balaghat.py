"""
SIH26009 — Balaghat Prescriptive Recommendations Ingestion & Seeding

Evaluates deterministic prescriptive rules and runs What-If scenario simulations
for Balaghat mine based on the latest persisted shortfall prediction.
Persists recommendations to PostgreSQL with idempotent overwrite semantics.
"""
import logging
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.services.scenario_simulator import get_recommendations_for_mine

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)


def evaluate_and_save_balaghat_recommendations(
    mine_id: str = "balaghat_mine",
    db: Session = None
) -> Dict[str, Any]:
    """
    Execute prescriptive recommendation pipeline for Balaghat mine.
    Evaluates rules and persists any generated recommendations idempotently.
    """
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        logger.info(f"Running prescriptive rules engine & What-If simulator for mine '{mine_id}'...")
        summary = get_recommendations_for_mine(db, mine_id)

        rec_count = summary.get("recommendations_count", 0)
        risk_tier = summary.get("risk_tier", "unknown")
        shortfall_pct = summary.get("shortfall_pct", 0.0)

        logger.info(
            f"Prescriptive evaluation completed: risk_tier='{risk_tier}', shortfall_pct={shortfall_pct}%, "
            f"status='{summary.get('status')}', recommendations_count={rec_count}"
        )

        if rec_count == 0:
            logger.info("✓ Data Honesty: Balaghat is operating at nominal risk (<5% shortfall). Zero corrective actions required.")
        else:
            for rec in summary.get("recommendations", []):
                logger.info(
                    f"  [Rank {rec['priority']}] {rec['scenario_id']}: {rec['action_text'][:60]}... | "
                    f"Recovery: {rec['predicted_recovery_tonnes']} t | Status: {rec['approval_status']}"
                )

        return summary
    finally:
        if close_session:
            db.close()


if __name__ == "__main__":
    evaluate_and_save_balaghat_recommendations()
