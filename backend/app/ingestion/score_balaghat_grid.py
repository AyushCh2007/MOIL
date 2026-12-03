"""
SIH26009 — Score Balaghat Grid Script (Module B Pipeline Step)
Scores all Balaghat grid cells using ProspectivityScorer and persists baseline predictions.
Run: python -m app.ingestion.score_balaghat_grid
"""
import logging
from app.db.session import engine, SessionLocal
from app.services.prospectivity_scorer import ProspectivityScorer
from app.db.models import Prediction

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)


def score_and_save_balaghat_predictions(overwrite: bool = True):
    """Score all Balaghat cells and persist predictions."""
    logger.info("=" * 70)
    logger.info("Scoring Balaghat Grid (Module B Exploration Engine)")
    logger.info("=" * 70)

    if engine is None or SessionLocal is None:
        logger.error("Database not initialized")
        return False

    db = SessionLocal()
    try:
        # Check existing predictions
        existing = db.query(Prediction).filter_by(mine_id="balaghat_mine").count()
        if existing > 0:
            if not overwrite:
                logger.info(f"Found {existing} existing predictions for balaghat_mine and overwrite=False. Skipping.")
                return True
            logger.info(f"Found {existing} existing predictions for balaghat_mine. Overwriting...")
            db.query(Prediction).filter_by(mine_id="balaghat_mine").delete()
            db.commit()

        scorer = ProspectivityScorer()
        scores = scorer.score_mine_grid(db, "balaghat_mine", save_predictions=True)
        logger.info(f"✓ Scored and persisted {len(scores)} predictions for balaghat_mine")
        logger.info("=" * 70)
        return True
    except Exception as e:
        logger.error(f"Scoring failed: {e}", exc_info=True)
        db.rollback()
        return False
    finally:
        db.close()


if __name__ == "__main__":
    success = score_and_save_balaghat_predictions()
    exit(0 if success else 1)
