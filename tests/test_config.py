"""Tests for LoggerConfig, build_config, env-var loading, and file loading."""

import json
import os
import tempfile

import pytest

from logger_pkg.config import (
    LoggerConfig,
    build_config,
    load_from_env,
    load_from_file,
    numeric_level,
)


class TestLoggerConfigDefaults:
    def test_default_values(self):
        cfg = LoggerConfig()
        assert cfg.level == "INFO"
        assert cfg.format == "console"
        assert cfg.console_enabled is True
        assert cfg.file_enabled is False
        assert cfg.async_queue_enabled is True
        assert cfg.pii_filter_enabled is False
        assert cfg.db_enabled is False
        assert cfg.propagate is False

    def test_numeric_level(self):
        cfg = LoggerConfig(level="DEBUG")
        assert numeric_level(cfg) == 10

    def test_numeric_level_invalid(self):
        cfg = LoggerConfig(level="INVALID")
        with pytest.raises(ValueError, match="Unknown log level"):
            numeric_level(cfg)


class TestLoadFromEnv:
    def test_loads_level(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "debug")
        cfg = load_from_env()
        assert cfg.level == "DEBUG"

    def test_loads_format(self, monkeypatch):
        monkeypatch.setenv("LOG_FORMAT", "json")
        cfg = load_from_env()
        assert cfg.format == "json"

    def test_invalid_format_ignored(self, monkeypatch):
        monkeypatch.setenv("LOG_FORMAT", "xml")
        cfg = load_from_env()
        assert cfg.format == "console"  # default preserved

    def test_loads_bool_true(self, monkeypatch):
        monkeypatch.setenv("LOG_FILE", "true")
        cfg = load_from_env()
        assert cfg.file_enabled is True

    def test_loads_bool_false(self, monkeypatch):
        monkeypatch.setenv("LOG_CONSOLE", "false")
        cfg = load_from_env()
        assert cfg.console_enabled is False

    def test_loads_int(self, monkeypatch):
        monkeypatch.setenv("LOG_FILE_MAX_BYTES", "5000")
        cfg = load_from_env()
        assert cfg.file_max_bytes == 5000

    def test_invalid_int_uses_default(self, monkeypatch):
        monkeypatch.setenv("LOG_FILE_MAX_BYTES", "not_a_number")
        cfg = load_from_env()
        assert cfg.file_max_bytes == 10 * 1024 * 1024

    def test_loads_float(self, monkeypatch):
        monkeypatch.setenv("LOG_SAMPLING_RATE", "0.25")
        cfg = load_from_env()
        assert cfg.sampling_rate == 0.25

    def test_db_connection_from_env(self, monkeypatch):
        monkeypatch.setenv("LOG_DB", "true")
        monkeypatch.setenv("LOG_DB_TYPE", "sqlite")
        monkeypatch.setenv("LOG_DB_FILE", "/tmp/test.db")
        cfg = load_from_env()
        assert cfg.db_enabled is True
        assert cfg.db_connection_details["file"] == "/tmp/test.db"

    def test_db_postgres_uses_dbname_key(self, monkeypatch):
        monkeypatch.setenv("LOG_DB_TYPE", "postgres")
        monkeypatch.setenv("LOG_DB_NAME", "mydb")
        cfg = load_from_env()
        assert cfg.db_connection_details["dbname"] == "mydb"

    def test_db_mysql_uses_database_key(self, monkeypatch):
        monkeypatch.setenv("LOG_DB_TYPE", "mysql")
        monkeypatch.setenv("LOG_DB_NAME", "mydb")
        cfg = load_from_env()
        assert cfg.db_connection_details["database"] == "mydb"

    def test_loki_labels_from_env(self, monkeypatch):
        monkeypatch.setenv("LOG_LOKI_LABEL_APP", "myapp")
        monkeypatch.setenv("LOG_LOKI_LABEL_ENV", "prod")
        cfg = load_from_env()
        assert cfg.loki_labels["app"] == "myapp"
        assert cfg.loki_labels["env"] == "prod"

    def test_es_hosts_from_env(self, monkeypatch):
        monkeypatch.setenv("LOG_ES_HOSTS", "http://es1:9200, http://es2:9200")
        cfg = load_from_env()
        assert cfg.elasticsearch_hosts == ["http://es1:9200", "http://es2:9200"]


class TestLoadFromFile:
    def test_json_file(self):
        data = {"level": "error", "format": "json", "file_enabled": True}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            f.flush()
            cfg = load_from_file(f.name)
        assert cfg.level == "ERROR"
        assert cfg.format == "json"
        assert cfg.file_enabled is True
        os.unlink(f.name)

    def test_unknown_keys_ignored(self):
        data = {"level": "debug", "unknown_field": "ignored"}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            f.flush()
            cfg = load_from_file(f.name)
        assert cfg.level == "DEBUG"
        assert not hasattr(cfg, "unknown_field")
        os.unlink(f.name)

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            load_from_file("/nonexistent/path.json")

    def test_unsupported_format(self):
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False) as f:
            f.write(b"<root/>")
            f.flush()
        with pytest.raises(ValueError, match="Unsupported"):
            load_from_file(f.name)
        os.unlink(f.name)


class TestBuildConfig:
    def test_layering_order(self, monkeypatch):
        # Env says DEBUG, kwargs say ERROR — kwargs win
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")
        cfg = build_config(level="ERROR")
        assert cfg.level == "ERROR"

    def test_file_overrides_env(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")
        data = {"level": "WARNING"}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            f.flush()
            cfg = build_config(config_file=f.name)
        assert cfg.level == "WARNING"
        os.unlink(f.name)

    def test_kwargs_override_file(self):
        data = {"level": "WARNING"}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            f.flush()
            cfg = build_config(config_file=f.name, level="CRITICAL")
        assert cfg.level == "CRITICAL"
        os.unlink(f.name)
