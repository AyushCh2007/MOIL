"""
SIH26009 — Balaghat Seeding Script
Populates the database with Balaghat mine, grid cells, and synthetic data.
Run after database tables are created: python -m app.ingestion.seed_balaghat
"""
import logging
from datetime import date, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db.session import engine, SessionLocal, init_db
from app.db.models import Mine, MineCell, ProductionRecord, EquipmentRecord, BlastingRecord
from app.ingestion.region_registry import generate_balaghat_grid, BALAGHAT
from app.ingestion.synthetic_data import generate_synthetic_dataset
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def clean_balaghat_data(db: Session):
    """Remove existing Balaghat mine and all cascading data to ensure idempotency."""
    logger.info("Cleaning existing Balaghat data if present...")
    # Deleting the mine cascades to mine_cells, production_records, equipment_records,
    # blasting_records, predictions, and geology_features.
    db.execute(text("DELETE FROM mines WHERE mine_id = 'balaghat_mine'"))
    db.commit()
    logger.info("✓ Existing Balaghat data cleaned.")


def seed_balaghat_mine(db: Session, overwrite: bool = True):
    """Create the Balaghat mine record."""
    logger.info("Seeding Balaghat mine...")

    existing = db.query(Mine).filter_by(mine_id="balaghat_mine").first()
    if existing:
        if not overwrite:
            logger.info("Balaghat mine already exists and overwrite=False. Skipping.")
            return
        clean_balaghat_data(db)

    # Create a simple polygon geometry for the mine boundary (approximate Balaghat bounds)
    mine_bounds = BALAGHAT.bounds
    # WKT format: POLYGON((lon lat, lon lat, ...))
    wkt_geom = f"POLYGON(({mine_bounds[2]} {mine_bounds[0]}, {mine_bounds[3]} {mine_bounds[0]}, {mine_bounds[3]} {mine_bounds[1]}, {mine_bounds[2]} {mine_bounds[1]}, {mine_bounds[2]} {mine_bounds[0]}))"

    # Use raw SQL to insert with PostGIS ST_GeomFromText
    db.execute(text("""
        INSERT INTO mines (mine_id, region, name, status, geometry, created_at)
        VALUES (
            'balaghat_mine',
            'balaghat',
            'Balaghat Manganese Belt',
            'ACTIVE',
            ST_GeomFromText(:geom, 4326),
            NOW()
        )
    """), {"geom": wkt_geom})
    db.commit()
    logger.info(f"✓ Created mine: balaghat_mine")


def seed_balaghat_grid(db: Session):
    """Generate and insert Balaghat grid cells."""
    logger.info("Generating Balaghat 500m grid...")

    grid = generate_balaghat_grid(cell_size_m=500)
    logger.info(f"  Generated {len(grid)} cells")

    # Insert in batches to avoid overwhelming the database
    batch_size = 100
    for i in range(0, len(grid), batch_size):
        batch = grid[i:i+batch_size]
        for cell_data in batch:
            # Convert GeoJSON to WKT
            coords = cell_data["geom"]["coordinates"][0]
            wkt_coords = ", ".join([f"{float(lon)} {float(lat)}" for lon, lat in coords])
            wkt_geom = f"POLYGON(({wkt_coords}))"

            db.execute(text("""
                INSERT INTO mine_cells (cell_id, mine_id, centroid_lat, centroid_lon, geom)
                VALUES (:cell_id, :mine_id, :centroid_lat, :centroid_lon, ST_GeomFromText(:geom, 4326))
            """), {
                "cell_id": cell_data["cell_id"],
                "mine_id": cell_data["mine_id"],
                "centroid_lat": float(cell_data["centroid_lat"]),
                "centroid_lon": float(cell_data["centroid_lon"]),
                "geom": wkt_geom
            })

        db.commit()
        logger.info(f"  ✓ Inserted {min(batch_size, len(grid) - i)} cells ({i + len(batch)}/{len(grid)})")

    logger.info(f"✓ Total cells inserted: {len(grid)}")


def seed_balaghat_synthetic_data(db: Session):
    """Generate and insert synthetic production, equipment, and blasting records."""
    logger.info("Generating synthetic data for Balaghat mine...")

    # Generate synthetic dataset
    dataset = generate_synthetic_dataset(
        mine_id="balaghat_mine",
        num_periods=12,
        start_date=date.today().replace(day=1) - timedelta(days=365),
        seed=42
    )

    # Insert production records
    logger.info(f"  Inserting {len(dataset['production'])} production records...")
    for rec_data in dataset["production"]:
        # Use lowercase string directly (now constrained VARCHAR, not ENUM)
        prod = ProductionRecord(
            mine_id=rec_data.mine_id,
            period=rec_data.period,
            planned_tonnes=rec_data.planned_tonnes,
            actual_tonnes=rec_data.actual_tonnes,
            source="synthetic"  # Plain string, not enum
        )
        db.add(prod)
    db.commit()
    logger.info(f"  ✓ Inserted {len(dataset['production'])} production records")

    # Insert equipment records
    logger.info(f"  Inserting {len(dataset['equipment'])} equipment records...")
    for rec_data in dataset["equipment"]:
        equip = EquipmentRecord(
            mine_id=rec_data.mine_id,
            period=rec_data.period,
            availability_pct=rec_data.availability_pct,
            downtime_hrs=rec_data.downtime_hrs,
            utilisation_pct=rec_data.utilisation_pct
        )
        db.add(equip)
    db.commit()
    logger.info(f"  ✓ Inserted {len(dataset['equipment'])} equipment records")

    # Insert blasting records
    logger.info(f"  Inserting {len(dataset['blasting'])} blasting records...")
    for rec_data in dataset["blasting"]:
        blast = BlastingRecord(
            mine_id=rec_data.mine_id,
            period=rec_data.period,
            planned_time=rec_data.planned_time,
            actual_time=rec_data.actual_time,
            delay_hrs=rec_data.delay_hrs
        )
        db.add(blast)
    db.commit()
    logger.info(f"  ✓ Inserted {len(dataset['blasting'])} blasting records")


def seed_balaghat_pipeline(db: Session, overwrite: bool = True) -> bool:
    """Orchestrates seeding of Balaghat mine, grid, and operational data."""
    # Seed in order: mine (with cleanup if overwrite=True) → grid → synthetic data
    seed_balaghat_mine(db, overwrite=overwrite)
    seed_balaghat_grid(db)
    seed_balaghat_synthetic_data(db)
    return True


def main(overwrite: bool = True):
    """Main seeding function."""
    logger.info("=" * 60)
    logger.info("Balaghat Seeding Script")
    logger.info("=" * 60)

    # Ensure database is initialized
    if engine is None:
        logger.error("Database engine not initialized. Call init_db() first.")
        return False

    # Ensure SessionLocal is available
    if SessionLocal is None:
        logger.error("Session factory not initialized.")
        return False

    db = SessionLocal()
    try:
        seed_balaghat_pipeline(db, overwrite=overwrite)

        logger.info("=" * 60)
        logger.info("✓ Seeding complete!")
        logger.info("=" * 60)
        return True

    except Exception as e:
        logger.error(f"Seeding failed: {e}", exc_info=True)
        db.rollback()
        return False
    finally:
        db.close()


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
