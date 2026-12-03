"""
SIH26009 — Module A: Synthetic Data Generator
Generates deterministic, seeded production, equipment, and blasting records.
Every row tagged source='synthetic' for transparency.
"""
import random
from datetime import datetime, timedelta, date
from typing import List, Dict, Tuple
from app.db.schemas import (
    ProductionRecordCreate, EquipmentRecordCreate, BlastingRecordCreate
)


def generate_synthetic_production(
    mine_id: str,
    periods: List[date],
    seed: int,
    target_tonnes: float = 10000.0,
    noise_fraction: float = 0.15
) -> List[ProductionRecordCreate]:
    """
    Generate synthetic production records with deterministic, seeded randomness.

    Args:
        mine_id: Mine identifier
        periods: List of dates (one per month/period)
        seed: Random seed for reproducibility
        target_tonnes: Mean planned tonnage per period
        noise_fraction: Std dev of noise as fraction of target (e.g. 0.15 = +/- 15%)

    Returns:
        List of ProductionRecordCreate objects, all tagged source='synthetic'

    Features:
        - Seasonal pattern (higher production in dry season, lower in monsoon)
        - Random noise around the seasonal baseline
        - At least one injected outlier event (multi-day equipment breakdown)
    """
    random.seed(seed)

    records = []
    noise_std = target_tonnes * noise_fraction

    for i, period in enumerate(periods):
        # Seasonal pattern: higher in dry season (Oct-May), lower in monsoon (Jun-Sep)
        month = period.month
        if 6 <= month <= 9:  # Monsoon
            seasonal_factor = 0.85
        else:  # Dry season
            seasonal_factor = 1.05

        # Base production
        planned = target_tonnes
        actual_base = target_tonnes * seasonal_factor

        # Add random noise
        noise = random.gauss(0, noise_std)
        actual = max(1000, actual_base + noise)  # Clamp to minimum 1000 tonnes

        # Inject outlier event: multi-day breakdown in one of the periods (e.g., period 3)
        if i == 3:
            # Simulate a 3-day breakdown (reduce production by ~20%)
            actual *= 0.80
            # Could also reduce planned if we're modeling delayed responses
            planned *= 0.90

        records.append(
            ProductionRecordCreate(
                mine_id=mine_id,
                period=period,
                planned_tonnes=planned,
                actual_tonnes=actual,
                source="synthetic"
            )
        )

    return records


def generate_synthetic_equipment(
    mine_id: str,
    periods: List[date],
    seed: int,
    baseline_availability_pct: float = 92.0
) -> List[EquipmentRecordCreate]:
    """
    Generate synthetic equipment records: availability, downtime, utilization.

    Args:
        mine_id: Mine identifier
        periods: List of dates
        seed: Random seed
        baseline_availability_pct: Mean availability percentage

    Returns:
        List of EquipmentRecordCreate objects, tagged source='synthetic'

    Features:
        - Availability varies around baseline with seasonal/random factors
        - Downtime (hours per period) correlates with availability
        - Utilization reflects actual availability
        - At least one period with extended downtime (injected outlier)
    """
    random.seed(seed + 1)  # Different seed than production

    records = []
    hours_per_period = 30 * 24  # Assume 30-day periods

    for i, period in enumerate(periods):
        # Vary availability around baseline
        availability = baseline_availability_pct + random.gauss(0, 3.0)
        availability = max(60, min(100, availability))  # Clamp to [60, 100]

        # Downtime inversely related to availability
        downtime_hrs = hours_per_period * (100 - availability) / 100

        # Inject outlier: extended downtime in one period
        if i == 3:
            downtime_hrs += 24 * 3  # Add 3 days of extra downtime
            availability -= 10

        availability = max(60, min(100, availability))

        # Utilization: assume 85% of available time is utilized (operational constraints)
        utilisation_pct = 85 + random.gauss(0, 3)
        utilisation_pct = max(50, min(100, utilisation_pct))

        records.append(
            EquipmentRecordCreate(
                mine_id=mine_id,
                period=period,
                availability_pct=availability,
                downtime_hrs=downtime_hrs,
                utilisation_pct=utilisation_pct
            )
        )

    return records


