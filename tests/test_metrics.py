"""Tests for metrics computation."""

from datetime import datetime, timedelta

import pytest

from monitor.metrics import (
    AvailabilityMetrics,
    ErrorRate,
    HealthCheckResult,
    LatencyStats,
    compute_availability,
    compute_error_rate,
    compute_latency_stats,
)


class TestLatencyStats:
    """Test latency statistics computation."""

    def test_compute_latency_stats_empty(self):
        """Test with empty results."""
        result = compute_latency_stats([])
        assert result is None

    def test_compute_latency_stats_basic(self):
        """Test basic latency computation."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            ),
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=200.0,
                success=True,
            ),
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=300.0,
                success=True,
            ),
        ]

        stats = compute_latency_stats(results)
        assert stats is not None
        assert stats.count == 3
        assert stats.average == 200.0
        assert stats.min == 100.0
        assert stats.max == 300.0
        assert stats.p50 == 200.0
        assert stats.p95 >= 200.0
        assert stats.p99 >= 200.0

    def test_compute_latency_stats_with_window(self):
        """Test latency computation with time window."""
        now = datetime.now()
        old_time = now - timedelta(minutes=120)

        results = [
            HealthCheckResult(
                timestamp=old_time,
                status_code=200,
                response_time_ms=1000.0,
                success=True,
            ),
            HealthCheckResult(
                timestamp=now,
                status_code=200,
                response_time_ms=100.0,
                success=True,
            ),
        ]

        # With 60 minute window, should only include recent result
        stats = compute_latency_stats(results, window_minutes=60)
        assert stats is not None
        assert stats.count == 1
        assert stats.average == 100.0

    def test_compute_latency_stats_excludes_failures(self):
        """Test that failed requests are excluded from latency stats."""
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
        ]

        stats = compute_latency_stats(results)
        assert stats is not None
        assert stats.count == 1
        assert stats.average == 100.0


class TestErrorRate:
    """Test error rate computation."""

    def test_compute_error_rate_empty(self):
        """Test with empty results."""
        result = compute_error_rate([])
        assert result.total_requests == 0
        assert result.error_count == 0
        assert result.error_rate == 0.0

    def test_compute_error_rate_no_errors(self):
        """Test with no errors."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(10)
        ]

        error_rate = compute_error_rate(results)
        assert error_rate.total_requests == 10
        assert error_rate.error_count == 0
        assert error_rate.error_rate == 0.0

    def test_compute_error_rate_with_5xx(self):
        """Test with 5xx errors."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(8)
        ] + [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(2)
        ]

        error_rate = compute_error_rate(results)
        assert error_rate.total_requests == 10
        assert error_rate.error_count == 2
        assert error_rate.error_rate == 0.2
        assert error_rate.http_5xx_count == 2

    def test_compute_error_rate_with_4xx(self):
        """Test with 4xx errors."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=404,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(3)
        ] + [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(7)
        ]

        error_rate = compute_error_rate(results)
        assert error_rate.total_requests == 10
        assert error_rate.error_count == 3
        assert error_rate.http_4xx_count == 3

    def test_compute_error_rate_connection_errors(self):
        """Test with connection errors."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=None,
                response_time_ms=0.0,
                success=False,
                error="timeout",
            )
            for _ in range(2)
        ] + [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(8)
        ]

        error_rate = compute_error_rate(results)
        assert error_rate.total_requests == 10
        assert error_rate.error_count == 2
        assert error_rate.connection_errors == 2


class TestAvailability:
    """Test availability computation."""

    def test_compute_availability_empty(self):
        """Test with empty results."""
        result = compute_availability([])
        assert result.total_checks == 0
        assert result.availability == 1.0
        assert result.uptime_percentage == 100.0

    def test_compute_availability_perfect(self):
        """Test with perfect availability."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(100)
        ]

        availability = compute_availability(results)
        assert availability.total_checks == 100
        assert availability.successful_checks == 100
        assert availability.failed_checks == 0
        assert availability.availability == 1.0
        assert availability.uptime_percentage == 100.0

    def test_compute_availability_with_failures(self):
        """Test with some failures."""
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(90)
        ] + [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(10)
        ]

        availability = compute_availability(results)
        assert availability.total_checks == 100
        assert availability.successful_checks == 90
        assert availability.failed_checks == 10
        assert availability.availability == 0.9
        assert availability.uptime_percentage == 90.0

    def test_compute_availability_with_window(self):
        """Test availability with time window."""
        now = datetime.now()
        old_time = now - timedelta(minutes=120)

        results = [
            HealthCheckResult(
                timestamp=old_time,
                status_code=500,
                response_time_ms=50.0,
                success=False,
            ),
            HealthCheckResult(
                timestamp=now,
                status_code=200,
                response_time_ms=100.0,
                success=True,
            ),
        ]

        # With 60 minute window, should only include recent result
        availability = compute_availability(results, window_minutes=60)
        assert availability.total_checks == 1
        assert availability.successful_checks == 1
        assert availability.availability == 1.0

