# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
import os
import configparser

# ---------------------------------------------------------------------------
# Load runtime configuration from config.properties (gitignored).
# Falls back to built-in defaults when the file or a key is missing.
# Copy config.properties.template → config.properties to get started.
# ---------------------------------------------------------------------------
_CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.properties")
_cfg = configparser.ConfigParser()
_cfg.read(_CONFIG_FILE, encoding="utf-8")

def _get(section: str, key: str, default: str) -> str:
    return _cfg.get(section, key, fallback=default)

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
    global USE_AI_MAIN_VERSION, USE_AI_METRIC_VERSION
    global GEO_FILTER_LIST, REGION_FILTER_LIST, POD_FILTER_LIST, OPPORTUNITY_FILTER_LIST
    global AP_USE_AI_MAIN_VERSION, AP_USE_AI_METRIC_VERSION
    global SCORE_THRESHOLD_HIGH, SCORE_THRESHOLD_MID

    _CONFIG_FILE = config_file
    _cfg = configparser.ConfigParser()
    _cfg.read(_CONFIG_FILE, encoding="utf-8")

    # Re-bind every constant that depends on the config file
    OPPORTUNITIES_SOURCE_DIR    = _get("opportunities", "OPPORTUNITIES_SOURCE_DIR",    "DATA/sources.meddpicc")
    OPPORTUNITIES_REPORT_DIR    = _get("opportunities", "OPPORTUNITIES_REPORT_DIR",    "DATA/reports.meddpicc")
    OPPORTUNITIES_EXCEL_FILE    = _get("opportunities", "OPPORTUNITIES_EXCEL_FILE",    "dummy_opportunity_load.xlsx")
    OPPORTUNITIES_CLOSE_PLANS   = _get("opportunities", "OPPORTUNITIES_CLOSE_PLANS",   "dummy_close_plan_events.xlsx")
    SOURCE_OPPORTUNITY_ACCOUNTS = _get("opportunities", "SOURCE_OPPORTUNITY_ACCOUNTS", "dummy_opp_to_account_mapping.xlsx")
    PARSED_OPPORTUNITY_CSV_DUMP = _get("opportunities", "PARSED_OPPORTUNITY_CSV_DUMP", "OpportunityParsedList.csv")
    LISTWITHMETRICFILENAME      = _get("opportunities", "LISTWITHMETRICFILENAME",      "OpportunityListWithMetrics.csv")
    OPPORTUNITIES_WITHAIERRORS  = _get("opportunities", "OPPORTUNITIES_WITHAIERRORS",   "OpportunitiesWithAIERRORS.csv")
    USE_AI_MAIN_VERSION        = _get("opportunities", "USE_AI_MAIN_VERSION",          "AIModelAzure54")
    USE_AI_METRIC_VERSION      = _get("opportunities", "USE_AI_METRIC_VERSION",        "AIModelAzure4o")
    GEO_FILTER_LIST            = _get_list("opportunities", "GEO_FILTER")
    REGION_FILTER_LIST         = _get_list("opportunities", "REGION_FILTER")
    POD_FILTER_LIST            = _get_list("opportunities", "POD_FILTER")
    OPPORTUNITY_FILTER_LIST    = _get_list("opportunities", "OPPORTUNITY_FILTER")

    ACCOUNT_PLAN_SOURCE_DIR       = _get("accountplan", "ACCOUNT_PLAN_SOURCE_DIR",       "DATA/sources.accountplans")
    ACCOUNT_PLAN_REPORT_DIR       = _get("accountplan", "ACCOUNT_PLAN_REPORT_DIR",       "DATA/reports.accountplans")
    SOURCE_STRATEGIC_PRIORITIES   = _get("accountplan", "SOURCE_STRATEGIC_PRIORITIES",   "dummy_strategic_priorities.xlsx")
    SOURCE_RELATIONSHIP_MAP       = _get("accountplan", "SOURCE_RELATIONSHIP_MAP",       "dummy_relationship_map.xlsx")
    SOURCE_ACTIONS                = _get("accountplan", "SOURCE_ACTIONS",                "dummy_actions.xlsx")
    SOURCE_INITIATIVES            = _get("accountplan", "SOURCE_INITIATIVES",            "dummy_initiatives.xlsx")
    SOURCE_PARTNERS               = _get("accountplan", "SOURCE_PARTNERS",               "dummy_partners.xlsx")
    PARSED_ACCOUNT_CSV_DUMP       = _get("accountplan", "PARSED_ACCOUNT_CSV_DUMP",       "AccountList.csv")
    ACCOUNTLISTWITHMETRICFILENAME = _get("accountplan", "ACCOUNTLISTWITHMETRICFILENAME", "AccountListWithMetrics.csv")
    ACCOUNT_WITHAIERRORS_FILEPATH = _get("accountplan", "ACCOUNT_WITHAIERRORS_FILEPATH", "AccountWithAIERRORS.csv")
    SOURCE_USE_CASES              = _get("accountplan", "SOURCE_USE_CASES",              "dummy_use_cases.xlsx")
    AP_USE_AI_MAIN_VERSION        = _get("accountplan", "USE_AI_MAIN_VERSION",           "AIModelAzure4o")
    AP_USE_AI_METRIC_VERSION      = _get("accountplan", "USE_AI_METRIC_VERSION",         "AIModelAzure4o")

    LOGO1 = _get("branding", "LOGO1", "DATA/dummy_logo1.jpg")
    LOGO2 = _get("branding", "LOGO2", "DATA/dummy_logo2.png")

    HEADER_MAPPING = _load_header_mapping(_CONFIG_FILE)

    SCORE_THRESHOLD_HIGH = int(_get("thresholds", "SCORE_THRESHOLD_HIGH", "70"))
    SCORE_THRESHOLD_MID  = int(_get("thresholds", "SCORE_THRESHOLD_MID",  "40"))

