# ------------------------------------------------------------------------------
# File:          _const.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""The constants of romlib.aimodel. The vocabulary of a conversation (ROLE_*, AIC_TYPE_*) is the one of
romlib.aiconversation, imported here so that the modules of the package read every constant from one place."""
from ..aiconversation import (  # pylint: disable=unused-import
    ROLE_USER, ROLE_ASSISTANT, ROLE_SYSTEM, ROLE_DEVELOPER, ROLE_TOOL,
    AIC_TYPE_TEXT, AIC_TYPE_IMAGE_URL, AIC_TYPE_FILE, AIC_TYPE_TOOL_CALL, AIC_TYPE_TOOL_RESULT,
    AIC_MODEL_NAME_FOR_TOKEN_COUNT)

#the models files: <provider>.models.ini in the models folder
MODELS_FILE_EXTENSION: str = ".models.ini"

#reasoning efforts, weakest to strongest (REASONING_EFFORT_ORDER: a requested effort is clamped into a model's range)
MAX_REASONING_EFFORT: str    = "max"
XHIGH_REASONING_EFFORT: str  = "xhigh"
HIGH_REASONING_EFFORT: str   = "high"
MEDIUM_REASONING_EFFORT: str = "medium"
LOW_REASONING_EFFORT: str    = "low"
NONE_REASONING_EFFORT: str   = "none"   #disables reasoning; only accepted by some models (e.g. gpt-5.1, gpt-5.2)
DEFAULT_REASONING_EFFORT: str = LOW_REASONING_EFFORT
REASONING_EFFORT_ORDER: list[str] = [
    NONE_REASONING_EFFORT,
    LOW_REASONING_EFFORT,
    MEDIUM_REASONING_EFFORT,
    HIGH_REASONING_EFFORT,
    XHIGH_REASONING_EFFORT,
    MAX_REASONING_EFFORT,
]

#the name of the messages argument of each OpenAI API
MSG_NAMES_CHAT: str       = "messages"
MSG_NAMES_COMPLETION: str = "prompt"
MSG_NAMES_RESPONSE: str   = "input"

#model parameters
OAI_TEMPERATURE_DEFAULT: float       = 0.7
OAI_TOP_P_DEFAULT: float             = 0.95
OAI_FREQUENCY_PENALTY_DEFAULT: float = 0
OAI_PRESENCE_PENALTY_DEFAULT: float  = 0
OAI_STOP_DEFAULT: str                = "None"
OAI_MAX_TOKENS_NAME_DEFAULT: str     = "max_tokens"
OAI_NEW_MAX_TOKEN_NAME: str          = "max_completion_tokens"
OAI_OPENAI_TIMEOUT_SECS: int         = 300  # 5 minutes

#the hosted web search of Azure (tools = websearch of the models files)
TOOL_DEFAULT_WEBSEARCH: list[dict[str, str]] = [{"type": "web_search_preview"}]

#the answer of a call that got none
NO_ANSWER_STRING: str = "No answer from OpenAI Talker"

#retries of a failed call ([Global] MAX_CHAT_RETRY, CHAT_RETRY_DELAY_SECS, BACKOFF_FACTOR of the properties)
MAX_CHAT_RETRY_DEFAULT: int        = 3
CHAT_RETRY_DELAY_SECS_DEFAULT: int = 10
BACKOFF_FACTOR_DEFAULT: int        = 10

#OpenAI
OPENAI_DEFAULT_API_BASE: str = "https://api.openai.com/v1"   # [provider] api = openai without an endpoint
OPENAI_NO_KEY: str           = "no-key"   # the key sent to an OpenAI-compatible server without one (the SDK needs one)

#Claude / Anthropic
CLAUDE_MODEL_PROVIDER: str          = "claude"
CLAUDE_DEFAULT_API_TIMEOUT_SECS: int = 300

#Ollama
# Ollama's own server of the cloud models: it lists and calls them without the cloud tag (gpt-oss:120b, not gpt-oss:120b-cloud)
OLLAMA_CLOUD_HOST: str          = "ollama.com"
#the api. parameters asking for a tool run by the provider: not sent when the program does not allow such tools
HOSTED_TOOL_PARAMS: tuple[str, ...] = ("tools", "tool_choice", "web_search_options", "mcp_servers", "plugins")
OLLAMA_CHECK_TIMEOUT_SECS: int  = 3      # does the Ollama server answer (only with a fallback server set)
OLLAMA_DEFAULT_API_BASE: str    = "http://localhost:11434"
OLLAMA_MIN_LOCAL_BYTES: int     = 1_000_000   # a listed model smaller than this has no weights: it runs on ollama.com
# Context of an Ollama model: its own context up to this value (more costs GPU memory), sent to Ollama as num_ctx
# with every request, so the program and the server agree. It is also the model's max response tokens.
OLLAMA_MAX_CONTEXT_TOKENS: int  = 32768
OLLAMA_API_TIMEOUT_SECS: int    = 900

#the provider and model the factory methods take when none is given
DEFAULT_PROVIDER: str = "azure"
DEFAULT_MODEL: str    = "gpt-6-luna"

#get_model_environment_variables(): every model / every provider
ALL_PROVIDERS: str = "all"
ALL_MODELS: str    = "all"
