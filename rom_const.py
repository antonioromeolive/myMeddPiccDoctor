# ------------------------------------------------------------------------------
# File:          rom_const.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.1.20
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
import configparser

import app_home
from romlib.aiconversation import (ROLE_USER, ROLE_SYSTEM, ROLE_ASSISTANT, ROLE_INTERNAL,
                                   AIC_TYPE_TEXT, AIC_TYPE_INTERNAL, AIC_TYPE_REASONING)

# ---------------------------------------------------------------------------
# Load runtime configuration from config.properties of the home folder
# (~/.myMeddPiccDoctor, see app_home.py), created at the first start from
# config.properties.template. Folders and files written there are absolute,
# or relative to the home folder.
# Falls back to built-in defaults when the file or a key is missing.
# ---------------------------------------------------------------------------
_CONFIG_FILE = app_home.config_file()
# the model and the reasoning effort used without the keys AI_MAIN_* / AI_METRIC_*
AI_DEFAULTS: dict[str, tuple[str, str]] = {"AI_MAIN": ("gpt-6.2-sol", "high"), "AI_METRIC": ("gpt-6-luna", "low")}
# the command line options that replace a model setting, in every section -> the setting
AI_OPTIONS: dict[str, str] = {"--main-provider": "AI_MAIN_PROVIDER", "--main-model": "AI_MAIN_MODEL",
                              "--main-reasoning": "AI_MAIN_REASONING", "--metric-provider": "AI_METRIC_PROVIDER",
                              "--metric-model": "AI_METRIC_MODEL", "--metric-reasoning": "AI_METRIC_REASONING"}
_ai_option_values: dict[str, str] = {}      # setting -> the value of its option; reload_config() keeps them
_cfg = configparser.ConfigParser()
_cfg.read(_CONFIG_FILE, encoding="utf-8")

def _get(section: str, key: str, default: str) -> str:
    return _cfg.get(section, key, fallback=default)

def _get_path(section: str, key: str, default: str) -> str:
    """A folder or file setting as a full path (relative = in the home folder)."""
    result: str = app_home.resolve_home_path(_get(section, key, default))
    return result

def set_ai_option(option: str, value: str) -> None:
    """An option of AI_OPTIONS given on the command line: it wins over the properties file."""
    _ai_option_values[AI_OPTIONS[option]] = value.strip()

def has_ai_option(use: str) -> bool:
    """An option of the command line changes the model of this use ("AI_MAIN" or "AI_METRIC")."""
    result: bool = False
    for setting, value in _ai_option_values.items():
        result = result or (value != "" and setting.startswith(use + "_"))
    return result

def _get_ai(section: str, setting: str, default: str) -> str:
    """A model setting: its command line option, else the properties file."""
    result: str = _ai_option_values.get(setting, "") or _get(section, setting, default)
    return result

def ai_settings(section: str, use: str) -> tuple[str, str, str]:
    """(provider, model, reasoning effort) of a section, use = "AI_MAIN" or "AI_METRIC"."""
    model, reasoning = AI_DEFAULTS[use]
    result: tuple[str, str, str] = (_get_ai(section, use + "_PROVIDER", "azure").lower(),
                                    _get_ai(section, use + "_MODEL", model),
                                    _get_ai(section, use + "_REASONING", reasoning).lower())
    return result

def old_ai_keys(section: str) -> list[str]:
    """The model keys of the versions before romlib still in a section: their values (AIModelAzure54...) mean nothing now."""
    result: list[str] = []
    for key in ("USE_AI_MAIN_VERSION", "USE_AI_METRIC_VERSION"):
        if _cfg.has_option(section, key):
            result.append(key)
    return result

def _get_list(section: str, key: str, default: str = "") -> list[str]:
    """Read a comma-separated config value into a list of trimmed, non-empty
    strings. Returns [] when the key is missing or blank (= no filtering).
    """
    raw = _cfg.get(section, key, fallback=default)
    return [item.strip() for item in raw.split(",") if item.strip()]

def _load_header_mapping(config_file: str) -> dict:
    """Load header remapping from [header_mapping] section, preserving case.
    Returns dict {code_name: excel_name} e.g. {'Why_Us_c__c': 'Why_ANYONE_c__c'}.
    """
    case_cfg = configparser.RawConfigParser()
    case_cfg.optionxform = str  # preserve case for header names
    case_cfg.read(config_file, encoding="utf-8")
    if case_cfg.has_section("header_mapping"):
        return dict(case_cfg.items("header_mapping"))
    return {}

