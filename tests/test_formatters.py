"""Tests for JSONFormatter and ConsoleFormatter."""

import json
import logging

from logger_pkg.formatters.json_formatter import JSONFormatter
from logger_pkg.formatters.console_formatter import ConsoleFormatter


# ---------------------------------------------------------------------------
# JSONFormatter
# ---------------------------------------------------------------------------

class TestJSONFormatter:
    def _make_record(self, msg="hello", level=logging.INFO, **extra):
        record = logging.LogRecord(
            name="test.app", level=level, pathname="test.py",
            lineno=42, msg=msg, args=(), exc_info=None,
        )
        for k, v in extra.items():
            setattr(record, k, v)
        return record

    def test_basic_json_output(self):
        fmt = JSONFormatter()
        record = self._make_record("test message")
        output = fmt.format(record)
        data = json.loads(output)

        assert data["level"] == "INFO"
        assert data["message"] == "test message"
        assert data["logger"] == "test.app"
        assert data["line"] == 42
        assert "timestamp" in data

    def test_timestamp_is_utc_iso(self):
        fmt = JSONFormatter()
        record = self._make_record()
        data = json.loads(fmt.format(record))

        ts = data["timestamp"]
        assert ts.endswith("Z")
        assert "T" in ts

    def test_extra_fields_static(self):
        fmt = JSONFormatter(extra_fields={"service": "api", "version": "1.0"})
        record = self._make_record()
        data = json.loads(fmt.format(record))

        assert data["service"] == "api"
        assert data["version"] == "1.0"

    def test_extra_fields_dynamic(self):
        fmt = JSONFormatter()
        record = self._make_record(request_id="abc-123")
        data = json.loads(fmt.format(record))

        assert data["request_id"] == "abc-123"

    def test_exception_included(self):
        fmt = JSONFormatter()
        try:
            raise ValueError("boom")
        except ValueError:
            record = self._make_record()
            record.exc_info = __import__("sys").exc_info()

        data = json.loads(fmt.format(record))
        assert "exc_info" in data
        assert "ValueError" in data["exc_info"]
        assert "boom" in data["exc_info"]

    def test_non_serialisable_fallback(self):
        fmt = JSONFormatter()
        record = self._make_record(custom_set={1, 2, 3})
        output = fmt.format(record)
        data = json.loads(output)
        assert sorted(data["custom_set"]) == [1, 2, 3]

    def test_single_line(self):
        fmt = JSONFormatter()
        record = self._make_record("multi\nline\nmessage")
        output = fmt.format(record)
        # The JSON itself should be one line (no indent)
        assert "\n" not in output

    def test_custom_timestamp_key(self):
        fmt = JSONFormatter(timestamp_key="@timestamp")
        record = self._make_record()
        data = json.loads(fmt.format(record))
        assert "@timestamp" in data
        assert "timestamp" not in data


# ---------------------------------------------------------------------------
# ConsoleFormatter
# ---------------------------------------------------------------------------

class TestConsoleFormatter:
    def _make_record(self, msg="hello", level=logging.INFO):
        return logging.LogRecord(
            name="test.app", level=level, pathname="test.py",
            lineno=10, msg=msg, args=(), exc_info=None,
        )

    def test_basic_output(self):
        fmt = ConsoleFormatter(force_color=False)
        output = fmt.format(self._make_record())
        assert "test.app" in output
        assert "hello" in output
        assert "INFO" in output

    def test_no_color_when_forced_off(self):
        fmt = ConsoleFormatter(force_color=False)
        output = fmt.format(self._make_record())
        assert "\033[" not in output

    def test_color_when_forced_on(self):
        fmt = ConsoleFormatter(force_color=True)
        output = fmt.format(self._make_record())
        assert "\033[" in output

    def test_different_levels_get_different_colors(self):
        fmt = ConsoleFormatter(force_color=True)
        info_out = fmt.format(self._make_record(level=logging.INFO))
        error_out = fmt.format(self._make_record(level=logging.ERROR))
        # Both have color codes but they should differ
        assert "\033[" in info_out
        assert "\033[" in error_out
        # Green (INFO) vs Red (ERROR)
        assert "\033[32m" in info_out
        assert "\033[31m" in error_out