#OPPORTUNITIES FILES
OPPORTUNITIES_SOURCE_DIR:str    = _get("opportunities", "OPPORTUNITIES_SOURCE_DIR",    "DATA/sources.meddpicc")
OPPORTUNITIES_REPORT_DIR:str    = _get("opportunities", "OPPORTUNITIES_REPORT_DIR",    "DATA/reports.meddpicc")
OPPORTUNITIES_EXCEL_FILE:str    = _get("opportunities", "OPPORTUNITIES_EXCEL_FILE",    "dummy_opportunity_load.xlsx")
OPPORTUNITIES_CLOSE_PLANS:str   = _get("opportunities", "OPPORTUNITIES_CLOSE_PLANS",   "dummy_close_plan_events.xlsx")
SOURCE_OPPORTUNITY_ACCOUNTS:str = _get("opportunities", "SOURCE_OPPORTUNITY_ACCOUNTS", "dummy_opp_to_account_mapping.xlsx")
PARSED_OPPORTUNITY_CSV_DUMP:str = _get("opportunities", "PARSED_OPPORTUNITY_CSV_DUMP", "OpportunityParsedList.csv")
LISTWITHMETRICFILENAME:str      = _get("opportunities", "LISTWITHMETRICFILENAME",      "OpportunityListWithMetrics.csv")
OPPORTUNITIES_WITHAIERRORS:str  = _get("opportunities", "OPPORTUNITIES_WITHAIERRORS",   "OpportunitiesWithAIERRORS.csv")
USE_AI_MAIN_VERSION:str        = _get("opportunities", "USE_AI_MAIN_VERSION",          "AIModelAzure54")
USE_AI_METRIC_VERSION:str      = _get("opportunities", "USE_AI_METRIC_VERSION",        "AIModelAzure4o")

# Opportunity processing filters (comma-separated; empty = no filtering).
# Case-insensitive partial match. OR within a list, AND across the four lists.
GEO_FILTER_LIST:list[str]         = _get_list("opportunities", "GEO_FILTER")
REGION_FILTER_LIST:list[str]      = _get_list("opportunities", "REGION_FILTER")
POD_FILTER_LIST:list[str]         = _get_list("opportunities", "POD_FILTER")
OPPORTUNITY_FILTER_LIST:list[str] = _get_list("opportunities", "OPPORTUNITY_FILTER")