def reload_config(config_file: str) -> None:
    """Re-read configuration from an alternative properties file.
    Call this early (before the module-level constants are used) to
    override the default config.properties values.
    """
    global _CONFIG_FILE, _cfg
    global OPPORTUNITIES_SOURCE_DIR, OPPORTUNITIES_REPORT_DIR, OPPORTUNITIES_EXCEL_FILE
    global OPPORTUNITIES_CLOSE_PLANS, SOURCE_OPPORTUNITY_ACCOUNTS, PARSED_OPPORTUNITY_CSV_DUMP
    global LISTWITHMETRICFILENAME, OPPORTUNITIES_WITHAIERRORS
    global ACCOUNT_PLAN_SOURCE_DIR, ACCOUNT_PLAN_REPORT_DIR, SOURCE_STRATEGIC_PRIORITIES
    global SOURCE_RELATIONSHIP_MAP, SOURCE_ACTIONS, SOURCE_INITIATIVES, SOURCE_PARTNERS
    global PARSED_ACCOUNT_CSV_DUMP, ACCOUNTLISTWITHMETRICFILENAME, ACCOUNT_WITHAIERRORS_FILEPATH
    global SOURCE_USE_CASES, LOGO1, LOGO2, HEADER_MAPPING
    global GEO_FILTER_LIST, REGION_FILTER_LIST, POD_FILTER_LIST, OPPORTUNITY_FILTER_LIST
    global SCORE_THRESHOLD_HIGH, SCORE_THRESHOLD_MID

    _CONFIG_FILE = config_file
    _cfg = configparser.ConfigParser()
    _cfg.read(_CONFIG_FILE, encoding="utf-8")

    # Re-bind every constant that depends on the config file
    OPPORTUNITIES_SOURCE_DIR    = _get_path("opportunities", "OPPORTUNITIES_SOURCE_DIR",    "sources/opportunities")
    OPPORTUNITIES_REPORT_DIR    = _get_path("opportunities", "OPPORTUNITIES_REPORT_DIR",    "reports/opportunities")
    OPPORTUNITIES_EXCEL_FILE    = _get("opportunities", "OPPORTUNITIES_EXCEL_FILE",    "dummy_opportunity_load.xlsx")
    OPPORTUNITIES_CLOSE_PLANS   = _get("opportunities", "OPPORTUNITIES_CLOSE_PLANS",   "dummy_close_plan_events.xlsx")
    SOURCE_OPPORTUNITY_ACCOUNTS = _get("opportunities", "SOURCE_OPPORTUNITY_ACCOUNTS", "dummy_opp_to_account_mapping.xlsx")
    PARSED_OPPORTUNITY_CSV_DUMP = _get("opportunities", "PARSED_OPPORTUNITY_CSV_DUMP", "OpportunityParsedList.csv")
    LISTWITHMETRICFILENAME      = _get("opportunities", "LISTWITHMETRICFILENAME",      "OpportunityListWithMetrics.csv")
    OPPORTUNITIES_WITHAIERRORS  = _get("opportunities", "OPPORTUNITIES_WITHAIERRORS",   "OpportunitiesWithAIERRORS.csv")
    GEO_FILTER_LIST            = _get_list("opportunities", "GEO_FILTER")
    REGION_FILTER_LIST         = _get_list("opportunities", "REGION_FILTER")
    POD_FILTER_LIST            = _get_list("opportunities", "POD_FILTER")
    OPPORTUNITY_FILTER_LIST    = _get_list("opportunities", "OPPORTUNITY_FILTER")

    ACCOUNT_PLAN_SOURCE_DIR       = _get_path("accountplan", "ACCOUNT_PLAN_SOURCE_DIR",       "sources/accountplans")
    ACCOUNT_PLAN_REPORT_DIR       = _get_path("accountplan", "ACCOUNT_PLAN_REPORT_DIR",       "reports/accountplans")
    SOURCE_STRATEGIC_PRIORITIES   = _get("accountplan", "SOURCE_STRATEGIC_PRIORITIES",   "dummy_strategic_priorities.xlsx")
    SOURCE_RELATIONSHIP_MAP       = _get("accountplan", "SOURCE_RELATIONSHIP_MAP",       "dummy_relationship_map.xlsx")
    SOURCE_ACTIONS                = _get("accountplan", "SOURCE_ACTIONS",                "dummy_actions.xlsx")
    SOURCE_INITIATIVES            = _get("accountplan", "SOURCE_INITIATIVES",            "dummy_initiatives.xlsx")
    SOURCE_PARTNERS               = _get("accountplan", "SOURCE_PARTNERS",               "dummy_partners.xlsx")
    PARSED_ACCOUNT_CSV_DUMP       = _get("accountplan", "PARSED_ACCOUNT_CSV_DUMP",       "AccountList.csv")
    ACCOUNTLISTWITHMETRICFILENAME = _get("accountplan", "ACCOUNTLISTWITHMETRICFILENAME", "AccountListWithMetrics.csv")
    ACCOUNT_WITHAIERRORS_FILEPATH = _get("accountplan", "ACCOUNT_WITHAIERRORS_FILEPATH", "AccountWithAIERRORS.csv")
    SOURCE_USE_CASES              = _get("accountplan", "SOURCE_USE_CASES",              "dummy_use_cases.xlsx")

    LOGO1 = _get_path("branding", "LOGO1", "elecar_logo.png")
    LOGO2 = _get_path("branding", "LOGO2", "elecar_presales_logo.png")

    HEADER_MAPPING = _load_header_mapping(_CONFIG_FILE)

    SCORE_THRESHOLD_HIGH = int(_get("thresholds", "SCORE_THRESHOLD_HIGH", "70"))
    SCORE_THRESHOLD_MID  = int(_get("thresholds", "SCORE_THRESHOLD_MID",  "40"))

