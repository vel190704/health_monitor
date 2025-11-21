"""Configuration management for the health monitor."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class MonitorConfig:
    """Configuration for the health monitor."""

    target_url: str
    poll_interval: int  # seconds
    webhook_url: Optional[str]
    slo_availability_target: float  # e.g., 0.999 for 99.9%
    slo_window_minutes: int  # rolling window for SLO evaluation
    container_name: Optional[str]  # Docker container to monitor/restart
    health_check_timeout: int  # seconds
    max_failures_before_restart: int
    log_file: str
    health_monitor_log: str

    @classmethod
    def from_env(cls) -> "MonitorConfig":
        """
        Load configuration from environment variables.

        Returns:
            MonitorConfig instance with values from environment
        """
        # Load .env file if it exists
        env_file = Path(".env")
        if env_file.exists():
            with open(env_file) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, value = line.split("=", 1)
                        os.environ.setdefault(key.strip(), value.strip())

        return cls(
            target_url=os.getenv("TARGET_URL", "http://localhost:8000/health"),
            poll_interval=int(os.getenv("POLL_INTERVAL", "30")),
            webhook_url=os.getenv("WEBHOOK_URL"),
            slo_availability_target=float(os.getenv("SLO_AVAILABILITY_TARGET", "0.999")),
            slo_window_minutes=int(os.getenv("SLO_WINDOW_MINUTES", "60")),
            container_name=os.getenv("CONTAINER_NAME"),
            health_check_timeout=int(os.getenv("HEALTH_CHECK_TIMEOUT", "10")),
            max_failures_before_restart=int(os.getenv("MAX_FAILURES_BEFORE_RESTART", "3")),
            log_file=os.getenv("LOG_FILE", "logs/monitor.log"),
            health_monitor_log=os.getenv("HEALTH_MONITOR_LOG", "logs/health_monitor.log"),
        )

    def validate(self) -> None:
        """
        Validate configuration values.

        Raises:
            ValueError: If configuration is invalid
        """
        if not self.target_url:
            raise ValueError("TARGET_URL must be set")
        if self.poll_interval < 1:
            raise ValueError("POLL_INTERVAL must be at least 1 second")
        if self.slo_availability_target < 0 or self.slo_availability_target > 1:
            raise ValueError("SLO_AVAILABILITY_TARGET must be between 0 and 1")
        if self.slo_window_minutes < 1:
            raise ValueError("SLO_WINDOW_MINUTES must be at least 1")
        if self.max_failures_before_restart < 1:
            raise ValueError("MAX_FAILURES_BEFORE_RESTART must be at least 1")

