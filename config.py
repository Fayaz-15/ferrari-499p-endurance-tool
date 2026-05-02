"""
Configuration constants for the Ferrari Endurance Tool.
"""

import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).parent.resolve()
DATA_DIR = BASE_DIR / "data"
DB_PATH = f"sqlite:///{BASE_DIR}/database/ferrari_telemetry.db"
FASTF1_CACHE_DIR = DATA_DIR / "cache"

# Ensure data directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
FASTF1_CACHE_DIR.mkdir(parents=True, exist_ok=True)
(BASE_DIR / "database").mkdir(parents=True, exist_ok=True)

# FastF1 Settings
YEAR = 2024
EVENT = 'Monza'  # Ferrari's home race
SESSION = 'R'    # Race session

# Target Drivers (Ferrari)
DRIVERS = ['16', '55']  # Charles Leclerc, Carlos Sainz

# Anomaly Severity Thresholds (FMEA-style)
CRITICAL_GAP_LAPS = 3          # Missing telemetry for >3 laps is CRITICAL
WARNING_SECTOR_STD_DEV = 2.0   # Sector time >2 std dev from mean is a WARNING

# MongoDB Configuration
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB = "ferrari_telemetry"
