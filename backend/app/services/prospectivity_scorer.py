"""
SIH26009 — Module B: Exploration Engine — Prospectivity Scoring

Weighted-sum baseline scorer for manganese prospectivity.
Normalizes feature groups, applies configured weights, computes confidence from evidence strength.
Designed for explainability and evidence attribution.
"""
import logging
from dataclasses import dataclass
from typing import Dict, Optional, List, Any
from datetime import date, datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import func, and_

from app.db.models import MineCell, SatelliteFeature, GeologyFeature, Borehole, Prediction, PredictionType
from app.ingestion.region_registry import get_region, get_primary_region

logger = logging.getLogger(__name__)


# ==================== CONFIG & WEIGHTS ====================

@dataclass
class ScorerConfig:
    """Configuration for weighted-sum prospectivity scorer."""
    geological_weight: float = 0.35
    spectral_weight: float = 0.25
    structural_weight: float = 0.15
    borehole_weight: float = 0.10
    geophysical_weight: float = 0.10
    environmental_weight: float = 0.05

    confidence_threshold: float = 0.50  # Below this = LOW_EVIDENCE

    def validate(self):
        """Ensure weights sum to 1.0"""
        total = (
            self.geological_weight +
            self.spectral_weight +
            self.structural_weight +
            self.borehole_weight +
            self.geophysical_weight +
            self.environmental_weight
        )
        assert abs(total - 1.0) < 1e-6, f"Weights must sum to 1.0, got {total}"


# ==================== SCORE COMPONENTS ====================

@dataclass
class FeatureNormalization:
    """Normalized feature scores [0, 1] with evidence flags."""
    geological_score: float = 0.0
    geological_evidence_strength: str = "none"  # none, weak, strong

    spectral_score: float = 0.0
    spectral_evidence_strength: str = "none"

    structural_score: float = 0.0
    structural_evidence_strength: str = "none"

    borehole_score: float = 0.0
    borehole_evidence_strength: str = "none"

    geophysical_score: float = 0.0
    geophysical_evidence_strength: str = "none"

    environmental_score: float = 0.0
    environmental_evidence_strength: str = "none"

    def breakdown(self) -> Dict[str, float]:
        """Return breakdown of normalized scores."""
        return {
            "geological": self.geological_score,
            "spectral": self.spectral_score,
            "structural": self.structural_score,
            "borehole": self.borehole_score,
            "geophysical": self.geophysical_score,
            "environmental": self.environmental_score,
        }

    def strong_evidence_count(self) -> int:
        """Count number of strong evidence sources."""
        return sum([
            self.geological_evidence_strength == "strong",
            self.spectral_evidence_strength == "strong",
            self.structural_evidence_strength == "strong",
            self.borehole_evidence_strength == "strong",
            self.geophysical_evidence_strength == "strong",
            self.environmental_evidence_strength == "strong",
        ])

    def weak_evidence_count(self) -> int:
        """Count number of weak evidence sources."""
        return sum([
            self.geological_evidence_strength == "weak",
            self.spectral_evidence_strength == "weak",
            self.structural_evidence_strength == "weak",
            self.borehole_evidence_strength == "weak",
            self.geophysical_evidence_strength == "weak",
            self.environmental_evidence_strength == "weak",
        ])


@dataclass
class ProspectivityScore:
    """Output of score_cell(): score, confidence, evidence breakdown."""
    cell_id: str
    score: float  # [0, 1]
    confidence: float  # [0, 1]
    evidence_flag: str  # "OK" or "LOW_EVIDENCE"

    breakdown: Dict[str, float]  # Normalized scores by group
    strong_evidence_count: int
    weak_evidence_count: int

    evidence_sources: Dict[str, str]  # "geological" -> "strong", etc.


# ==================== SCORER ====================

