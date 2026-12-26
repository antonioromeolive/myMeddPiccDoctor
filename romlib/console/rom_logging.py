# ------------------------------------------------------------------------------
# File:          rom_logging.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.55
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
rom_logging.py - Centralized logging infrastructure using Python's standard logging module.

This module has ZERO imports from application modules (romlib.console: reusable, see romlib/__init__.py)
to avoid circular dependency chains. It sits at the bottom of the dependency tree.

Usage:
    from romlib.console import rom_logging
    rom_logging.setup_logging(log_filename, debug_on_file, debug_mode)

Import as: from romlib.console import rom_logging
"""

import logging
import os
import sys
import threading
from logging.handlers import RotatingFileHandler

# Defaults (the app reads them through rom_const)
LOG_FORMAT_DEFAULT: str       = "%(asctime)s %(levelname)-8s %(name)s:%(lineno)d %(funcName)s - %(message)s"
LOG_DATE_FORMAT_DEFAULT: str  = "%Y-%m-%d %H:%M:%S"
LOG_MAX_BYTES_DEFAULT: int    = 10 * 1024 * 1024  # 10 MB per log file
LOG_BACKUP_COUNT_DEFAULT: int = 5                 # keep 5 rotated files
LOG_LEVEL_DEFAULT: str        = "none"            # console default (silent)
LOG_FILE_LEVEL_DEFAULT: str   = "info"            # file default: one line per event, plus warnings and errors


# ---------------------------------------------------------------------------
# Module-level handler references (needed for runtime toggling)
# ---------------------------------------------------------------------------
_file_handler: RotatingFileHandler | None = None
_console_handler: logging.StreamHandler | None = None
_initialized: bool = False


# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
def setup_logging(
    log_filename: str,
    debug_on_file: "bool | str" = LOG_FILE_LEVEL_DEFAULT,
    debug_mode: "bool | str" = LOG_LEVEL_DEFAULT,
) -> None:
    """
    Configure the root logger with file and console handlers.

    - FileHandler: RotatingFileHandler, level set by debug_on_file (str level name or bool).
    - ConsoleHandler: StreamHandler, level set by debug_mode (str level name or bool).
    - Root logger level = the lowest handler level: a record no handler writes is not even built.
    - Default file level: LOG_FILE_LEVEL_DEFAULT ('info').
    - Default console level: LOG_LEVEL_DEFAULT ('none').
    """
    global _file_handler, _console_handler, _initialized

    root_logger = logging.getLogger()

    formatter = logging.Formatter(
        LOG_FORMAT_DEFAULT,
        datefmt=LOG_DATE_FORMAT_DEFAULT,
    )

    # ---- File handler (with rotation) ----
    if _file_handler is not None:
        root_logger.removeHandler(_file_handler)
        _file_handler.close()
        _file_handler = None

    log_dir = os.path.dirname(log_filename)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)

    _file_handler = RotatingFileHandler(
        log_filename,
        maxBytes=LOG_MAX_BYTES_DEFAULT,
        backupCount=LOG_BACKUP_COUNT_DEFAULT,
        encoding="utf-8",
    )
    _file_handler.setFormatter(formatter)
    _file_handler.setLevel(logging.DEBUG)
    root_logger.addHandler(_file_handler)
    set_file_logging(debug_on_file)

    # ---- Console handler ----
    if _console_handler is None:
        _console_handler = logging.StreamHandler()
        _console_handler.setFormatter(formatter)
        _console_handler.setLevel(logging.DEBUG)
        root_logger.addHandler(_console_handler)

    set_console_logging(debug_mode)
    _cap_library_logging()
    if not _initialized:
        _install_exception_hooks()

    _initialized = True


# ---------------------------------------------------------------------------
# Runtime toggles
# ---------------------------------------------------------------------------
def parse_log_level(level) -> int:
    """
    Convert a level name string or bool to a Python logging level int.

    - 'none'              → logging.CRITICAL + 1  (disable handler)
    - 'debug'/'info'/...  → corresponding logging constant
    - True                → logging.DEBUG  (backward compat)
    - False               → logging.CRITICAL + 1  (backward compat)
    """
    if isinstance(level, bool):
        return logging.DEBUG if level else logging.CRITICAL + 1
    s = str(level).strip().lower()
    if s in ("none", "false"):          # "false" = backward compat for old bool props
        return logging.CRITICAL + 1
    if s == "true":                      # "true"  = backward compat for old bool props
        return logging.DEBUG
    numeric = getattr(logging, s.upper(), None)
    if isinstance(numeric, int):
        return numeric
    return logging.DEBUG  # safe fallback


#libraries whose DEBUG / INFO records hold request URLs (private endpoints), headers and payloads,
#and HTTP traces: only their warnings and errors reach our handlers, whatever the app level
LIBRARY_LOGGERS: tuple[str, ...] = ("openai", "anthropic", "ollama", "httpx", "httpcore", "urllib3")


def _cap_library_logging() -> None:
    for name in LIBRARY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


def _install_exception_hooks() -> None:
    """An uncaught exception (main thread or any other thread) is logged as CRITICAL with its traceback, then the
    previous hook runs (it prints the traceback as before). This module cannot import rom_messages: the ID is
    written by hand."""
    logger = logging.getLogger(__name__)
    previous_sys_hook = sys.excepthook
    previous_thread_hook = threading.excepthook

    def sys_hook(exc_type, exc_value, exc_traceback):
        if not issubclass(exc_type, KeyboardInterrupt):
            logger.critical("[CFG-001] Uncaught exception: the program stops -> If it happens again, report it with "
                            "this log file", exc_info=(exc_type, exc_value, exc_traceback))
        previous_sys_hook(exc_type, exc_value, exc_traceback)

    def thread_hook(args):
        if not issubclass(args.exc_type, SystemExit):
            thread_name = args.thread.name if args.thread is not None else "?"
            logger.critical("[CFG-002] Uncaught exception in thread %s: that thread stopped -> If it happens again, "
                            "report it with this log file", thread_name,
                            exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
        previous_thread_hook(args)

    sys.excepthook = sys_hook
    threading.excepthook = thread_hook


def _sync_root_level() -> None:
    """Root logger level = the lowest level of our handlers. With the root at DEBUG every dropped DEBUG call would
    still build a full record (caller lookup included): ~50 times the cost of a call stopped by the logger level."""
    levels = [h.level for h in (_file_handler, _console_handler) if h is not None]
    if levels:
        logging.getLogger().setLevel(min(levels))


def set_console_logging(level) -> None:
    """
    Set the console handler to the given log level.

    Accepts a level name string ('none', 'debug', 'info', 'warning', 'error',
    'critical') or a bool (True → debug, False → none) for backward compat.
    """
    numeric = parse_log_level(level)
    if _console_handler is not None:
        _console_handler.setLevel(numeric)
    _sync_root_level()


def set_file_logging(level) -> None:
    """
    Set the file handler to the given log level.

    Accepts a level name string or bool (backward compat).
    """
    if _file_handler is not None:
        _file_handler.setLevel(parse_log_level(level))
    _sync_root_level()


def get_console_log_level_name() -> str:
    """Return the current console handler level as a lowercase name (or 'none')."""
    if _console_handler is None:
        return "none"
    lvl = _console_handler.level
    if lvl > logging.CRITICAL:
        return "none"
    return logging.getLevelName(lvl).lower()


def get_file_log_level_name() -> str:
    """Return the current file handler level as a lowercase name (or 'none')."""
    if _file_handler is None:
        return "none"
    lvl = _file_handler.level
    if lvl > logging.CRITICAL:
        return "none"
    return logging.getLevelName(lvl).lower()

