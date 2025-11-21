"""Main monitoring loop and orchestration."""

import logging
import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List

import requests
from requests.exceptions import RequestException, Timeout

from monitor.alerts import send_container_restart_alert, send_slo_violation_alert
from monitor.config import MonitorConfig
from monitor.logging_utils import log_action, setup_logger
from monitor.metrics import HealthCheckResult
from monitor.slo import SLOEvaluator

# Global state for graceful shutdown
shutdown_requested = False
request_history: List[HealthCheckResult] = []
logger = None  # Will be initialized in run_monitoring_loop


def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    global shutdown_requested
    if logger:
        logger.info(f"Received signal {signum}, shutting down gracefully...")
    shutdown_requested = True


def perform_health_check(
    target_url: str,
    timeout: int = 10,
) -> HealthCheckResult:
    """
    Perform a single health check against the target URL.

    Args:
        target_url: URL to check
        timeout: Request timeout in seconds

    Returns:
        HealthCheckResult with status and timing information
    """
    start_time = time.time()
    timestamp = datetime.now()

    try:
        response = requests.get(target_url, timeout=timeout)
        response_time_ms = (time.time() - start_time) * 1000

        success = response.status_code < 400
        return HealthCheckResult(
            timestamp=timestamp,
            status_code=response.status_code,
            response_time_ms=response_time_ms,
            success=success,
            error=None,
        )
    except Timeout:
        response_time_ms = (time.time() - start_time) * 1000
        return HealthCheckResult(
            timestamp=timestamp,
            status_code=None,
            response_time_ms=response_time_ms,
            success=False,
            error="timeout",
        )
    except RequestException as e:
        response_time_ms = (time.time() - start_time) * 1000
        return HealthCheckResult(
            timestamp=timestamp,
            status_code=None,
            response_time_ms=response_time_ms,
            success=False,
            error=str(e),
        )


def should_restart_container(
    recent_results: List[HealthCheckResult],
    max_failures: int,
) -> bool:
    """
    Determine if container should be restarted based on recent failures.

    Args:
        recent_results: Recent health check results
        max_failures: Maximum number of consecutive failures before restart

    Returns:
        True if container should be restarted
    """
    if len(recent_results) < max_failures:
        return False

    # Check last N results
    last_n = recent_results[-max_failures:]
    all_failed = all(not r.success or r.is_error() for r in last_n)

    # Also check for repeated 5xx errors
    has_repeated_5xx = sum(
        1 for r in last_n if r.status_code and 500 <= r.status_code < 600
    ) >= max_failures

    return all_failed or has_repeated_5xx


