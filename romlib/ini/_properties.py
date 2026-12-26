# ------------------------------------------------------------------------------
# File:          _properties.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.56
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""RomProperties: the settings of a program in one INI-like file, one instance per process (singleton), thread-safe.

The file is edited line by line (read_file / write_file of this package): only the lines of what changed are written,
every comment line stays where it is, the write is atomic. Its first line is its format line
"#<FORMAT_LABEL>, format <N>": getFormat() / setFormat(), the program runs its own migrations.

A program configures it with a subclass (class attributes), constructed once with its file:
    class Settings(RomProperties):
        FORMAT_LABEL   = "myProgram settings"
        CURRENT_FORMAT = 3                              # the format written in a new file
        DEFAULT_FILE   = "/path/settings.properties"    # used when the first construction gives no file
"""
import os
import re
import logging
import threading
import traceback
import time
from . import _property_list as rpl
from . import _ini_lines as ril
from ..console import rom_messages as rm


#the first line of the file (no format line = format 1)
_FORMAT_LINE: str = "#{label}, format {format}: comment lines (starting with #) can be anywhere, they stay where they are"

logger = logging.getLogger(__name__)


class RomProperties:
    FORMAT_LABEL: str   = "settings"     #the format line of the file: "#<FORMAT_LABEL>, format <N>"
    CURRENT_FORMAT: int = 1              #the format written in a new file
    DEFAULT_FILE: str   = ""             #the file when the first construction gives none ("" = a file is required)

    _instance = None
    _instance_lock = threading.Lock()
    _file_lock = threading.RLock()  # Shared class-level lock
    __my_property_list: rpl.RomPropertyList
    __lines: ril.IniLines                   # the file as read: a write changes only the lines of what changed
    __initialized:bool = False

    def __new__(cls, *args, **kwargs):
        with cls._instance_lock:
            if not cls._instance:
                cls._instance = super(RomProperties, cls).__new__(cls)
            return cls._instance
    
    def __init__(self, property_file:str = "") -> None:
        """ the first construction reads the file (property_file, else DEFAULT_FILE; created when missing), the next
            ones return the same instance and ignore their argument """
        with self._file_lock:
            if not self.__initialized:
                the_file: str = property_file or self.DEFAULT_FILE
                if not the_file:
                    raise ValueError(f"{type(self).__name__}: the first construction needs the settings file")
                self.__initialized = True
                self.__property_file: str = the_file
                self.__my_property_list   = rpl.RomPropertyList()

                #create a new property file if it does not exist
                if not os.path.isfile(self.__property_file):
                    with open(self.__property_file, "w", encoding="utf-8") as f:
                        f.write(_FORMAT_LINE.format(label=self.FORMAT_LABEL, format=self.CURRENT_FORMAT) + "\n")

                self._load_from_file_locked()

    def _load_from_file_locked(self) -> None:
        """Re-read the property file from disk into the in-memory cache.
        Must be called from within _file_lock. Resets the lines and the property list."""
        self.__my_property_list = rpl.RomPropertyList()
        self.__lines = ril.read_file(self.__property_file, ril.PROPERTIES)

        section_name: str | None = None
        line_number: int = 0
        for line in self.__lines.lines:
            line = line.strip()
            if len(line) > 0 and line[0] != "#":        # comment lines are ignored (and stay where they are)
                if line[0] == "[" and line[-1] == "]":
                    section_name = line[1:-1]
                    if section_name is None or section_name == "":
                        rm.warning(logger, "CFG-004", f"Line {line_number + 1} of {self.__property_file}: empty "
                                   "section name []", "Name the section, or delete the line")
                    elif section_name not in self.__my_property_list.getPropertyList():
                        self.__my_property_list.insert_section(section_name)
                elif "=" not in line:
                    rm.warning(logger, "CFG-005", f"Line {line_number + 1} of {self.__property_file} ignored: "
                               f"no '=' ({line})", "Fix or delete that line")
                else:
                    property_name: str
                    property_value: str
                    property_name, property_value = line.split("=", 1)
                    property_name = property_name.strip()
                    property_value = property_value.strip()
                    self.__my_property_list.insert_property(section_name, property_name, property_value)
            line_number += 1

    def reload(self) -> None:
        """Re-read the property file from disk, refreshing the in-memory cache.
        Call this before accessing properties that may have been changed externally
        (e.g. when the user edits the file while the program is at the main menu)."""
        with self._file_lock:
            self._load_from_file_locked()
        logger.debug("RomProperties: property file reloaded from disk: %s", self.__property_file)

    def setProperty(self, section_name:str, property_name:str, property_value:str) -> None:
        logger.debug("RomProperties.setProperty: section_name=%s, property_name=%s, property_value=%s", section_name, property_name, property_value)
        with self._file_lock:
            self.__my_property_list.insert_property(section_name, property_name, property_value)
            self.writePropertyFile()
        return

    def save(self) ->None:
        with self._file_lock:
            self.writePropertyFile()
        return

    def copySection(self, source_section:str, target_section:str) -> None:
        """ copy every property of source_section into target_section (created when missing), then write the file """
        with self._file_lock:
            source_properties: dict = dict(self.__my_property_list.getPropertyList().get(source_section.upper(), {}))
            for property_name, property_value in source_properties.items():
                self.__my_property_list.insert_property(target_section, property_name, property_value)
            self.writePropertyFile()
        return

    def removeSection(self, section_name:str) -> None:
        """ remove a section and all its properties (nothing when missing), then write the file """
        with self._file_lock:
            self.__my_property_list.remove_section(section_name)
            self.writePropertyFile()
        return

    def removeProperty(self, section_name: str, property_name: str) -> None:
        """ remove a property (nothing when missing), then write the file """
        with self._file_lock:
            if self.__my_property_list.read_value(section_name, property_name) is not None:
                self.__my_property_list.remove_property(section_name, property_name)
                self.writePropertyFile()
        return

    def getSections(self) -> list[str]:
        """ the names of the sections (upper case, as the reader keeps them) """
        with self._file_lock:
            result: list[str] = list(self.__my_property_list.getPropertyList())
        return result

    def getSection(self, section_name: str) -> dict[str, str]:
        """ a copy of the properties of a section (names in lower case), empty when it is missing; never writes """
        with self._file_lock:
            result: dict[str, str] = dict(self.__my_property_list.getPropertyList().get(section_name.upper(), {}))
        return result

    @classmethod
    def _format_pattern(cls) -> "re.Pattern[str]":
        """ the format line of FORMAT_LABEL """
        result = re.compile(r"#\s*" + re.escape(cls.FORMAT_LABEL) + r", format (\d+)")
        return result

    def getFormat(self) -> int:
        """ the format of the file, from its first line (no format line = 1) """
        with self._file_lock:
            lines = self.__lines.lines
            match = self._format_pattern().match(lines[0]) if lines else None
            result: int = int(match.group(1)) if match else 1
        return result

    def setFormat(self, file_format: int) -> None:
        """ write the format line as the first line of the file (replacing the one there), then write the file """
        with self._file_lock:
            lines = self.__lines.lines
            line = _FORMAT_LINE.format(label=self.FORMAT_LABEL, format=file_format)
            if lines and self._format_pattern().match(lines[0]):
                lines[0] = line
            else:
                lines.insert(0, line)
            self.writePropertyFile()
        return

    def writePropertyFile(self) -> None:
        # Note: This method should only be called from within a locked context
        logger.debug("RomProperties.writePropertyFile")

        max_retries = 3
        base_backoff = 0.2  # 200ms, 400ms, 800ms

        for attempt in range(max_retries):
            try:
                self._write_property_file_to_disk()
                return
            except PermissionError as e:
                if attempt < max_retries - 1:
                    wait = base_backoff * (2 ** attempt)
                    logger.info("PermissionError writing property file (attempt %d/%d), retrying in %.1fs: %s",
                                attempt + 1, max_retries, wait, e)
                    time.sleep(wait)
                else:
                    rm.error(logger, "CFG-006", f"Settings NOT saved: {self.__property_file} is locked ({e})",
                             "Close the program locking it (an editor, OneDrive sync), then change the setting again")

    def _write_property_file_to_disk(self) -> None:
        """Actual file write — separated so writePropertyFile can retry. Only the lines of what changed since the file
        was read are changed (rom_ini_lines): every comment stays where it is; written atomically."""
        lines = self.__lines
        properties: dict = self.__my_property_list.getPropertyList()
        in_file: dict[str, dict[str, str]] = lines.snapshot()     # one pass: only what differs is looked up again
        for section_name in in_file:
            if section_name not in properties:
                lines.remove_section(section_name)
        for section_name, values in properties.items():
            written_values: "dict[str, str] | None" = in_file.get(section_name)
            if written_values is None:
                lines.add_section(section_name)
                written_values = {}
            for property_name in written_values:
                if property_name not in values:
                    lines.remove(section_name, property_name)
            for property_name, current_value in values.items():
                written = "" if current_value is None else current_value.strip()
                if written_values.get(property_name) != written:
                    lines.set(section_name, property_name, written)
        ril.write_file(self.__property_file, lines)
    
    def getProperty(self, section_name:str, property_name:str, property_default:str)->str:
        with self._file_lock:
            if section_name is None or section_name == "":
                rm.error(logger, "CFG-007", f"Property {property_name} read with an empty section: section DEFAULT used",
                         "This is a program error: report it with the log file (the call stack is at DEBUG)")
                logger.debug("Called from:\n%s", "".join(traceback.format_stack()))
                section_name = "DEFAULT"

            result: str | None = self.__my_property_list.read_value(section_name, property_name)
            if (result) is None or (result==""):
                self._store_default_locked(section_name, property_name, property_default)
                result = property_default
            return result

    def _store_default_locked(self, section_name: str, property_name: str, value: str) -> None:
        """ store the default a getter returns in place of a missing or empty value, and write the file only when that
            changes it: an empty value with an empty default (or None) would otherwise rewrite the file at every read """
        if self.__my_property_list.read_value(section_name, property_name) != value:
            self.__my_property_list.insert_property(section_name, property_name, value)
            self.writePropertyFile()

    def getPropertyStringOrNone(self, section_name:str, property_name:str, property_default:str = "")->str:
        """ return 'None' or empty string or 'None'. Set value to '' if non existant or empty string"""
        with self._file_lock:
            result: str | None = property_default
            if section_name is None or section_name == "":
                rm.error(logger, "CFG-008", f"Property {property_name} read with an empty section: section DEFAULT used",
                         "This is a program error: report it with the log file (the call stack is at DEBUG)")
                logger.debug("Called from:\n%s", "".join(traceback.format_stack()))
                section_name = "DEFAULT"

            result = self.__my_property_list.read_value(section_name, property_name)
            if (result) is None or (result=="") or (result == "None"):
                self._store_default_locked(section_name, property_name, "None")
                result = ""
            return result


    def getPropertyInt(self, section_name:str, property_name:str, property_default:int=0)->int:
        """ Return 0 if not found or not a number """
        with self._file_lock:
            result: str | None = self.__my_property_list.read_value(section_name, property_name)
            result_int: int = property_default
            #if result is a number then return it as an int
            try:
                result_int = int(result)  # type: ignore[arg-type]  # None intentionally raises TypeError, caught below
            except (TypeError, ValueError) as e:
                if result is not None:
                    rm.warning(logger, "CFG-009", f"{property_name} = '{result}' in [{section_name}] of "
                               f"{self.__property_file} is not an integer: replaced by {property_default}",
                               f"Set the value you want in that file (an integer), or keep {property_default}")
                else:
                    logger.debug("Property '%s.%s' not found, using default: %s", section_name, property_name, property_default)
                result_int = property_default
                self.__my_property_list.insert_property(section_name, property_name, str(result_int))
                self.writePropertyFile()

            return result_int
    
    def setPropertyInt(self, section_name:str, property_name:str, property_value:int) -> None:  
        self.setProperty(section_name, property_name, str(property_value))
        return
    
    def setPropertyFloat(self, section_name:str, property_name:str, property_value:float) -> None:  
        self.setProperty(section_name, property_name, str(property_value))
        return

    def setPropertyBool(self, section_name:str, property_name:str, property_value:bool) -> None:  
        self.setProperty(section_name, property_name, str(property_value))
        return
    
    def getPropertyBool(self, section_name:str, property_name:str, property_default:bool=False) -> bool:
        # callers may pass the default as text ("False"): any non-empty string is truthy, so convert it
        if not isinstance(property_default, bool):
            property_default = str(property_default).strip().lower() == "true"
        with self._file_lock:
            result: str | None = self.__my_property_list.read_value(section_name, property_name)
            if (result) is None or (result==""):
                self.__my_property_list.insert_property(section_name, property_name, str(property_default))
                self.writePropertyFile()
                result_bool:bool = property_default
            elif result.lower() == "true":
                result_bool:bool = True
            elif result.lower() == "false":
                result_bool:bool = False
            else:
                result_bool:bool = property_default

            return result_bool

    def has_property(self, section_name: str, property_name: str) -> bool:
        """Return True if the property exists with a non-empty value (does NOT auto-create)."""
        with self._file_lock:
            result = self.__my_property_list.read_value(section_name, property_name)
            return result is not None and result.strip() != ""

    def getPropertyFilename(self)->str:
        return  self.__property_file
    
    def getPropertyFullPath(self)->str:
        return os.path.abspath(self.__property_file)

if __name__ == '__main__':
    print("RomProperties.py - not an executable module.")