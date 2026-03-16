"""Tests for ContextFilter, PIIFilter, and SamplingFilter."""

import logging
import random

from logger_pkg.filters.context_filter import ContextFilter
from logger_pkg.filters.pii_filter import PIIFilter
from logger_pkg.filters.sampling_filter import SamplingFilter
from logger_pkg.context import bind_context, clear_context


# ---------------------------------------------------------------------------
# ContextFilter
# ---------------------------------------------------------------------------

class TestContextFilter:
    def _make_record(self, msg="hello"):
        return logging.LogRecord(
            name="test", level=logging.INFO, pathname="test.py",
            lineno=1, msg=msg, args=(), exc_info=None,
        )

    def test_injects_context_fields(self):
        bind_context(request_id="abc", user_id=42)
        filt = ContextFilter()
        record = self._make_record()
        filt.filter(record)

        assert record.request_id == "abc"
        assert record.user_id == 42

    def test_no_context_no_crash(self):
        clear_context()
        filt = ContextFilter()
        record = self._make_record()
        result = filt.filter(record)
        assert result is True

    def test_prefix(self):
        bind_context(trace="xyz")
        filt = ContextFilter(prefix="ctx_")
        record = self._make_record()
        filt.filter(record)

        assert record.ctx_trace == "xyz"
        assert not hasattr(record, "trace")

    def test_always_returns_true(self):
        filt = ContextFilter()
        record = self._make_record()
        assert filt.filter(record) is True


# ---------------------------------------------------------------------------
# PIIFilter
# ---------------------------------------------------------------------------

class TestPIIFilter:
    def _make_record(self, msg):
        return logging.LogRecord(
            name="test", level=logging.INFO, pathname="test.py",
            lineno=1, msg=msg, args=(), exc_info=None,
        )

    def test_scrubs_email(self):
        filt = PIIFilter()
        record = self._make_record("User alice@example.com logged in")
        filt.filter(record)
        assert "[EMAIL]" in record.msg
        assert "alice@example.com" not in record.msg

    def test_scrubs_credit_card(self):
        filt = PIIFilter()
        record = self._make_record("Card 4111-1111-1111-1111 charged")
        filt.filter(record)
        assert "[CC_NUMBER]" in record.msg
        assert "4111" not in record.msg

    def test_scrubs_ssn(self):
        filt = PIIFilter()
        record = self._make_record("SSN: 123-45-6789")
        filt.filter(record)
        assert "[SSN]" in record.msg
        assert "123-45-6789" not in record.msg

    def test_scrubs_bearer_token(self):
        filt = PIIFilter()
        record = self._make_record("Auth: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig")
        filt.filter(record)
        assert "[TOKEN]" in record.msg

    def test_scrubs_password_key_value(self):
        filt = PIIFilter()
        record = self._make_record("password=s3cr3t123")
        filt.filter(record)
        assert "[REDACTED]" in record.msg
        assert "s3cr3t123" not in record.msg

    def test_scrubs_args_tuple(self):
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="test.py",
            lineno=1, msg="User %s from %s",
            args=("alice@example.com", "192.168.1.1"),
            exc_info=None,
        )
        filt = PIIFilter()
        filt.filter(record)
        assert "[EMAIL]" in record.args[0]
        assert "[IPv4]" in record.args[1]

    def test_scrubs_args_dict(self):
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="test.py",
            lineno=1, msg="%(email)s", args=(), exc_info=None,
        )
        # Set dict args after construction to avoid LogRecord validation
        record.args = {"email": "bob@test.com"}
        filt = PIIFilter()
        filt.filter(record)
        assert "[EMAIL]" in record.args["email"]

    def test_custom_extra_pattern(self):
        filt = PIIFilter(extra_patterns=[
            (r"\bACME-\d{6}\b", "[ACME_ID]"),
        ])
        record = self._make_record("Customer ACME-123456 called")
        filt.filter(record)
        assert "[ACME_ID]" in record.msg

    def test_disable_builtins(self):
        filt = PIIFilter(disable_builtins=True)
        record = self._make_record("alice@example.com")
        filt.filter(record)
        # Builtins disabled, so email should survive
        assert "alice@example.com" in record.msg

    def test_returns_true(self):
        filt = PIIFilter()
        record = self._make_record("safe message")
        assert filt.filter(record) is True


# ---------------------------------------------------------------------------
# SamplingFilter
# ---------------------------------------------------------------------------

class TestSamplingFilter:
    def _make_record(self, level=logging.DEBUG):
        return logging.LogRecord(
            name="test", level=level, pathname="test.py",
            lineno=1, msg="msg", args=(), exc_info=None,
        )

    def test_rate_1_keeps_all(self):
        filt = SamplingFilter(rate=1.0)
        results = [filt.filter(self._make_record()) for _ in range(100)]
        assert all(results)

    def test_rate_0_drops_all(self):
        filt = SamplingFilter(rate=0.0)
        results = [filt.filter(self._make_record()) for _ in range(100)]
        assert not any(results)

    def test_warning_always_passes(self):
        filt = SamplingFilter(rate=0.0, max_level=logging.DEBUG)
        record = self._make_record(level=logging.WARNING)
        assert filt.filter(record) is True

    def test_error_always_passes(self):
        filt = SamplingFilter(rate=0.0, max_level=logging.INFO)
        record = self._make_record(level=logging.ERROR)
        assert filt.filter(record) is True

    def test_partial_rate(self):
        rng = random.Random(42)
        filt = SamplingFilter(rate=0.5, rng=rng)
        results = [filt.filter(self._make_record()) for _ in range(1000)]
        kept = sum(results)
        # With 1000 samples at 50%, expect ~500 ± reasonable margin
        assert 350 < kept < 650

    def test_invalid_rate_raises(self):
        import pytest
        with pytest.raises(ValueError):
            SamplingFilter(rate=1.5)
        with pytest.raises(ValueError):
            SamplingFilter(rate=-0.1)

    def test_rate_setter(self):
        filt = SamplingFilter(rate=1.0)
        filt.rate = 0.5
        assert filt.rate == 0.5

    def test_rate_setter_validates(self):
        import pytest
        filt = SamplingFilter(rate=1.0)
        with pytest.raises(ValueError):
            filt.rate = 2.0
