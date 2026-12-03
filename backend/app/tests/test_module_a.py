"""
SIH26009 — Module A Tests
Unit and integration tests for data contracts, synthetic generators, and GEE client.
"""
import pytest
from datetime import date, timedelta
from app.db.models import Mine, MineCell, SatelliteFeature, ProductionRecord
from app.db.session import Base, SessionLocal, init_db
from app.db.schemas import (
    MineCreate, MineCellCreate, SatelliteFeatureCreate,
    ProductionRecordCreate, EquipmentRecordCreate, BlastingRecordCreate
)
from app.ingestion.synthetic_data import (
    generate_synthetic_production, generate_synthetic_equipment,
    generate_synthetic_blasting, generate_synthetic_dataset
)
from app.ingestion.region_registry import (
    generate_balaghat_grid, get_region, is_region_fully_available
)
from app.ingestion.gee_client import GEEClient


# ==================== FIXTURES ====================

@pytest.fixture
def mock_db_session():
    """Create in-memory SQLite session for testing."""
    # Note: In a real test, would use PostgreSQL with PostGIS mock
    # For now, we'll test models and schemas directly without DB connection
    pass


# ==================== REGION REGISTRY TESTS ====================

class TestRegionRegistry:
    """Tests for region configuration and grid generation."""

    def test_balaghat_is_primary(self):
        """Confirm Balaghat is marked as the primary region."""
        region = get_region("balaghat")
        assert region is not None
        assert region.is_primary is True
        assert region.has_public_data is True

    def test_is_region_fully_available_balaghat(self):
        """Confirm Balaghat is identified as fully available."""
        assert is_region_fully_available("balaghat") is True

    def test_is_region_fully_available_unknown(self):
        """Confirm unknown region is not fully available."""
        assert is_region_fully_available("unknown_region") is False

    def test_balaghat_grid_generation(self):
        """Generate Balaghat 500m grid and verify structure."""
        grid = generate_balaghat_grid(cell_size_m=500)

        assert len(grid) > 0, "Grid should have cells"
        assert all("cell_id" in cell for cell in grid), "All cells should have cell_id"
        assert all("centroid_lat" in cell for cell in grid), "All cells should have centroid_lat"
        assert all("centroid_lon" in cell for cell in grid), "All cells should have centroid_lon"
        assert all("geom" in cell for cell in grid), "All cells should have geom (GeoJSON)"

        # Verify cell_ids are unique
        cell_ids = [cell["cell_id"] for cell in grid]
        assert len(cell_ids) == len(set(cell_ids)), "All cell IDs should be unique"

        # Verify geometry is valid GeoJSON Polygon
        for cell in grid[:5]:
            assert cell["geom"]["type"] == "Polygon"
            assert "coordinates" in cell["geom"]
            assert len(cell["geom"]["coordinates"]) > 0

    def test_balaghat_grid_bounds(self):
        """Verify grid cells are within Balaghat bounds."""
        grid = generate_balaghat_grid(cell_size_m=500)
        min_lat, max_lat, min_lon, max_lon = 22.0, 23.0, 80.0, 81.5

        for cell in grid:
            assert min_lat <= cell["centroid_lat"] <= max_lat, f"Lat {cell['centroid_lat']} outside bounds"
            assert min_lon <= cell["centroid_lon"] <= max_lon, f"Lon {cell['centroid_lon']} outside bounds"


# ==================== SYNTHETIC DATA TESTS ====================

