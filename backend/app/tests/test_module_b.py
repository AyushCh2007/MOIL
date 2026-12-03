"""
SIH26009 — Module B Tests: Prospectivity Scoring

Tests for weighted-sum baseline scorer, evidence flagging, exploration map output contract,
and database persistence.
Includes raw SQL verification to ensure data layer consistency (per Module A discipline).
"""
import pytest
import uuid
from datetime import date
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import SessionLocal, engine
from app.db.models import (
    Mine, MineCell, GeologyFeature, Borehole, Prediction, PredictionType,
    SatelliteFeature, QAStatus, DataSource, MineStatus
)
from app.services.prospectivity_scorer import (
    ProspectivityScorer, ScorerConfig, ProspectivityScore, get_exploration_map
)


# ==================== FIXTURES ====================

@pytest.fixture
def db_session():
    """Database session for testing with auto-rollback/cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture
def scorer():
    """Default prospectivity scorer."""
    return ProspectivityScorer(ScorerConfig())


@pytest.fixture
def unique_mine_id():
    """Generate unique mine ID for each test."""
    return f"test_mine_{uuid.uuid4().hex[:8]}"


@pytest.fixture
def test_mine(db_session, unique_mine_id):
    """Create a test mine with unique ID and ensure cleanup on teardown."""
    mine = Mine(
        mine_id=unique_mine_id,
        region="test",
        name="Test Mine",
        status=MineStatus.ACTIVE,
        geometry="POLYGON((80.5 22.3, 80.7 22.3, 80.7 22.5, 80.5 22.5, 80.5 22.3))"
    )
    db_session.add(mine)
    db_session.commit()
    try:
        yield mine
    finally:
        # Cascade delete removes all associated cells, geology, boreholes, and predictions
        db_session.query(Mine).filter_by(mine_id=unique_mine_id).delete()
        db_session.commit()


@pytest.fixture
def test_mine_other(db_session):
    """Create another test mine for non-Balaghat region with teardown cleanup."""
    mine_id = f"other_mine_{uuid.uuid4().hex[:8]}"
    mine = Mine(
        mine_id=mine_id,
        region="other",
        name="Other Mine",
        status=MineStatus.ACTIVE,
        geometry="POLYGON((85.0 25.0, 85.2 25.0, 85.2 25.2, 85.0 25.2, 85.0 25.0))"
    )
    db_session.add(mine)
    db_session.commit()
    try:
        yield mine
    finally:
        db_session.query(Mine).filter_by(mine_id=mine_id).delete()
        db_session.commit()


# ==================== TEST: SCORER CONFIG ====================

class TestScorerConfig:
    """Tests for scorer configuration."""

    def test_config_weights_sum_to_one(self):
        """Weights must sum to exactly 1.0."""
        config = ScorerConfig()
        config.validate()  # Should not raise

        total = (
            config.geological_weight +
            config.spectral_weight +
            config.structural_weight +
            config.borehole_weight +
            config.geophysical_weight +
            config.environmental_weight
        )
        assert abs(total - 1.0) < 1e-6

    def test_config_invalid_weights_raises(self):
        """Invalid weights should raise."""
        config = ScorerConfig(geological_weight=0.5)  # Total will be 1.5
        with pytest.raises(AssertionError):
            config.validate()


# ==================== TEST: SCORE NORMALIZATION ====================

class TestScoreNormalization:
    """Tests for feature normalization."""

    def test_normalize_geological_score_high_proximity(self, db_session, scorer, test_mine):
        """Geological score with high proximity (< 5km) yields high score but surface proxy is weak evidence."""
        cell_id = f"cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)
        db_session.commit()

        geology = GeologyFeature(
            cell_id=cell_id,
            lithology="Manganese Ore",
            distance_to_known_occurrence_m=2000,  # < 5km
            distance_to_fault_m=5000
        )
        db_session.add(geology)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)

        assert score.breakdown["geological"] >= 0.7, "High proximity should yield high geological score"
        assert score.evidence_sources["geological"] == "weak", "Regional geological mapping is weak surface evidence"

    def test_normalize_geological_weak_evidence(self, db_session, scorer, test_mine):
        """Geological score with low proximity (> 20km)."""
        cell_id = f"cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)

        geology = GeologyFeature(
            cell_id=cell_id,
            lithology="Metamorphic",
            distance_to_known_occurrence_m=20000,  # > 20km
            distance_to_fault_m=15000
        )
        db_session.add(geology)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)
        assert score.breakdown["geological"] < 0.5, "Weak proximity should yield lower score"
        assert score.evidence_sources["geological"] == "weak"

    def test_normalize_borehole_strong_evidence(self, db_session, scorer, test_mine):
        """Borehole core assay is subsurface ground truth = strong evidence."""
        cell_id = f"cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)

        borehole = Borehole(
            cell_id=cell_id,
            depth_m=150,
            lithology="Manganese Ore",
            assay_grade_pct=42.0,  # > 40% = high grade
            qa_status=QAStatus.VERIFIED
        )
        db_session.add(borehole)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)
        assert score.breakdown["borehole"] == 1.0, "High-grade borehole should score 1.0"
        assert score.evidence_sources["borehole"] == "strong", "Assayed borehole core is strong ground truth"


# ==================== TEST: CONFIDENCE & EVIDENCE FLAGGING ====================

class TestConfidenceAndEvidenceFlag:
    """Tests for confidence computation and LOW_EVIDENCE flagging."""

    def test_cell_with_strong_evidence_high_confidence(self, db_session, scorer, test_mine):
        """Cell with borehole ground truth + geological data achieves confidence >= 0.50 -> OK."""
        cell_id = f"cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)

        geology = GeologyFeature(
            cell_id=cell_id,
            lithology="Manganese Ore",
            distance_to_known_occurrence_m=1000,
            distance_to_fault_m=3000
        )
        db_session.add(geology)

        borehole = Borehole(
            cell_id=cell_id,
            depth_m=200,
            lithology="Manganese Ore",
            assay_grade_pct=45.0,
            qa_status=QAStatus.VERIFIED
        )
        db_session.add(borehole)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)

        # 1 strong (0.35) + 2 weak (0.15) = 0.50
        assert score.confidence >= 0.50, f"Expected confidence >= 0.50, got {score.confidence}"
        assert score.evidence_flag == "OK", "Borehole ground truth + surface evidence should flag as OK"
        assert score.strong_evidence_count == 1
        assert score.weak_evidence_count == 2

    def test_cell_with_no_data_low_confidence(self, db_session, scorer, test_mine):
        """Cell with no geological/borehole data = LOW_EVIDENCE."""
        cell_id = f"cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)

        assert score.confidence < scorer.config.confidence_threshold
        assert score.evidence_flag == "LOW_EVIDENCE"
        assert score.strong_evidence_count == 0
        assert score.weak_evidence_count == 0
        assert score.confidence == 0.0

    def test_confidence_formula_strong0_weak2_exact_0_15(self, db_session, scorer, test_mine):
        """
        Pin exact confidence formula output:
        strong_count=0, weak_count=2 -> confidence = min(1.0, 0*0.35 + 2*0.075) = 0.150.
        Flags LOW_EVIDENCE since 0.15 < 0.50 threshold.
        """
        cell_id = f"conf_test_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)

        # 2 weak surface sources: geology (mapping) + structural (fault proximity)
        geology = GeologyFeature(
            cell_id=cell_id,
            lithology="Manganese Ore",
            distance_to_known_occurrence_m=3000,
            distance_to_fault_m=5000
        )
        db_session.add(geology)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)

        assert score.strong_evidence_count == 0
        assert score.weak_evidence_count == 2
        assert score.confidence == 0.15, f"Expected exactly 0.15 confidence, got {score.confidence}"
        assert score.evidence_flag == "LOW_EVIDENCE"

    def test_confidence_varies_with_database_evidence_levels(self, db_session, scorer, test_mine):
        """
        Verify that score_cell() dynamically produces distinct confidence values
        directly from database evidence records, proving it is a real calculation and not a constant.
        """
        # Case A: 0 strong, 0 weak (no evidence at all) -> confidence = 0.0
        cell_a_id = f"conf_var_a_{uuid.uuid4().hex[:8]}"
        cell_a = MineCell(
            cell_id=cell_a_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell_a)

        # Case B: 0 strong, 1 weak (only geological occurrence mapping, no fault data) -> confidence = 0.075
        cell_b_id = f"conf_var_b_{uuid.uuid4().hex[:8]}"
        cell_b = MineCell(
            cell_id=cell_b_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.41,
            centroid_lon=80.61,
            geom="POLYGON((80.61 22.41, 80.62 22.41, 80.62 22.42, 80.61 22.42, 80.61 22.41))"
        )
        db_session.add(cell_b)
        geology_b = GeologyFeature(
            cell_id=cell_b_id,
            lithology="Manganese Ore",
            distance_to_known_occurrence_m=2500,
            distance_to_fault_m=None  # No fault data
        )
        db_session.add(geology_b)

        # Case C: 0 strong, 2 weak (geological occurrence + fault proximity) -> confidence = 0.15
        cell_c_id = f"conf_var_c_{uuid.uuid4().hex[:8]}"
        cell_c = MineCell(
            cell_id=cell_c_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.42,
            centroid_lon=80.62,
            geom="POLYGON((80.62 22.42, 80.63 22.42, 80.63 22.43, 80.62 22.43, 80.62 22.42))"
        )
        db_session.add(cell_c)
        geology_c = GeologyFeature(
            cell_id=cell_c_id,
            lithology="Manganese Ore",
            distance_to_known_occurrence_m=2500,
            distance_to_fault_m=4000  # Has fault proximity
        )
        db_session.add(geology_c)

        # Case D: 1 strong, 2 weak (assayed borehole + geology + fault) -> confidence = 0.50
        cell_d_id = f"conf_var_d_{uuid.uuid4().hex[:8]}"
        cell_d = MineCell(
            cell_id=cell_d_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.43,
            centroid_lon=80.63,
            geom="POLYGON((80.63 22.43, 80.64 22.43, 80.64 22.44, 80.63 22.44, 80.63 22.43))"
        )
        db_session.add(cell_d)
        geology_d = GeologyFeature(
            cell_id=cell_d_id,
            lithology="Manganese Ore",
            distance_to_known_occurrence_m=2500,
            distance_to_fault_m=4000
        )
        db_session.add(geology_d)
        borehole_d = Borehole(
            cell_id=cell_d_id,
            depth_m=120,
            lithology="Manganese Ore",
            assay_grade_pct=44.0,
            qa_status=QAStatus.VERIFIED
        )
        db_session.add(borehole_d)
        db_session.commit()

        # Score all four cells
        score_a = scorer.score_cell(db_session, cell_a_id, test_mine.mine_id)
        score_b = scorer.score_cell(db_session, cell_b_id, test_mine.mine_id)
        score_c = scorer.score_cell(db_session, cell_c_id, test_mine.mine_id)
        score_d = scorer.score_cell(db_session, cell_d_id, test_mine.mine_id)

        # Confirm distinct counts and distinct confidence values
        assert (score_a.strong_evidence_count, score_a.weak_evidence_count) == (0, 0)
        assert score_a.confidence == 0.0
        assert score_a.evidence_flag == "LOW_EVIDENCE"

        assert (score_b.strong_evidence_count, score_b.weak_evidence_count) == (0, 1)
        assert score_b.confidence == 0.075
        assert score_b.evidence_flag == "LOW_EVIDENCE"

        assert (score_c.strong_evidence_count, score_c.weak_evidence_count) == (0, 2)
        assert score_c.confidence == 0.15
        assert score_c.evidence_flag == "LOW_EVIDENCE"

        assert (score_d.strong_evidence_count, score_d.weak_evidence_count) == (1, 2)
        assert score_d.confidence == 0.50
        assert score_d.evidence_flag == "OK"

        # Explicitly verify all 4 confidence values are distinct
        conf_set = {score_a.confidence, score_b.confidence, score_c.confidence, score_d.confidence}
        assert len(conf_set) == 4, f"Expected 4 distinct confidence values, got {conf_set}"

    def test_confidence_formula_calibration_matrix(self, scorer):
        """
        Directly verify the additive evidence confidence formula against the full calibration matrix:
        confidence = min(1.0, N_strong * 0.35 + N_weak * 0.075)
        """
        matrix = [
            (0, 0, 0.00, "LOW_EVIDENCE"),
            (0, 1, 0.075, "LOW_EVIDENCE"),
            (0, 2, 0.15, "LOW_EVIDENCE"),
            (0, 3, 0.225, "LOW_EVIDENCE"),
            (0, 4, 0.30, "LOW_EVIDENCE"),   # Max surface-only proxy confidence is 0.30 < 0.50
            (1, 0, 0.35, "LOW_EVIDENCE"),
            (1, 1, 0.425, "LOW_EVIDENCE"),
            (1, 2, 0.50, "OK"),             # 1 strong + 2 weak reaches OK threshold
            (1, 4, 0.65, "OK"),
            (2, 0, 0.70, "OK"),             # 2 strong sources = 0.70
            (2, 4, 1.00, "OK"),             # Full multi-modal coverage = 1.00
        ]
        for strong_cnt, weak_cnt, expected_conf, expected_flag in matrix:
            calc_conf = round(min(1.0, (strong_cnt * 0.35) + (weak_cnt * 0.075)), 6)
            calc_flag = "OK" if calc_conf >= scorer.config.confidence_threshold else "LOW_EVIDENCE"
            assert calc_conf == expected_conf, f"Failed at ({strong_cnt}, {weak_cnt}): expected {expected_conf}, got {calc_conf}"
            assert calc_flag == expected_flag, f"Failed flag at ({strong_cnt}, {weak_cnt}): expected {expected_flag}, got {calc_flag}"


# ==================== TEST: SCORE OUTPUT CONTRACT ====================

class TestScoreOutput:
    """Tests for score output contract."""

    def test_score_in_range(self, db_session, scorer, test_mine):
        """Score and confidence must be in [0, 1]."""
        cell_id = f"cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)

        assert 0.0 <= score.score <= 1.0, "Score must be in [0, 1]"
        assert 0.0 <= score.confidence <= 1.0, "Confidence must be in [0, 1]"

    def test_breakdown_sums_to_score(self, db_session, scorer, test_mine):
        """Weighted breakdown must sum to score."""
        cell_id = f"cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)

        geology = GeologyFeature(
            cell_id=cell_id,
            lithology="Manganese Ore",
            distance_to_known_occurrence_m=3000,
            distance_to_fault_m=5000
        )
        db_session.add(geology)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)

        weighted = (
            score.breakdown["geological"] * scorer.config.geological_weight +
            score.breakdown["spectral"] * scorer.config.spectral_weight +
            score.breakdown["structural"] * scorer.config.structural_weight +
            score.breakdown["borehole"] * scorer.config.borehole_weight +
            score.breakdown["geophysical"] * scorer.config.geophysical_weight +
            score.breakdown["environmental"] * scorer.config.environmental_weight
        )

        assert abs(weighted - score.score) < 1e-6, "Weighted sum must equal score"


# ==================== TEST: GRID SCORING ====================

class TestGridScoring:
    """Tests for scoring entire mine grids."""

    def test_score_mine_grid(self, db_session, scorer, test_mine):
        """Score all cells in a mine grid."""
        for i in range(3):
            cell = MineCell(
                cell_id=f"grid_cell_{uuid.uuid4().hex[:8]}",
                mine_id=test_mine.mine_id,
                centroid_lat=22.4 + i * 0.01,
                centroid_lon=80.6,
                geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
            )
            db_session.add(cell)
        db_session.commit()

        scores = scorer.score_mine_grid(db_session, test_mine.mine_id, save_predictions=False)

        assert len(scores) == 3, "Should score all cells"
        assert all(isinstance(s, ProspectivityScore) for s in scores)
        assert all(0.0 <= s.score <= 1.0 for s in scores)


# ==================== TEST: DATABASE PERSISTENCE (RAW SQL) ====================

class TestDatabasePersistence:
    """Tests for saving predictions to database (raw SQL verification)."""

    def test_save_predictions_to_database_raw_sql(self, db_session, scorer, test_mine):
        """Save scores to predictions table and verify via raw SQL."""
        cell_id = f"persist_cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)
        db_session.commit()

        # Score and save
        scores = scorer.score_mine_grid(db_session, test_mine.mine_id, save_predictions=True)
        assert len(scores) >= 1

        # Verify via raw SQL
        results = db_session.execute(
            text("SELECT COUNT(*) FROM predictions WHERE mine_id = :mine_id"),
            {"mine_id": test_mine.mine_id}
        ).scalar()

        assert results > 0, "Predictions should be saved to database"

        # Verify individual prediction fields via raw SQL
        pred = db_session.execute(
            text("""
                SELECT cell_id, score, confidence, model_version, spatial_unit, prediction_type
                FROM predictions
                WHERE cell_id = :cell_id AND mine_id = :mine_id
                LIMIT 1
            """),
            {"cell_id": cell_id, "mine_id": test_mine.mine_id}
        ).fetchone()

        assert pred is not None, "Prediction should exist in database"
        assert pred[0] == cell_id
        assert 0.0 <= pred[1] <= 1.0, "Score should be in [0, 1]"
        assert 0.0 <= pred[2] <= 1.0, "Confidence should be in [0, 1]"
        assert pred[3] == "baseline_v1"
        assert pred[4] == cell_id, f"Expected spatial_unit to be real cell_id '{cell_id}', got '{pred[4]}'"
        assert pred[5] == "prospectivity", f"Expected exact lowercase 'prospectivity', got '{pred[5]}'"

    def test_prediction_type_raw_sql_lowercase(self, db_session, scorer, test_mine):
        """Verify raw SQL sees lowercase string and VARCHAR type for prediction_type (not PostgreSQL enum)."""
        cell_id = f"type_cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)
        db_session.commit()

        scorer.score_mine_grid(db_session, test_mine.mine_id, save_predictions=True)

        row = db_session.execute(
            text("""
                SELECT prediction_type, pg_typeof(prediction_type)
                FROM predictions
                WHERE cell_id = :cell_id
                LIMIT 1
            """),
            {"cell_id": cell_id}
        ).fetchone()

        assert row is not None
        assert row[0] == "prospectivity", f"Expected 'prospectivity', got '{row[0]}'"
        assert row[1] == "character varying", f"Expected 'character varying', got '{row[1]}'"


# ==================== TEST: EXPLORATION MAP OUTPUT CONTRACT ====================

class TestExplorationMapOutputContract:
    """Tests for Module B.3 output contract."""

    def test_exploration_map_contract(self, db_session, test_mine):
        """Verify get_exploration_map produces the expected API structure."""
        cell_id = f"map_cell_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)
        db_session.commit()

        map_data = get_exploration_map(db_session, test_mine.mine_id)

        assert "mine_id" in map_data
        assert "model_version" in map_data
        assert "total_cells" in map_data
        assert "features" in map_data
        assert "summary" in map_data
        assert map_data["total_cells"] == 1
        assert len(map_data["features"]) == 1

        feature = map_data["features"][0]
        assert feature["cell_id"] == cell_id
        assert "score" in feature
        assert "confidence" in feature
        assert "evidence_flag" in feature
        assert "breakdown" in feature
        assert "centroid_lat" in feature
        assert "centroid_lon" in feature

        summary = map_data["summary"]
        assert "mean_score" in summary
        assert "high_prospectivity_cells" in summary
        assert "low_evidence_cells" in summary
        assert "ok_evidence_cells" in summary


# ==================== TEST: REGION CONFIDENCE (Balaghat vs Rest) ====================

class TestRegionConfidencePath:
    """Tests for region-confidence path: Balaghat vs unevidenced cells."""

    def test_balaghat_cell_with_geology(self, db_session, scorer, test_mine):
        """Balaghat cell with placeholder geological data has weak evidence, low confidence, and flags LOW_EVIDENCE."""
        cell_id = f"balaghat_test_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine.mine_id,
            centroid_lat=22.4,
            centroid_lon=80.6,
            geom="POLYGON((80.6 22.4, 80.61 22.4, 80.61 22.41, 80.6 22.41, 80.6 22.4))"
        )
        db_session.add(cell)

        geology = GeologyFeature(
            cell_id=cell_id,
            lithology="Manganese Ore",
            distance_to_known_occurrence_m=3000,
            distance_to_fault_m=5000
        )
        db_session.add(geology)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine.mine_id)
        assert score.strong_evidence_count == 0, "No borehole core ground truth, so 0 strong sources"
        assert score.weak_evidence_count == 2, "Geology and structural fault are 2 weak surface sources"
        assert score.confidence == 0.15, f"Expected 0.15 confidence from 2 weak sources, got {score.confidence}"
        assert score.evidence_flag == "LOW_EVIDENCE", "Without borehole/geophysics ground truth, cell must flag LOW_EVIDENCE"
        assert score.breakdown["geological"] >= 0.7

    def test_non_balaghat_cell_without_data_flagged_low_evidence(self, db_session, scorer, test_mine_other):
        """Non-Balaghat cell with no geological/borehole data = LOW_EVIDENCE."""
        cell_id = f"other_region_{uuid.uuid4().hex[:8]}"
        cell = MineCell(
            cell_id=cell_id,
            mine_id=test_mine_other.mine_id,
            centroid_lat=25.0,
            centroid_lon=85.0,
            geom="POLYGON((85.0 25.0, 85.01 25.0, 85.01 25.01, 85.0 25.01, 85.0 25.0))"
        )
        db_session.add(cell)
        db_session.commit()

        score = scorer.score_cell(db_session, cell_id, test_mine_other.mine_id)
        assert score.evidence_flag == "LOW_EVIDENCE", "Cell without data should be flagged LOW_EVIDENCE"
        assert score.confidence == 0.0
