"""
Reliability Monitor Module (FMEA-style).
This is the core reliability monitoring system, mirroring the tools used by
Ferrari's Endurance software team to ensure tool and data integrity during races.
Detects data dropouts, sensor anomalies, and logic errors.
"""

import logging
import pandas as pd
from database.db_handler import db_session, LapData, TelemetryAnomaly
from config import CRITICAL_GAP_LAPS, WARNING_SECTOR_STD_DEV


def _detect_telemetry_dropouts(db, df, session_id):
    """Internal helper to detect gaps in telemetry data."""
    anomalies_added = 0
    for driver in df['driver_number'].unique():
        driver_laps = df[df['driver_number'] == driver].sort_values('lap_number')
        lap_nums = driver_laps['lap_number'].tolist()

        for i in range(1, len(lap_nums)):
            gap = lap_nums[i] - lap_nums[i - 1]
            if gap > 1:
                severity = "CRITICAL" if gap >= CRITICAL_GAP_LAPS else "WARNING"
                db.add(TelemetryAnomaly(
                    session_id=session_id,
                    driver_number=driver,
                    lap_number=lap_nums[i - 1] + 1,
                    severity=severity,
                    anomaly_type="TELEMETRY_DROPOUT",
                    description=f"Missing telemetry for {gap - 1} laps starting at lap "
                                f"{lap_nums[i - 1] + 1}."
                ))
                anomalies_added += 1
    return anomalies_added


def _detect_sector_outliers(db, df, session_id):
    """Internal helper to detect sector time outliers using standard deviation."""
    anomalies_added = 0
    for driver in df['driver_number'].unique():
        # Only analyze non-pit laps for sector pace outliers
        driver_df = df[(df['driver_number'] == driver) &
                       (~df['pit_in']) & (~df['pit_out'])].copy()

        for sector in ['s1', 's2', 's3']:
            if driver_df[sector].isnull().all():
                continue

            mean_time = driver_df[sector].mean()
            std_time = driver_df[sector].std()

            # Find outliers
            outliers = driver_df[
                (driver_df[sector] > mean_time + WARNING_SECTOR_STD_DEV * std_time) |
                (driver_df[sector] < mean_time - WARNING_SECTOR_STD_DEV * std_time)
            ]

            for _, row in outliers.iterrows():
                db.add(TelemetryAnomaly(
                    session_id=session_id,
                    driver_number=driver,
                    lap_number=int(row['lap_number']),
                    severity="WARNING",
                    anomaly_type="SECTOR_OUTLIER",
                    description=f"{sector.upper()} time {row[sector]:.2f}s is > "
                                f"{WARNING_SECTOR_STD_DEV} std dev from mean."
                ))
                anomalies_added += 1
    return anomalies_added


def _detect_data_inconsistencies(db, df, session_id):
    """Internal helper to detect missing metadata like tyre compounds."""
    anomalies_added = 0
    inconsistent_laps = df[
        (df['compound'].isnull() | (df['compound'] == 'UNKNOWN')) &
        (~df['pit_out'])
    ]
    for _, row in inconsistent_laps.iterrows():
        db.add(TelemetryAnomaly(
            session_id=session_id,
            driver_number=row['driver_number'],
            lap_number=int(row['lap_number']),
            severity="INFO",
            anomaly_type="MISSING_COMPOUND",
            description="Tyre compound data missing or unknown."
        ))
        anomalies_added += 1
    return anomalies_added


def run_fmea_analysis(session_id: int):
    """
    Runs a comprehensive Failure Mode and Effects Analysis (FMEA) on telemetry.

    Args:
        session_id: The ID of the session to analyze.

    Returns:
        dict: Summary of anomalies found.
    """
    with db_session() as db:
        # Clear existing anomalies for this run
        db.query(TelemetryAnomaly).filter_by(session_id=session_id).delete()

        laps_query = db.query(LapData).filter_by(session_id=session_id).all()
        if not laps_query:
            logging.warning("No laps found for FMEA analysis.")
            return {}

        # Convert to dicts INSIDE session context
        lap_data = [
            {
                'id': lap.id,
                'driver_number': lap.driver_number,
                'lap_number': lap.lap_number,
                'lap_time': lap.lap_time_seconds,
                's1': lap.sector1_time,
                's2': lap.sector2_time,
                's3': lap.sector3_time,
                'stint': lap.stint,
                'compound': lap.compound,
                'speed_variance': lap.speed_variance,
                'pit_in': lap.is_pit_in_lap,
                'pit_out': lap.is_pit_out_lap
            }
            for lap in laps_query
        ]

        df = pd.DataFrame(lap_data)

        count = 0
        count += _detect_telemetry_dropouts(db, df, session_id)
        count += _detect_sector_outliers(db, df, session_id)
        count += _detect_data_inconsistencies(db, df, session_id)

        # Generate Reliability Report - Query and process INSIDE session context
        anomalies_query = db.query(TelemetryAnomaly).filter_by(session_id=session_id).all()
        anomaly_list = [{'severity': a.severity} for a in anomalies_query]

    # Process counts outside session context
    critical_count = sum(1 for a in anomaly_list if a['severity'] == 'CRITICAL')
    warning_count = sum(1 for a in anomaly_list if a['severity'] == 'WARNING')
    info_count = sum(1 for a in anomaly_list if a['severity'] == 'INFO')

    total_laps = len(lap_data)
    completeness = ((total_laps - critical_count) / total_laps * 100) if total_laps > 0 else 0

    return {
        "total_anomalies": count,
        "critical": critical_count,
        "warning": warning_count,
        "info": info_count,
        "data_completeness_pct": round(completeness, 2)
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run_fmea_analysis(1))