#AccountPlan Files
ACCOUNT_PLAN_SOURCE_DIR:str       = _get("accountplan", "ACCOUNT_PLAN_SOURCE_DIR",       "DATA/sources.accountplans")
ACCOUNT_PLAN_REPORT_DIR:str       = _get("accountplan", "ACCOUNT_PLAN_REPORT_DIR",       "DATA/reports.accountplans")
SOURCE_STRATEGIC_PRIORITIES:str   = _get("accountplan", "SOURCE_STRATEGIC_PRIORITIES",   "dummy_strategic_priorities.xlsx")
SOURCE_RELATIONSHIP_MAP:str       = _get("accountplan", "SOURCE_RELATIONSHIP_MAP",       "dummy_relationship_map.xlsx")
SOURCE_ACTIONS:str                = _get("accountplan", "SOURCE_ACTIONS",                "dummy_actions.xlsx")
SOURCE_INITIATIVES:str            = _get("accountplan", "SOURCE_INITIATIVES",            "dummy_initiatives.xlsx")
SOURCE_PARTNERS:str               = _get("accountplan", "SOURCE_PARTNERS",               "dummy_partners.xlsx")
PARSED_ACCOUNT_CSV_DUMP:str       = _get("accountplan", "PARSED_ACCOUNT_CSV_DUMP",       "AccountList.csv")
ACCOUNTLISTWITHMETRICFILENAME:str = _get("accountplan", "ACCOUNTLISTWITHMETRICFILENAME", "AccountListWithMetrics.csv")
ACCOUNT_WITHAIERRORS_FILEPATH:str = _get("accountplan", "ACCOUNT_WITHAIERRORS_FILEPATH", "AccountWithAIERRORS.csv")
SOURCE_USE_CASES:str              = _get("accountplan", "SOURCE_USE_CASES",              "dummy_use_cases.xlsx")
AP_USE_AI_MAIN_VERSION:str        = _get("accountplan", "USE_AI_MAIN_VERSION",           "AIModelAzure4o")
AP_USE_AI_METRIC_VERSION:str      = _get("accountplan", "USE_AI_METRIC_VERSION",         "AIModelAzure4o")

#Branding
LOGO1:str = _get("branding", "LOGO1", "DATA/dummy_logo1.jpg")
LOGO2:str = _get("branding", "LOGO2", "DATA/dummy_logo2.png")

#Header Mapping - remap Excel column names to code-expected names
HEADER_MAPPING:dict = _load_header_mapping(_CONFIG_FILE)

# Score thresholds for color coding (percentage)
# >= HIGH → green, >= MID → orange, below MID → red
SCORE_THRESHOLD_HIGH:int = int(_get("thresholds", "SCORE_THRESHOLD_HIGH", "70"))
SCORE_THRESHOLD_MID:int  = int(_get("thresholds", "SCORE_THRESHOLD_MID",  "40"))

#model providers
ALL_PROVIDERS:str         = "all"
ALL_MODELS:str            = "all"

#provider names
AZURE_OPENAI_PROVIDER:str = "azure"
AZURE_MODEL_PROVIDER:str  = "azure"
OLLAMA_MODEL_PROVIDER:str = "ollama"
OPENAI_MODEL_PROVIDER:str = "openai"
FAKEAI_MODEL_PROVIDER:str = "fakeai"
LOCAL_MODEL_PROVIDER:str  = "local"

