"""Structured logging utilities for the health monitor."""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


def setup_logger(
    name: str,
    log_file: Optional[str] = None,
    level: int = logging.INFO,
    format_string: Optional[str] = None,
) -> logging.Logger:
    """
    Set up a structured logger with both file and console handlers.

    Args:
        name: Logger name
        log_file: Optional path to log file. If provided, logs will be written to file.
        level: Logging level (default: INFO)
        format_string: Custom format string. If None, uses a structured format.

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.handlers.clear()  # Avoid duplicate handlers

    if format_string is None:
        format_string = (
            "%(asctime)s - %(name)s - %(levelname)s - "
            "[%(filename)s:%(lineno)d] - %(message)s"
        )

    formatter = logging.Formatter(format_string, datefmt="%Y-%m-%d %H:%M:%S")

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler if log_file is provided
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def log_action(
    logger: logging.Logger,
    action: str,
    details: dict,
    level: int = logging.INFO,
) -> None:
    """
    Log a structured action with details.

    Args:
        logger: Logger instance
        action: Action description
        details: Dictionary of action details
        level: Logging level
    """
    message = f"{action} | Details: {details}"
    logger.log(level, message)

