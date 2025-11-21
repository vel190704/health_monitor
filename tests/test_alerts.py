"""Tests for alerting functionality."""

from unittest.mock import Mock, patch

import pytest
import requests

from monitor.alerts import send_alert, send_container_restart_alert, send_slo_violation_alert


class TestAlerts:
    """Test alerting functionality."""

    @patch("monitor.alerts.requests.post")
    def test_send_alert_success(self, mock_post):
        """Test successful alert sending."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_post.return_value = mock_response

        result = send_alert(
            "TEST_EVENT",
            {"key": "value"},
            webhook_url="http://localhost:8000/webhook",
        )

        assert result is True
        mock_post.assert_called_once()
        call_args = mock_post.call_args
        assert call_args[0][0] == "http://localhost:8000/webhook"
        assert call_args[1]["json"]["event"] == "TEST_EVENT"
        assert call_args[1]["json"]["details"]["key"] == "value"

    @patch("monitor.alerts.requests.post")
    def test_send_alert_no_webhook_url(self, mock_post):
        """Test alert with no webhook URL."""
        result = send_alert("TEST_EVENT", {"key": "value"}, webhook_url=None)

        assert result is False
        mock_post.assert_not_called()

    @patch("monitor.alerts.requests.post")
    def test_send_alert_failure(self, mock_post):
        """Test alert sending failure."""
        mock_post.side_effect = requests.exceptions.ConnectionError("Connection refused")

        result = send_alert(
            "TEST_EVENT",
            {"key": "value"},
            webhook_url="http://localhost:8000/webhook",
        )

        assert result is False

    @patch("monitor.alerts.send_alert")
    def test_send_slo_violation_alert(self, mock_send_alert):
        """Test SLO violation alert."""
        mock_send_alert.return_value = True

        result = send_slo_violation_alert(
            slo_name="availability_99.9",
            target=0.999,
            current_value=0.95,
            window_minutes=60,
            webhook_url="http://localhost:8000/webhook",
        )

        assert result is True
        mock_send_alert.assert_called_once()
        call_args = mock_send_alert.call_args
        assert call_args[0][0] == "SLO_VIOLATION"
        assert "slo" in call_args[0][1]
        assert call_args[0][1]["slo"] == "availability_99.9"

    @patch("monitor.alerts.send_alert")
    def test_send_container_restart_alert(self, mock_send_alert):
        """Test container restart alert."""
        mock_send_alert.return_value = True

        result = send_container_restart_alert(
            container_name="test-container",
            restart_count=3,
            reason="Health check failures",
            webhook_url="http://localhost:8000/webhook",
        )

        assert result is True
        mock_send_alert.assert_called_once()
        call_args = mock_send_alert.call_args
        assert call_args[0][0] == "CONTAINER_RESTART"
        assert call_args[0][1]["container_name"] == "test-container"
        assert call_args[0][1]["restart_count"] == 3

