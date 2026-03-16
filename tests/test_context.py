"""Tests for context propagation (bind_context, reset_context, bound_context)."""

from logger_pkg.context import (
    bind_context,
    reset_context,
    get_context,
    clear_context,
    bound_context,
    new_correlation_id,
)


class TestBindAndReset:
    def test_bind_adds_fields(self):
        bind_context(request_id="abc", user_id=42)
        ctx = get_context()
        assert ctx["request_id"] == "abc"
        assert ctx["user_id"] == 42

    def test_reset_restores_previous(self):
        bind_context(a=1)
        token = bind_context(b=2)
        assert get_context() == {"a": 1, "b": 2}

        reset_context(token)
        assert get_context() == {"a": 1}

    def test_reset_none_clears_all(self):
        bind_context(x="y")
        reset_context(None)
        assert get_context() == {}

    def test_clear_context(self):
        bind_context(foo="bar")
        clear_context()
        assert get_context() == {}

    def test_get_context_returns_copy(self):
        bind_context(key="val")
        ctx = get_context()
        ctx["mutated"] = True
        # Original should be unaffected
        assert "mutated" not in get_context()

    def test_bind_overwrites_existing_key(self):
        bind_context(x=1)
        bind_context(x=2)
        assert get_context()["x"] == 2


class TestBoundContext:
    def test_context_manager_binds_and_resets(self):
        bind_context(outer="yes")
        with bound_context(inner="yes"):
            ctx = get_context()
            assert ctx["outer"] == "yes"
            assert ctx["inner"] == "yes"
        # After exiting, inner should be gone
        ctx = get_context()
        assert ctx["outer"] == "yes"
        assert "inner" not in ctx

    def test_context_manager_restores_on_exception(self):
        bind_context(safe="yes")
        try:
            with bound_context(temp="yes"):
                raise RuntimeError("boom")
        except RuntimeError:
            pass
        ctx = get_context()
        assert ctx["safe"] == "yes"
        assert "temp" not in ctx


class TestNewCorrelationId:
    def test_returns_uuid_string(self):
        cid = new_correlation_id()
        assert isinstance(cid, str)
        assert len(cid) == 36  # UUID4 format
        assert cid.count("-") == 4

    def test_unique(self):
        ids = {new_correlation_id() for _ in range(100)}
        assert len(ids) == 100
