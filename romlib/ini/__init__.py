# ------------------------------------------------------------------------------
# File:          __init__.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.56
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""romlib.ini: INI-like files edited line by line (every comment stays where it is, atomic write), and RomProperties,
the settings of a program in such a file.

VERSIONED PACKAGE: the names of __all__ are its interface (API.txt, checked by test/test_romlib_api.py). Import them
from here only (from romlib.ini import RomProperties), never from a _module. Uses romlib.console.
"""
from ._ini_lines import MODELS, PROPERTIES, Dialect, IniLines, read_file, update_file, write_file
from ._properties import RomProperties

__version__ = "1.0.0"

__all__ = ["Dialect", "IniLines", "MODELS", "PROPERTIES", "RomProperties", "read_file", "update_file", "write_file"]
