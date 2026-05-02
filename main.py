"""
Main Entry Point for the Ferrari 499P Data Intelligence Tool.
Runs the ingestion, FMEA analysis, and generates static charts.
Integrates SQLite and MongoDB as primary/secondary data stores.
"""

import logging
import sys
import time
from database.db_handler import init_db, db_session, SessionData, LapData, TelemetryAnomaly
from database.mongo_handler import MongoHandler
from ingestion.fetch_session_data import fetch_and_process_data
from analysis.reliability_monitor import run_fmea_analysis
from analysis.strategy_engine import calculate_pit_window
from visualisation.static_charts import generate_static_charts
from config import YEAR, EVENT, SESSION, DRIVERS

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)


def _log_to_mongo(mongo, session_id, fmea_results, laps_count, elapsed):
    """Internal helper to handle secondary MongoDB logging."""
    # 1. Log Session Metadata
    session_meta = {
        "session_name": f"{YEAR} {EVENT} {SESSION}",
        "total_laps": laps_count,
        "drivers": DRIVERS,
        "data_completeness": fmea_results.get('data_completeness_pct', 0),
        "processing_time": elapsed
    }
    mongo.log_session(session_meta)

    # 2. Log individual anomalies
    with db_session() as db:
        anomalies = db.query(TelemetryAnomaly).filter_by(session_id=session_id).all()
        for anomaly in anomalies:
            mongo.log_anomaly({
                "driver": anomaly.driver_number,
                "lap": anomaly.lap_number,
                "severity": anomaly.severity,
                "anomaly_type": anomaly.anomaly_type,
                "description": anomaly.description
            })


def _print_report(laps_count, fmea_results, pit_16, pit_55, elapsed, charts_saved):
    """Prints the final execution report to the terminal."""
    print("\n" + "=" * 45)
    print(" FERRARI 499P DATA INTELLIGENCE TOOL")
    print(" Pipeline Execution Report")
    print("=" * 45)
    print(f" Session: {YEAR} {EVENT} - {SESSION}")
    print(" Drivers: Leclerc (16), Sainz (55)")
    print(f" Total Laps: {laps_count}")
    print(f" Data Completeness: {fmea_results.get('data_completeness_pct', 0):.1f}%")
    print(f" FMEA Anomalies: {fmea_results.get('total_anomalies', 0)} "
          f"({fmea_results.get('critical', 0)} Crit)")
    print(f" Pit Windows: Car 16 {pit_16} | Car 55 {pit_55}")
    print(f" Processing Time: {elapsed:.1f}s")
    print(f" Static Charts: {charts_saved} saved to /screenshots/")
    print(" Dashboard: http://localhost:8050")
    print(" REST API: http://localhost:5000")
    print("=" * 45 + "\n")


def main():
    """Executes the Ferrari 499P telemetry pipeline and prints a summary report."""
    start_time = time.time()

    # Initialize Databases
    init_db()
    mongo = MongoHandler()

    # Run Data Ingestion
    if not fetch_and_process_data():
        logging.error("Ingestion failed. Exiting.")
        return

    with db_session() as db:
        session_record = db.query(SessionData).order_by(SessionData.id.desc()).first()

        if session_record:
            # Capture ID inside the session context to avoid DetachedInstanceError
            session_id = session_record.id

            # Run FMEA Analysis
            fmea_results = run_fmea_analysis(session_id)

            # Generate Visual Reports
            charts_saved = generate_static_charts(session_id)

            # Calculate summary metrics
            laps_count = db.query(LapData).filter_by(session_id=session_id).count()
            pit_16 = calculate_pit_window(session_id, '16')
            pit_55 = calculate_pit_window(session_id, '55')

            elapsed = time.time() - start_time

            # Handle MongoDB logging
            _log_to_mongo(mongo, session_id, fmea_results, laps_count, elapsed)

            # Output Terminal Report
            _print_report(laps_count, fmea_results, pit_16, pit_55, elapsed, charts_saved)
        else:
            logging.warning("No session found in DB to analyze.")

    mongo.close()


if __name__ == "__main__":
    main()
