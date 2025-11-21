"""SLI (Service Level Indicator) computation and metrics tracking."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional


@dataclass
class HealthCheckResult:
    """Result of a single health check."""

    timestamp: datetime
    status_code: Optional[int]
    response_time_ms: float
    success: bool
    error: Optional[str] = None

    def is_error(self) -> bool:
        """Check if the result represents an error (4xx/5xx or connection failure)."""
        if not self.success:
            return True
        if self.status_code is None:
            return True
        return 400 <= self.status_code < 600


@dataclass
class LatencyStats:
    """Latency statistics."""

    p50: float
    p95: float
    p99: float
    average: float
    min: float
    max: float
    count: int


@dataclass
class ErrorRate:
    """Error rate metrics."""

    total_requests: int
    error_count: int
    error_rate: float  # 0.0 to 1.0
    http_4xx_count: int
    http_5xx_count: int
    connection_errors: int


@dataclass
class AvailabilityMetrics:
    """Availability/uptime metrics."""

    total_checks: int
    successful_checks: int
    failed_checks: int
    availability: float  # 0.0 to 1.0
    uptime_percentage: float  # same as availability, for clarity


def compute_latency_stats(
    results: List[HealthCheckResult],
    window_minutes: Optional[int] = None,
) -> Optional[LatencyStats]:
    """
    Compute latency statistics (p50, p95, p99, average) from health check results.

    Args:
        results: List of health check results
        window_minutes: Optional time window to filter results. If None, uses all results.

    Returns:
        LatencyStats if results exist, None otherwise
    """
    if not results:
        return None

    # Filter by time window if specified
    if window_minutes:
        cutoff = datetime.now() - timedelta(minutes=window_minutes)
        results = [r for r in results if r.timestamp >= cutoff]

    if not results:
        return None

    # Extract response times
    response_times = [r.response_time_ms for r in results if r.success]
    if not response_times:
        return None

    response_times_sorted = sorted(response_times)
    count = len(response_times_sorted)

    def percentile(data: List[float], p: float) -> float:
        """Calculate percentile."""
        if not data:
            return 0.0
        k = (len(data) - 1) * p
        f = int(k)
        c = k - f
        if f + 1 < len(data):
            return data[f] + c * (data[f + 1] - data[f])
        return data[f]

    return LatencyStats(
        p50=percentile(response_times_sorted, 0.50),
        p95=percentile(response_times_sorted, 0.95),
        p99=percentile(response_times_sorted, 0.99),
        average=sum(response_times_sorted) / count,
        min=min(response_times_sorted),
        max=max(response_times_sorted),
        count=count,
    )


def compute_error_rate(
    results: List[HealthCheckResult],
    window_minutes: Optional[int] = None,
) -> ErrorRate:
    """
    Compute error rate from health check results.

    Args:
        results: List of health check results
        window_minutes: Optional time window to filter results. If None, uses all results.

    Returns:
        ErrorRate metrics
    """
    if not results:
        return ErrorRate(
            total_requests=0,
            error_count=0,
            error_rate=0.0,
            http_4xx_count=0,
            http_5xx_count=0,
            connection_errors=0,
        )

    # Filter by time window if specified
    if window_minutes:
        cutoff = datetime.now() - timedelta(minutes=window_minutes)
        results = [r for r in results if r.timestamp >= cutoff]

    if not results:
        return ErrorRate(
            total_requests=0,
            error_count=0,
            error_rate=0.0,
            http_4xx_count=0,
            http_5xx_count=0,
            connection_errors=0,
        )

    total = len(results)
    error_count = 0
    http_4xx_count = 0
    http_5xx_count = 0
    connection_errors = 0

    for result in results:
        if result.is_error():
            error_count += 1
            if result.status_code is None:
                connection_errors += 1
            elif 400 <= result.status_code < 500:
                http_4xx_count += 1
            elif 500 <= result.status_code < 600:
                http_5xx_count += 1

    error_rate = error_count / total if total > 0 else 0.0

    return ErrorRate(
        total_requests=total,
        error_count=error_count,
        error_rate=error_rate,
        http_4xx_count=http_4xx_count,
        http_5xx_count=http_5xx_count,
        connection_errors=connection_errors,
    )


def compute_availability(
    results: List[HealthCheckResult],
    window_minutes: Optional[int] = None,
) -> AvailabilityMetrics:
    """
    Compute availability/uptime from health check results.

    Args:
        results: List of health check results
        window_minutes: Optional time window to filter results. If None, uses all results.

    Returns:
        AvailabilityMetrics
    """
    if not results:
        return AvailabilityMetrics(
            total_checks=0,
            successful_checks=0,
            failed_checks=0,
            availability=1.0,
            uptime_percentage=100.0,
        )

    # Filter by time window if specified
    if window_minutes:
        cutoff = datetime.now() - timedelta(minutes=window_minutes)
        results = [r for r in results if r.timestamp >= cutoff]

    if not results:
        return AvailabilityMetrics(
            total_checks=0,
            successful_checks=0,
            failed_checks=0,
            availability=1.0,
            uptime_percentage=100.0,
        )

    total = len(results)
    successful = sum(1 for r in results if r.success and not r.is_error())
    failed = total - successful

    availability = successful / total if total > 0 else 1.0
    uptime_percentage = availability * 100.0

    return AvailabilityMetrics(
        total_checks=total,
        successful_checks=successful,
        failed_checks=failed,
        availability=availability,
        uptime_percentage=uptime_percentage,
    )

