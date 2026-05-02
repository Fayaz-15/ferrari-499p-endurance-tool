"""
Static Charts Module.
Generates static Matplotlib and Seaborn charts for reporting.
Ensures directory existence and provides save confirmations.
"""

from pathlib import Path
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from database.db_handler import db_session, LapData, TelemetryAnomaly
from config import BASE_DIR


def _save_lap_time_comparison(df, output_dir):
    """Saves the lap time comparison line plot."""
    plt.figure(figsize=(12, 6))
    sns.lineplot(data=df, x='lap_number', y='lap_time', hue='driver')
    plt.title('Lap Time Comparison: Car 16 vs Car 55')
    plt.xlabel('Lap Number')
    plt.ylabel('Lap Time (s)')
    fname = "lap_time_comparison.png"
    plt.savefig(output_dir / fname)
    print(f"Saved: screenshots/{fname}")
    plt.close()


def _save_tyre_degradation(df, output_dir):
    """Saves the tyre degradation scatter plot."""
    plt.figure(figsize=(12, 6))
    sns.scatterplot(data=df, x='lap_number', y='lap_time', hue='compound', style='driver')
    plt.title('Tyre Degradation Curves')
    plt.xlabel('Lap Number')
    plt.ylabel('Lap Time (s)')
    fname = "tyre_degradation_curves.png"
    plt.savefig(output_dir / fname)
    print(f"Saved: screenshots/{fname}")
    plt.close()


def _save_sector_heatmap(df, output_dir):
    """Saves the average sector times heatmap."""
    sector_df = df.dropna(subset=['s1', 's2', 's3']).groupby('driver')[['s1', 's2', 's3']].mean()
    if not sector_df.empty:
        plt.figure(figsize=(8, 4))
        sns.heatmap(sector_df, annot=True, cmap='coolwarm', fmt=".2f")
        plt.title('Average Sector Times Heatmap')
        fname = "sector_heatmap.png"
        plt.savefig(output_dir / fname)
        print(f"Saved: screenshots/{fname}")
        plt.close()
        return True
    return False


def _save_anomaly_distribution(anomaly_data, output_dir):
    """
    Saves the FMEA anomaly distribution pie chart.
    Args:
        anomaly_data: List of dicts with severity info.
    """
    if not anomaly_data:
        return False
    adf = pd.DataFrame(anomaly_data)
    counts = adf['severity'].value_counts()

    # Map colors based on index
    color_map = {'CRITICAL': 'red', 'WARNING': 'orange', 'INFO': 'blue'}
    colors = [color_map.get(x, 'gray') for x in counts.index]

    plt.figure(figsize=(6, 6))
    plt.pie(counts, labels=counts.index, autopct='%1.1f%%', colors=colors)
    plt.title('FMEA Anomaly Distribution')
    fname = "fmea_anomaly_distribution.png"
    plt.savefig(output_dir / fname)
    print(f"Saved: screenshots/{fname}")
    plt.close()
    return True


def generate_static_charts(session_id: int):
    """
    Generates and saves the required static charts to the /screenshots/ folder.

    Args:
        session_id: The database session ID.

    Returns:
        int: Number of charts successfully saved.
    """
    with db_session() as db:
        laps = db.query(LapData).filter_by(session_id=session_id).all()
        # Convert SQLAlchemy objects to dicts INSIDE the session
        lap_data = [{
            'driver': lap.driver_number,
            'stint': lap.stint,
            'lap_number': lap.lap_number,
            'lap_time': lap.lap_time_seconds,
            's1': lap.sector1_time,
            's2': lap.sector2_time,
            's3': lap.sector3_time,
            'compound': lap.compound
        } for lap in laps if lap.lap_time_seconds is not None]

        anomalies = db.query(TelemetryAnomaly).filter_by(session_id=session_id).all()
        # Convert anomalies to dicts INSIDE the session
        anomaly_data = [{'severity': a.severity} for a in anomalies]

    if not lap_data:
        print("Pipeline Warning: No lap data found in database to generate static charts.")
        return 0

    df = pd.DataFrame(lap_data)

    output_dir = Path(BASE_DIR) / "screenshots"
    output_dir.mkdir(parents=True, exist_ok=True)

    charts_saved = 0
    try:
        _save_lap_time_comparison(df, output_dir)
        charts_saved += 1

        _save_tyre_degradation(df, output_dir)
        charts_saved += 1

        if _save_sector_heatmap(df, output_dir):
            charts_saved += 1

        if _save_anomaly_distribution(anomaly_data, output_dir):
            charts_saved += 1

    except (OSError, ValueError, TypeError) as e:
        print(f"Static Chart Error: Failed to save charts. {e}")

    return charts_saved
