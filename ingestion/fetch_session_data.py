"""
Data Ingestion Module.
Fetches raw telemetry data using FastF1, processes it into a normalized format,
and inserts it into the SQLite database.
"""

import logging
import fastf1
import pandas as pd
from tqdm import tqdm
from config import YEAR, EVENT, SESSION, DRIVERS, FASTF1_CACHE_DIR
from database.db_handler import init_db, db_session, SessionData, LapData

# Enable FastF1 caching
fastf1.Cache.enable_cache(str(FASTF1_CACHE_DIR))

# Suppress FastF1 warnings for clean output
logging.getLogger("fastf1").setLevel(logging.ERROR)


def _map_lap_to_model(lap, session_id):
    """Internal helper to convert a FastF1 lap series to a LapData model."""
    driver = str(lap['DriverNumber'])
    lap_num = int(lap['LapNumber'])

    # Extract lap time in seconds
    lap_time_secs = lap['LapTime'].total_seconds() if pd.notnull(lap['LapTime']) else None
    s1_secs = lap['Sector1Time'].total_seconds() if pd.notnull(lap['Sector1Time']) else None
    s2_secs = lap['Sector2Time'].total_seconds() if pd.notnull(lap['Sector2Time']) else None
    s3_secs = lap['Sector3Time'].total_seconds() if pd.notnull(lap['Sector3Time']) else None

    # Extract Speed Variance (ERS Proxy)
    speed_variance = None
    if pd.notnull(lap['LapTime']):
        try:
            telemetry = lap.get_telemetry()
            if not telemetry.empty:
                speed_variance = float(telemetry['Speed'].var())
        except (ValueError, KeyError, RuntimeError):
            pass

    return LapData(
        session_id=session_id,
        driver_number=driver,
        lap_number=lap_num,
        lap_time_seconds=lap_time_secs,
        sector1_time=s1_secs,
        sector2_time=s2_secs,
        sector3_time=s3_secs,
        stint=int(lap['Stint']) if pd.notnull(lap['Stint']) else None,
        compound=str(lap['Compound']) if pd.notnull(lap['Compound']) else None,
        tyre_life=int(lap['TyreLife']) if pd.notnull(lap['TyreLife']) else None,
        is_pit_out_lap=bool(pd.notnull(lap['PitOutTime'])),
        is_pit_in_lap=bool(pd.notnull(lap['PitInTime'])),
        speed_variance=speed_variance
    )


def fetch_and_process_data():
    """
    Fetches FastF1 data, cleans it, and populates the database.

    Returns:
        bool: True if ingestion was successful, False otherwise.
    """
    logging.info("Fetching data for %s %s - Session %s...", YEAR, EVENT, SESSION)

    try:
        session_obj = fastf1.get_session(YEAR, EVENT, SESSION)
        session_obj.load(telemetry=True, laps=True, weather=False)
    except Exception as e:
        logging.error("Failed to fetch session data: %s", e)
        return False

    with db_session() as db:
        # 0. Clean Slate: Delete all existing laps
        db.query(LapData).delete()

        # 1. Create or get Session Record
        session_record = db.query(SessionData).filter_by(
            year=YEAR, event_name=EVENT, session_type=SESSION
        ).first()

        if not session_record:
            session_record = SessionData(year=YEAR, event_name=EVENT, session_type=SESSION)
            db.add(session_record)
            db.flush()

        session_id = session_record.id

        # 2. Process Laps for Target Drivers
        logging.info("Processing laps for drivers: %s", DRIVERS)
        try:
            target_laps = session_obj.laps.pick_drivers(DRIVERS)
        except (ValueError, KeyError) as e:
            logging.error("Could not extract laps for drivers %s: %s", DRIVERS, e)
            return False

        print("Extracting telemetry for all laps...")
        for _, lap in tqdm(target_laps.iterrows(), total=len(target_laps), desc="Processing Laps"):
            try:
                new_lap = _map_lap_to_model(lap, session_id)
                db.add(new_lap)
            except (ValueError, TypeError) as e:
                logging.error("Failed to map lap for driver %s: %s", lap['DriverNumber'], e)

        logging.info("Data ingestion completed successfully.")

    return True


if __name__ == "__main__":
    init_db()
    fetch_and_process_data()