class TestSyntheticDataGenerators:
    """Tests for deterministic synthetic data generation."""

    def test_synthetic_production_deterministic(self):
        """Same seed produces identical output."""
        periods = [date(2023, 1, 1) + timedelta(days=30*i) for i in range(3)]

        data1 = generate_synthetic_production("test_mine", periods, seed=42)
        data2 = generate_synthetic_production("test_mine", periods, seed=42)

        assert len(data1) == len(data2)
        for r1, r2 in zip(data1, data2):
            assert r1.period == r2.period
            assert r1.planned_tonnes == r2.planned_tonnes
            assert r1.actual_tonnes == r2.actual_tonnes
            assert r1.source == "synthetic"

    def test_synthetic_production_different_seeds(self):
        """Different seeds produce different output."""
        periods = [date(2023, 1, 1) + timedelta(days=30*i) for i in range(3)]

        data1 = generate_synthetic_production("test_mine", periods, seed=42)
        data2 = generate_synthetic_production("test_mine", periods, seed=99)

        # At least one value should differ
        different = any(
            r1.actual_tonnes != r2.actual_tonnes
            for r1, r2 in zip(data1, data2)
        )
        assert different, "Different seeds should produce different data"

    def test_synthetic_production_has_outlier(self):
        """Synthetic production contains at least one outlier (multi-day breakdown)."""
        periods = [date(2023, 1, 1) + timedelta(days=30*i) for i in range(12)]
        data = generate_synthetic_production("test_mine", periods, seed=42)

        # Outlier should be in period 3 (index 3)
        # Check that production drops significantly compared to adjacent periods
        if len(data) >= 5:
            period_2_actual = data[2].actual_tonnes
            period_3_actual = data[3].actual_tonnes
            period_4_actual = data[4].actual_tonnes

            # Period 3 should be noticeably lower than adjacent periods
            assert (period_3_actual < period_2_actual or period_3_actual < period_4_actual), \
                "Outlier period should have lower production"

    def test_synthetic_production_source_tag(self):
        """All production records tagged source='synthetic'."""
        periods = [date(2023, 1, 1)]
        data = generate_synthetic_production("test_mine", periods, seed=42)

        assert all(rec.source == "synthetic" for rec in data), \
            "All records must be tagged source='synthetic'"

    def test_synthetic_production_source_lowercase_exact(self):
        """Source tag is exactly lowercase 'synthetic', not uppercase."""
        periods = [date(2023, 1, 1)]
        data = generate_synthetic_production("test_mine", periods, seed=42)

        for rec in data:
            assert rec.source == "synthetic", \
                f"Source must be lowercase 'synthetic', got '{rec.source}'"
            assert rec.source != "SYNTHETIC", \
                "Source must not be uppercase 'SYNTHETIC'"

    def test_production_record_source_raw_sql_lowercase(self):
        """Verify raw SQL returns lowercase source (not masked by ORM layer)."""
        from app.db.session import SessionLocal, engine
        from sqlalchemy import text

        # Verify the column type and raw value
        db = SessionLocal()
        try:
            result = db.execute(text(
                "SELECT source, pg_typeof(source) FROM production_records LIMIT 1"
            )).fetchone()

            if result:  # Only test if data exists
                raw_value, col_type = result
                assert raw_value == "synthetic", \
                    f"Raw SQL must return lowercase 'synthetic', got '{raw_value}'"
                assert "character varying" in col_type or "varchar" in col_type, \
                    f"Column type must be VARCHAR/character varying, got '{col_type}'"
        finally:
            db.close()

    def test_synthetic_equipment_deterministic(self):
        """Equipment records are deterministic."""
        periods = [date(2023, 1, 1) + timedelta(days=30*i) for i in range(3)]

        data1 = generate_synthetic_equipment("test_mine", periods, seed=42)
        data2 = generate_synthetic_equipment("test_mine", periods, seed=42)

        assert len(data1) == len(data2)
        for r1, r2 in zip(data1, data2):
            assert r1.availability_pct == r2.availability_pct
            assert r1.downtime_hrs == r2.downtime_hrs

    def test_synthetic_equipment_availability_range(self):
        """Equipment availability is within valid range [0, 100]."""
        periods = [date(2023, 1, 1) + timedelta(days=30*i) for i in range(12)]
        data = generate_synthetic_equipment("test_mine", periods, seed=42)

        for rec in data:
            assert 0 <= rec.availability_pct <= 100, \
                f"Availability {rec.availability_pct} out of range"
            assert rec.downtime_hrs >= 0, f"Downtime {rec.downtime_hrs} cannot be negative"
            assert 0 <= rec.utilisation_pct <= 100, \
                f"Utilisation {rec.utilisation_pct} out of range"

    def test_synthetic_blasting_deterministic(self):
        """Blasting records are deterministic."""
        periods = [date(2023, 1, 1) + timedelta(days=30*i) for i in range(3)]

        data1 = generate_synthetic_blasting("test_mine", periods, seed=42)
        data2 = generate_synthetic_blasting("test_mine", periods, seed=42)

        assert len(data1) == len(data2)
        for r1, r2 in zip(data1, data2):
            assert r1.planned_time == r2.planned_time
            assert r1.delay_hrs == r2.delay_hrs

    def test_synthetic_blasting_has_outlier_delay(self):
        """Blasting records include at least one period with significant delay."""
        periods = [date(2023, 1, 1) + timedelta(days=30*i) for i in range(12)]
        data = generate_synthetic_blasting("test_mine", periods, seed=42)

        # Outlier should be in period 5
        if len(data) >= 7:
            period_5_delay = data[5].delay_hrs
            # Check that this period has notably higher delay than neighbors
            period_4_delay = data[4].delay_hrs
            period_6_delay = data[6].delay_hrs

            assert (period_5_delay > period_4_delay or period_5_delay > period_6_delay), \
                "Outlier period should have higher delay"

    def test_synthetic_dataset_complete(self):
        """Complete synthetic dataset has all three components."""
        dataset = generate_synthetic_dataset("test_mine", num_periods=12, seed=42)

        assert "production" in dataset
        assert "equipment" in dataset
        assert "blasting" in dataset

        assert len(dataset["production"]) == 12
        assert len(dataset["equipment"]) == 12
        assert len(dataset["blasting"]) == 12


