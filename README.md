# Ferrari 499P Endurance Data Intelligence Tool

This tool mirrors Ferrari's trackside data infrastructure used by the Endurance software team at Maranello. It processes 499P telemetry to support race strategy and reliability decisions during the WEC championship.

## System Architecture
```text
      [ Telemetry Source ]
               |
      [ Ingestion Pipeline ] <---- [ FMEA Reliability Monitor ]
               |                             |
      [ SQLite (Telemetry) ] <------- [ MongoDB (Logs/Metadata) ]
               |                             |
      [ Engineer Dashboard ] <------- [ Flask REST API ]
```

## Features
- **Reliability Monitor**: FMEA-style anomaly detection for sensor and data integrity.
- **Strategy Engine**: Real-time pit window and tyre degradation modeling.
- **REST API**: Standardized access to telemetry and strategy insights.
- **Dockerized Stack**: Containerized deployment for trackside infrastructure simulation.

## API Endpoints
| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/health` | GET | Health check and DB metrics. |
| `/api/session` | GET | Latest session metadata and summary. |
| `/api/laps` | GET | Full telemetry feed for both drivers. |
| `/api/laps/16` | GET | Telemetry for Car 16 only. |
| `/api/anomalies` | GET | Feed of all FMEA-detected anomalies. |
| `/api/strategy` | GET | Pit recommendations and undercut delta. |
| `/api/mongo/sessions`| GET | History of pipeline runs (from MongoDB). |

## Deployment (Docker)
Ensure Docker and Docker Compose are installed, then run:
```bash
docker-compose up --build
```
- **Dashboard**: http://localhost:8050
- **REST API**: http://localhost:5000
- **MongoDB**: http://localhost:27017

## Local Development
1. Install dependencies: `pip install -r requirements.txt`
2. Run pipeline: `python main.py`
3. Launch API: `python api/app.py`
4. Launch Dashboard: `python dashboard/app.py`

## Quality Metrics
Run `scripts/run_quality_check.bat` to generate the latest report:
- **Pylint Score**: > 7.0/10
- **Test Coverage**: ~90%
- **PEP8 Compliance**: Verified via `flake8`
Full reports are available in the `/reports/` directory.

---
*Note: Uses F1 Monza data as a proxy for WEC 499P telemetry validation.*
