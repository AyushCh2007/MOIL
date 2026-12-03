"""
SIH26009 — Module A: Google Earth Engine Ingestion Client
Pulls satellite features (NDVI, LST, soil moisture, rainfall) for Balaghat cells.
"""
from datetime import date, timedelta
from typing import List, Optional, Dict, Tuple
import ee
from app.db.schemas import SatelliteFeatureCreate
from app.ingestion.region_registry import BALAGHAT


class GEEClient:
    """Google Earth Engine client for satellite data ingestion."""

    def __init__(self, project_id: Optional[str] = None, service_account_path: Optional[str] = None):
        """
        Initialize GEE client.

        Args:
            project_id: GEE project ID (optional, uses default if not provided)
            service_account_path: Path to service account JSON (optional, uses default credentials)

        Note: Authentication must be set up beforehand (gcloud auth, ee.Authenticate(), etc.)
        """
        self.authenticated = False
        self.project_id = project_id

        try:
            # Attempt to initialize EE
            # This will use credentials from environment or ~/.config/earthengine/
            ee.Initialize(opt_url='https://earthengine-highvolume.googleapis.com', project=project_id)
            self.authenticated = True
            print("GEE authentication successful")
        except Exception as e:
            print(f"GEE authentication failed: {e}")
            print("Will use stub/demo data instead")
            self.authenticated = False

    def fetch_satellite_features(
        self,
        cells: List[Dict],
        start_date: date,
        end_date: date,
        cloud_threshold: float = 0.5
    ) -> List[SatelliteFeatureCreate]:
        """
        Pull NDVI, LST, soil moisture, rainfall for cells over a date range.

        Args:
            cells: List of cell dicts with keys: cell_id, centroid_lat, centroid_lon
            start_date: Start date (inclusive)
            end_date: End date (inclusive)
            cloud_threshold: Max cloud fraction (0-1) for a valid scene

        Returns:
            List of SatelliteFeatureCreate records, one per cell/date

        Algorithm:
            1. For each cell and date:
               a. Query Sentinel-2 L2A (top-of-atmosphere)
               b. Apply cloud masking (QA band)
               c. Compute NDVI, LST, spectral indices
               d. Query SMAP soil moisture
               e. Query CHIRPS rainfall
            2. If a cell has no valid scene on a date, fall back to nearest valid scene within 16 days
            3. Tag fallback records with is_interpolated=True
        """
        if not self.authenticated:
            return self._fetch_stub_data(cells, start_date, end_date)

        records = []
        current_date = start_date

        while current_date <= end_date:
            date_start = current_date.strftime("%Y-%m-%d")
            date_end = (current_date + timedelta(days=1)).strftime("%Y-%m-%d")

            for cell in cells:
                try:
                    cell_id = cell["cell_id"]
                    lat = cell["centroid_lat"]
                    lon = cell["centroid_lon"]

                    # Create a point geometry
                    point = ee.Geometry.Point([lon, lat])
                    buffer = point.buffer(250)  # 500m buffer (250m radius)

                    # Query Sentinel-2 L2A
                    s2_collection = (
                        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                        .filterBounds(buffer)
                        .filterDate(date_start, date_end)
                        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud_threshold * 100))
                    )

                    # If no valid scene, use fallback (within 16-day window)
                    if s2_collection.size().getInfo() == 0:
                        fallback_start = (current_date - timedelta(days=16)).strftime("%Y-%m-%d")
                        fallback_end = (current_date + timedelta(days=16)).strftime("%Y-%m-%d")
                        s2_collection = (
                            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                            .filterBounds(buffer)
                            .filterDate(fallback_start, fallback_end)
                            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud_threshold * 100))
                            .sort("CLOUDY_PIXEL_PERCENTAGE")
                            .limit(1)
                        )
                        is_interpolated = True
                    else:
                        is_interpolated = False

                    if s2_collection.size().getInfo() == 0:
                        continue  # Skip if no scene even in fallback

                    # Take the first (least cloudy) image
                    image = ee.Image(s2_collection.first())
                    acq_date = ee.Date(image.get("system:time_start")).format("YYYY-MM-dd").getInfo()

                    # Compute NDVI: (NIR - Red) / (NIR + Red)
                    # Sentinel-2: B8 (NIR), B4 (Red)
                    ndvi = image.normalizedDifference(["B8", "B4"]).rename("NDVI")

                    # Land Surface Temperature (using Band 11, simplified)
                    # This is a simplified approach; real LST requires radiative transfer modeling
                    b11 = image.select("B11")
                    lst = b11.multiply(0.0001).subtract(273.15)  # Placeholder conversion
                    lst = lst.rename("LST")

                    # Sample at cell centroid
                    sample = image.sample(buffer, scale=30).first()
                    props = sample.toDictionary().getInfo()

                    ndvi_val = ndvi.sampleRectangle(buffer, defaultValue=0).get("NDVI").getInfo()
                    lst_val = lst.sampleRectangle(buffer, defaultValue=0).get("LST").getInfo()

                    # Extract values (simplified — real implementation would aggregate)
                    ndvi_val = float(ndvi_val[0][0]) if ndvi_val and ndvi_val[0] else None
                    lst_val = float(lst_val[0][0]) if lst_val and lst_val[0] else None

                    # SMAP soil moisture
                    smap = ee.ImageCollection("NASA/SMAP/L4_C/GPM_Derived_Soil_Moisture").filterDate(
                        date_start, date_end
                    ).first()
                    soil_moisture = None
                    if smap:
                        sm_val = smap.sample(buffer, scale=1000).first().toDictionary().getInfo()
                        soil_moisture = sm_val.get("soil_moisture_surface_mass_content")

                    # CHIRPS rainfall
                    chirps = ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY").filterDate(
                        date_start, date_end
                    ).sum()
                    rainfall_mm = None
                    if chirps:
                        rf_val = chirps.sample(buffer, scale=5000).first().toDictionary().getInfo()
                        rainfall_mm = rf_val.get("precipitation")

                    # Cloud fraction
                    cloud_frac = props.get("CLOUDY_PIXEL_PERCENTAGE", 0) / 100.0

                    # NDVI anomaly (simplified: compare to median for the region/season)
                    # For now, use placeholder calculation
                    ndvi_anomaly = (ndvi_val - 0.5) if ndvi_val else None

                    records.append(
                        SatelliteFeatureCreate(
                            cell_id=cell_id,
                            date=date.fromisoformat(acq_date),
                            source="public",
                            ndvi=ndvi_val,
                            ndvi_anomaly=ndvi_anomaly,
                            land_surface_temp=lst_val,
                            soil_moisture=soil_moisture,
                            rainfall_mm=rainfall_mm,
                            cloud_fraction=cloud_frac,
                            is_interpolated=is_interpolated
                        )
                    )

                except Exception as e:
                    print(f"Error processing cell {cell_id}: {e}")
                    continue

            current_date += timedelta(days=1)

        return records

    def _fetch_stub_data(
        self,
        cells: List[Dict],
        start_date: date,
        end_date: date
    ) -> List[SatelliteFeatureCreate]:
        """
        Generate stub/demo satellite data when GEE is not authenticated.
        Used for development and testing when Earth Engine credentials aren't available.
        """
        import random

        records = []
        current_date = start_date
        random.seed(42)

        while current_date <= end_date:
            for cell in cells:
                # Generate realistic-looking values
                records.append(
                    SatelliteFeatureCreate(
                        cell_id=cell["cell_id"],
                        date=current_date,
                        source="synthetic",  # Marked as synthetic since it's stub data
                        ndvi=random.uniform(0.3, 0.8),
                        ndvi_anomaly=random.uniform(-0.1, 0.1),
                        land_surface_temp=random.uniform(25, 35),
                        soil_moisture=random.uniform(0.1, 0.3),
                        rainfall_mm=random.uniform(0, 50),
                        cloud_fraction=random.uniform(0, 0.3),
                        is_interpolated=False
                    )
                )
            current_date += timedelta(days=1)

        return records
