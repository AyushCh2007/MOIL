"""
SIH26009 — Region Registry Configuration
Defines data-available zones (Balaghat as primary, optional other zones) and their characteristics.
Used by Module A (ingestion) to determine which zones get full pipeline coverage vs low-confidence fallback.
"""
from dataclasses import dataclass
from typing import Optional, Dict, Tuple, List
from datetime import date


@dataclass
class RegionConfig:
    """Configuration for a data-available region."""
    region_id: str
    name: str
    state: str
    is_primary: bool  # Primary regions get full pipeline coverage
    has_public_data: bool  # Has published public satellite/geological data
    has_ground_truth: bool  # Has borehole/field validation data
    bounds: Tuple[float, float, float, float]  # (min_lat, max_lat, min_lon, max_lon)
    default_grid_cell_m: int = 500  # Default cell size in meters
    evidence_flag: str = "OK"  # "OK" for primary, "LOW_EVIDENCE" for others
    description: str = ""

    @property
    def default_evidence_flag(self) -> str:
        return self.evidence_flag


# ==================== REGION REGISTRY ====================

# Primary region: Balaghat
# Rationale: Published remote-sensing prospectivity literature exists; historical mining presence;
# scientifically defensible choice for SIH hackathon prototype.
BALAGHAT = RegionConfig(
    region_id="balaghat",
    name="Balaghat Manganese Belt",
    state="Madhya Pradesh",
    is_primary=True,
    has_public_data=True,
    has_ground_truth=False,  # Set to True if we later get authorized MOIL data
    bounds=(22.3, 22.491, 80.5, 80.691),  # Balaghat mine AOI (~1800 cells at 500m grid)
    evidence_flag="OK",
    description="Primary demonstration region with published peer-reviewed remote-sensing prospectivity studies."
)

# Optional secondary regions (expand only if public data coverage verified)
# Currently disabled — would add regions only if published studies/geological data confirmed
OPTIONAL_REGIONS: Dict[str, RegionConfig] = {
    # Example — do NOT add without verifying actual public data coverage
    # "nagpur": RegionConfig(
    #     region_id="nagpur",
    #     name="Nagpur Manganese Belt",
    #     state="Maharashtra",
    #     is_primary=False,
    #     has_public_data=True,  # Verify before enabling
    #     has_ground_truth=False,
    #     bounds=(20.5, 21.5, 79.0, 80.0),
    #     evidence_flag="LOW_EVIDENCE",
    #     description="Secondary region with limited public data coverage."
    # )
}

# Complete registry: primary + active secondary regions
REGION_REGISTRY: Dict[str, RegionConfig] = {
    BALAGHAT.region_id: BALAGHAT,
    **OPTIONAL_REGIONS
}
REGIONS = REGION_REGISTRY


def get_region(region_id: str) -> Optional[RegionConfig]:
    """Fetch region config by ID."""
    return REGION_REGISTRY.get(region_id)


def get_all_regions() -> List[RegionConfig]:
    """Get all configured regions."""
    return list(REGION_REGISTRY.values())


def get_primary_region() -> RegionConfig:
    """Get the primary (fully data-available) region."""
    primaries = [r for r in REGION_REGISTRY.values() if r.is_primary]
    if not primaries:
        raise ValueError("No primary region configured")
    return primaries[0]


def is_region_fully_available(region_id: str) -> bool:
    """Check if region has full data availability (is primary)."""
    region = get_region(region_id)
    return region is not None and region.is_primary


# ==================== BALAGHAT GRID GENERATION ====================

def generate_balaghat_grid(cell_size_m: int = 500) -> List[Dict]:
    """
    Generate a 500m x 500m fixed mine-cell grid for Balaghat region.
    Returns list of cell definitions with cell_id, centroid_lat, centroid_lon, and polygon geometry.

    Uses approximate Balaghat bounds (22.0–23.0°N, 80.0–81.5°E).
    Grid cells are identified by a (row, col) index.
    """
    import numpy as np
    from shapely.geometry import box

    min_lat, max_lat, min_lon, max_lon = BALAGHAT.bounds

    # Convert 500m to approximate degrees (1 degree ≈ 111 km at equator)
    cell_size_degrees = cell_size_m / 111000.0

    # Generate grid
    lats = np.arange(min_lat, max_lat, cell_size_degrees)
    lons = np.arange(min_lon, max_lon, cell_size_degrees)

    cells = []
    for row, lat in enumerate(lats):
        for col, lon in enumerate(lons):
            cell_id = f"balaghat_{row:04d}_{col:04d}"
            centroid_lat = lat + cell_size_degrees / 2
            centroid_lon = lon + cell_size_degrees / 2

            # Create polygon (GeoJSON)
            poly = box(lon, lat, lon + cell_size_degrees, lat + cell_size_degrees)
            geom_geojson = {
                "type": "Polygon",
                "coordinates": [list(poly.exterior.coords)]
            }

            cells.append({
                "cell_id": cell_id,
                "mine_id": "balaghat_mine",
                "centroid_lat": centroid_lat,
                "centroid_lon": centroid_lon,
                "geom": geom_geojson
            })

    return cells


# Example usage (for testing/initialization)
if __name__ == "__main__":
    print(f"Primary region: {get_primary_region().name}")
    print(f"Total regions: {len(REGION_REGISTRY)}")
    print()
    print("Generating Balaghat grid sample (first 5 cells)...")
    grid = generate_balaghat_grid()
    for cell in grid[:5]:
        print(f"  {cell['cell_id']}: ({cell['centroid_lat']:.4f}, {cell['centroid_lon']:.4f})")
    print(f"  ... (total: {len(grid)} cells)")
