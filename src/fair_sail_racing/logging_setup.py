# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing
"""Logging configuration for the whole package, set up once from the CLI.

Modules only do:

    import logging
    logger = logging.getLogger(__name__)

Developers: a TOML file in logging.config.dictConfig format chooses the level
and format per module. It is found, in order:
  1. the environment variable FSR_LOG_CONFIG, if set;
  2. Scratch_Pad/logging_dev.toml in the current folder or any parent folder;
  3. Scratch_Pad/logging_dev.toml in the source checkout (editable install).
Users have no such file, so they get the plain default.
"""
import logging
import logging.config
import os
import sys
import tomllib
from pathlib import Path

PACKAGE = "fair_sail_racing"
ENV_VAR = "FSR_LOG_CONFIG"
VERBOSE_FORMAT = "%(levelname)-8s: %(message)s"

# Developer reminders. Off unless a developer config enables this logger, e.g.
#   [loggers."fair_sail_racing.fixme"]
#   level = "WARNING"
FIXME_LOGGER = f"{PACKAGE}.fixme"
_fixme_logger = logging.getLogger(FIXME_LOGGER)
_fixme_logger.setLevel(logging.CRITICAL + 1)  # users never see FIXMEs


def fixme(msg: str, *args) -> None:
    """Log a developer reminder, e.g. fixme('Move lag calcs to handicapping').

    Shown only when the 'fair_sail_racing.fixme' logger is enabled in the
    developer logging config. File, line and function point at the caller.
    """
    _fixme_logger.warning("FIXME: " + msg, *args, stacklevel=2)


class UserFormatter(logging.Formatter):
    """Plain messages for users: a symbol marks warnings and errors."""

    SYMBOLS = {logging.WARNING: "⚠️", logging.ERROR: "❌", logging.CRITICAL: "❌"}

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        symbol = self.SYMBOLS.get(record.levelno)
        if symbol is None or text.lstrip().startswith(symbol):
            return text
        return f"{symbol} {text}"


DEV_CONFIG = Path("Scratch_Pad") / "logging_dev.toml"


def find_dev_config() -> Path | None:
    """Return the developer logging config to use, or None for the default."""
    env_path = os.environ.get(ENV_VAR)
    if env_path:
        if Path(env_path).is_file():
            return Path(env_path)
        print(f"⚠️ {ENV_VAR}={env_path} not found; using default logging.",
              file=sys.stderr)
        return None
    cwd = Path.cwd()
    # Source checkout root: src/fair_sail_racing/logging_setup.py -> parents[2]
    candidates = [d / DEV_CONFIG for d in (cwd, *cwd.parents)]
    candidates.append(Path(__file__).resolve().parents[2] / DEV_CONFIG)
    return next((c for c in candidates if c.is_file()), None)


def setup_logging(level: int = logging.INFO) -> Path | None:
    """Configure logging. Call once, at program start.

    :param level: package log level when no developer config is used.
    :returns: the developer config used, or None for the default.
    """
    path = find_dev_config()
    if path:
        config = tomllib.loads(path.read_text())
        config.setdefault("version", 1)
        # Loggers already exist (modules are imported first): keep them.
        config.setdefault("disable_existing_loggers", False)
        logging.config.dictConfig(config)
        print(f"Logging: using {path}", file=sys.stderr)
        return path

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter(VERBOSE_FORMAT) if level <= logging.DEBUG
        else UserFormatter())
    logging.basicConfig(level=logging.WARNING, handlers=[handler])
    logging.getLogger(PACKAGE).setLevel(level)
    return None