def run_monitoring_loop(config: MonitorConfig) -> None:
    """
    Run the main monitoring loop.

    Args:
        config: Monitor configuration
    """
    global shutdown_requested, request_history, logger

    logger = setup_logger(
        __name__,
        log_file=config.log_file,
        level=logging.INFO,
    )

    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    logger.info("Starting health monitor", extra={"config": {
        "target_url": config.target_url,
        "poll_interval": config.poll_interval,
        "slo_target": config.slo_availability_target,
        "slo_window": config.slo_window_minutes,
    }})

    slo_evaluator = SLOEvaluator(
        availability_target=config.slo_availability_target,
        window_minutes=config.slo_window_minutes,
    )

    consecutive_failures = 0
    container_restart_count = 0
    last_slo_violation_alert_time = None
    alert_cooldown_seconds = 300  # 5 minutes between SLO violation alerts

    try:
        while not shutdown_requested:
            # Perform health check
            result = perform_health_check(config.target_url, config.health_check_timeout)
            request_history.append(result)

            # Keep only recent history (last 24 hours worth of checks)
            max_history = (24 * 60 * 60) // config.poll_interval
            if len(request_history) > max_history:
                request_history = request_history[-max_history:]

            # Log the result
            if result.success and not result.is_error():
                logger.debug(
                    f"Health check OK: {result.status_code} in {result.response_time_ms:.2f}ms"
                )
                consecutive_failures = 0
            else:
                consecutive_failures += 1
                logger.warning(
                    f"Health check failed: status={result.status_code}, "
                    f"error={result.error}, response_time={result.response_time_ms:.2f}ms, "
                    f"consecutive_failures={consecutive_failures}"
                )

            # Evaluate SLOs
            slo_statuses = slo_evaluator.evaluate_all_slos(request_history)

            for slo_status in slo_statuses:
                logger.info(
                    f"SLO {slo_status.slo_name}: {slo_status.current_value:.4f} "
                    f"(target: {slo_status.target:.4f}, met: {slo_status.is_met})"
                )

                # Send alert if SLO is violated (with cooldown)
                if slo_status.is_violated:
                    now = datetime.now()
                    should_alert = (
                        last_slo_violation_alert_time is None
                        or (now - last_slo_violation_alert_time).total_seconds() >= alert_cooldown_seconds
                    )

                    if should_alert:
                        log_action(
                            logger,
                            "SLO_VIOLATION",
                            {
                                "slo": slo_status.slo_name,
                                "current": slo_status.current_value,
                                "target": slo_status.target,
                                "details": slo_status.details,
                            },
                            level=logging.ERROR,
                        )

                        send_slo_violation_alert(
                            slo_name=slo_status.slo_name,
                            target=slo_status.target,
                            current_value=slo_status.current_value,
                            window_minutes=slo_status.window_minutes,
                            additional_details=slo_status.details,
                            webhook_url=config.webhook_url,
                        )
                        last_slo_violation_alert_time = now

            # Check if container restart is needed
            if config.container_name and should_restart_container(
                request_history,
                config.max_failures_before_restart,
            ):
                logger.warning(
                    f"Container restart triggered for {config.container_name} "
                    f"after {consecutive_failures} consecutive failures"
                )

                # Trigger bash script for container restart
                restart_success = restart_container_via_script(
                    config.container_name,
                    config.health_monitor_log,
                    logger,
                    config,
                )

                if restart_success:
                    container_restart_count += 1
                    log_action(
                        logger,
                        "CONTAINER_RESTART",
                        {
                            "container": config.container_name,
                            "restart_count": container_restart_count,
                            "consecutive_failures": consecutive_failures,
                        },
                        level=logging.WARNING,
                    )

                    # Send alert if restart count exceeds threshold
                    if container_restart_count >= 5:
                        send_container_restart_alert(
                            container_name=config.container_name,
                            restart_count=container_restart_count,
                            reason=f"{consecutive_failures} consecutive health check failures",
                            webhook_url=config.webhook_url,
                        )

                    # Reset failure count after restart
                    consecutive_failures = 0
                else:
                    logger.error(f"Failed to restart container {config.container_name}")

            # Sleep until next poll
            time.sleep(config.poll_interval)

    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down...")
    except Exception as e:
        logger.exception(f"Unexpected error in monitoring loop: {e}")
        raise
    finally:
        logger.info("Health monitor stopped")


def restart_container_via_script(
    container_name: str,
    log_file: str,
    logger,
    config: MonitorConfig,
) -> bool:
    """
    Trigger container restart via bash script.

    Args:
        container_name: Name of container to restart
        log_file: Log file for the bash script
        logger: Logger instance
        config: Monitor configuration

    Returns:
        True if restart was successful
    """
    script_path = Path(__file__).parent.parent / "scripts" / "health_check.sh"

    if not script_path.exists():
        logger.error(f"Health check script not found at {script_path}")
        return False

    try:
        # Make script executable
        script_path.chmod(0o755)

        # Set environment variable for log file
        env = os.environ.copy()
        env["HEALTH_MONITOR_LOG"] = log_file

        # Run the script with config values
        result = subprocess.run(
            [
                str(script_path),
                container_name,
                str(config.max_failures_before_restart),  # retries
                str(config.health_check_timeout),  # timeout
                config.target_url,  # healthcheck URL from config
            ],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )

        if result.returncode == 0:
            logger.info(f"Container {container_name} restarted successfully")
            return True
        else:
            logger.error(
                f"Failed to restart container: {result.stderr}",
                extra={"stdout": result.stdout, "stderr": result.stderr},
            )
            return False
    except subprocess.TimeoutExpired:
        logger.error("Container restart script timed out")
        return False
    except Exception as e:
        logger.error(f"Error running restart script: {e}")
        return False


def main() -> None:
    """Main entry point."""
    global logger
    logger = setup_logger(__name__)

    try:
        config = MonitorConfig.from_env()
        config.validate()
    except ValueError as e:
        logger.error(f"Invalid configuration: {e}")
        sys.exit(1)

    run_monitoring_loop(config)


if __name__ == "__main__":
    main()

