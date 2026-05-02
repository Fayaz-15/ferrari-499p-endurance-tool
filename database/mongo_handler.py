"""
MongoDB Handler Module.
Manages secondary unstructured data storage for sessions and FMEA anomalies.
"""

import logging
from datetime import datetime
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError, PyMongoError
from config import MONGO_URI, MONGO_DB


class MongoHandler:
    """
    Handles MongoDB operations for the Ferrari Endurance Tool.
    Uses pymongo to store session metadata and anomaly logs.
    """

    def __init__(self):
        """Initializes the MongoHandler state."""
        self.client = None
        self.db = None
        self.is_connected = False
        self.connect()

    def connect(self):
        """Initializes the MongoDB connection."""
        try:
            self.client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
            self.client.admin.command('ping')  # Check if server is up
            self.db = self.client[MONGO_DB]
            self.is_connected = True
            logging.info("Connected to MongoDB at %s", MONGO_URI)
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            logging.warning("MongoDB not available: %s. Continuing with SQLite only.", e)
            self.is_connected = False

    def log_session(self, session_data: dict):
        """
        Stores session metadata in the 'sessions' collection.

        Args:
            session_data: Dictionary containing session info.
        """
        if not self.is_connected:
            return

        try:
            session_doc = {
                "session_name": session_data.get("session_name"),
                "run_timestamp": datetime.now(),
                "total_laps": session_data.get("total_laps"),
                "drivers": session_data.get("drivers"),
                "data_completeness": session_data.get("data_completeness"),
                "processing_time": session_data.get("processing_time")
            }
            self.db.sessions.insert_one(session_doc)
            logging.info("Session metadata logged to MongoDB.")
        except PyMongoError as e:
            logging.error("Failed to log session to MongoDB: %s", e)

    def log_anomaly(self, anomaly_data: dict):
        """
        Stores an anomaly in the 'anomaly_log' collection.

        Args:
            anomaly_data: Dictionary containing anomaly details.
        """
        if not self.is_connected:
            return

        try:
            anomaly_doc = {
                "driver": anomaly_data.get("driver"),
                "lap": anomaly_data.get("lap"),
                "severity": anomaly_data.get("severity"),
                "anomaly_type": anomaly_data.get("anomaly_type"),
                "description": anomaly_data.get("description"),
                "detected_at": datetime.now()
            }
            self.db.anomaly_log.insert_one(anomaly_doc)
        except PyMongoError as e:
            logging.error("Failed to log anomaly to MongoDB: %s", e)

    def get_latest_sessions(self, limit=5):
        """
        Retrieves the last N session runs.

        Args:
            limit (int): Number of sessions to retrieve.

        Returns:
            list: List of session documents.
        """
        if not self.is_connected:
            return []
        try:
            cursor = self.db.sessions.find().sort("run_timestamp", -1).limit(limit)
            return list(cursor)
        except PyMongoError as e:
            logging.error("Error fetching sessions from MongoDB: %s", e)
            return []

    def get_all_anomalies(self):
        """
        Retrieves the full anomaly log.

        Returns:
            list: List of anomaly documents.
        """
        if not self.is_connected:
            return []
        try:
            return list(self.db.anomaly_log.find().sort("detected_at", -1))
        except PyMongoError as e:
            logging.error("Error fetching anomalies from MongoDB: %s", e)
            return []

    def close(self):
        """Closes the MongoDB client connection."""
        if self.client:
            self.client.close()
            self.is_connected = False
