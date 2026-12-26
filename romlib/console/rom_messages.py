# ------------------------------------------------------------------------------
# File:          rom_messages.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.61
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
rom_messages.py - errors and warnings shown to the user AND logged, with a message ID.

Every ERROR / WARNING / CRITICAL goes through these functions:
    screen (red / orange): <text> -> <action> (<ID>)
    log (same level):      [<ID>] <text> -> <action>

- <ID> = <AREA>-<nnn> (MSG_ID_PATTERN below): one ID = one call site, never reused or renumbered, so searching for an ID
  finds the code that wrote it. The level is not part of the ID.
- <text> says what happened and its consequence; <action> says what the user should do. A warning without an action
  is an INFO (see CLAUDE.md, "Logging and messages").
- The caller passes its own logger: the log line shows the caller's module, line and function (stacklevel).
- exc: an unexpected exception, logged with its traceback (never shown on screen).
- screen=False: logged only; the functions return the screen line, for a GUI that shows it its own way (a toast).
- Before the logging is set up (no handler yet) a message is only shown: Python's last-resort handler would print
  it a second time on stderr.
- Never put secret values, endpoints or message content in <text> / <action>.

Import as: from romlib.console import rom_messages as rm
"""

import logging
import re

from .rom_printing_utils import printColor

#an ID: <AREA>-<nnn>, the area 2 to 5 capital letters. The areas of a program are its own (myLocalChat:
#rom_const.MESSAGE_AREAS, checked by its tests)
MSG_ID_PATTERN = re.compile(r"^[A-Z]{2,5}-\d{3}$")

_COLORS: dict[int, str] = {logging.CRITICAL: "red", logging.ERROR: "red", logging.WARNING: "orange"}


def format_message(msg_id: str, text: str, action: str) -> tuple[str, str]:
    """(screen line, log line) of a message"""
    body = f"{text} -> {action}" if action else text
    return f"{body} ({msg_id})", f"[{msg_id}] {body}"


#called with every message (level, ID, screen line), in the thread reporting it: the native GUI shows the errors and
#warnings of a command or of an AI call. None = only printed and logged
_message_listener = None


def set_message_listener(listener) -> None:
    """ listener(level:int, msg_id:str, screen_line:str) receives every message; None removes it """
    global _message_listener
    _message_listener = listener


def show(level: int, msg_id: str, text: str, action: str, screen: bool = True) -> str:
    """ shows a message without logging it: on screen (unless screen=False) and to the listener. For a message its
        caller logs itself (the reporter of romlib.aiconversation); returns the screen line """
    screen_line, _log_line = format_message(msg_id, text, action)
    if screen:
        printColor(screen_line, _COLORS[level])
    if _message_listener is not None:
        _message_listener(level, msg_id, screen_line)
    return screen_line


def _report(level: int, logger: logging.Logger, msg_id: str, text: str, action: str,
            exc: BaseException | None, screen: bool) -> str:
    screen_line, log_line = format_message(msg_id, text, action)
    show(level, msg_id, text, action, screen)
    if logger.hasHandlers():
        # stacklevel 3: the caller of critical() / error() / warning(), not this function
        logger.log(level, log_line, exc_info=exc, stacklevel=3)
    return screen_line


def critical(logger: logging.Logger, msg_id: str, text: str, action: str,
             exc: BaseException | None = None, screen: bool = True) -> str:
    """the program cannot go on: the caller stops it after this"""
    return _report(logging.CRITICAL, logger, msg_id, text, action, exc, screen)


def error(logger: logging.Logger, msg_id: str, text: str, action: str,
          exc: BaseException | None = None, screen: bool = True) -> str:
    """what the user asked failed (not done, partly done, or data at risk)"""
    return _report(logging.ERROR, logger, msg_id, text, action, exc, screen)


def warning(logger: logging.Logger, msg_id: str, text: str, action: str, screen: bool = True) -> str:
    """the program goes on, but not as asked or configured: the user should act"""
    return _report(logging.WARNING, logger, msg_id, text, action, None, screen)