class ProspectivityScorer:
    """Weighted-sum baseline prospectivity scorer."""

    def __init__(self, config: Optional[ScorerConfig] = None):
        self.config = config or ScorerConfig()
        self.config.validate()

    def score_cell(
        self,
        db: Session,
        cell_id: str,
        mine_id: str,
        geology: Optional[GeologyFeature] = None,
        satellite: Optional[SatelliteFeature] = None,
        borehole: Optional[Borehole] = None,
        preloaded: bool = False,
    ) -> ProspectivityScore:
        """
        Score a single mine cell for manganese prospectivity.

        Process:
        1. Extract features from database for this cell
        2. Normalize each feature group to [0, 1]
        3. Compute confidence from strong vs weak evidence (strong=borehole/geophysics, weak=surface proxies)
        4. Apply weights and return score + evidence breakdown
        5. Flag LOW_EVIDENCE if confidence < threshold (0.50)

        Args:
            db: SQLAlchemy session
            cell_id: Grid cell ID
            mine_id: Mine ID (used for region context)
            geology: Optional pre-fetched GeologyFeature
            satellite: Optional pre-fetched SatelliteFeature
            borehole: Optional pre-fetched Borehole
            preloaded: If True, uses the passed feature arguments directly

        Returns:
            ProspectivityScore with [0, 1] score, confidence, evidence flags
        """
        # Extract features
        norm = self._extract_and_normalize_features(
            db, cell_id, geology=geology, satellite=satellite, borehole=borehole, preloaded=preloaded
        )

        # Compute weighted score
        weighted_score = (
            (norm.geological_score * self.config.geological_weight) +
            (norm.spectral_score * self.config.spectral_weight) +
            (norm.structural_score * self.config.structural_weight) +
            (norm.borehole_score * self.config.borehole_weight) +
            (norm.geophysical_score * self.config.geophysical_weight) +
            (norm.environmental_score * self.config.environmental_weight)
        )

        # Compute confidence:
        # Strong evidence (borehole assay, geophysics): 0.35 each (up to 0.70)
        # Weak evidence (geology, spectral, structural, environmental): 0.075 each (up to 0.30)
        # Without at least 1 strong evidence source, max confidence is 4 * 0.075 = 0.30 < 0.50 (guarantees LOW_EVIDENCE)
        strong_count = norm.strong_evidence_count()
        weak_count = norm.weak_evidence_count()
        confidence = min(1.0, (strong_count * 0.35) + (weak_count * 0.075))

        # Flag LOW_EVIDENCE if confidence below threshold
        evidence_flag = "OK" if confidence >= self.config.confidence_threshold else "LOW_EVIDENCE"

        return ProspectivityScore(
            cell_id=cell_id,
            score=round(weighted_score, 6),
            confidence=round(confidence, 6),
            evidence_flag=evidence_flag,
            breakdown=norm.breakdown(),
            strong_evidence_count=strong_count,
            weak_evidence_count=weak_count,
            evidence_sources={
                "geological": norm.geological_evidence_strength,
                "spectral": norm.spectral_evidence_strength,
                "structural": norm.structural_evidence_strength,
                "borehole": norm.borehole_evidence_strength,
                "geophysical": norm.geophysical_evidence_strength,
                "environmental": norm.environmental_evidence_strength,
            }
        )

    def score_mine_grid(
        self,
        db: Session,
        mine_id: str,
        save_predictions: bool = False,
    ) -> List[ProspectivityScore]:
        """
        Score all cells in a mine's grid.

        Args:
            db: SQLAlchemy session
            mine_id: Mine ID
            save_predictions: Whether to save results to predictions table

        Returns:
            List of ProspectivityScore for all cells
        """
        # Get all cells for this mine
        cells = db.query(MineCell).filter_by(mine_id=mine_id).all()
        if not cells:
            return []

        cell_ids = [c.cell_id for c in cells]

        # Bulk fetch all features for the mine cells to eliminate N+1 roundtrips
        geology_records = db.query(GeologyFeature).filter(GeologyFeature.cell_id.in_(cell_ids)).all()
        geology_map = {g.cell_id: g for g in geology_records}

        borehole_records = db.query(Borehole).filter(Borehole.cell_id.in_(cell_ids)).all()
        borehole_map = {b.cell_id: b for b in borehole_records}

        satellite_records = db.query(SatelliteFeature).filter(
            SatelliteFeature.cell_id.in_(cell_ids)
        ).order_by(SatelliteFeature.date.desc()).all()
        satellite_map = {}
        for s in satellite_records:
            if s.cell_id not in satellite_map:
                satellite_map[s.cell_id] = s

        scores = []
        predictions_to_save = []
        for cell in cells:
            score = self.score_cell(
                db,
                cell.cell_id,
                mine_id,
                geology=geology_map.get(cell.cell_id),
                satellite=satellite_map.get(cell.cell_id),
                borehole=borehole_map.get(cell.cell_id),
                preloaded=True,
            )
            scores.append(score)

            # Optionally save to database
            if save_predictions:
                predictions_to_save.append(
                    Prediction(
                        cell_id=score.cell_id,
                        mine_id=mine_id,
                        model_version="baseline_v1",
                        spatial_unit=score.cell_id,
                        prediction_type="prospectivity",
                        score=score.score,
                        confidence=score.confidence,
                        evidence={
                            "evidence_flag": score.evidence_flag,
                            "breakdown": score.breakdown,
                            "strong_evidence_count": score.strong_evidence_count,
                            "weak_evidence_count": score.weak_evidence_count,
                            "evidence_sources": score.evidence_sources,
                        }
                    )
                )

        if save_predictions and predictions_to_save:
            for pred in predictions_to_save:
                db.add(pred)
            db.commit()

        return scores

    def _extract_and_normalize_features(
        self,
        db: Session,
        cell_id: str,
        geology: Optional[GeologyFeature] = None,
        satellite: Optional[SatelliteFeature] = None,
        borehole: Optional[Borehole] = None,
        preloaded: bool = False,
    ) -> FeatureNormalization:
        """
        Extract and normalize all feature groups for a cell according to Build Spec B.1.

        Evidence classification rules:
        - Strong evidence: ONLY subsurface ground truth (boreholes with assays, high-resolution geophysics).
        - Weak evidence: Regional surface proxies (geological mapping, fault proximity, spectral indices, environmental).
        - None: Missing/unmeasured data.
        """
        norm = FeatureNormalization()

        if not preloaded:
            geology = db.query(GeologyFeature).filter_by(cell_id=cell_id).first()
            satellite = db.query(SatelliteFeature).filter_by(cell_id=cell_id).order_by(
                SatelliteFeature.date.desc()
            ).first()
            borehole = db.query(Borehole).filter_by(cell_id=cell_id).first()

        # ==================== GEOLOGICAL ====================
        # Regional surface proxy -> weak evidence when present
        if geology:
            distance_to_known = geology.distance_to_known_occurrence_m
            if distance_to_known is not None and distance_to_known < 5000:  # < 5km
                norm.geological_score = 0.8
                norm.geological_evidence_strength = "weak"
            elif distance_to_known is not None and distance_to_known < 20000:  # < 20km
                norm.geological_score = 0.5
                norm.geological_evidence_strength = "weak"
            elif distance_to_known is not None:
                norm.geological_score = 0.2
                norm.geological_evidence_strength = "weak"
            else:
                norm.geological_score = 0.0
                norm.geological_evidence_strength = "none"

            # Boost if favorable manganese-bearing lithology
            if geology.lithology and "manganese" in geology.lithology.lower():
                norm.geological_score = min(1.0, norm.geological_score + 0.3)
                norm.geological_evidence_strength = "weak"

        # ==================== SPECTRAL ====================
        # Optical satellite surface proxy -> weak evidence when present
        if satellite:
            if satellite.ndvi_anomaly is not None:
                # NDVI anomaly in [-1, 1]; negative anomaly suggests disturbance/mining signal
                norm.spectral_score = max(0.0, min(1.0, 1.0 - satellite.ndvi_anomaly))
                norm.spectral_evidence_strength = "weak"
            elif satellite.ndvi is not None:
                norm.spectral_score = max(0.0, min(1.0, 1.0 - satellite.ndvi))
                norm.spectral_evidence_strength = "weak"
            else:
                norm.spectral_score = 0.0
                norm.spectral_evidence_strength = "none"

        # ==================== STRUCTURAL ====================
        # Structural lineaments/fault proximity -> weak evidence when present
        if geology and geology.distance_to_fault_m is not None:
            distance_to_fault = geology.distance_to_fault_m
            if distance_to_fault < 10000:  # < 10km
                norm.structural_score = max(0.0, min(1.0, 1.0 - (distance_to_fault / 10000.0)))
                norm.structural_evidence_strength = "weak"
            else:
                norm.structural_score = 0.1
                norm.structural_evidence_strength = "weak"

        # ==================== BOREHOLE ====================
        # Subsurface drilling & core assays -> STRONG ground-truth evidence
        if borehole:
            if borehole.assay_grade_pct is not None:
                grade = borehole.assay_grade_pct
                if grade >= 40.0:
                    norm.borehole_score = 1.0
                elif grade >= 30.0:
                    norm.borehole_score = 0.6
                else:
                    norm.borehole_score = 0.2
                norm.borehole_evidence_strength = "strong"
            else:
                norm.borehole_score = 0.3
                norm.borehole_evidence_strength = "weak"

        # ==================== GEOPHYSICAL ====================
        # Subsurface geophysical surveys (ground magnetic, gravity, EM) -> STRONG when present
        # Currently not ingested -> stays 0.0 / "none"
        norm.geophysical_score = 0.0
        norm.geophysical_evidence_strength = "none"

        # ==================== ENVIRONMENTAL ====================
        # Surface environmental conditions (rainfall, soil moisture) -> weak evidence when present
        if satellite and satellite.rainfall_mm is not None:
            rainfall = satellite.rainfall_mm
            norm.environmental_score = max(0.0, min(1.0, 1.0 - (rainfall / 200.0)))
            norm.environmental_evidence_strength = "weak"
        elif satellite and satellite.soil_moisture is not None:
            norm.environmental_score = max(0.0, min(1.0, 1.0 - satellite.soil_moisture))
            norm.environmental_evidence_strength = "weak"

        return norm

    def _save_prediction(
        self,
        db: Session,
        score: ProspectivityScore,
        mine_id: str,
    ):
        """Save prospectivity score to database."""
        prediction = Prediction(
            cell_id=score.cell_id,
            mine_id=mine_id,
            model_version="baseline_v1",
            spatial_unit=score.cell_id,
            prediction_type="prospectivity",
            score=score.score,
            confidence=score.confidence,
            evidence={
                "evidence_flag": score.evidence_flag,
                "breakdown": score.breakdown,
                "strong_evidence_count": score.strong_evidence_count,
                "weak_evidence_count": score.weak_evidence_count,
                "evidence_sources": score.evidence_sources,
            }
        )
        db.add(prediction)


