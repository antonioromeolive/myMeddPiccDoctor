# ------------------------------------------------------------------------------
# File:          __init__.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""romlib.aimodel: the AI models of a program, whatever their provider. AIModel (the interface: capabilities, tokens,
prices, the session totals), its providers (AIModelAzure: Azure OpenAI, OpenAI and the OpenAI-compatible servers;
AIModelClaude: the Anthropic API, also on Azure AI Foundry; AIModelOllama: Ollama, ollama.com; the fake models),
the models files (<provider>.models.ini: one section per model, $NAME values read from the environment) and
AIModelFactory (every model of the files, the discovered Ollama models and the fake ones, by provider and name).

The program calls configure() once: its models folder, its settings, the fallback model of each provider. The
catalog of models files shipped with the package is in CATALOG_DIRECTORY (models/): a program copies the files it
wants into its models folder and keeps them up to date with update_models_directory().

The constants and configure() are imported with the package; the classes and functions (they import the SDKs:
openai, anthropic, ollama, about 1 s) at their first use only.

VERSIONED PACKAGE: the names of __all__ are its interface (API.txt, checked by test/test_romlib_api.py). Import them
from here only (from romlib import aimodel), never from a _module. The models file format is part of the interface.
Uses romlib.console, romlib.ini and romlib.aiconversation.
"""
from typing import TYPE_CHECKING, Any

from ._const import (MODELS_FILE_EXTENSION, MAX_REASONING_EFFORT, XHIGH_REASONING_EFFORT, HIGH_REASONING_EFFORT,
                     MEDIUM_REASONING_EFFORT, LOW_REASONING_EFFORT, NONE_REASONING_EFFORT, DEFAULT_REASONING_EFFORT,
                     REASONING_EFFORT_ORDER, MSG_NAMES_CHAT, MSG_NAMES_COMPLETION, MSG_NAMES_RESPONSE,
                     OAI_TEMPERATURE_DEFAULT, OAI_TOP_P_DEFAULT, OAI_FREQUENCY_PENALTY_DEFAULT,
                     OAI_PRESENCE_PENALTY_DEFAULT, OAI_STOP_DEFAULT, OAI_MAX_TOKENS_NAME_DEFAULT,
                     OAI_NEW_MAX_TOKEN_NAME, OAI_OPENAI_TIMEOUT_SECS, TOOL_DEFAULT_WEBSEARCH, NO_ANSWER_STRING,
                     MAX_CHAT_RETRY_DEFAULT, CHAT_RETRY_DELAY_SECS_DEFAULT, BACKOFF_FACTOR_DEFAULT,
                     OPENAI_DEFAULT_API_BASE, OPENAI_NO_KEY, CLAUDE_DEFAULT_API_TIMEOUT_SECS, OLLAMA_CLOUD_HOST,
                     OLLAMA_CHECK_TIMEOUT_SECS, OLLAMA_DEFAULT_API_BASE, OLLAMA_MAX_CONTEXT_TOKENS,
                     OLLAMA_API_TIMEOUT_SECS, DEFAULT_PROVIDER, DEFAULT_MODEL, ALL_PROVIDERS, ALL_MODELS)
from ._settings import CATALOG_DIRECTORY, configure, set_hosted_tools_check

if TYPE_CHECKING:   # the lazy names below, for the type checkers and linters only
    from . import _openai_decoder as openai_decoder
    from ._azure import AIModelAzure
    from ._claude import AIModelClaude
    from ._factory import AIModelFactory
    from ._fake import AIModelFake
    from ._files import (TEMPLATE_PROVIDER, add_model, add_provider, copied_settings, defaults_of, file_providers,
                         freeze_discovered_model, identity_key, model_name_problem, model_sections, model_settings,
                         models_path, new_provider_defaults, provider_name_problem, refresh_model_class,
                         remove_model, remove_provider, set_default, set_model_enabled, set_model_key,
                         set_provider_enabled)
    from ._ini import (API_BASE_CLASSES, API_PARAM_PREFIX, DEFAULTS_SECTION, MODELS_FORMAT, PROVIDER_SECTION, api_of,
                       connection_keys, file_format, identity_keys, provider_files, setting_problem)
    from ._model import AIModel, parse_peak_hours
    from ._ollama import AIModelOllama
    from ._update import update_models_directory

__version__ = "1.1.0"

#the names imported at their first use: {name: its _module}; openai_decoder is the module itself
_LAZY_NAMES: dict[str, str] = {
    "AIModel": "_model", "parse_peak_hours": "_model",
    "AIModelFactory": "_factory",
    "AIModelAzure": "_azure", "AIModelClaude": "_claude", "AIModelOllama": "_ollama", "AIModelFake": "_fake",
    "setting_problem": "_ini", "file_format": "_ini", "api_of": "_ini", "identity_keys": "_ini",
    "connection_keys": "_ini", "provider_files": "_ini", "MODELS_FORMAT": "_ini", "DEFAULTS_SECTION": "_ini",
    "PROVIDER_SECTION": "_ini", "API_PARAM_PREFIX": "_ini", "API_BASE_CLASSES": "_ini",
    "identity_key": "_files", "file_providers": "_files", "models_path": "_files", "set_provider_enabled": "_files",
    "set_default": "_files", "defaults_of": "_files", "provider_name_problem": "_files",
    "new_provider_defaults": "_files", "add_provider": "_files", "remove_provider": "_files",
    "model_sections": "_files", "model_name_problem": "_files", "copied_settings": "_files", "add_model": "_files",
    "set_model_enabled": "_files", "set_model_key": "_files", "remove_model": "_files", "model_settings": "_files",
    "freeze_discovered_model": "_files", "refresh_model_class": "_files", "TEMPLATE_PROVIDER": "_files",
    "update_models_directory": "_update",
    "openai_decoder": "_openai_decoder",
}

__all__ = [  # pylint: disable=undefined-all-variable  # the lazy names come from __getattr__
    "configure", "set_hosted_tools_check", "CATALOG_DIRECTORY",
    "MODELS_FILE_EXTENSION", "MAX_REASONING_EFFORT", "XHIGH_REASONING_EFFORT", "HIGH_REASONING_EFFORT",
    "MEDIUM_REASONING_EFFORT", "LOW_REASONING_EFFORT", "NONE_REASONING_EFFORT", "DEFAULT_REASONING_EFFORT",
    "REASONING_EFFORT_ORDER", "MSG_NAMES_CHAT", "MSG_NAMES_COMPLETION", "MSG_NAMES_RESPONSE",
    "OAI_TEMPERATURE_DEFAULT", "OAI_TOP_P_DEFAULT", "OAI_FREQUENCY_PENALTY_DEFAULT", "OAI_PRESENCE_PENALTY_DEFAULT",
    "OAI_STOP_DEFAULT", "OAI_MAX_TOKENS_NAME_DEFAULT", "OAI_NEW_MAX_TOKEN_NAME", "OAI_OPENAI_TIMEOUT_SECS",
    "TOOL_DEFAULT_WEBSEARCH", "NO_ANSWER_STRING", "MAX_CHAT_RETRY_DEFAULT", "CHAT_RETRY_DELAY_SECS_DEFAULT",
    "BACKOFF_FACTOR_DEFAULT", "OPENAI_DEFAULT_API_BASE", "OPENAI_NO_KEY", "CLAUDE_DEFAULT_API_TIMEOUT_SECS",
    "OLLAMA_CLOUD_HOST", "OLLAMA_CHECK_TIMEOUT_SECS", "OLLAMA_DEFAULT_API_BASE", "OLLAMA_MAX_CONTEXT_TOKENS",
    "OLLAMA_API_TIMEOUT_SECS", "DEFAULT_PROVIDER", "DEFAULT_MODEL", "ALL_PROVIDERS", "ALL_MODELS",
    *_LAZY_NAMES,
]


def __getattr__(name: str) -> Any:
    """ a name of the classes and functions, imported now """
    if name in _LAZY_NAMES:
        import importlib   # pylint: disable=import-outside-toplevel
        module = importlib.import_module(f"{__name__}.{_LAZY_NAMES[name]}")
        result = module if name == "openai_decoder" else getattr(module, name)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return result
