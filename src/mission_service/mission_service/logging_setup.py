"""Structured logging with a run ID, switchable levels and per-module toggles.

Environment variables (documented in .env.example and docs/config_reference.md):

* ``LOG_LEVEL``         global level: DEBUG, INFO, WARNING, ERROR (default INFO)
* ``LOG_FORMAT``        ``json`` (default) or ``kv`` (key=value, easier to read)
* ``LOG_MODULES_OFF``   comma list of module loggers to silence, e.g. ``rl_gate,px4``
* ``LOG_LEVEL_<MOD>``   per-module level, e.g. ``LOG_LEVEL_STATE_MACHINE=DEBUG``
* ``RUN_ID``            run identifier shared by all services (generated if unset)
* ``ARTIFACTS_DIR``     root folder; logs go to ``$ARTIFACTS_DIR/$RUN_ID/<service>.log``

Every record carries ``run_id``, ``service`` and ``module``; extra structured
fields are passed with ``log.info("msg", extra={"fields": {...}})`` or the
:func:`event` helper.
"""

from __future__ import annotations

import datetime as _dt
import json
import logging
import os
import sys
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

# Root logger namespace for all project loggers.
ROOT = "fwrl"
_KNOWN_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def make_run_id() -> str:
    """Return a sortable, unique run ID such as ``20261120T101500Z-1a2b3c``."""
    stamp = _dt.datetime.now(_dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{uuid.uuid4().hex[:6]}"


class _ContextFilter(logging.Filter):
    """Inject run_id/service/module into every record."""

    def __init__(self, run_id: str, service: str) -> None:
        super().__init__()
        self.run_id = run_id
        self.service = service

    def filter(self, record: logging.LogRecord) -> bool:
        record.run_id = self.run_id
        record.service = self.service
        record.module_name = record.name.removeprefix(ROOT + ".") or ROOT
        if not hasattr(record, "fields"):
            record.fields = {}
        return True


class _ModuleToggleFilter(logging.Filter):
    """Drop records from modules listed in LOG_MODULES_OFF."""

    def __init__(self, disabled: set[str]) -> None:
        super().__init__()
        self.disabled = disabled

    def filter(self, record: logging.LogRecord) -> bool:
        mod = getattr(record, "module_name", record.name)
        return mod.split(".")[0] not in self.disabled


class JsonFormatter(logging.Formatter):
    """One JSON object per line; safe for log shippers and the e2e grader."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": _dt.datetime.fromtimestamp(record.created, _dt.UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "run_id": getattr(record, "run_id", ""),
            "service": getattr(record, "service", ""),
            "module": getattr(record, "module_name", record.name),
            "msg": record.getMessage(),
        }
        payload.update(getattr(record, "fields", {}) or {})
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, sort_keys=False)


class KvFormatter(logging.Formatter):
    """``key=value`` lines, easier to read in a terminal."""

    def format(self, record: logging.LogRecord) -> str:
        parts = [
            f"ts={_dt.datetime.fromtimestamp(record.created, _dt.UTC).isoformat(timespec='milliseconds')}",
            f"level={record.levelname}",
            f"run_id={getattr(record, 'run_id', '')}",
            f"service={getattr(record, 'service', '')}",
            f"module={getattr(record, 'module_name', record.name)}",
            f"msg={json.dumps(record.getMessage())}",
        ]
        for k, v in (getattr(record, "fields", {}) or {}).items():
            parts.append(f"{k}={json.dumps(v, default=str)}")
        if record.exc_info:
            parts.append(f"exc={json.dumps(self.formatException(record.exc_info))}")
        return " ".join(parts)


def setup_logging(service: str, env: Mapping[str, str] | None = None) -> tuple[str, Path | None]:
    """Configure the ``fwrl`` logger tree. Returns ``(run_id, log_file_or_None)``.

    Idempotent: calling it twice replaces the handlers instead of duplicating them.

    A log file that cannot be created is a warning on stderr, not a crash.
    stdout logging still works. The node used to die here on a CI runner whose
    uid did not own ``$ARTIFACTS_DIR/$RUN_ID``.
    """
    env = os.environ if env is None else env
    run_id = env.get("RUN_ID") or make_run_id()
    level_name = env.get("LOG_LEVEL", "INFO").upper()
    if level_name not in _KNOWN_LEVELS:
        level_name = "INFO"
    fmt = JsonFormatter() if env.get("LOG_FORMAT", "json").lower() != "kv" else KvFormatter()
    disabled = {m.strip().lower() for m in env.get("LOG_MODULES_OFF", "").split(",") if m.strip()}

    root = logging.getLogger(ROOT)
    root.setLevel(logging.DEBUG)  # handlers/levels below do the filtering
    root.propagate = False
    for h in list(root.handlers):
        root.removeHandler(h)

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    log_file: Path | None = None
    artifacts = env.get("ARTIFACTS_DIR")
    if artifacts:
        run_dir = Path(artifacts) / run_id
        log_file = run_dir / f"{service}.log"
        try:
            # Host-owned 0755 directory (CI runner uid 1001, image uid 1000).
            # Opening the file must not take down the node.
            run_dir.mkdir(parents=True, exist_ok=True)
            handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
        except OSError as exc:
            print(f"fwrl warning: cannot open log file {log_file}: {exc}", file=sys.stderr)
            log_file = None

    for h in handlers:
        h.setLevel(logging.getLevelName(level_name))
        h.setFormatter(fmt)
        h.addFilter(_ContextFilter(run_id, service))
        h.addFilter(_ModuleToggleFilter(disabled))
        root.addHandler(h)

    # Per-module levels: LOG_LEVEL_STATE_MACHINE=DEBUG -> logger fwrl.state_machine.
    for key, value in env.items():
        if key.startswith("LOG_LEVEL_") and value.upper() in _KNOWN_LEVELS:
            mod = key.removeprefix("LOG_LEVEL_").lower()
            logging.getLogger(f"{ROOT}.{mod}").setLevel(value.upper())
            for h in handlers:  # let more verbose module levels through the handler
                if logging.getLevelName(value.upper()) < h.level:
                    h.setLevel(logging.getLevelName(value.upper()))
                    # keep the global level for everything else
                    h.addFilter(_GlobalLevelFilter(logging.getLevelName(level_name), env))
    return run_id, log_file


class _GlobalLevelFilter(logging.Filter):
    """When a handler was lowered for one module, keep other modules at LOG_LEVEL."""

    def __init__(self, global_level: int, env: Mapping[str, str]) -> None:
        super().__init__()
        self.global_level = global_level
        self.overrides = {
            k.removeprefix("LOG_LEVEL_").lower(): logging.getLevelName(v.upper())
            for k, v in env.items()
            if k.startswith("LOG_LEVEL_") and v.upper() in _KNOWN_LEVELS
        }

    def filter(self, record: logging.LogRecord) -> bool:
        mod = getattr(record, "module_name", "").split(".")[0]
        threshold = self.overrides.get(mod, self.global_level)
        return record.levelno >= threshold


def get_logger(module: str) -> logging.Logger:
    """Return the project logger for ``module`` (e.g. ``state_machine``)."""
    return logging.getLogger(f"{ROOT}.{module}")


def event(logger: logging.Logger, msg: str, level: int = logging.INFO, **fields: Any) -> None:
    """Log ``msg`` with structured ``fields`` (shown as JSON keys)."""
    logger.log(level, msg, extra={"fields": fields})