# ==================== GEE CLIENT TESTS ====================

class TestGEEClient:
    """Tests for GEE satellite data ingestion."""

    def test_gee_client_stub_data(self):
        """GEE client generates stub data when not authenticated."""
        client = GEEClient()

        cells = [
            {"cell_id": "test_001", "centroid_lat": 22.5, "centroid_lon": 80.5},
            {"cell_id": "test_002", "centroid_lat": 22.6, "centroid_lon": 80.6},
        ]

        start = date(2023, 1, 1)
        end = date(2023, 1, 3)

        records = client.fetch_satellite_features(cells, start, end)

        assert len(records) > 0, "Should return stub data"

        # Verify stub data structure
        for rec in records:
            assert rec.ndvi is not None
            assert 0 <= rec.ndvi <= 1, "NDVI should be in [0, 1]"
            assert rec.land_surface_temp is not None
            assert rec.soil_moisture is not None
            assert rec.rainfall_mm is not None
            assert rec.cloud_fraction is not None

    def test_gee_client_stub_covers_all_cells_and_dates(self):
        """Stub data covers all cells and date range."""
        client = GEEClient()

        cells = [
            {"cell_id": "test_001", "centroid_lat": 22.5, "centroid_lon": 80.5},
            {"cell_id": "test_002", "centroid_lat": 22.6, "centroid_lon": 80.6},
        ]

        start = date(2023, 1, 1)
        end = date(2023, 1, 3)

        records = client.fetch_satellite_features(cells, start, end)

        # Should have records for all cells x dates (2 cells x 3 dates = 6)
        assert len(records) == 6, f"Expected 6 records, got {len(records)}"

        # Verify date range
        dates = set(rec.date for rec in records)
        assert len(dates) == 3, "Should have 3 unique dates"


# ==================== PYDANTIC SCHEMA TESTS ====================

class TestPydanticSchemas:
    """Tests for Pydantic schema validation."""

    def test_production_record_create_validation(self):
        """ProductionRecordCreate validates correctly."""
        rec = ProductionRecordCreate(
            mine_id="test_mine",
            period=date(2023, 1, 1),
            planned_tonnes=10000,
            actual_tonnes=9500,
            source="synthetic"
        )

        assert rec.mine_id == "test_mine"
        assert rec.source == "synthetic"

    def test_satellite_feature_create_validation(self):
        """SatelliteFeatureCreate validates correctly."""
        rec = SatelliteFeatureCreate(
            cell_id="balaghat_0000_0000",
            date=date(2023, 1, 1),
            source="public",
            ndvi=0.65,
            land_surface_temp=28.5,
            is_interpolated=False
        )

        assert rec.cell_id == "balaghat_0000_0000"
        assert rec.is_interpolated is False


# ==================== DATA HEALTH CHECK ====================

