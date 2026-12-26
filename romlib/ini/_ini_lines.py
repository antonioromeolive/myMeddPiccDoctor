# ------------------------------------------------------------------------------
# File:          _ini_lines.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.56
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
An INI-like file edited line by line: a change touches only its own lines, so every comment stays where it is.
Used by RomProperties (the properties file) and by the writer of the model files (AIModelIni).

Rules of a change:
- a key set again keeps its line: only the value changes (the alignment, and the inline comment of a models file,
  stay);
- a new key goes after the last key of its section; a new section at the end of the file, after the last section's
  last key (comment lines at the end of the file, like the TEMPLATE of a models file, stay last);
- a key or a section removed takes the comment lines right above it (no blank line between), never the first line
  of the file (the format marker);
- the file is written to a temporary file of the same folder, then put in place (os.replace()): a crash never
  leaves half a file.
Comments are ignored when reading.
"""
import os
import re
import tempfile
import threading
from dataclasses import dataclass
from typing import Callable

_SECTION = re.compile(r"\[(?P<name>.+)\]$")                       #configparser: from the first [ to the last ]
_INI_KEY = re.compile(r"(?P<key>[^\s;#\[=:][^=:]*?)\s*[=:]")      #a key at the start of a line, before = or :
_INLINE_COMMENT = re.compile(r"\s;")                                #configparser: ; after a space starts a comment

_file_locks: dict[str, threading.Lock] = {}
_file_locks_lock = threading.Lock()


@dataclass(frozen=True)
class Dialect:
    """ How a kind of file is read: its comment marks, how names compare, which occurrence of a key counts """
    comment_prefixes: tuple[str, ...]
    section_name: Callable[[str], str]      #the name a section is compared by
    key_name: Callable[[str], str]          #the name a key is compared by
    first_wins: bool                        #a key written twice: the first one counts (configparser), else the last
    inline_comments: bool                   #"value ; comment" (models file)
    continuation: bool                      #an indented line continues the value above (configparser)


# the properties file (RomProperties): '#' comments, case-insensitive names, the last key counts, no inline comments
PROPERTIES = Dialect(("#",), str.upper, str.lower, first_wins=False, inline_comments=False, continuation=False)
# a models file (AIModelIni, configparser with optionxform = str): ';' and '#' comments, key case kept
MODELS = Dialect((";", "#"), str.lower, lambda name: name, first_wins=True, inline_comments=True, continuation=True)


class IniLines:
    """ The lines of one file and the changes made to them """

    def __init__(self, text: str, dialect: Dialect) -> None:
        self.dialect: Dialect = dialect
        self.lines: list[str] = text.splitlines()

    # ------------------------------------------------------------------ reading the lines

    def text(self) -> str:
        result: str = "\n".join(self.lines) + "\n" if self.lines else ""
        return result

    def _is_comment(self, line: str) -> bool:
        stripped = line.strip()
        result: bool = stripped != "" and stripped.startswith(self.dialect.comment_prefixes)
        return result

    def _section_of(self, line: str) -> "str | None":
        """ the section name of a header line (None for any other line), read as the reader of the file reads it:
            the properties file = the whole stripped line in brackets (a chat path may hold brackets); a models file
            = configparser, from the first [ to the last ] once an inline comment is removed """
        result: "str | None" = None
        stripped = line.strip()
        if self._is_comment(line) or not stripped:
            result = None
        elif self.dialect.inline_comments:
            match = _SECTION.match(_INLINE_COMMENT.split(line, 1)[0].strip())
            result = match.group("name").strip() if match else None
        elif stripped.startswith("[") and stripped.endswith("]"):
            result = stripped[1:-1].strip()
        return result

    def _key_of(self, line: str) -> "str | None":
        result: "str | None" = None
        if line.strip() and not self._is_comment(line) and self._section_of(line) is None:
            if self.dialect.continuation:
                match = _INI_KEY.match(line)
                if match:
                    result = match.group("key").strip()
            elif "=" in line:
                result = line.split("=", 1)[0].strip()
        return result

    def _is_continuation(self, index: int) -> bool:
        line = self.lines[index]
        result: bool = (self.dialect.continuation and line[:1].isspace() and line.strip() != ""
                        and not self._is_comment(line))
        return result

    def sections(self) -> list[str]:
        """ the section names as written, in file order (a section written twice: once) """
        result: list[str] = []
        seen: set[str] = set()
        for line in self.lines:
            name = self._section_of(line)
            if name is not None and self.dialect.section_name(name) not in seen:
                seen.add(self.dialect.section_name(name))
                result.append(name)
        return result

    def _section_ranges(self, section: str) -> list[tuple[int, int]]:
        """ (header line, end) of each part of the section that counts: a models file = the first one (configparser
            ignores the others), the properties file = all of them (RomProperties merges them); end = the line after
            its last key line or value line (the comments after it belong to what follows) """
        wanted = self.dialect.section_name(section)
        result: list[tuple[int, int]] = []
        index = 0
        while index < len(self.lines) and not (result and self.dialect.first_wins):
            name = self._section_of(self.lines[index])
            if name is not None and self.dialect.section_name(name) == wanted:
                end = index + 1
                scan = index + 1
                while scan < len(self.lines) and self._section_of(self.lines[scan]) is None:
                    if self._key_of(self.lines[scan]) is not None or self._is_continuation(scan):
                        end = scan + 1
                    scan += 1
                result.append((index, end))
            index += 1
        return result

    def _section_range(self, section: str) -> "tuple[int, int] | None":
        """ the part of the section a new key goes to: the one that counts last (None when there is no section) """
        ranges = self._section_ranges(section)
        result: "tuple[int, int] | None" = ranges[-1] if ranges else None
        return result

    def _key_lines(self, section: str, key: str) -> list[int]:
        """ the lines of the key in the section, in order (a key written twice: each) """
        result: list[int] = []
        wanted = self.dialect.key_name(key)
        for start, end in self._section_ranges(section):
            for index in range(start + 1, end):
                name = self._key_of(self.lines[index])
                if name is not None and self.dialect.key_name(name) == wanted:
                    result.append(index)
        return result

    def _key_line(self, section: str, key: str) -> "int | None":
        lines = self._key_lines(section, key)
        result: "int | None" = None
        if lines:
            result = lines[0] if self.dialect.first_wins else lines[-1]
        return result

    def _value_span(self, index: int) -> tuple[int, int]:
        """ (start, end) of the value in the line of a key: after '=' (or ':') and its spaces, before an inline comment
            and the spaces in front of it """
        line = self.lines[index]
        if self.dialect.continuation:
            match = _INI_KEY.match(line)
            separator = match.end() - 1 if match else len(line)
        else:
            separator = line.find("=")
        end = len(line)
        if self.dialect.inline_comments:
            comment = _INLINE_COMMENT.search(line, separator)
            if comment:
                end = comment.start()
        start = separator + 1
        while start < end and line[start].isspace():
            start += 1
        while end > start and line[end - 1].isspace():
            end -= 1
        result: tuple[int, int] = (start, end)
        return result

    def get(self, section: str, key: str) -> "str | None":
        """ the written value of the key that counts (continuation lines not included), None when there is none """
        index = self._key_line(section, key)
        result: "str | None" = None
        if index is not None:
            start, end = self._value_span(index)
            result = self.lines[index][start:end]
        return result

    def keys(self, section: str) -> list[str]:
        """ the keys of the section as written, in order (a key written twice: once) """
        result: list[str] = []
        seen: set[str] = set()
        for start, end in self._section_ranges(section):
            for index in range(start + 1, end):
                name = self._key_of(self.lines[index])
                if name is not None and self.dialect.key_name(name) not in seen:
                    seen.add(self.dialect.key_name(name))
                    result.append(name)
        return result

    def snapshot(self) -> dict[str, dict[str, str]]:
        """ every value, in one pass: {section name compared: {key name compared: written value}}, the occurrences
            that count (as get()); continuation lines not included """
        result: dict[str, dict[str, str]] = {}
        current: "dict[str, str] | None" = None
        for index, line in enumerate(self.lines):
            section = self._section_of(line)
            if section is not None:
                name = self.dialect.section_name(section)
                if name in result and self.dialect.first_wins:
                    current = None                              #a section written again: ignored
                else:
                    current = result.setdefault(name, {})
            elif current is not None:
                key = self._key_of(line)
                if key is not None and not (self.dialect.first_wins and self.dialect.key_name(key) in current):
                    start, end = self._value_span(index)
                    current[self.dialect.key_name(key)] = line[start:end]
        return result

    # ------------------------------------------------------------------ changing them

    def _end_of_last_section(self) -> int:
        """ the line after the last key / header of the file: comment lines after it (a TEMPLATE) stay last """
        result: int = len(self.lines)
        sections = self.sections()
        if sections:
            found = self._section_range(sections[-1])
            if found is not None:
                result = found[1]
        return result

    def add_section(self, section: str, first: bool = False) -> None:
        """ a new empty section at the end of the file, or (first) before the first section and the comment lines right
            above it (nothing when it exists) """
        if self._section_range(section) is None:
            sections = self.sections()
            if first and sections:
                at = self._comments_above(self._section_ranges(sections[0])[0][0])
                self.lines[at:at] = [f"[{section}]", ""]
            else:
                at = self._end_of_last_section()
                new = ([""] if at > 0 and self.lines[at - 1].strip() else []) + [f"[{section}]"]
                self.lines[at:at] = new

    def section_block(self, section: str) -> list[str]:
        """ the lines of the section as written: the comment lines right above it, its header, its lines up to its
            last key line (empty when there is no section) """
        found = self._section_range(section) if self.dialect.first_wins else (self._section_ranges(section) or [None])[0]
        result: list[str] = []
        if found is not None:
            result = self.lines[self._comments_above(found[0]):found[1]]
        return result

    def append_block(self, block: list[str]) -> None:
        """ lines put after the last key of the file (a blank line before them): comment lines at the end of the file
            (a TEMPLATE) stay last """
        at = self._end_of_last_section()
        new = ([""] if at > 0 and self.lines[at - 1].strip() else []) + list(block)
        self.lines[at:at] = new

    def comment_above(self, section: str, key: "str | None", text: str) -> bool:
        """ a comment line right above the line of the key (key None: above the header of the section), unless the
            comment lines right above it hold it already; True when it was added """
        lines = self._key_lines(section, key) if key is not None else [r[0] for r in self._section_ranges(section)[:1]]
        result: bool = False
        if lines:
            index = lines[0] if self.dialect.first_wins else lines[-1]
            above = self.lines[self._comments_above(index):index]
            line = f"{self.dialect.comment_prefixes[0]} {text}"
            if line not in above:
                self.lines.insert(index, line)
                result = True
        return result

    def new_section(self, section: str, items: "list[tuple[str, str]]") -> None:
        """ a new section with its keys, aligned once on the longest one, at the end of the file (as add_section());
            raises ValueError when the section exists """
        if self._section_range(section) is not None:
            raise ValueError(f"[{section}] exists")
        self.add_section(section)
        at = self._section_range(section)[1]
        width = max([len(key) for key, _value in items] + [0])
        separator = " = " if self.dialect.inline_comments else "="
        self.lines[at:at] = [f"{key.ljust(width) if self.dialect.inline_comments else key}{separator}{value}"
                             for key, value in items]

    def _new_key_line(self, section_range: tuple[int, int], key: str, value: str) -> str:
        """ "key = value" aligned like the last key line of the section (properties: key=value) """
        result: str = f"{key}={value}"
        if self.dialect.inline_comments:
            result = f"{key} = {value}"
            index = section_range[1] - 1
            while index > section_range[0] and self._key_of(self.lines[index]) is None:
                index -= 1
            if index > section_range[0]:
                line = self.lines[index]
                start, _ = self._value_span(index)
                separator = line.find("=") if "=" in line else line.find(":")
                if 0 <= separator < start and len(key) < separator:
                    result = key.ljust(separator) + line[separator:start] + value
        return result

    def set(self, section: str, key: str, value: str) -> None:
        """ set the value of the key (the section is created when missing): only that line changes """
        index = self._key_line(section, key)
        if index is not None:
            line = self.lines[index]
            start, end = self._value_span(index)
            rest = line[end:]
            if rest.strip() and len(value) != end - start:      #keep the column of an inline comment when possible
                padding = len(rest) - len(rest.lstrip())
                rest = " " * max(1, padding + (end - start) - len(value)) + rest.lstrip()
            self.lines[index] = line[:start] + value + rest
            continuation = index + 1
            while continuation < len(self.lines) and self._is_continuation(continuation):
                del self.lines[continuation]
        else:
            self.add_section(section)
            found = self._section_range(section)
            assert found is not None
            self.lines.insert(found[1], self._new_key_line(found, key, value))

    def _comments_above(self, index: int) -> int:
        """ the first line of the comment lines right above line index (index when none); never line 0 """
        result: int = index
        while result > 1 and self._is_comment(self.lines[result - 1]):
            result -= 1
        return result

    def remove(self, section: str, key: str) -> bool:
        """ remove every line of the key in the section, with its continuation lines and the comment lines right
            above it; True when there was one """
        lines = self._key_lines(section, key)
        for index in reversed(lines):
            end = index + 1
            while end < len(self.lines) and self._is_continuation(end):
                end += 1
            del self.lines[self._comments_above(index):end]
        result: bool = bool(lines)
        return result

    def remove_section(self, section: str) -> bool:
        """ remove the section (each part of it that counts), its lines and the comment lines right above its header;
            True when there was one """
        ranges = self._section_ranges(section)
        for header, section_end in reversed(ranges):
            start = self._comments_above(header)
            end = section_end
            while end < len(self.lines) and not self.lines[end].strip():
                end += 1                                    #the blank lines after it
            if end == len(self.lines):                      #nothing after it: the blank lines before it instead
                while start > 1 and not self.lines[start - 1].strip():
                    start -= 1
            del self.lines[start:end]
        result: bool = bool(ranges)
        return result

    def rename_section(self, section: str, new_name: str) -> bool:
        """ the header line of each part of the section that counts takes the new name (its keys, its comments and
            an inline comment of the header stay); True when there was one """
        ranges = self._section_ranges(section)
        for header, _ in ranges:
            line = self.lines[header]
            head = _INLINE_COMMENT.split(line, 1)[0] if self.dialect.inline_comments else line   #as _section_of()
            self.lines[header] = line[:line.index("[") + 1] + new_name + line[head.rindex("]"):]
        result: bool = bool(ranges)
        return result


def _lock_of(path: str) -> threading.Lock:
    key = os.path.normcase(os.path.abspath(path))
    with _file_locks_lock:
        if key not in _file_locks:
            _file_locks[key] = threading.Lock()
        result: threading.Lock = _file_locks[key]
    return result


def read_file(path: str, dialect: Dialect) -> IniLines:
    """ the lines of the file (none when it does not exist) """
    text: str = ""
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as file:
            text = file.read()
    result: IniLines = IniLines(text, dialect)
    return result


def write_file(path: str, lines: IniLines) -> None:
    """ write the file atomically: a temporary file of the same folder, then os.replace() (raises OSError) """
    folder = os.path.dirname(os.path.abspath(path))
    handle, temporary = tempfile.mkstemp(prefix=os.path.basename(path) + ".", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            file.write(lines.text())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def update_file(path: str, dialect: Dialect, change: Callable[[IniLines], None]) -> IniLines:
    """ read the file again, apply change() to its lines, write it atomically: the latest content is changed, never
        an older copy (raises OSError) """
    with _lock_of(path):
        lines = read_file(path, dialect)
        change(lines)
        write_file(path, lines)
    return lines
