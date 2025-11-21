"""Tests for monitor orchestration."""

from datetime import datetime
from unittest.mock import MagicMock, Mock, patch

import pytest

from monitor.config import MonitorConfig
from monitor.metrics import HealthCheckResult
from monitor.monitor import perform_health_check, should_restart_container


class TestHealthCheck:
    """Test health check functionality."""

    @patch("monitor.monitor.requests.get")
    def test_perform_health_check_success(self, mock_get):
        """Test successful health check."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        result = perform_health_check("http://localhost:8000/health", timeout=10)

        assert result.success is True
        assert result.status_code == 200
        assert result.error is None
        assert result.response_time_ms > 0

    @patch("monitor.monitor.requests.get")
    def test_perform_health_check_5xx(self, mock_get):
        """Test health check with 5xx error."""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_get.return_value = mock_response

        result = perform_health_check("http://localhost:8000/health", timeout=10)

        assert result.success is False
        assert result.status_code == 500
        assert result.is_error() is True

    @patch("monitor.monitor.requests.get")
    def test_perform_health_check_timeout(self, mock_get):
        """Test health check timeout."""
        from requests.exceptions import Timeout

        mock_get.side_effect = Timeout("Request timed out")

        result = perform_health_check("http://localhost:8000/health", timeout=10)

        assert result.success is False
        assert result.status_code is None
        assert result.error == "timeout"
        assert result.is_error() is True

    @patch("monitor.monitor.requests.get")
    def test_perform_health_check_connection_error(self, mock_get):
        """Test health check connection error."""
        from requests.exceptions import ConnectionError

        mock_get.side_effect = ConnectionError("Connection refused")

        result = perform_health_check("http://localhost:8000/health", timeout=10)

        assert result.success is False
        assert result.status_code is None
        assert "Connection" in result.error or "refused" in result.error


class TestContainerRestartLogic:
    """Test container restart decision logic."""

    def test_should_restart_container_not_enough_failures(self):
        """Test that container is not restarted with insufficient failures."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(2)  # Only 2 failures, need 3
        ]

        assert should_restart_container(results, max_failures=3) is False

    def test_should_restart_container_consecutive_failures(self):
        """Test that container is restarted with enough consecutive failures."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(3)  # 3 consecutive failures
        ]

        assert should_restart_container(results, max_failures=3) is True

    def test_should_restart_container_repeated_5xx(self):
        """Test that container is restarted with repeated 5xx errors."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(3)
        ]

        assert should_restart_container(results, max_failures=3) is True

    def test_should_restart_container_mixed_results(self):
        """Test that container is not restarted with mixed success/failure."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            ),
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            ),
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            ),
        ]

        # Last 2 are failures, but not consecutive from the start
        assert should_restart_container(results, max_failures=3) is False

    def test_should_restart_container_success_in_between(self):
        """Test that success resets the failure count."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            ),
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            ),
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            ),
        ]

        assert should_restart_container(results, max_failures=3) is False

