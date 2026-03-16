# logger-pkg

A unified, reusable Python logging package. Zero-config for quick scripts, fully configurable for production systems.

Built on top of Python's standard `logging` module — no vendor lock-in, no magic. Every logger you get is a regular `logging.Logger`.

## Features

- **Zero-config start** — one line to get structured logging
- **JSON and console output** — machine-readable or human-friendly, switch with one flag
- **Context propagation** — attach `request_id`, `user_id`, or any field to all log records automatically (thread-safe and asyncio-safe via `contextvars`)
- **Non-blocking async queue** — decouple your application from I/O with a background queue
- **File rotation** — size-based or time-based rotation with optional gzip compression
- **PII scrubbing** — automatically redact emails, credit cards, SSNs, tokens, and passwords from log messages
- **Sampling filter** — probabilistically drop high-frequency low-value logs to reduce volume
- **Database logging** — persist logs to SQLite, PostgreSQL, MySQL, MongoDB, or Redis via `db-accessor`
- **External services** — ship logs to CloudWatch, Loki, Elasticsearch, or Sentry
- **Monitoring** — OpenTelemetry trace correlation and Prometheus log counters
- **Environment variable config** — configure everything via `LOG_*` env vars, no code changes needed
- **YAML/JSON config files** — load configuration from files for complex setups

## Installation

### Basic (no optional dependencies)

```bash
pip install logger-pkg
```

Or install from a built wheel:

```bash
pip install dist/logger_pkg-0.1.0-py3-none-any.whl
```

### With optional features

```bash
# Database logging (SQLite, PostgreSQL, MySQL, MongoDB, Redis)
pip install logger-pkg[db]

# AWS CloudWatch
pip install logger-pkg[cloudwatch]

# Grafana Loki
pip install logger-pkg[loki]

# Elasticsearch
pip install logger-pkg[elasticsearch]

# Sentry error tracking
pip install logger-pkg[sentry]

# OpenTelemetry trace correlation
pip install logger-pkg[otel]

# Prometheus metrics
pip install logger-pkg[prometheus]

# Everything
pip install logger-pkg[all]
```

## Quick Start

### Minimal — two lines

```python
from logger_pkg import setup_logging, get_logger

setup_logging()
log = get_logger(__name__)

log.info("Application started")
log.warning("Something looks off")
log.error("Something broke", exc_info=True)
```

Output (coloured in terminal):

```
2026-03-09 12:00:00 [INFO ] __main__ — Application started
2026-03-09 12:00:00 [WARN ] __main__ — Something looks off
2026-03-09 12:00:00 [ERROR] __main__ — Something broke
Traceback (most recent call last):
  ...
```

### JSON output

```python
from logger_pkg import setup_logging, get_logger

setup_logging(format="json", level="DEBUG")
log = get_logger("myapp")

log.info("Server ready", extra={"port": 8080})
```

Output:

```json
{"timestamp": "2026-03-09T12:00:00.000Z", "level": "INFO", "logger": "myapp", "message": "Server ready", "port": 8080}
```

### Context propagation

Attach fields like `request_id` or `user_id` once — they appear in every log record automatically.

```python
from logger_pkg import setup_logging, get_logger, bind_context, bound_context

setup_logging(format="json")
log = get_logger("myapp")

# Option 1: bind/reset manually
token = bind_context(request_id="req-123", user_id=42)
log.info("Processing request")  # includes request_id and user_id
# reset_context(token) when done

# Option 2: context manager (recommended)
with bound_context(request_id="req-456"):
    log.info("Handling request")  # includes request_id
log.info("Outside context")      # request_id is gone
```

Works correctly across threads and asyncio tasks — each gets its own isolated context.

## Configuration

### Using `build_config()`