def get_exploration_map(
    db: Session,
    mine_id: str,
    model_version: str = "baseline_v1",
    save_predictions: bool = False,
) -> Dict[str, Any]:
    """
    Generate exploration prospectivity map for a mine grid (Module B.3 Output Contract).
    Matches the contract structure for GET /api/v1/exploration/map/{mine_id}.
    """
    scorer = ProspectivityScorer()
    cells = db.query(MineCell).filter_by(mine_id=mine_id).all()
    if not cells:
        return {
            "mine_id": mine_id,
            "model_version": model_version,
            "total_cells": 0,
            "scored_at": datetime.now(timezone.utc).isoformat(),
            "features": [],
            "summary": {
                "mean_score": 0.0,
                "high_prospectivity_cells": 0,
                "low_evidence_cells": 0,
                "ok_evidence_cells": 0,
            }
        }

    scores = scorer.score_mine_grid(db, mine_id, save_predictions=save_predictions)
    score_by_cell = {s.cell_id: s for s in scores}

    features = []
    high_prospectivity_count = 0
    low_evidence_count = 0
    ok_evidence_count = 0
    total_score = 0.0

    for cell in cells:
        s = score_by_cell.get(cell.cell_id)
        if not s:
            continue
        total_score += s.score
        if s.score >= 0.7:
            high_prospectivity_count += 1
        if s.evidence_flag == "LOW_EVIDENCE":
            low_evidence_count += 1
        else:
            ok_evidence_count += 1

        features.append({
            "cell_id": cell.cell_id,
            "centroid_lat": cell.centroid_lat,
            "centroid_lon": cell.centroid_lon,
            "geometry": str(cell.geom) if cell.geom is not None else None,
            "score": s.score,
            "confidence": s.confidence,
            "evidence_flag": s.evidence_flag,
            "breakdown": s.breakdown,
            "strong_evidence_count": s.strong_evidence_count,
            "weak_evidence_count": s.weak_evidence_count,
            "evidence_sources": s.evidence_sources,
        })

    n = len(features)
    mean_score = (total_score / n) if n > 0 else 0.0

    return {
        "mine_id": mine_id,
        "model_version": model_version,
        "total_cells": n,
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "features": features,
        "summary": {
            "mean_score": round(mean_score, 4),
            "high_prospectivity_cells": high_prospectivity_count,
            "low_evidence_cells": low_evidence_count,
            "ok_evidence_cells": ok_evidence_count,
        }
    }

