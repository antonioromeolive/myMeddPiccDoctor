# ------------------------------------------------------------------------------
# File:          rom_console.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.55
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
Terminal input of the CLI that also works in the native GUI (myLocalChatWin.py), where the CLI
runs with a stdin that is not a terminal, and the marks the GUI uses to follow the CLI.

Before reading a line the CLI marks what the line is (expect()): QUERY = the prompt of a chat, CHOICE = the
conversation list of the selection screen; any other line read is the QUESTION of a command. In a terminal nobody
reads the marks.
"""

import sys
from prompt_toolkit import prompt
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.keys import Keys
from prompt_toolkit.shortcuts import clear

QUERY    = "query"      # the CLI waits for the next line of a chat; context = the AIChat
CHOICE   = "choice"     # the selection screen waits for a choice; context = the list of ConversationMetadata
QUESTION = "question"   # any other line: a command asks something; context = None, or the question of ask()

# the kinds of answer of ask(): a text, one of the choices, yes / no, a file path
TEXT, CHOICE_OF, YES_NO, PATH = "text", "choice", "yesno", "path"

_expected: "tuple[str, object] | None" = None
_list_in_window = False     # a window shows the conversation list: the selection screen does not print it
_query_history = InMemoryHistory()  # the lines typed at the chat prompt, on Up / Down


class Interrupted(BaseException):
    """ the Stop of the GUI: ends the running command and the CLI goes back to the chat prompt. A BaseException, so the
        `except Exception` of the models and of the commands let it through. Never raised in a terminal """


def is_terminal() -> bool:
    return sys.stdin is not None and sys.stdin.isatty()


def expect(kind: str, context: object = None) -> None:
    """ mark what the next line read is (QUERY or CHOICE) """
    global _expected
    _expected = (kind, context)


def take_expected() -> "tuple[str, object]":
    """ what the line being read is, (QUESTION, None) when not marked; the mark is used once """
    global _expected
    result = _expected or (QUESTION, None)
    _expected = None
    return result


def set_list_in_window(shown: bool) -> None:
    """ True while a window (the native GUI) shows the conversation list: the selection screen does not print it """
    global _list_in_window
    _list_in_window = shown


def is_list_in_window() -> bool:
    return _list_in_window


def read_line(message: str, default: str = "", completer=None) -> str:
    """ read a line with prompt_toolkit on a terminal. Without one (the console panel of the native GUI) with input():
        a stdin with set_default() offers the default ready to edit. The message may hold ANSI colours
        (rpu.colorText()): a label printed before the prompt instead is unknown to prompt_toolkit, which redraws the
        line from its start (cursor at the start of the line, the text pushed down) """
    if is_terminal():
        return prompt(ANSI(message), default=default, completer=completer)
    if default and hasattr(sys.stdin, "set_default"):
        sys.stdin.set_default(default)
    return input(message)


def ask(question: str, kind: str = TEXT, choices: "list[tuple[str, str]] | None" = None, default: str = "",
        save: bool = False, completer=None) -> str:
    """ ask a question of a command and read the answer as read_line() does. The question is marked with what it asks,
        so that a window can show a real control: kind TEXT, CHOICE_OF (choices = (value, label) pairs: the answer is
        a value), YES_NO (the answer is "yes" or "no", never preset) or PATH (save = a file to write) """
    expect(QUESTION, {"question": question.strip(), "kind": kind, "choices": list(choices or []), "default": default,
                      "save": save})
    return read_line(question, default=default, completer=completer)


def read_query(message: str) -> "tuple[str, str | None]":
    """ read the line typed at the chat prompt: (line, pasted). On a terminal a text of several lines pasted (Ctrl+V)
        ends the line at once: pasted = that text, line = what was typed before it; the caller sends it as /paste does.
        Without a terminal pasted is None: the message box of the native GUI sends a text of several lines as one line """
    if not is_terminal():
        return input(message), None
    pasted: list[str] = []
    bindings = KeyBindings()

    @bindings.add(Keys.BracketedPaste)
    def _on_paste(event) -> None:
        text = event.data.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        if "\n" in text:
            pasted.append(text)
            event.app.exit(result=event.current_buffer.text)
        else:
            event.current_buffer.insert_text(text)

    line = prompt(ANSI(message), history=_query_history, key_bindings=bindings)
    return line, (pasted[0] if pasted else None)


def clear_screen() -> None:
    """ clear the terminal; the console panel keeps its text """
    if is_terminal():
        clear()