#OLLAMA settings
OLLAMA_ENV_OLLAMA_API_BASE:str       = "OLLAMA_API_BASE"
OLLAMA_ENABLED:bool                = True
OLLAMA_DISCOVERY_CACHE_TIMEOUT_SECS:int  = 300  # 5 minutes
OLLAMA_API_BASE:str                = "http://localhost:11434"
OLLAMA_HEALTH_CHECK_ENDPOINT:str   = "http://localhost:11434/api/health"
OLLAMA_DEFAULT_MODEL:str           = "llama2"
OLLAMA_DEFAULT_TAG:str             = "latest"
OLLAMA_DEFAULT_RETRY:int           = 3
OLLAMA_RETRY_DELAY_SECS:int        = 10 
OLLAMA_BACKOFF_FACTOR:int         = 10
OLLAMA_API_TIMEOUT_SECS:int           = 300  # 5 minutes
OLLAMA_MAX_TOKENS_DEFAULT:int     = 2048
OLLAMA_DEFAULT_RESPONSE_TOKENS:int= 512
OLLAMA_DEFAULT_TEMPERATURE:float  = 0.7 
OLLAMA_DEFAULT_TOP_P:float        = 0.95
OLLAMA_DEFAULT_STOP:str          = "None"
OLLAMA_DEFAULT_STREAMING:bool     = False
OLLAMA_EXCLUDE_PATTERNS: list[str] = ["test*", "*:dev", "experimental*"]


# Default values for the constants
FAKE_AI_MODE_DEFAULT:bool          = False
DEBUG_MODE_DEFAULT:bool            = False
DEBUG_ON_FILE_DEFAULT:bool         = True
DEBUG_FILENAME_DEFAULT:str         = "debug.log"
PROPERTY_FILENAME_DEFAULT:str      = "rom.properties"
PRIVACY_MODE_DEFAULT:bool          = True
WORKING_DIRECTORY_DEFAULT:str      = ".//"
CHAT_DIRECTORY_DEFAULT:str         = ".//conv//"
LOG_DIRECTORY_DEFAULT:str          = os.getenv('TEMP', os.getenv('TMP', './/logs//'))
CHAT_EXTENSION_DEFAULT:str         = ".conv.txt"
MAX_CHAT_RETRY_DEFAULT:int         = 3
CHAT_RETRY_DELAY_SECS_DEFAULT:int  = 10
BACKOFF_FACTOR_DEFAULT:int         = 10
GPT_TIKTOKEN_MODEL_DEFAULT:str     = "gpt-4"
GPT_MODELSIZE_DEFAULT:str          = "gpt-5"
GPT_VISIONMODEL_DEFAULT:str        = "gpt-5"
GPT_FAKEAI_MODEL_NAME:str          = "FAKEAI"
MAX_MESSAGES_DEFAULT:int           = 25
AICHAT_MAX_MESSAGES_DEFAULT:int    = MAX_MESSAGES_DEFAULT
AIAGENT_MAX_MESSAGES_DEFAULT:int   = 2
AZUREAICHAT_FILENAME_PREFIX:str    = "zzz"

HIGH_REASONING_EFFORT:str          = "high"
MEDIUM_REASONING_EFFORT:str        = "medium"
LOW_REASONING_EFFORT:str           = "low"

DEFAULT_REASONING_EFFORT:str       = HIGH_REASONING_EFFORT

MSG_NAMES_CHAT:str                 = "messages"
MSG_NAMES_COMPLETION:str           = "prompt"
MSG_NAMES_RESPONSE:str             = "input"

# OpenAI GPT settings
OAI_STREAMING_MODE_DEFAULT: bool     = False
OAI_TEMPERATURE_DEFAULT: float       = 0.7
OAI_TOP_P_DEFAULT: float             = 0.95
OAI_FREQUENCY_PENALTY_DEFAULT: float = 0
OAI_PRESENCE_PENALTY_DEFAULT: float  = 0
OAI_STOP_DEFAULT: str                = "None"
OAI_MAX_TOKENS_NAME_DEFAULT:str      = "max_tokens"
OAI_NEW_MAX_TOKEN_NAME:str           = "max_completion_tokens"

TOOL_DEFAULT_WEBSEARCH: list[dict[str, str]]  =[{"type": "web_search_preview"}]

#simpledv databases settings
DB_DIRECTORY_DEFAULT                    = ".//db//"  #default directory for the databases. MUST ENDS WUTH //
CONVERSATIONS_DB_FILENAME_DEFAULT: str  = "conversations.db"
PROMPTS_DB_FILENAME_DEFAULT: str        = "prompts.db"

