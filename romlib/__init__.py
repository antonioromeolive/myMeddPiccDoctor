# ------------------------------------------------------------------------------
# File:          __init__.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.54
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""romlib: the modules of myLocalChat that other projects can reuse.

Rule: a module of this package imports only the other modules of the package (relative imports), the standard library
and third-party packages, never a module of the app (test/test_reusable_boundary.py). What the app must decide (paths,
defaults, message areas) is passed in by the app.
"""
