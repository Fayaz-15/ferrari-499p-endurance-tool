"""
Pytest Configuration and Fixtures.
Provides shared resources for the Ferrari Endurance Tool test suite.
"""

import os
import sys
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# pylint: disable=wrong-import-position
from api.app import app as flask_app  # noqa: E402


@pytest.fixture(scope="session")
def db_engine():
    """Provides a connection to the real DB for integration tests."""
    from config import DB_PATH  # pylint: disable=import-outside-toplevel
    engine = create_engine(DB_PATH)
    yield engine
    engine.dispose()


@pytest.fixture(scope="function")
def test_db_session(db_engine):
    """Provides a SQLAlchemy session for testing."""
    session_factory = sessionmaker(bind=db_engine)
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def client():
    """Provides a Flask test client for API testing."""
    with flask_app.test_client() as test_client:
        yield test_client