#used by the AITalker hyearchy....
AITALKER_DEFAULT_MEMORY_SIZE:int              = MAX_MESSAGES_DEFAULT
AITALKER_DEFAULT_CHAT_EXTENSION: str          = ".talk.txt"  
AITALKER_DEFAULT_FILENAME_START:str           = "z_NewTalk_" 
AITALKER_NOANSWER_STRING:str                  = "No answer from OpenAI Talker"
AITALKER_FAKEANSWER_STRING:str                = "I am not a real AI Talker... I am just a fake AI Talker"
AITALKER_DEFAULT_SYSTEM_MESSAGE:str           = "You are a useful AI assistant trying to help"
AITALKER_DEFAULT_MODEL_SIZE:str               = "gpt-5"
AITALKER_DEFAULT_OAI_STREAMING_MODE:bool      = OAI_STREAMING_MODE_DEFAULT
AITALKER_DEFAULT_OAI_TEMPERATURE:float        = OAI_TEMPERATURE_DEFAULT
AITALKER_DEFAULT_OAI_TOP_P:float              = OAI_TOP_P_DEFAULT
AITALKER_DEFAULT_OAI_FREQUENCY_PENALTY:float  = OAI_FREQUENCY_PENALTY_DEFAULT
AITALKER_DEFAULT_OAI_PRESENCE_PENALTY:float   = OAI_PRESENCE_PENALTY_DEFAULT
AITALKER_DEFAULT_OAI_STOP:str                 = OAI_STOP_DEFAULT
AITALKER_DEFAULT_BOT_NAME                     = "AITalker"
AITALKER_DEFAULT_USER_NAME:str                = "User"
AITALKER_O1_OAI_TEMPERATURE:float             = 1.0
AITALKER_O1_OAI_TOP_P:float                   = 1.0

AIAGENT_DEFAULT_MEMORY_SIZE:int              = 2
AIAGENT_DEFAULT_CHAT_EXTENSION: str          = ".agent.txt"  
AIAGENT_DEFAULT_FILENAME_START:str           = "z_NewAgent_" 
AIAGENT_NOANSWER_STRING:str                  = "No answer from OpenAI AGENT"
AIAGENT_FAKEANSWER_STRING:str                = "I am not a real AI Agent ... I am just a fake AI Agent"
AIAGENT_DEFAULT_SYSTEM_MESSAGE:str           = "You are a reviewer ff AI-generated results."
AIAGENT_DEFAULT_MODEL_SIZE:str               = "gpt-5-chat"
AIAGENT_DEFAULT_OAI_STREAMING_MODE           = OAI_STREAMING_MODE_DEFAULT
AIAGENT_DEFAULT_OAI_TEMPERATURE:float        = 0.5
AIAGENT_DEFAULT_OAI_TOP_P:float              = OAI_TOP_P_DEFAULT
AIAGENT_DEFAULT_OAI_FREQUENCY_PENALTY:float  = OAI_FREQUENCY_PENALTY_DEFAULT
AIAGENT_DEFAULT_OAI_PRESENCE_PENALTY:float   = OAI_PRESENCE_PENALTY_DEFAULT
AIAGENT_DEFAULT_OAI_STOP:str                 = OAI_STOP_DEFAULT
AIAGENT_DEFAULT_BOT_NAME                     = "AIAgent"
AIAGENT_DEFAULT_USER_NAME:str                = "AIChat"

