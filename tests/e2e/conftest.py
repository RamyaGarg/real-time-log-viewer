"""
Local E2E fixtures for the Real-Time Log Viewer.

Built on the pytest-playwright fixtures (``page``, ``context``, ``browser``) —
no BrowserStack dependencies. The app under test must be running; point the
tests at it with ``PLAYWRIGHT_BASE_URL`` (default ``http://localhost:8001``).

Run:
    PLAYWRIGHT_BASE_URL=http://localhost:8001 python -m pytest tests/e2e -v
"""
import os
import pathlib

import httpx
import pytest

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_BASE_URL = "http://localhost:8001"


def _resolve_base_url() -> str:
    return os.environ.get("PLAYWRIGHT_BASE_URL", DEFAULT_BASE_URL)


@pytest.fixture(scope="session")
def base_url() -> str:
    """Override pytest-playwright's base_url so relative URLs hit our server."""
    return _resolve_base_url()


@pytest.fixture(scope="session")
def http_client():
    """Session-wide httpx client for driving the API directly."""
    with httpx.Client(base_url=_resolve_base_url(), timeout=20.0) as client:
        yield client


@pytest.fixture
def log_path() -> pathlib.Path:
    """Absolute path of the log file the server watches."""
    return PROJECT_ROOT / "logs" / "app.log"
