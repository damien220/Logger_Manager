"""Tests for setup_logging() — the main entry point."""

import logging
import json
import time

from logger_pkg import setup_logging, get_logger, bind_context, build_config
from logger_pkg.context import clear_context


class TestSetupLogging:
    def test_zero_config(self, capsys):
        setup_logging(async_queue_enabled=False)
        log = get_logger("test.zero")
        log.info("zero config works")
        captured = capsys.readouterr()
        assert "zero config works" in captured.err

    def test_json_format(self, capsys):
        setup_logging(format="json", async_queue_enabled=False)
        log = get_logger("test.json")
        log.info("json test")
        captured = capsys.readouterr()
        data = json.loads(captured.err.strip())
        assert data["message"] == "json test"
        assert data["level"] == "INFO"

    def test_context_injection(self, capsys):
        setup_logging(format="json", async_queue_enabled=False)
        log = get_logger("test.ctx")
        bind_context(request_id="ctx-123")
        log.info("with context")
        captured = capsys.readouterr()
        data = json.loads(captured.err.strip())
        assert data["request_id"] == "ctx-123"

    def test_pii_filter(self, capsys):
        setup_logging(
            format="json",
            pii_filter_enabled=True,
            async_queue_enabled=False,
        )
        log = get_logger("test.pii")
        log.warning("User alice@example.com logged in")
        captured = capsys.readouterr()
        data = json.loads(captured.err.strip())
        assert "[EMAIL]" in data["message"]
        assert "alice@example.com" not in data["message"]

    def test_idempotent(self, capsys):
        setup_logging(async_queue_enabled=False)
        setup_logging(async_queue_enabled=False)
        log = get_logger("test.idem")
        log.info("only once")
        captured = capsys.readouterr()
        # Should appear exactly once, not duplicated
        assert captured.err.count("only once") == 1

    def test_with_queue_listener(self, capsys):
        listener = setup_logging(
            async_queue_enabled=True,
            async_queue_size=100,
        )
        assert listener is not None
        log = get_logger("test.async")
        log.info("async test")
        time.sleep(0.5)
        listener.stop()

    def test_level_respected(self, capsys):
        setup_logging(level="WARNING", async_queue_enabled=False)
        log = get_logger("test.level")
        log.debug("should not appear")
        log.warning("should appear")
        captured = capsys.readouterr()
        assert "should not appear" not in captured.err
        assert "should appear" in captured.err

    def test_get_logger(self):
        log = get_logger("test.factory")
        assert isinstance(log, logging.Logger)
        assert log.name == "test.factory"

    def test_propagate_false_by_default(self):
        setup_logging(logger_name="test.prop", async_queue_enabled=False)
        log = logging.getLogger("test.prop")
        assert log.propagate is False

    def test_config_object(self, capsys):
        cfg = build_config(level="DEBUG", format="json", async_queue_enabled=False)
        setup_logging(config=cfg)
        log = get_logger("test.cfgobj")
        log.debug("debug via config obj")
        captured = capsys.readouterr()
        data = json.loads(captured.err.strip())
        assert data["level"] == "DEBUG"
