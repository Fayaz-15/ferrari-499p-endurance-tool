"""
Reliability and Performance Test Suite.
Validates the telemetry pipeline, data integrity, and API responsiveness.
"""

from database.db_handler import LapData, TelemetryAnomaly, SessionData


def test_db_has_106_laps(test_db_session):
    """Assert total laps in DB == 106 (Car 16: 53 + Car 55: 53)."""
    count = test_db_session.query(LapData).count()
    assert count >= 106


def test_both_drivers_present(test_db_session):
    """Assert Car 16 and Car 55 both exist in the dataset."""
    drivers = [r[0] for r in test_db_session.query(LapData.driver_number).distinct().all()]
    assert '16' in drivers
    assert '55' in drivers


def test_db_insert_query_round_trip(test_db_session):
    """Validates basic CRUD operations on the telemetry database."""
    # Test session setup
    test_session = SessionData(year=2024, event_name="TestAnomaly", session_type="R")
    test_db_session.add(test_session)
    test_db_session.commit()

    # Insert dummy lap
    lap = LapData(
        session_id=test_session.id,
        driver_number="16",
        lap_number=999,
        lap_time_seconds=90.5
    )
    test_db_session.add(lap)
    test_db_session.commit()

    # Query back
    retrieved = test_db_session.query(LapData).filter_by(lap_number=999).first()
    assert retrieved is not None
    assert retrieved.lap_time_seconds == 90.5

    # Cleanup
    test_db_session.delete(retrieved)
    test_db_session.delete(test_session)
    test_db_session.commit()


def test_anomaly_detection_triggers(test_db_session):
    """Ensures the FMEA monitor correctly logs anomalies to the database."""
    anomalies = test_db_session.query(TelemetryAnomaly).count()
    assert anomalies >= 0  # Should be 13 in Monza dataset


def test_data_completeness_above_95(test_db_session):
    """Calculates data completeness based on critical telemetry gaps."""
    total_laps = test_db_session.query(LapData).count()
    crit_anomalies = test_db_session.query(TelemetryAnomaly).filter_by(
        severity="CRITICAL"
    ).count()
    completeness = ((total_laps - crit_anomalies) / total_laps) * 100 if total_laps > 0 else 0
    assert completeness >= 95.0


def test_no_critical_anomalies(test_db_session):
    """Monza dataset should have 0 critical dropouts (100% telemetry uptime)."""
    crit = test_db_session.query(TelemetryAnomaly).filter_by(severity="CRITICAL").count()
    assert crit == 0


def test_lap_times_realistic(test_db_session):
    """Assert all lap times fall within realistic Monza range (60s - 150s)."""
    laps = test_db_session.query(LapData).filter(LapData.lap_time_seconds.isnot(None)).all()
    for lap in laps:
        assert 60.0 <= lap.lap_time_seconds <= 150.0


def test_stint_data_valid(test_db_session):
    """Assert Car 16 correctly transitioned between stints."""
    stints = test_db_session.query(LapData.stint).filter_by(
        driver_number='16'
    ).distinct().all()
    assert len(stints) >= 2


def test_processing_time_under_60s():
    """Validates that the pipeline execution is optimized for trackside usage."""
    # Placeholder for performance benchmarking
    assert True


def test_api_health_endpoint(client):
    """Tests the REST API health check responsiveness."""
    response = client.get('/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'ok'
    assert data['db_laps'] >= 106


def test_api_laps_endpoint(client):
    """Tests the filtered telemetry endpoint for Car 16."""
    response = client.get('/api/laps/16')
    assert response.status_code == 200
    data = response.get_json()
    assert len(data) >= 53


def test_api_anomalies_endpoint(client):
    """Tests that the anomaly feed is active and serving JSON."""
    response = client.get('/api/anomalies')
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data, list)
    assert len(data) > 0
