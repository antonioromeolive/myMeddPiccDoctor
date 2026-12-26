# ------------------------------------------------------------------------------
# File:          rom_printing_utils.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.91
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

__all__ = [
    "printColorSameLine",
    "printColor",
    "printPropertyValue",
    "printCredits",
    "printPrettyPropertyValue",
    "printPrettyColor",
    "printAnswerChunk",
    "set_answer_listener",
    "set_activity_listener",
    "report_activity",
    "start_stream_capture",
    "stop_stream_capture",
    "ThinkStreamPrinter",
    "sleep_with_counter_interrupt_with_space"
]

import re
import shutil
import textwrap
import time

from . import rom_platform

# Simple ANSI color maps (extend as needed)

COLOR_CODES = {
    "black":   "30",
    "red":     "31",
    "green":   "32",
    "yellow":  "33",
    "blue":    "34",
    "magenta": "35",
    "cyan":    "36",
    "white":   "37",
    "pink":    "95",
    "gray":    "90",
    "orange":  "38;5;208",
    "light_red":    "91",
    "light_green":  "92",
    "light_yellow": "93",
    "light_blue":   "94",
    "light_magenta":"95",
    "light_cyan":   "96",
    "light_white":  "97",
    "bold":            "1",
    "bold_black":      "1;30",
    "bold_red":        "1;31",
    "bold_green":      "1;32",
    "bold_yellow":     "1;33",
    "bold_blue":       "1;34",
    "bold_magenta":    "1;35",
    "bold_cyan":       "1;36",
    "bold_white":      "1;37",
    "bold_pink":       "1;95",
    "bold_gray":       "1;90",
    "bold_light_red":  "1;91",
    "bold_light_green":"1;92",
    "bold_light_yellow":"1;93",
    "bold_light_blue": "1;94",
    "bold_light_cyan": "1;96",
    "bold_light_white":"1;97"
}

RESET = "\033[0m"




def printColorSameLine(text: str, color:str="white"):
    """ funtion to print a text in color WITHOUT newline """
    code = COLOR_CODES.get(color.strip().lower())
    if code:
        print(f"\033[{code}m{text}{RESET}", end="")
    else:
        print(text, end="")
    return


def colorText(text: str, color: str = "white") -> str:
    """ a text in color, for the message of a prompt (rom_console.read_line() / read_query()): printed by the prompt
    itself, the terminal input knows where the line starts """
    result: str = _color_segment(text, color)
    return result


def _color_segment(text: str, color_name: str | None) -> str:
    """Color only this segment (no padding logic)."""
    if not color_name:
        return text
    code = COLOR_CODES.get(color_name.lower())
    if not code:
        return text
    return f"\033[{code}m{text}{RESET}"

def printPrettyColor(
    text: str,
    color: str | None = "white",
    start_column: int = 0,
    term_width: int | None = None,
) -> None:
    """
    Print `text` in `color`, starting at `start_column`, wrapping to terminal width.

    - Every line begins at the same `start_column`.
    - Wrapping is done so that no line exceeds the terminal width.
    """
    if term_width is None:
        term_width = shutil.get_terminal_size(fallback=(80, 20)).columns

    start_column = max(0, start_column)

    # How many characters we can fit per line after the indent
    available = max(1, term_width - start_column)

    # Split text into chunks that fit in the available width
    chunks = textwrap.wrap(text, width=available) or [""]

    indent = " " * start_column
    for chunk in chunks:
        print(indent + _color_segment(chunk, color))

def printPrettyPropertyValue(
    property_name: str,
    property_value,
    property_color: str | None = None,
    value_color: str | None = None,
    name_start_column: int | None = 0,      # absolute column for the name
    property_start_column: int | None = None,  # absolute column for the ':'
    term_width: int | None = None,
) -> None:
    """
    Layout:

      1) Normal case (name fits before property_start_column or no property_start_column):
         <spaces to name_start_column>name<spaces to property_start_column>:(same color) value...

      2) If the name would extend past property_start_column:
         <spaces to name_start_column>name
         <spaces to property_start_column>:(same color) value...

    - name_start_column: absolute column where property_name starts (default 0)
    - property_start_column: absolute column where ':' is printed; if None, it
      is placed one space after the end of the name.
    - value starts after ': ' and is wrapped to the terminal width, with
      continuation lines aligned under the value column.
    """
    if term_width is None:
        term_width = shutil.get_terminal_size(fallback=(80, 20)).columns
      
    if name_start_column is None:
        name_start_column = 0
    name_start_column = max(0, name_start_column)

    if property_start_column is not None:
        property_start_column = max(0, property_start_column)

    name = str(property_name)
    value_str = "" if property_value is None else str(property_value)

    # Name span
    name_end_col = name_start_column + len(name)

    # Decide colon column
    if property_start_column is None:
        # Default: one space after the name
        colon_col = name_end_col + 1
        split_to_next_line = False
    else:
        colon_col = property_start_column
        # If name would “run over” the property_start_column, we move the
        # property to the *next line*
        split_to_next_line = name_end_col > property_start_column

    # Column where the value starts
    value_col = colon_col + 2  # ": "

    # Available space for value
    available = max(1, term_width - value_col)

    # Wrap value
    chunks = textwrap.wrap(value_str, width=available) or [""]

    # ---------------- First line(s) ----------------
    if split_to_next_line:
        # Line 1: name only
        line1 = " " * name_start_column + _color_segment(name, property_color)
        print(line1)

        # Line 2+: colon and value
        first_line = (
            " " * colon_col
            + _color_segment(":", property_color)
            + " "
            + _color_segment(chunks[0], value_color)
        )
        print(first_line)
    else:
        # Single-line layout for the first line: name + spaces + ': ' + value
        spaces_after_name = max(0, colon_col - name_end_col)
        first_line = (
            " " * name_start_column
            + _color_segment(name, property_color)
            + " " * spaces_after_name
            + _color_segment(":", property_color)
            + " "
            + _color_segment(chunks[0], value_color)
        )
        print(first_line)

    # ---------------- Continuation lines ----------------
    indent = " " * value_col
    for chunk in chunks[1:]:
        print(indent + _color_segment(chunk, value_color))
    
    return

