"""Tests for SLO evaluation."""

from datetime import datetime

import pytest

from monitor.metrics import HealthCheckResult
from monitor.slo import SLOEvaluator, SLOStatus


class TestSLOEvaluator:
    """Test SLO evaluation logic."""

    def test_evaluate_availability_slo_met(self):
        """Test SLO evaluation when target is met."""
        evaluator = SLOEvaluator(availability_target=0.999, window_minutes=60)

        # Create 1000 results with 99.9% success (999 success, 1 failure)
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(999)
        ] + [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
        ]

        status = evaluator.evaluate_availability_slo(results)
        assert status.slo_name == "availability_99.9"
        assert status.target == 0.999
        assert status.current_value >= 0.999
        assert status.is_met is True
        assert status.is_violated is False

    def test_evaluate_availability_slo_violated(self):
        """Test SLO evaluation when target is violated."""
        evaluator = SLOEvaluator(availability_target=0.999, window_minutes=60)

        # Create 1000 results with 99% success (990 success, 10 failures)
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(990)
        ] + [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(10)
        ]

        status = evaluator.evaluate_availability_slo(results)
        assert status.target == 0.999
        assert status.current_value < 0.999
        assert status.is_met is False
        assert status.is_violated is True
        assert "total_checks" in status.details
        assert "successful_checks" in status.details

    def test_evaluate_error_rate_slo_met(self):
        """Test error rate SLO when target is met."""
        evaluator = SLOEvaluator(
            availability_target=0.999,
            window_minutes=60,
            error_rate_threshold=0.01,
        )

        # 1% error rate (10 errors out of 1000)
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(990)
        ] + [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(10)
        ]

        status = evaluator.evaluate_error_rate_slo(results)
        assert status.slo_name == "error_rate"
        assert status.target == 0.01
        assert status.current_value == 0.01
        assert status.is_met is True
        assert status.is_violated is False

    def test_evaluate_error_rate_slo_violated(self):
        """Test error rate SLO when target is violated."""
        evaluator = SLOEvaluator(
            availability_target=0.999,
            window_minutes=60,
            error_rate_threshold=0.01,
        )

        # 5% error rate (50 errors out of 1000)
        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(950)
        ] + [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(50)
        ]

        status = evaluator.evaluate_error_rate_slo(results)
        assert status.current_value == 0.05
        assert status.is_met is False
        assert status.is_violated is True
        assert status.details["http_5xx_count"] == 50

    def test_evaluate_all_slos(self):
        """Test evaluating all SLOs."""
        evaluator = SLOEvaluator(availability_target=0.999, window_minutes=60)

        results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(100)
        ]

        statuses = evaluator.evaluate_all_slos(results)
        assert len(statuses) == 2
        assert any(s.slo_name == "availability_99.9" for s in statuses)
        assert any(s.slo_name == "error_rate" for s in statuses)

    def test_has_any_violation(self):
        """Test has_any_violation method."""
        evaluator = SLOEvaluator(availability_target=0.999, window_minutes=60)

        # Perfect results - no violation
        perfect_results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=200,
                response_time_ms=100.0,
                success=True,
            )
            for _ in range(100)
        ]
        assert evaluator.has_any_violation(perfect_results) is False

        # Many failures - violation
        failing_results = [
            HealthCheckResult(
                timestamp=datetime.now(),
                status_code=500,
                response_time_ms=50.0,
                success=False,
            )
            for _ in range(100)
        ]
        assert evaluator.has_any_violation(failing_results) is True

