"""
Database handler for the Ferrari Endurance Tool.
Manages the SQLite database schema and CRUD operations using SQLAlchemy.
"""

import logging
import sys
from contextlib import contextmanager
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, ForeignKey, \
    UniqueConstraint
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from config import DB_PATH

# Configure logging to print to stdout
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

Base = declarative_base()


class SessionData(Base):
    """Stores high-level session metadata."""
    __tablename__ = 'sessions'

    id = Column(Integer, primary_key=True, autoincrement=True)
    year = Column(Integer, nullable=False)
    event_name = Column(String, nullable=False)
    session_type = Column(String, nullable=False)

    laps = relationship("LapData", back_populates="session")
    anomalies = relationship("TelemetryAnomaly", back_populates="session")


class LapData(Base):
    """Stores lap-by-lap telemetry metrics."""
    __tablename__ = 'laps'

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey('sessions.id'), nullable=False)
    driver_number = Column(String, nullable=False)
    lap_number = Column(Integer, nullable=False)
    lap_time_seconds = Column(Float, nullable=True)
    sector1_time = Column(Float, nullable=True)
    sector2_time = Column(Float, nullable=True)
    sector3_time = Column(Float, nullable=True)
    stint = Column(Integer, nullable=True)
    compound = Column(String, nullable=True)
    tyre_life = Column(Integer, nullable=True)
    is_pit_out_lap = Column(Boolean, default=False)
    is_pit_in_lap = Column(Boolean, default=False)
    speed_variance = Column(Float, nullable=True)  # Proxy for ERS deployment

    session = relationship("SessionData", back_populates="laps")

    # Add Unique Constraint with REPLACE strategy for SQLite
    __table_args__ = (
        UniqueConstraint(
            'session_id', 'driver_number', 'lap_number', name='_session_driver_lap_uc'
        ),
    )


class TelemetryAnomaly(Base):
    """Stores detected reliability anomalies (FMEA-style)."""
    __tablename__ = 'telemetry_anomalies'

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey('sessions.id'), nullable=False)
    driver_number = Column(String, nullable=False)
    lap_number = Column(Integer, nullable=True)  # Can be null if it's a session-level anomaly
    severity = Column(String, nullable=False)  # CRITICAL, WARNING, INFO
    anomaly_type = Column(String, nullable=False)
    description = Column(String, nullable=False)

    session = relationship("SessionData", back_populates="anomalies")


def init_db():
    """Initialises the database and creates tables if they don't exist."""
    try:
        engine = create_engine(DB_PATH, echo=False)
        Base.metadata.create_all(engine)
        logging.info("Database initialized at %s", DB_PATH)
    except Exception as e:
        logging.error("Failed to initialize database: %s", e)
        raise


@contextmanager
def db_session():
    """Context manager for SQLAlchemy sessions to ensure proper closure."""
    engine = create_engine(DB_PATH)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()


def get_session():
    """
    Returns a new SQLAlchemy session.
    Note: Usage of db_session() context manager is preferred.
    """
    engine = create_engine(DB_PATH)
    session_factory = sessionmaker(bind=engine)
    return session_factory()