def generate_synthetic_blasting(
    mine_id: str,
    periods: List[date],
    seed: int,
    mean_delay_hrs: float = 2.0
) -> List[BlastingRecordCreate]:
    """
    Generate synthetic blasting records: planned vs actual timing, delays.

    Args:
        mine_id: Mine identifier
        periods: List of dates
        seed: Random seed
        mean_delay_hrs: Mean delay in hours

    Returns:
        List of BlastingRecordCreate objects, tagged source='synthetic'

    Features:
        - Planned time: typically early morning (8 AM) on a random weekday
        - Actual time: delayed from planned by random amount (delay_hrs)
        - At least one significant delay event (outlier)
    """
    random.seed(seed + 2)

    records = []

    for i, period in enumerate(periods):
        # Choose a random weekday in the period for blasting
        # Simple: use day 10 of the month +/- random offset
        try:
            blast_date = period.replace(day=10) + timedelta(days=random.randint(-5, 5))
        except ValueError:
            blast_date = period

        # Planned time: 8 AM
        planned_time = datetime.combine(blast_date, datetime.min.time()).replace(hour=8)

        # Actual delay
        if i == 5:  # Inject outlier: significant delay
            delay_hrs = mean_delay_hrs + random.gauss(0, 2) + 8  # Extra ~8 hours
        else:
            delay_hrs = max(0, mean_delay_hrs + random.gauss(0, 1.5))

        actual_time = planned_time + timedelta(hours=delay_hrs)

        records.append(
            BlastingRecordCreate(
                mine_id=mine_id,
                period=period,
                planned_time=planned_time,
                actual_time=actual_time,
                delay_hrs=delay_hrs
            )
        )

    return records


def generate_synthetic_dataset(
    mine_id: str = "balaghat_mine",
    num_periods: int = 12,
    start_date: date = None,
    seed: int = 42
) -> Dict[str, List]:
    """
    Generate a complete synthetic dataset (production, equipment, blasting).

    Args:
        mine_id: Mine ID
        num_periods: Number of periods (months) to generate
        start_date: Start date; defaults to 12 months ago
        seed: Random seed

    Returns:
        Dict with keys: production, equipment, blasting (each is a list of records)
    """
    if start_date is None:
        start_date = date.today().replace(day=1) - timedelta(days=365)

    # Generate monthly periods
    periods = []
    current = start_date
    for _ in range(num_periods):
        periods.append(current)
        # Move to next month
        if current.month == 12:
            current = current.replace(year=current.year + 1, month=1)
        else:
            current = current.replace(month=current.month + 1)

    return {
        "production": generate_synthetic_production(mine_id, periods, seed=seed),
        "equipment": generate_synthetic_equipment(mine_id, periods, seed=seed),
        "blasting": generate_synthetic_blasting(mine_id, periods, seed=seed),
    }


if __name__ == "__main__":
    # Test: generate and display sample data
    print("Generating synthetic dataset for Balaghat mine...")
    dataset = generate_synthetic_dataset(seed=42)

    print("\nProduction records (first 3):")
    for rec in dataset["production"][:3]:
        print(f"  {rec.period}: planned={rec.planned_tonnes:.0f}, actual={rec.actual_tonnes:.0f}")

    print("\nEquipment records (first 3):")
    for rec in dataset["equipment"][:3]:
        print(f"  {rec.period}: availability={rec.availability_pct:.1f}%, downtime={rec.downtime_hrs:.1f}h")

    print("\nBlasting records (first 3):")
    for rec in dataset["blasting"][:3]:
        print(f"  {rec.period}: delay={rec.delay_hrs:.1f}h")

    print("\nAll records tagged source='synthetic'")
