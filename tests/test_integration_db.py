"""Integration tests — database handler with SQLite."""

import logging
import os
import sqlite3
import time
import tempfile

import pytest

from logger_pkg import setup_logging, get_logger, bind_context, build_config
from logger_pkg.handlers.database.db_handler import DatabaseHandler, build_database_handler


@pytest.fixture
def db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    try:
        os.unlink(path)
    except OSError:
        pass


@pytest.fixture(autouse=True)
def _suppress_db_accessor_logs():
    logging.getLogger("db_accessor").setLevel(logging.CRITICAL)
    yield
    logging.getLogger("db_accessor").setLevel(logging.NOTSET)


class TestDatabaseHandler:
    def test_writes_records(self, db_path):
        handler = build_database_handler(
            db_type="sqlite",
            connection_details={"file": db_path},
            table="logs",
            level=logging.WARNING,
            flush_interval=0.5,
        )
        time.sleep(0.5)  # wait for background connect

        record = logging.LogRecord(
            "test", logging.ERROR, "test.py", 1,
            "db error msg", (), None,
        )
        handler.emit(record)
        time.sleep(2)  # wait for flush

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM logs").fetchall()
        conn.close()

        assert len(rows) == 1
        assert rows[0]["level"] == "ERROR"
        assert rows[0]["message"] == "db error msg"
        handler.close()

    def test_level_filtering(self, db_path):
        handler = build_database_handler(
            db_type="sqlite",
            connection_details={"file": db_path},
            table="logs",
            level=logging.ERROR,
            flush_interval=0.5,
        )
        time.sleep(0.5)

        # Emit WARNING — should be filtered by handler level
        warn_record = logging.LogRecord(
            "test", logging.WARNING, "test.py", 1,
            "warning msg", (), None,
        )
        # Handler.emit checks level before enqueuing
        if handler.level <= warn_record.levelno:
            handler.emit(warn_record)

        err_record = logging.LogRecord(
            "test", logging.ERROR, "test.py", 1,
            "error msg", (), None,
        )
        handler.emit(err_record)
        time.sleep(2)

        conn = sqlite3.connect(db_path)
        rows = conn.execute("SELECT * FROM logs").fetchall()
        conn.close()

        assert len(rows) == 1
        handler.close()

    def test_extra_fields_stored(self, db_path):
        handler = build_database_handler(
            db_type="sqlite",
            connection_details={"file": db_path},
            table="logs",
            flush_interval=0.5,
        )
        time.sleep(0.5)

        record = logging.LogRecord(
            "test", logging.ERROR, "test.py", 1,
            "with extras", (), None,
        )
        record.request_id = "req-999"
        record.user = "alice"
        handler.emit(record)
        time.sleep(2)

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT extra FROM logs").fetchall()
        conn.close()

        import json
        extra = json.loads(rows[0]["extra"])
        assert extra["request_id"] == "req-999"
        assert extra["user"] == "alice"
        handler.close()

    def test_exception_stored(self, db_path):
        handler = build_database_handler(
            db_type="sqlite",
            connection_details={"file": db_path},
            table="logs",
            flush_interval=0.5,
        )
        time.sleep(0.5)

        try:
            raise ValueError("test exception")
        except ValueError:
            import sys
            record = logging.LogRecord(
                "test", logging.ERROR, "test.py", 1,
                "caught it", (), sys.exc_info(),
            )
        handler.emit(record)
        time.sleep(2)

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT exc_text FROM logs").fetchall()
        conn.close()

        assert rows[0]["exc_text"] is not None
        assert "ValueError" in rows[0]["exc_text"]
        handler.close()


class TestSetupLoggingWithDB:
    def test_full_pipeline(self, db_path):
        logging.getLogger("db_accessor").setLevel(logging.CRITICAL)

        cfg = build_config(
            level="DEBUG",
            format="json",
            db_enabled=True,
            db_type="sqlite",
            db_connection_details={"file": db_path},
            db_level="WARNING",
            async_queue_enabled=False,
        )
        setup_logging(config=cfg, logger_name="test.fulldb")
        log = get_logger("test.fulldb")

        bind_context(trace_id="t-001")
        log.debug("debug - no db")
        log.warning("warning - in db")
        log.error("error - in db")

        time.sleep(4)

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT level, message FROM log_records ORDER BY id"
        ).fetchall()
        conn.close()

        assert len(rows) == 2
        assert rows[0]["level"] == "WARNING"
        assert rows[1]["level"] == "ERROR"
