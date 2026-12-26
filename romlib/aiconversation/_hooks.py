# ------------------------------------------------------------------------------
# File:          _hooks.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.61
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""What a program plugs into the package (configure()): who shows its messages, how tokens are counted.

Messages: every message is logged (standard logging, "[<ID>] <text> -> <action>", at the level of its kind), then
given to the reporter of the program, which shows it its own way: reporter(kind, msg_id, text, action, screen) with
kind "error" | "warning" | "info" | "progress" (a retry going on) and screen False for a detail meant for the log only.
A notice (info, progress: notify()) is only given to the reporter, with an empty msg_id and action; the code giving it
logs the event itself. Without a reporter nothing is shown.

Tokens: count_tokens() uses the counter of the program (text -> number of tokens), else tiktoken (imported at the
first count; the encoding of AIC_MODEL_NAME_FOR_TOKEN_COUNT), else, when tiktoken is missing or cannot load its
encoding, the UTF-8 length of the text (an overestimate: the memory is trimmed too early, never too late), reported
once.
"""
import logging
from typing import Any, Callable

from ._types import AIC_MODEL_NAME_FOR_TOKEN_COUNT

logger = logging.getLogger(__name__)

ERROR: str    = "error"
WARNING: str  = "warning"
INFO: str     = "info"
PROGRESS: str = "progress"
_LEVELS: dict[str, int] = {ERROR: logging.ERROR, WARNING: logging.WARNING, INFO: logging.INFO, PROGRESS: logging.INFO}

_settings: dict[str, Any] = {"reporter": None, "token_counter": None}
#the tiktoken encodings by model name (None = tiktoken cannot count: the UTF-8 length is used)
_encodings: dict[str, Any] = {}


def configure(reporter: Callable[[str, str, str, str, bool], None] | None = None,
              token_counter: Callable[[str], int] | None = None) -> None:
    """ what the program gives the package; an argument None keeps the current value.
        reporter(kind, msg_id, text, action, screen): shows a message ("error" | "warning" | "info" | "progress");
        token_counter(text) -> int: the number of tokens of a text """
    if reporter is not None:
        _settings["reporter"] = reporter
    if token_counter is not None:
        _settings["token_counter"] = token_counter


def report(kind: str, log: logging.Logger, msg_id: str, text: str, action: str = "",
           exc: "BaseException | None" = None, screen: bool = True) -> None:
    """ logs the message (the log line shows the caller's module and line), then gives it to the reporter. Before the
        logging is set up (no handler) it is only given to the reporter: Python's last-resort handler would print it """
    body: str = f"{text} -> {action}" if action else text
    log_line: str = f"[{msg_id}] {body}" if msg_id else body
    if log.hasHandlers():
        log.log(_LEVELS[kind], log_line, exc_info=exc, stacklevel=2)
    reporter = _settings["reporter"]
    if reporter is not None:
        reporter(kind, msg_id, text, action, screen)


def notify(kind: str, text: str) -> None:
    """ a notice for the user only ("info" | "progress"; the caller logs the event its own way): given to the reporter """
    reporter = _settings["reporter"]
    if reporter is not None:
        reporter(kind, "", text, "", True)


def _encoding(model_name: str) -> Any:
    """ the tiktoken encoding of the model (cached), its family's when tiktoken does not know the model; None when
        tiktoken is missing or cannot load the encoding (reported once) """
    if model_name not in _encodings:
        try:
            import tiktoken   # pylint: disable=import-outside-toplevel  # optional: the count falls back without it
            try:
                encoding = tiktoken.encoding_for_model(model_name)
            except KeyError:
                encoding = tiktoken.get_encoding("o200k_base")
        except Exception as e:   # pylint: disable=broad-exception-caught  # missing package, no encoding file, no network
            encoding = None
            if None not in _encodings.values():
                report(WARNING, logger, "CONV-006", f"tiktoken cannot load its encoding: token counts and costs are "
                       f"estimated from the text length ({type(e).__name__}: {e})",
                       "Check that tiktoken is installed and can download its encoding files (network / proxy), "
                       "then restart")
        _encodings[model_name] = encoding
    result = _encodings[model_name]
    return result


def count_tokens(text: str, model_name: str = AIC_MODEL_NAME_FOR_TOKEN_COUNT) -> int:
    """ the number of tokens of the text: the counter of the program (configure()), else tiktoken with the encoding of
        the model, else the UTF-8 length of the text """
    counter = _settings["token_counter"]
    if counter is not None:
        result: int = counter(text)
    else:
        encoding = _encoding(model_name)
        result = len(encoding.encode(text)) if encoding is not None else len(text.encode("utf-8"))
    return result
