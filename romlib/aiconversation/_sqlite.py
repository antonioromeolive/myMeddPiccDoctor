# ------------------------------------------------------------------------------
# File:          _sqlite.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.61
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""SQLite helpers of the two DBs of romlib.aiconversation: retry of transient errors, damaged file detection and
renaming, the messages of a DB error. Every connection uses the DELETE journal mode, never WAL (unsafe on network
file systems and OneDrive folders)."""
import sqlite3
import os
import time
import functools
import logging
from ._hooks import ERROR, report

logger = logging.getLogger(__name__)

# Transient SQLite errors that should be retried
_TRANSIENT_ERROR_MESSAGES = ["database is locked", "disk i/o error", "database is busy"]
# Errors that mean the DB file is held by another process — not worth retrying.
_LOCK_ERROR_MESSAGES = ["database is locked", "database is busy", "being used by another process"]
_MAX_RETRIES = 3
_BASE_BACKOFF_SECONDS = 1


class DatabaseInUseError(Exception):
    """Exception raised when a database file is locked / in use by another process."""

    def __init__(self, db_name:str, message="Database is in use by another process"):
        self.db_name = db_name
        self.message = message
        super().__init__(f"{message}: {db_name}")


def is_corruption_error(error: BaseException) -> bool:
    """True when the error means the DB file itself is damaged: SQLITE_CORRUPT ("database disk image is malformed")
    or SQLITE_NOTADB ("file is not a database"). Never for a locked, busy or unreachable file: those are temporary."""
    if not isinstance(error, sqlite3.DatabaseError):
        return False
    error_name = getattr(error, "sqlite_errorname", "") or ""
    return error_name.startswith(("SQLITE_CORRUPT", "SQLITE_NOTADB")) or \
           any(text in str(error).lower() for text in ("malformed", "file is not a database"))


def rename_corrupt_db(db_path: str) -> str:
    """Rename a damaged DB file to <name>.CORRUPTED.db (<name>.<timestamp>.CORRUPTED.db when that exists), with its
    -journal / -wal / -shm files (a new DB must not pick them up), so a new empty DB can take its place.
    Returns the new name. Raises OSError when the file cannot be renamed (e.g. open in another process): nothing is
    deleted, and no new DB must be created then. The data can be rebuilt from the conversation files
    (save_conversations_2_db.py / save_prompts_2_db.py)."""
    import datetime
    root, extension = os.path.splitext(db_path)
    target = f"{root}.CORRUPTED{extension}"
    if any(os.path.exists(target + suffix) for suffix in ("", "-journal", "-wal", "-shm")):
        target = f"{root}.{datetime.datetime.now():%Y-%m-%d-%H%M%S}.CORRUPTED{extension}"
    os.rename(db_path, target)
    for suffix in ("-journal", "-wal", "-shm"):
        if os.path.exists(db_path + suffix):
            os.rename(db_path + suffix, target + suffix)
    return target


def report_corrupt_db(db_path: str, corrupted_path: str, rebuild_script: str) -> None:
    report(ERROR, logger, "DB-001", f"Database {db_path} is damaged: renamed to {corrupted_path}, and a new empty database "
           "was created", f'Rebuild it from the chat files: python {rebuild_script} -c <chat folder> -b "{db_path}"')


def report_corrupt_db_not_renamed(db_path: str, error: OSError) -> None:
    report(ERROR, logger, "DB-002", f"Database {db_path} is damaged and cannot be renamed: nothing changed ({error})",
           "Close the programs using it (another myLocalChat, a DB browser, OneDrive sync), then retry")


def report_db_error(db_path: str, operation: str, error: BaseException) -> None:
    """An error raised to the caller: the caller tells the user what to do, this is the detail for the log."""
    report(ERROR, logger, "DB-003", f"{operation} failed on {db_path}: {type(error).__name__}: {error}",
           "See the message of the command that ran it", screen=False)


def report_db_read_error(db_path: str, operation: str, error: BaseException, rebuild_script: str) -> None:
    """A read error NOT raised (the reader returns no rows): the user must know the result is empty for that reason."""
    report(ERROR, logger, "DB-004", f"Cannot read {db_path}: {operation} returns nothing ({type(error).__name__}: {error})",
           f"Retry; if it repeats, rebuild the database: python {rebuild_script} -c <chat folder> -b \"{db_path}\"")


def report_db_not_open(db_path: str, operation: str) -> None:
    report(ERROR, logger, "DB-005", f"Database {db_path} is not open: {operation} not done",
           "Retry; if it repeats, restart the program")


def _retry_on_transient(func):
    """Decorator that retries a function on transient SQLite/OS errors with exponential backoff."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        last_error = None
        for attempt in range(_MAX_RETRIES):
            try:
                return func(*args, **kwargs)
            except sqlite3.OperationalError as e:
                error_msg = str(e).lower()
                if any(msg in error_msg for msg in _TRANSIENT_ERROR_MESSAGES):
                    last_error = e
                    if attempt < _MAX_RETRIES - 1:
                        wait = _BASE_BACKOFF_SECONDS * (2 ** attempt)
                        logger.info("Transient DB error (attempt %s/%s), retrying in %ss: %s", attempt + 1, _MAX_RETRIES, wait, e)
                        time.sleep(wait)
                        continue
                raise
            except OSError as e:
                last_error = e
                if attempt < _MAX_RETRIES - 1:
                    wait = _BASE_BACKOFF_SECONDS * (2 ** attempt)
                    logger.info("OS I/O error (attempt %s/%s), retrying in %ss: %s", attempt + 1, _MAX_RETRIES, wait, e)
                    time.sleep(wait)
                    continue
                raise
        assert last_error is not None
        raise last_error
    return wrapper
