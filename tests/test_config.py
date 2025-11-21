"""Tests for configuration management."""

import os
from unittest.mock import patch

import pytest

from monitor.config import MonitorConfig


class TestMonitorConfig:
    """Test configuration loading and validation."""

    def test_from_env_defaults(self):
        """Test loading configuration with defaults."""
        with patch.dict(os.environ, {}, clear=True):
            config = MonitorConfig.from_env()

            assert config.target_url == "http://localhost:8000/health"
            assert config.poll_interval == 30
            assert config.slo_availability_target == 0.999
            assert config.slo_window_minutes == 60
            assert config.max_failures_before_restart == 3

    def test_from_env_custom(self):
        """Test loading configuration with custom values."""
        env_vars = {
            "TARGET_URL": "http://example.com/health",
            "POLL_INTERVAL": "60",
            "SLO_AVAILABILITY_TARGET": "0.99",
            "SLO_WINDOW_MINUTES": "120",
            "WEBHOOK_URL": "http://webhook.example.com",
            "CONTAINER_NAME": "my-app",
            "MAX_FAILURES_BEFORE_RESTART": "5",
        }

        with patch.dict(os.environ, env_vars, clear=True):
            config = MonitorConfig.from_env()

            assert config.target_url == "http://example.com/health"
            assert config.poll_interval == 60
            assert config.slo_availability_target == 0.99
            assert config.slo_window_minutes == 120
            assert config.webhook_url == "http://webhook.example.com"
            assert config.container_name == "my-app"
            assert config.max_failures_before_restart == 5

    def test_validate_success(self):
        """Test successful validation."""
        config = MonitorConfig(
            target_url="http://localhost:8000/health",
            poll_interval=30,
            webhook_url=None,
            slo_availability_target=0.999,
            slo_window_minutes=60,
            container_name=None,
            health_check_timeout=10,
            max_failures_before_restart=3,
            log_file="logs/monitor.log",
            health_monitor_log="logs/health_monitor.log",
        )

        # Should not raise
        config.validate()

    def test_validate_empty_target_url(self):
        """Test validation fails with empty target URL."""
        config = MonitorConfig(
            target_url="",
            poll_interval=30,
            webhook_url=None,
            slo_availability_target=0.999,
            slo_window_minutes=60,
            container_name=None,
            health_check_timeout=10,
            max_failures_before_restart=3,
            log_file="logs/monitor.log",
            health_monitor_log="logs/health_monitor.log",
        )

        with pytest.raises(ValueError, match="TARGET_URL"):
            config.validate()

    def test_validate_invalid_poll_interval(self):
        """Test validation fails with invalid poll interval."""
        config = MonitorConfig(
            target_url="http://localhost:8000/health",
            poll_interval=0,
            webhook_url=None,
            slo_availability_target=0.999,
            slo_window_minutes=60,
            container_name=None,
            health_check_timeout=10,
            max_failures_before_restart=3,
            log_file="logs/monitor.log",
            health_monitor_log="logs/health_monitor.log",
        )

        with pytest.raises(ValueError, match="POLL_INTERVAL"):
            config.validate()

    def test_validate_invalid_slo_target(self):
        """Test validation fails with invalid SLO target."""
        config = MonitorConfig(
            target_url="http://localhost:8000/health",
            poll_interval=30,
            webhook_url=None,
            slo_availability_target=1.5,  # Invalid: > 1.0
            slo_window_minutes=60,
            container_name=None,
            health_check_timeout=10,
            max_failures_before_restart=3,
            log_file="logs/monitor.log",
            health_monitor_log="logs/health_monitor.log",
        )

        with pytest.raises(ValueError, match="SLO_AVAILABILITY_TARGET"):
            config.validate()

