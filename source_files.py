# ------------------------------------------------------------------------------
# File:          source_files.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.1.20
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
source_files.py - the two analyses and the Excel files each one reads, for the window (myMeddPiccDoctor.py).

- ANALYSES: the program of each analysis, its settings and the columns it needs in each file. The names of the settings
  are those of config.properties and of rom_const. A column added to a parse_*() function is added here too
  (tests/test_gui.py compares the two lists).
- check_file(): can the program read this file? Asked before the AI is paid.
- write_run_settings(): config.properties with the files and models chosen in the window, for the -p option of the programs.
Nothing here uses Qt.
"""
import csv
import os
from dataclasses import dataclass

import pandas as pd

from file_utils import remap_dataframe_headers
from romlib import ini


@dataclass(frozen=True)
class SourceFile:
    """ an Excel file: its setting, its name in the window, the columns the program reads """
    setting: str
    label: str
    columns: tuple[str, ...]


@dataclass(frozen=True)
class Analysis:
    """ a program and its settings """
    name: str                   # in the window
    program: str                # the script, or the executable of the distribution
    section: str                # of config.properties
    source_folder_setting: str
    report_folder_setting: str
    errors_file_setting: str
    strips_headers: bool        # the program ignores the spaces around the names of the columns
    files: tuple[SourceFile, ...]


OPPORTUNITIES = Analysis(
    "Opportunities", "checkOpportunities", "opportunities", "OPPORTUNITIES_SOURCE_DIR", "OPPORTUNITIES_REPORT_DIR",
    "OPPORTUNITIES_WITHAIERRORS", True, (
        SourceFile("OPPORTUNITIES_EXCEL_FILE", "Opportunities", (
            "Opportunity Name", "Code", "AccountId", "CloseDate", "StageName", "aoa_0_Geo", "aoa_2_Region", "aoa_3_Pod",
            "Next_Steps__c", "People AI - Metric", "People AI - Economic Buyer", "People AI - Decision Criteria",
            "People AI - Decision Process", "People AI - Procurement Process", "People AI - Identify Pain",
            "People AI - Compelling Event", "People AI - Champion", "Why_Change_c__c", "Why_Us_c__c", "Why_Now_c__c")),
        SourceFile("OPPORTUNITIES_CLOSE_PLANS", "Close plans", (
            "Opportunity Name", "ID - 18 Digit", "CP: Event ID", "Name", "Start Date", "End Date", "Closed On", "Closed",
            "Status")),
        SourceFile("SOURCE_OPPORTUNITY_ACCOUNTS", "Opportunity to account mapping", (
            "Opportunity Name", "ID - 18 Digit", "Account Name", "18 Digit Account ID"))))

ACCOUNT_PLANS = Analysis(
    "Account plans", "checkAccountPlan", "accountplan", "ACCOUNT_PLAN_SOURCE_DIR", "ACCOUNT_PLAN_REPORT_DIR",
    "ACCOUNT_WITHAIERRORS_FILEPATH", False, (
        SourceFile("SOURCE_STRATEGIC_PRIORITIES", "Strategic priorities", (
            "Account", "Account Code", "Strategic Priority", "Description", "Rank", "How We Will Help",
            "# Linked Initiatives", "Customer Owner", "GTMP Priority")),
        SourceFile("SOURCE_ACTIONS", "Actions", (
            "Account Name", "Account Code", "Action", "Due Date", "Status", "Vendor Owner", "Partner", "Partner Owner",
            "Open Action?")),
        SourceFile("SOURCE_INITIATIVES", "Initiatives", (
            "Target Account", "Target Account Code", "Initiatives", "Sales Play or Other Initiative", "Strategic Priority",
            "Strategic Priority #", "Opportunity", "GTMP Priority Code")),
        SourceFile("SOURCE_PARTNERS", "Partners", (
            "Account", "Account Code", "Business Area", "GTM Partner", "GTM Partner Access Level", "Vendor Access Level",
            "Partner agreed to work with Vendor?", "Partner agreed to align", "Joint Action Plan in progress?",
            "Joint Action Plan w. LoB Partner?", "Partner Client Team Alignment", "Billing Country", "Cloud Partner",
            "Auditor", "HQ Account", "Industry", "Sub-Industry", "ARR", "# Open Opps", "FY26 Pipeline", "FY25 Pipeline",
            "FY26 Won", "FY25 Won", "Rank")),
        SourceFile("SOURCE_RELATIONSHIP_MAP", "Relationship maps", (
            "Account", "Account Code", "Paste link to Relationship Map")),
        SourceFile("SOURCE_USE_CASES", "Use cases", (
            "Use Case Name", "Code", "Parent", "Parent Code", "Status", "# Users (Final)", "Annualised Savings (Final)"))))

ANALYSES: tuple[Analysis, ...] = (OPPORTUNITIES, ACCOUNT_PLANS)


def check_file(path: str, source: SourceFile, strips_headers: bool, header_mapping: dict[str, str]) -> tuple[str, int]:
    """ (why the program cannot read the file, "" when it can; its rows). The columns are renamed by the
    [header_mapping] settings first, as the program does """
    problem: str = ""
    rows: int = 0
    if not path.strip():
        problem = "Choose a file"
    elif not os.path.isfile(path):
        problem = "File not found"
    else:
        try:
            table = pd.read_excel(path)
            table.columns = [str(name).strip() if strips_headers else str(name) for name in table.columns]
            remap_dataframe_headers(table, header_mapping)
            missing: list[str] = []
            for column in source.columns:
                if column not in table.columns:
                    missing.append(header_mapping.get(column, column))      # the name to look for in the Excel file
            rows = len(table)
            if missing:
                problem = "Missing columns: " + ", ".join(missing)
            elif rows == 0:
                problem = "The file has no rows"
        except Exception as e:      # whatever pandas or openpyxl raise on a damaged file: told, never a crash
            problem = f"Not readable as Excel ({type(e).__name__}: {e})"
    result: tuple[str, int] = (problem, rows)
    return result


def write_run_settings(settings_file: str, run_file: str, analysis: Analysis, paths: dict[str, str],
                       values: "dict[str, str] | None" = None) -> None:
    """ copies the settings to run_file with other values for some keys of the analysis: paths = setting -> full path,
    values = setting -> value (the AI models). The settings file is only read. A % is doubled: rom_const reads the
    values with configparser """
    lines = ini.read_file(settings_file, ini.PROPERTIES)
    for setting, path in paths.items():
        lines.set(analysis.section, setting, os.path.abspath(path).replace("%", "%%"))
    for setting, value in (values or {}).items():
        lines.set(analysis.section, setting, value.replace("%", "%%"))
    ini.write_file(run_file, lines)


def failed_items(errors_file: str) -> int:
    """ the items of the errors file of a run without an assessment; the empty ones are not failures """
    failed: set[tuple[str, ...]] = set()
    if os.path.isfile(errors_file):
        with open(errors_file, encoding="utf-8", newline="") as errors:
            rows = list(csv.reader(errors))
        for row in rows[1:]:
            if len(row) > 2 and not row[2].startswith("EMPTY"):
                failed.add(tuple(row[:2]))
    result: int = len(failed)
    return result