def test_data_health_check_balaghat():
    """Verify Balaghat data sources are correctly tagged."""
    # Generate complete dataset
    synthetic_prod = generate_synthetic_production(
        "balaghat_mine",
        [date(2023, 1, 1)],
        seed=42
    )

    synthetic_equip = generate_synthetic_equipment(
        "balaghat_mine",
        [date(2023, 1, 1)],
        seed=42
    )

    client = GEEClient()
    cells = generate_balaghat_grid()[:1]  # Just one cell for speed
    gee_data = client.fetch_satellite_features(
        cells,
        date(2023, 1, 1),
        date(2023, 1, 1)
    )

    # Data health check
    assert all(rec.source == "synthetic" for rec in synthetic_prod), \
        "Production records should be synthetic"
    # Equipment records don't have source field — they're always operational data
    assert len(synthetic_equip) > 0, "Should have equipment records"
    # GEE stub data (when not authenticated) has source="synthetic"
    # Real GEE data would have source="public"
    assert len(gee_data) > 0, "Should have satellite features"

    print(f"\nData health check:")
    print(f"  Production records: {len(synthetic_prod)} (source: synthetic)")
    print(f"  Equipment records: {len(synthetic_equip)} (operational data)")
    print(f"  Satellite records: {len(gee_data)} (source: public or synthetic stub)")


# ==================== SEEDING IDEMPOTENCY TEST ====================

class TestSeedingIdempotency:
    """Tests to guarantee that running seeding scripts repeatedly is strictly idempotent."""

    def test_seeding_pipeline_idempotent(self):
        """Running the full Balaghat pipeline twice in a row must yield identical row counts and zero duplicates."""
        from sqlalchemy import text
        from app.ingestion.seed_balaghat import seed_balaghat_pipeline
        from app.ingestion.seed_geology_balaghat import seed_balaghat_geological_features
        from app.ingestion.score_balaghat_grid import score_and_save_balaghat_predictions
        from app.db.models import (
            Mine, MineCell, ProductionRecord, EquipmentRecord,
            BlastingRecord, GeologyFeature, Prediction, Borehole
        )

        db = SessionLocal()
        try:
            # First pass: seed everything
            seed_balaghat_pipeline(db, overwrite=True)
            seed_balaghat_geological_features(db, overwrite=True)
            score_and_save_balaghat_predictions(overwrite=True)

            def get_counts():
                return {
                    "mines": db.query(Mine).filter_by(mine_id="balaghat_mine").count(),
                    "mine_cells": db.query(MineCell).filter_by(mine_id="balaghat_mine").count(),
                    "production": db.query(ProductionRecord).filter_by(mine_id="balaghat_mine").count(),
                    "equipment": db.query(EquipmentRecord).filter_by(mine_id="balaghat_mine").count(),
                    "blasting": db.query(BlastingRecord).filter_by(mine_id="balaghat_mine").count(),
                    "geology": db.query(GeologyFeature).join(MineCell).filter(MineCell.mine_id == "balaghat_mine").count(),
                    "predictions": db.query(Prediction).filter_by(mine_id="balaghat_mine", prediction_type="prospectivity").count(),
                    "boreholes": db.query(Borehole).count(),
                }

            counts_run_1 = get_counts()

            # Verify run 1 expectations
            assert counts_run_1["mines"] == 1
            assert counts_run_1["mine_cells"] == 1849
            assert counts_run_1["production"] == 12
            assert counts_run_1["equipment"] == 12
            assert counts_run_1["blasting"] == 12
            assert counts_run_1["geology"] == 1849
            assert counts_run_1["predictions"] == 1849
            assert counts_run_1["boreholes"] == 0

            # Second pass: re-run full pipeline immediately
            seed_balaghat_pipeline(db, overwrite=True)
            seed_balaghat_geological_features(db, overwrite=True)
            score_and_save_balaghat_predictions(overwrite=True)

            counts_run_2 = get_counts()

            # Assert identical row counts on second run
            assert counts_run_1 == counts_run_2, f"Idempotency failed: run 1 was {counts_run_1}, run 2 was {counts_run_2}"

            # Check no duplicate cell_ids
            duplicate_cells = db.execute(text(
                "SELECT cell_id, count(*) FROM mine_cells GROUP BY cell_id HAVING count(*) > 1"
            )).fetchall()
            assert len(duplicate_cells) == 0, f"Found duplicate cells: {duplicate_cells}"

            # Check no duplicate predictions for same spatial unit
            duplicate_preds = db.execute(text(
                "SELECT spatial_unit, count(*) FROM predictions GROUP BY spatial_unit HAVING count(*) > 1"
            )).fetchall()
            assert len(duplicate_preds) == 0, f"Found duplicate predictions: {duplicate_preds}"
        finally:
            db.close()
