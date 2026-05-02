"""
Stint & Tyre Analysis Module.
Mirrors 499P ERS and tyre management by calculating degradation curves
and ERS deployment proxies.
"""

import pandas as pd
from database.db_handler import db_session, LapData


def get_tyre_degradation(session_id: int, driver_number: str):
    """
    Calculates tyre degradation slope per stint for a driver.

    Args:
        session_id (int): The database session ID.
        driver_number (str): The driver's car number.

    Returns:
        pd.DataFrame: DataFrame containing stint, tyre_life, lap_time, and compound.
    """
    with db_session() as db:
        laps = db.query(LapData).filter_by(
            session_id=session_id,
            driver_number=driver_number,
            is_pit_in_lap=False,
            is_pit_out_lap=False
        ).all()

        # Convert to dicts INSIDE session context to avoid DetachedInstanceError
        lap_data = [
            {
                'stint': lap.stint,
                'tyre_life': lap.tyre_life,
                'lap_time': lap.lap_time_seconds,
                'compound': lap.compound
            }
            for lap in laps
        ]

    if not lap_data:
        return pd.DataFrame()

    # Filter for valid lap times outside the session context
    return pd.DataFrame([lap for lap in lap_data if lap['lap_time'] is not None])


def get_ers_proxy_data(session_id: int):
    """
    Returns speed variance data as a proxy for ERS deployment/clipping patterns.

    Args:
        session_id (int): The database session ID.

    Returns:
        pd.DataFrame: DataFrame containing driver, lap, and speed_variance.
    """
    with db_session() as db:
        laps = db.query(LapData).filter_by(session_id=session_id).all()

        # Convert to dicts INSIDE session context to avoid DetachedInstanceError
        lap_data = [
            {
                'driver': lap.driver_number,
                'lap': lap.lap_number,
                'speed_variance': lap.speed_variance
            }
            for lap in laps
        ]

    if not lap_data:
        return pd.DataFrame()

    # Filter for valid speed variance outside the session context
    return pd.DataFrame([lap for lap in lap_data if lap['speed_variance'] is not None])