#OPPORTUNITIES FILES
OPPORTUNITIES_SOURCE_DIR:str    = _get_path("opportunities", "OPPORTUNITIES_SOURCE_DIR",    "sources/opportunities")
OPPORTUNITIES_REPORT_DIR:str    = _get_path("opportunities", "OPPORTUNITIES_REPORT_DIR",    "reports/opportunities")
OPPORTUNITIES_EXCEL_FILE:str    = _get("opportunities", "OPPORTUNITIES_EXCEL_FILE",    "dummy_opportunity_load.xlsx")
OPPORTUNITIES_CLOSE_PLANS:str   = _get("opportunities", "OPPORTUNITIES_CLOSE_PLANS",   "dummy_close_plan_events.xlsx")
SOURCE_OPPORTUNITY_ACCOUNTS:str = _get("opportunities", "SOURCE_OPPORTUNITY_ACCOUNTS", "dummy_opp_to_account_mapping.xlsx")
PARSED_OPPORTUNITY_CSV_DUMP:str = _get("opportunities", "PARSED_OPPORTUNITY_CSV_DUMP", "OpportunityParsedList.csv")
LISTWITHMETRICFILENAME:str      = _get("opportunities", "LISTWITHMETRICFILENAME",      "OpportunityListWithMetrics.csv")
OPPORTUNITIES_WITHAIERRORS:str  = _get("opportunities", "OPPORTUNITIES_WITHAIERRORS",   "OpportunitiesWithAIERRORS.csv")

# Opportunity processing filters (comma-separated; empty = no filtering).
# Case-insensitive partial match. OR within a list, AND across the four lists.
GEO_FILTER_LIST:list[str]         = _get_list("opportunities", "GEO_FILTER")
REGION_FILTER_LIST:list[str]      = _get_list("opportunities", "REGION_FILTER")
POD_FILTER_LIST:list[str]         = _get_list("opportunities", "POD_FILTER")
OPPORTUNITY_FILTER_LIST:list[str] = _get_list("opportunities", "OPPORTUNITY_FILTER")

#AccountPlan Files
ACCOUNT_PLAN_SOURCE_DIR:str       = _get_path("accountplan", "ACCOUNT_PLAN_SOURCE_DIR",       "sources/accountplans")
ACCOUNT_PLAN_REPORT_DIR:str       = _get_path("accountplan", "ACCOUNT_PLAN_REPORT_DIR",       "reports/accountplans")
SOURCE_STRATEGIC_PRIORITIES:str   = _get("accountplan", "SOURCE_STRATEGIC_PRIORITIES",   "dummy_strategic_priorities.xlsx")
SOURCE_RELATIONSHIP_MAP:str       = _get("accountplan", "SOURCE_RELATIONSHIP_MAP",       "dummy_relationship_map.xlsx")
SOURCE_ACTIONS:str                = _get("accountplan", "SOURCE_ACTIONS",                "dummy_actions.xlsx")
SOURCE_INITIATIVES:str            = _get("accountplan", "SOURCE_INITIATIVES",            "dummy_initiatives.xlsx")
SOURCE_PARTNERS:str               = _get("accountplan", "SOURCE_PARTNERS",               "dummy_partners.xlsx")
PARSED_ACCOUNT_CSV_DUMP:str       = _get("accountplan", "PARSED_ACCOUNT_CSV_DUMP",       "AccountList.csv")
ACCOUNTLISTWITHMETRICFILENAME:str = _get("accountplan", "ACCOUNTLISTWITHMETRICFILENAME", "AccountListWithMetrics.csv")
ACCOUNT_WITHAIERRORS_FILEPATH:str = _get("accountplan", "ACCOUNT_WITHAIERRORS_FILEPATH", "AccountWithAIERRORS.csv")
SOURCE_USE_CASES:str              = _get("accountplan", "SOURCE_USE_CASES",              "dummy_use_cases.xlsx")

#Branding
LOGO1:str = _get_path("branding", "LOGO1", "elecar_logo.png")
LOGO2:str = _get_path("branding", "LOGO2", "elecar_presales_logo.png")

#Header Mapping - remap Excel column names to code-expected names
HEADER_MAPPING:dict = _load_header_mapping(_CONFIG_FILE)

# Score thresholds for color coding (percentage)
# >= HIGH → green, >= MID → orange, below MID → red
SCORE_THRESHOLD_HIGH:int = int(_get("thresholds", "SCORE_THRESHOLD_HIGH", "70"))
SCORE_THRESHOLD_MID:int  = int(_get("thresholds", "SCORE_THRESHOLD_MID",  "40"))

# extension of the conversation files
CHAT_EXTENSION_DEFAULT:str = ".conv.txt"


if __name__ == '__main__':
    print("rom_const.py - not an executable module.")
