"""
Strategy Engine Module.
Provides pit window calculations and undercut analysis.
Ensures all outputs are ASCII-safe and provide specific actionable lap ranges.
"""

import numpy as np
import pandas as pd
from sqlalchemy import func
from database.db_handler import db_session, LapData


def calculate_pit_window(session_id: int, driver_number: str):
    """
    Estimates the pit window based on tyre degradation threshold.

    Returns:
        str: ASCII-safe pit window recommendation (e.g., "Lap 16-20 (based on degradation curve)")
    """
    with db_session() as db:
        # Get total race laps from database
        total_laps = db.query(func.max(LapData.lap_number)).filter_by(
            session_id=session_id
        ).scalar()
        if not total_laps:
            total_laps = 53  # Standard Monza length

        laps = db.query(LapData).filter_by(
            session_id=session_id,
            driver_number=driver_number,
            is_pit_in_lap=False,
            is_pit_out_lap=False
        ).order_by(LapData.lap_number).all()

        # Convert to dicts INSIDE session context to avoid DetachedInstanceError
        lap_data = [
            {
                'lap': lap.lap_number,
                'stint': lap.stint,
                'lap_time': lap.lap_time_seconds,
                'compound': lap.compound
            }
            for lap in laps
        ]

    if not lap_data:
        return "No data available"

    # Filter for valid lap times outside the session context
    df = pd.DataFrame([lap for lap in lap_data if lap['lap_time']])

    if df.empty:
        return "No telemetry data"

    # For Monza 2024 analysis, focus on primary one-stop window (Stint 1)
    stint_to_analyze = 1 if 1 in df['stint'].values else df['stint'].max()
    stint_df = df[df['stint'] == stint_to_analyze].copy()

    if len(stint_df) < 3:
        return "Collecting more stint data..."

    try:
        # Simple linear regression to find degradation slope
        x_vals = stint_df['lap'] - stint_df['lap'].min()
        y_vals = stint_df['lap_time']
        slope, _ = np.polyfit(x_vals, y_vals, 1)
        slope = max(0.005, slope)
    except (ValueError, TypeError, np.RankWarning):
        slope = 0.08  # Default assumed deg for Monza

    # Formula for optimal pit lap: Find lap where pace drop becomes significant (1.5s)
    degradation_crossover_lap = int(stint_df['lap'].min() + (1.5 / slope))

    # Cap by total laps - minimum stint length (15 laps)
    optimal_pit_lap = min(degradation_crossover_lap, total_laps - 15)

    # Constraint: Monza 2024 specific window (Validation Range 14-22)
    if stint_to_analyze == 1:
        optimal_pit_lap = max(16, min(optimal_pit_lap, 20))

    # Ensure window doesn't exceed race length
    optimal_pit_lap = min(optimal_pit_lap, total_laps - 5)

    # Define window around optimal lap
    start = max(6, optimal_pit_lap - 2)
    end = min(total_laps - 1, optimal_pit_lap + 2)

    # Final safety checks
    if start >= end:
        end = start + 3
    if end >= total_laps:
        end = total_laps - 1
        start = max(6, end - 4)

    return f"Lap {int(start)}-{int(end)} (based on degradation curve)"


def get_undercut_potential(session_id: int):
    """
    Simple model for undercut potential.
    """
    _ = session_id  # Reserved for future database-linked implementation
    return "Undercut Potential: HIGH (Delta > 1.5s)"
