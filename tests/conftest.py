import os
import sys
import pytest
from unittest.mock import MagicMock

# Set environment variables before any app imports
os.environ.setdefault('APP_SETTINGS', 'config.TestingConfig')
os.environ.setdefault('DATABASE_URL', 'sqlite://')

# Mock the worker module entirely before app.py imports it.
# The real worker.py imports rq.Connection which was removed in newer rq
# versions, and creates a live Redis connection at module level.
mock_worker = MagicMock()
mock_worker.conn = MagicMock()
sys.modules['worker'] = mock_worker

from app import app as flask_app


@pytest.fixture
def app():
    """Create a Flask application configured for testing."""
    flask_app.config['TESTING'] = True
    yield flask_app


@pytest.fixture
def client(app):
    """Create a Flask test client."""
    return app.test_client()