```python
from logger_pkg import setup_logging, build_config

cfg = build_config(
    level="INFO",
    format="json",

    # File logging with rotation
    file_enabled=True,
    file_path="logs/app.log",
    file_rotation="size",        # "size", "time", or "none"
    file_max_bytes=10_485_760,   # 10 MB
    file_backup_count=5,
    file_gzip=True,              # compress rotated files

    # Non-blocking queue
    async_queue_enabled=True,

    # PII scrubbing
    pii_filter_enabled=True,

    # Sampling (keep 50% of DEBUG logs, always keep WARNING+)
    sampling_filter_enabled=True,
    sampling_rate=0.5,
    sampling_level="DEBUG",
)

listener = setup_logging(config=cfg, logger_name="myapp")

# On shutdown:
if listener:
    listener.stop()
```

### Using environment variables

Every setting can be configured via `LOG_*` environment variables:

```bash
export LOG_LEVEL=INFO
export LOG_FORMAT=json
export LOG_FILE=true
export LOG_FILE_PATH=/var/log/myapp/app.log
export LOG_PII_FILTER=true
export LOG_ASYNC_QUEUE=true
```

Then in code:

```python
from logger_pkg import setup_logging, get_logger

setup_logging()  # picks up LOG_* env vars automatically
log = get_logger(__name__)
```

Key environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `LOG_LEVEL` | `INFO` | Logging level |
| `LOG_FORMAT` | `console` | `json` or `console` |
| `LOG_FILE` | `false` | Enable file handler |
| `LOG_FILE_PATH` | `app.log` | Log file path |
| `LOG_ASYNC_QUEUE` | `true` | Non-blocking async queue |
| `LOG_PII_FILTER` | `false` | Enable PII scrubbing |
| `LOG_SAMPLING` | `false` | Enable sampling filter |
| `LOG_SAMPLING_RATE` | `1.0` | Fraction of records to keep |
| `LOG_PROPAGATE` | `false` | Propagate to root logger |

### Using a config file

```python
from logger_pkg import setup_logging

listener = setup_logging(config_file="logger.yaml")
```

Example `logger.yaml`:

```yaml
level: INFO
format: json
file_enabled: true
file_path: logs/app.log
pii_filter_enabled: true
async_queue_enabled: true
```

### Configuration priority

Settings are layered (later values win):

1. **Defaults** — sensible out of the box
2. **Environment variables** — `LOG_*` vars
3. **Config file** — YAML or JSON
4. **Keyword arguments** — passed to `build_config()` or `setup_logging()`

## Feature Guide

### PII Scrubbing

Automatically redacts sensitive data from log messages before they are written anywhere.

```python
setup_logging(pii_filter_enabled=True)
log = get_logger(__name__)

log.info("User alice@example.com logged in")
# Output: "User [EMAIL] logged in"

log.info("Card 4111-1111-1111-1111 charged")
# Output: "Card [CC_NUMBER] charged"

log.info("SSN: 123-45-6789")
# Output: "SSN: [SSN]"

log.info("Auth: Bearer eyJhbG...payload.sig")
# Output: "Auth: [TOKEN]"

log.info("password=s3cr3t123")
# Output: "[REDACTED]"
```

Built-in patterns: email, credit card, SSN, IPv4, Bearer tokens, key=value secrets. Add custom patterns:

```python
from logger_pkg.filters.pii_filter import PIIFilter

filt = PIIFilter(extra_patterns=[
    (r"\bACME-\d{6}\b", "[ACME_ID]"),
])
```

### Database Logging

Persist logs to any database supported by `db-accessor`.

```bash
pip install logger-pkg[db]
```

```python
cfg = build_config(
    db_enabled=True,
    db_type="sqlite",                       # or postgres, mysql, mongodb, redis
    db_connection_details={"file": "logs.db"},
    db_level="WARNING",                     # only persist WARNING and above
    db_table="log_records",
    db_flush_interval=2.0,
)
listener = setup_logging(config=cfg)
```

Or via environment variables:

```bash
export LOG_DB=true
export LOG_DB_TYPE=postgres
export LOG_DB_HOST=localhost
export LOG_DB_PORT=5432
export LOG_DB_NAME=myapp
export LOG_DB_USER=logger
export LOG_DB_PASSWORD=secret
export LOG_DB_LEVEL=WARNING
```

### External Services

#### AWS CloudWatch

