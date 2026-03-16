"""Tests for monitoring integrations (OTel + Prometheus)."""

import logging

import pytest

from logger_pkg.integrations import check_monitoring_deps
from logger_pkg.integrations.opentelemetry import is_available as otel_available
from logger_pkg.integrations.prometheus import is_available as prom_available


class TestCheckMonitoringDeps:
    def test_returns_dict(self):
        deps = check_monitoring_deps()
        assert isinstance(deps, dict)
        assert "opentelemetry" in deps
        assert "prometheus" in deps
        assert all(isinstance(v, bool) for v in deps.values())


class TestOTelIntegration:
    def test_is_available_returns_bool(self):
        assert isinstance(otel_available(), bool)

    def test_enable_otel_without_sdk_raises(self):
        if otel_available():
            pytest.skip("OTel SDK is installed")
        from logger_pkg.integrations.opentelemetry import enable_otel
        with pytest.raises(ImportError, match="opentelemetry"):
            enable_otel()

    def test_disable_otel_is_safe_noop(self):
        from logger_pkg.integrations.opentelemetry import disable_otel
        # Should not raise even if OTel was never enabled
        disable_otel()


class TestPrometheusIntegration:
    def test_is_available(self):
        assert prom_available() is True  # installed in Phase 4 testing

    def test_metrics_handler(self):
        if not prom_available():
            pytest.skip("prometheus_client not installed")

        from prometheus_client import CollectorRegistry
        from logger_pkg.integrations.prometheus import PrometheusMetricsHandler

        registry = CollectorRegistry()
        handler = PrometheusMetricsHandler(
            service_name="test-svc",
            registry=registry,
        )

        record = logging.LogRecord(
            "test.prom", logging.INFO, "test.py", 1,
            "info msg", (), None,
        )
        handler.emit(record)

        err_record = logging.LogRecord(
            "test.prom", logging.ERROR, "test.py", 1,
            "error msg", (), None,
        )
        try:
            raise TypeError("test")
        except TypeError:
            import sys
            err_record.exc_info = sys.exc_info()
        handler.emit(err_record)

        from prometheus_client import generate_latest
        metrics = generate_latest(registry).decode()

        assert 'log_messages_total{level="INFO"' in metrics
        assert 'log_messages_total{level="ERROR"' in metrics
        assert 'log_errors_total{' in metrics
        assert 'exception_type="TypeError"' in metrics
        assert 'service="test-svc"' in metrics

    def test_get_metrics_handler_factory(self):
        if not prom_available():
            pytest.skip("prometheus_client not installed")

        from prometheus_client import CollectorRegistry
        from logger_pkg.integrations.prometheus import get_metrics_handler

        registry = CollectorRegistry()
        handler = get_metrics_handler(
            service_name="factory-test",
            registry=registry,
        )
        assert isinstance(handler, logging.Handler)