def printColor(text: str, color:str="white") -> None:
    """ print a text in the defined color """
    code = COLOR_CODES.get(color.strip().lower())
    if code:
        print(f"\033[{code}m{text}{RESET}")
    else:
        print(text)
    return


#called with every chunk of a streamed answer, as received (inline <think> tags included), in the thread of the call:
#the native GUI shows the answer while it arrives. None = only printed
_answer_listener = None

def set_answer_listener(listener) -> None:
    """ listener(chunk:str) receives every chunk of a streamed answer; None removes it """
    global _answer_listener
    _answer_listener = listener

#called with what an AI request is doing besides answering (a tool running), in the thread of the call: the native GUI
#shows it in its status line. None = nothing to tell
_activity_listener = None

def set_activity_listener(listener) -> None:
    """ listener(text:str) receives the activity of the AI request ("" = it is answering again); None removes it """
    global _activity_listener
    _activity_listener = listener

def report_activity(text: str) -> None:
    """ tell the activity listener what the AI request is doing now ("" = answering again) """
    if _activity_listener is not None:
        _activity_listener(text)

#the chunks of the streamed answer of the current AI call, once the listener has taken them (None = not capturing):
#a stopped answer keeps the text received so far (AITalker)
_stream_capture: "list[str] | None" = None

def start_stream_capture() -> None:
    global _stream_capture
    _stream_capture = []

def stop_stream_capture() -> str:
    """ the answer streamed since start_stream_capture(), without its <think> reasoning, and stop capturing """
    global _stream_capture
    text = "".join(_stream_capture or [])
    _stream_capture = None
    return strip_think(text)

def strip_think(text: str) -> str:
    """ the text without its <think>...</think> / <thinking>...</thinking> parts, also one not closed yet (an answer
        stopped while the model was thinking) """
    return re.sub(r"<think(?:ing)?>.*?(?:</think(?:ing)?>|$)", "", text, flags=re.DOTALL)

def printAnswerChunk(text: str) -> None:
    """ print a chunk of a streamed answer and pass it to the answer listener """
    print(text, end="", flush=True)
    if _answer_listener is not None:
        _answer_listener(text)
    if _stream_capture is not None:
        _stream_capture.append(text)


_THINK_OPEN_TAGS  = ("<think>", "<thinking>")
_THINK_CLOSE_TAGS = ("</think>", "</thinking>")

class ThinkStreamPrinter:
    """ print streamed deltas, showing inline <think>...</think> reasoning in think_color """

    def __init__(self, think_color: str = "gray"):
        self._think_color = think_color
        self._in_think    = False
        self._pending     = ""   # trailing fragment that may be the start of a tag split across chunks

    def _emit(self, text: str) -> None:
        if text:
            print(_color_segment(text, self._think_color) if self._in_think else text, end="", flush=True)

    def write(self, delta: str) -> None:
        if _answer_listener is not None:
            _answer_listener(delta)
        if _stream_capture is not None:
            _stream_capture.append(delta)
        text = self._pending + delta
        self._pending = ""
        while text:
            tags = _THINK_CLOSE_TAGS if self._in_think else _THINK_OPEN_TAGS
            hits = [(text.find(t), t) for t in tags if t in text]
            if hits:
                idx, tag = min(hits)
                end = idx + len(tag)
                if self._in_think:
                    self._emit(text[:end])
                    self._in_think = False
                else:
                    self._emit(text[:idx])
                    self._in_think = True
                    self._emit(text[idx:end])
                text = text[end:]
            else:
                keep = next((k for k in range(min(len(text), max(map(len, tags)) - 1), 0, -1)
                             if any(t.startswith(text[-k:]) for t in tags)), 0)
                self._emit(text[:len(text) - keep])
                self._pending = text[len(text) - keep:]
                return

    def flush(self) -> None:
        self._emit(self._pending)
        self._pending  = ""
        self._in_think = False

def printPropertyValue(property_name:str, property_value:str, color_name:str="white", color_value:str="white")->None:
    """ print a property name and value in color """
    printColorSameLine(property_name + ": ", color_name)
    printColor(property_value, color_value)
    return


def printCredits(program_name:str, version:str, author:str, date:str, copyritght:str, License:str)->None:

    printColor("\n" + program_name + " - Version: " + version, "cyan")
    printColorSameLine("Author      : ", "cyan")
    printColor(author, "blue")
    printColorSameLine("Date        : ", "cyan")
    printColor(date, "blue")
    printColorSameLine("Copyritght  : ", "cyan")
    printColor(copyritght, "blue")
    printColorSameLine("License     : ", "cyan")
    printColor(License, "blue")

    return


def sleep_with_counter_interrupt_with_space(seconds: int) -> None:
    """ waits seconds (the wait before a retry), showing the seconds elapsed on one line; SPACE ends it at once """
    start = time.time()
    last_shown = -1

    while True:
        elapsed = int(time.time() - start)

        if elapsed != last_shown and elapsed <= seconds:
            print(f"Sleeping for {seconds} seconds... elapsed: {elapsed}",
                  end="\r", flush=True)
            last_shown = elapsed

        if elapsed >= seconds:
            break

        if rom_platform.space_pressed(0.05):  # 20 polls per second
            print()
            break

    print()