```bash
pip install logger-pkg[cloudwatch]
```

```python
cfg = build_config(
    cloudwatch_enabled=True,
    cloudwatch_log_group="my-app-logs",
    cloudwatch_region="us-east-1",
    cloudwatch_level="INFO",
)
```

#### Grafana Loki

```python
cfg = build_config(
    loki_enabled=True,
    loki_url="http://localhost:3100/loki/api/v1/push",
    loki_labels={"app": "myapp", "env": "production"},
    loki_level="INFO",
)
```

#### Elasticsearch

```bash
pip install logger-pkg[elasticsearch]
```

```python
cfg = build_config(
    elasticsearch_enabled=True,
    elasticsearch_hosts=["http://localhost:9200"],
    elasticsearch_index_prefix="app-logs",
    elasticsearch_level="INFO",
)
```

#### Sentry

```bash
pip install logger-pkg[sentry]
```

```python
cfg = build_config(
    sentry_enabled=True,
    sentry_dsn="https://key@sentry.io/123",
    sentry_environment="production",
    sentry_event_level="ERROR",
)
```

### Monitoring Integrations

#### OpenTelemetry

Injects `trace_id` and `span_id` into log records for trace correlation.

```bash
pip install logger-pkg[otel]
```

```python
cfg = build_config(
    otel_enabled=True,
    otel_service_name="my-service",
)
```

#### Prometheus

Exposes `log_messages_total` and `log_errors_total` counters.

```bash
pip install logger-pkg[prometheus]
```

```python
cfg = build_config(
    prometheus_enabled=True,
    prometheus_service_name="my-service",
)
```

## API Reference

### Core Functions

| Function | Description |
|----------|-------------|
| `setup_logging(config=None, logger_name=None, config_file=None, **overrides)` | Configure the logging pipeline. Returns `QueueListener` or `None`. |
| `get_logger(name)` | Get a named logger (wrapper around `logging.getLogger`). |
| `build_config(config_file=None, **overrides)` | Build a `LoggerConfig` from defaults + env vars + file + kwargs. |

### Context Functions

| Function | Description |
|----------|-------------|
| `bind_context(**fields)` | Attach fields to the current context. Returns a token for reset. |
| `reset_context(token)` | Restore context to state before `bind_context`. Pass `None` to clear all. |
| `bound_context(**fields)` | Context manager — binds fields for the duration of the block. |
| `get_context()` | Returns a copy of the current context dict. |
| `clear_context()` | Removes all context fields. |
| `new_correlation_id()` | Generate a UUID4 string for use as a correlation ID. |

### Shutdown

When using the async queue (`async_queue_enabled=True`, which is the default), `setup_logging()` returns a `QueueListener`. You must stop it on shutdown to flush pending records:

```python
listener = setup_logging(config=cfg)

# ... application runs ...

# On shutdown:
if listener:
    listener.stop()
```

## Project Structure

```
logger_pkg/
├── __init__.py              # Public API
├── config.py                # LoggerConfig dataclass + env/file loaders
├── context.py               # ContextVar-based context propagation
├── setup.py                 # setup_logging() factory
├── formatters/
│   ├── json_formatter.py    # Single-line JSON output (UTC)
│   └── console_formatter.py # Coloured human-readable output
├── filters/
│   ├── context_filter.py    # Injects context vars into log records
│   ├── pii_filter.py        # Regex-based PII scrubbing
│   └── sampling_filter.py   # Probabilistic log sampling
├── handlers/
│   ├── async_queue.py       # Non-blocking QueueHandler + QueueListener
│   ├── rotating_file.py     # Size/time rotation with gzip
│   ├── database/
│   │   └── db_handler.py    # Database persistence via db-accessor
│   └── external/
│       ├── cloudwatch_handler.py
│       ├── loki_handler.py
│       ├── elasticsearch_handler.py
│       └── sentry_handler.py
└── integrations/
    ├── opentelemetry.py     # OTel trace correlation
    └── prometheus.py        # Prometheus log counters
```

## Requirements

- Python 3.11+
- No required dependencies — all optional features use extras

## License

MIT