AICHAT_DEFAULT_MEMORY_SIZE:int              = MAX_MESSAGES_DEFAULT
AICHAT_DEFAULT_CHAT_EXTENSION: str          = ".conv.txt"  
AICHAT_DEFAULT_FILENAME_START:str           = "z_NewChat_" 
AICHAT_NOANSWER_STRING:str                  = "No answer from OpenAI"
AICHAT_FAKEANSWER_STRING:str                = "I am not a real AI... I am just a fake AI"
AICHAT_DEFAULT_SYSTEM_MESSAGE:str           = "You are a useful AI assistant trying to help"
AICHAT_DEFAULT_MODEL_SIZE:str               = GPT_MODELSIZE_DEFAULT
AICHAT_DEFAULT_OAI_STREAMING_MODE           = OAI_STREAMING_MODE_DEFAULT
AICHAT_DEFAULT_OAI_TEMPERATURE:float        = OAI_TEMPERATURE_DEFAULT
AICHAT_DEFAULT_OAI_TOP_P:float              = OAI_TOP_P_DEFAULT
AICHAT_DEFAULT_OAI_FREQUENCY_PENALTY:float  = OAI_FREQUENCY_PENALTY_DEFAULT
AICHAT_DEFAULT_OAI_PRESENCE_PENALTY:float   = OAI_PRESENCE_PENALTY_DEFAULT
AICHAT_DEFAULT_OAI_STOP:str                 = OAI_STOP_DEFAULT
AICHAT_DEFAULT_BOT_NAME                     = "AIChat"
AICHAT_DEFAULT_USER_NAME:str                = "User"

#used by prinColor functions
RU_COLOR_RED:str          = "\033[31m {}\033[00m"
RU_COLOR_GREEN:str        = "\033[32m {}\033[00m"
RU_COLOR_BLUE:str         = "\033[34m {}\033[00m"
RU_COLOR_YELLOW:str       = "\033[33m {}\033[00m"
RU_COLOR_PINK:str         = "\033[35m {}\033[00m"
RU_COLOR_CYAN:str         = "\033[36m {}\033[00m"
RU_COLOR_WHITE:str        = "\033[37m {}\033[00m"
RU_COLOR_BLACK:str        = "\033[30m {}\033[00m"
RU_COLOR_GRAY:str         = "\033[90m {}\033[00m"
RU_COLOR_LIGHT_RED:str    = "\033[91m {}\033[00m"
RU_COLOR_LIGHT_GREEN:str  = "\033[92m {}\033[00m"
RU_COLOR_LIGHT_YELLOW:str = "\033[93m {}\033[00m"
RU_COLOR_LIGHT_BLUE:str   = "\033[94m {}\033[00m"
RU_COLOR_LIGHT_MAGENTA:str= "\033[95m {}\033[00m"
RU_COLOR_LIGHT_CYAN:str   = "\033[96m {}\033[00m"
RU_COLOR_LIGHT_WHITE:str  = "\033[97m {}\033[00m"

#message roles
ROLE_USER        = "user"
ROLE_SYSTEM      = "system"
ROLE_ASSISTANT   = "assistant"
ROLE_UNKNOWN     = "unknown"
ROLE_DEVELOPER   = "developer"
ROLE_INTERNAL    = "internal"    #message with ROLE INTERNAL will never be sent to AI model and will not count in any sizing, history size etc....
ROLE_FUNCTION    = "function" 
ROLE_TOOL        = "tool"

#conversation constants
#types of messages
AIC_TYPE_TEXT        = "text"
AIC_TYPE_IMAGE_URL   = "image_url"
AIC_TYPE_FILE        = "file"     #not implemented yet
AIC_TYPE_UNKNOWN     = "unknown"  #not implemented yet
AIC_TYPE_INTERNAL    = "internal" #used to send "commands" to the system
AIC_TYPE_REASONING   = "reasoning"

#internal commands
AIC_COMMAND_NEWTOPIC = "/NEWTOPIC"
AIC_COMMAND_CHANGEMODEL = "/SIZE"
AIC_COMMAND_RESPONSETOKENS = "/RESPONSETOKENS"
AIC_COMMAND_MAXMESSAGES = "/MAXMESSAGES"
AIC_COMMAND_REASONING_EFFORT = "/REASONINGEFFORT"

#message status
AIC_DEFAULT_SYSTEM_PROMPT       = "You are an AI assistant trying to be useful"
AIC_TEST_SYSTEM_PROMPT          = "You are an AI assistant. I am testing communication with you. You reply as you would normally do except you start with *** TEST OK *** if you are ok with the question"
AIC_DEFAULT_MEMORY_SIZE         = MAX_MESSAGES_DEFAULT
AIC_MODEL_NAME_FOR_TOKEN_COUNT  = "gpt-4"


if __name__ == '__main__':
    print("rom_const.py - not an executable module.")
