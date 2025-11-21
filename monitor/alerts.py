"""Webhook alerting functionality."""

import json
from datetime import datetime
from typing import Any, Dict, Optional

import requests
from requests.exceptions import RequestException

from monitor.logging_utils import setup_logger

logger = setup_logger(__name__)


def send_alert(
    event_type: str,
    details: Dict[str, Any],
    webhook_url: Optional[str] = None,
    timeout: int = 10,
) -> bool:
    """
    Send an alert via webhook POST request.

    Args:
        event_type: Type of event (e.g., "SLO_VIOLATION", "CONTAINER_RESTART")
        details: Dictionary of event details
        webhook_url: Webhook URL to send alert to. If None, logs warning and returns False.
        timeout: Request timeout in seconds

    Returns:
        True if alert was sent successfully, False otherwise
    """
    if not webhook_url:
        logger.warning("No webhook URL configured, skipping alert")
        return False

    payload = {
        "event": event_type,
        "timestamp": datetime.now().isoformat(),
        "details": details,
    }

    try:
        response = requests.post(
            webhook_url,
            json=payload,
            timeout=timeout,
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
        logger.info(
            f"Alert sent successfully: {event_type} to {webhook_url}",
            extra={"payload": payload},
        )
        return True
    except RequestException as e:
        logger.error(
            f"Failed to send alert to {webhook_url}: {str(e)}",
            extra={"payload": payload, "error": str(e)},
        )
        return False


def send_slo_violation_alert(
    slo_name: str,
    target: float,
    current_value: float,
    window_minutes: int,
    additional_details: Optional[Dict[str, Any]] = None,
    webhook_url: Optional[str] = None,
) -> bool:
    """
    Send an SLO violation alert.

    Args:
        slo_name: Name of the violated SLO
        target: Target value
        current_value: Current value
        window_minutes: Evaluation window
        additional_details: Optional additional details
        webhook_url: Webhook URL

    Returns:
        True if alert was sent successfully
    """
    details = {
        "slo": slo_name,
        "target": target,
        "current_value": current_value,
        "window_minutes": window_minutes,
        "violation_severity": "high" if current_value < target * 0.9 else "medium",
    }
    if additional_details:
        details.update(additional_details)

    return send_alert("SLO_VIOLATION", details, webhook_url)


def send_container_restart_alert(
    container_name: str,
    restart_count: int,
    reason: str,
    webhook_url: Optional[str] = None,
) -> bool:
    """
    Send an alert when a container is restarted.

    Args:
        container_name: Name of the restarted container
        restart_count: Number of times container has been restarted
        reason: Reason for restart
        webhook_url: Webhook URL

    Returns:
        True if alert was sent successfully
    """
    details = {
        "container_name": container_name,
        "restart_count": restart_count,
        "reason": reason,
        "threshold_exceeded": restart_count >= 5,  # Flag if too many restarts
    }

    return send_alert("CONTAINER_RESTART", details, webhook_url)

