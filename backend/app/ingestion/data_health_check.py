"""
SIH26009 — Data Health Check
Verify database state: table row counts, source breakdown, data quality.
"""
import logging
from sqlalchemy import text
from app.db.session import engine, SessionLocal

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def run_health_check():
    """Run comprehensive data health check."""
    logger.info("=" * 70)
    logger.info("DATA HEALTH CHECK")
    logger.info("=" * 70)

    if engine is None or SessionLocal is None:
        logger.error("Database not initialized")
        return False

    db = SessionLocal()
    try:
        # Table row counts
        tables = [
            "mines",
            "mine_cells",
            "satellite_features",
            "production_records",
            "equipment_records",
            "blasting_records",
            "boreholes",
            "geology_features",
            "predictions",
            "recommendations"
        ]

        logger.info("\n[TABLE ROW COUNTS]")
        for table in tables:
            result = db.execute(text(f"SELECT COUNT(*) FROM {table}"))
            count = result.scalar()
            logger.info(f"  {table:.<40} {count:>6} rows")

        # Source breakdown (production_records only has source column)
        logger.info("\n[SOURCE BREAKDOWN - production_records]")
        result = db.execute(text("SELECT source, COUNT(*) as cnt FROM production_records GROUP BY source ORDER BY source"))
        rows = result.fetchall()
        for source, cnt in rows:
            logger.info(f"  {source:.<40} {cnt:>6} rows")

        # Prediction type breakdown (predictions table)
        logger.info("\n[PREDICTION TYPE BREAKDOWN - predictions]")
        result = db.execute(text("SELECT prediction_type, COUNT(*) as cnt FROM predictions GROUP BY prediction_type ORDER BY prediction_type"))
        rows = result.fetchall()
        if not rows:
            logger.info("  (0 rows)")
        for ptype, cnt in rows:
            logger.info(f"  {ptype:.<40} {cnt:>6} rows")

        # Balaghat-specific breakdown
        logger.info("\n[BALAGHAT MINE BREAKDOWN]")
        result = db.execute(text("""
            SELECT
                'mines' as table_name, COUNT(*) as cnt
            FROM mines WHERE mine_id='balaghat_mine'
            UNION ALL
            SELECT 'mine_cells', COUNT(*) FROM mine_cells WHERE mine_id='balaghat_mine'
            UNION ALL
            SELECT 'production_records', COUNT(*) FROM production_records WHERE mine_id='balaghat_mine'
            UNION ALL
            SELECT 'equipment_records', COUNT(*) FROM equipment_records WHERE mine_id='balaghat_mine'
            UNION ALL
            SELECT 'blasting_records', COUNT(*) FROM blasting_records WHERE mine_id='balaghat_mine'
            UNION ALL
            SELECT 'geology_features', COUNT(*) FROM geology_features gf JOIN mine_cells mc ON gf.cell_id = mc.cell_id WHERE mc.mine_id='balaghat_mine'
            UNION ALL
            SELECT 'boreholes', COUNT(*) FROM boreholes bh JOIN mine_cells mc ON bh.cell_id = mc.cell_id WHERE mc.mine_id='balaghat_mine'
        """))
        rows = result.fetchall()
        for table_name, cnt in rows:
            logger.info(f"  {table_name:.<40} {cnt:>6} rows")

        # Production source breakdown for Balaghat
        logger.info("\n[BALAGHAT PRODUCTION SOURCES]")
        result = db.execute(text("""
            SELECT source, COUNT(*) as cnt
            FROM production_records
            WHERE mine_id='balaghat_mine'
            GROUP BY source
            ORDER BY source
        """))
        rows = result.fetchall()
        for source, cnt in rows:
            logger.info(f"  {source:.<40} {cnt:>6} rows")

        logger.info("\n" + "=" * 70)
        logger.info("✓ Health check complete")
        logger.info("=" * 70)
        return True

    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return False
    finally:
        db.close()


if __name__ == "__main__":
    success = run_health_check()
    exit(0 if success else 1)
