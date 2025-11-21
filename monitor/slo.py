"""SLO (Service Level Objective) definition and evaluation."""

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from monitor.metrics import AvailabilityMetrics, ErrorRate, HealthCheckResult, compute_availability, compute_error_rate


@dataclass
class SLOStatus:
    """Status of an SLO evaluation."""

    slo_name: str
    target: float
    current_value: float
    is_met: bool
    is_violated: bool
    window_minutes: int
    evaluation_timestamp: datetime
    details: dict


class SLOEvaluator:
    """Evaluates Service Level Objectives against metrics."""

    def __init__(
        self,
        availability_target: float = 0.999,
        window_minutes: int = 60,
        error_rate_threshold: float = 0.01,  # 1% error rate threshold
    ):
        """
        Initialize SLO evaluator.

        Args:
            availability_target: Target availability (0.0 to 1.0), e.g., 0.999 for 99.9%
            window_minutes: Rolling window in minutes for evaluation
            error_rate_threshold: Maximum acceptable error rate
        """
        self.availability_target = availability_target
        self.window_minutes = window_minutes
        self.error_rate_threshold = error_rate_threshold

    def evaluate_availability_slo(
        self,
        results: List[HealthCheckResult],
        slo_name: str = "availability_99.9",
    ) -> SLOStatus:
        """
        Evaluate availability SLO against health check results.

        Args:
            results: List of health check results
            slo_name: Name of the SLO being evaluated

        Returns:
            SLOStatus indicating whether SLO is met
        """
        availability_metrics = compute_availability(results, self.window_minutes)

        current_value = availability_metrics.availability
        is_met = current_value >= self.availability_target
        is_violated = not is_met

        details = {
            "total_checks": availability_metrics.total_checks,
            "successful_checks": availability_metrics.successful_checks,
            "failed_checks": availability_metrics.failed_checks,
            "uptime_percentage": availability_metrics.uptime_percentage,
        }

        return SLOStatus(
            slo_name=slo_name,
            target=self.availability_target,
            current_value=current_value,
            is_met=is_met,
            is_violated=is_violated,
            window_minutes=self.window_minutes,
            evaluation_timestamp=datetime.now(),
            details=details,
        )

    def evaluate_error_rate_slo(
        self,
        results: List[HealthCheckResult],
        slo_name: str = "error_rate",
    ) -> SLOStatus:
        """
        Evaluate error rate SLO against health check results.

        Args:
            results: List of health check results
            slo_name: Name of the SLO being evaluated

        Returns:
            SLOStatus indicating whether error rate is within acceptable threshold
        """
        error_rate_metrics = compute_error_rate(results, self.window_minutes)

        current_value = error_rate_metrics.error_rate
        is_met = current_value <= self.error_rate_threshold
        is_violated = not is_met

        details = {
            "total_requests": error_rate_metrics.total_requests,
            "error_count": error_rate_metrics.error_count,
            "http_4xx_count": error_rate_metrics.http_4xx_count,
            "http_5xx_count": error_rate_metrics.http_5xx_count,
            "connection_errors": error_rate_metrics.connection_errors,
        }

        return SLOStatus(
            slo_name=slo_name,
            target=self.error_rate_threshold,
            current_value=current_value,
            is_met=is_met,
            is_violated=is_violated,
            window_minutes=self.window_minutes,
            evaluation_timestamp=datetime.now(),
            details=details,
        )

    def evaluate_all_slos(
        self,
        results: List[HealthCheckResult],
    ) -> List[SLOStatus]:
        """
        Evaluate all configured SLOs.

        Args:
            results: List of health check results

        Returns:
            List of SLOStatus for each evaluated SLO
        """
        slo_statuses = [
            self.evaluate_availability_slo(results),
            self.evaluate_error_rate_slo(results),
        ]
        return slo_statuses

    def has_any_violation(self, results: List[HealthCheckResult]) -> bool:
        """
        Check if any SLO is currently violated.

        Args:
            results: List of health check results

        Returns:
            True if any SLO is violated
        """
        slo_statuses = self.evaluate_all_slos(results)
        return any(status.is_violated for status in slo_statuses)

