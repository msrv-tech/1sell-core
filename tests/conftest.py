"""
Pytest configuration and fixtures
"""
import os
import subprocess
import pytest


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """
    Fixture to setup test database before running tests.
    This runs once per test session.
    """
    # Only run if RUN_DB_TESTS is set
    if os.getenv("RUN_DB_TESTS") != "1":
        return
    
    # Seed the database with test data
    # This runs the seed script to populate the database
    # The script is already executed in CI, so we skip it here
    # to avoid double execution
    
    yield
    
    # Cleanup after tests (optional)
    # We don't clean up because other tests might need the data

