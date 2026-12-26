# ------------------------------------------------------------------------------
# File:          _settings.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""What the program gives romlib.aimodel: configure() once, the values are read at every use (a function given is
called each time, so the program may change its folders later)."""
import os
from typing import Any, Callable

#the catalog of models files shipped with the package (copied into a program's models folder)
CATALOG_DIRECTORY: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")

_settings: dict[str, Any] = {"models_directory": None, "template_directory": None, "properties": None,
                             "fallback_models": {}, "on_discovered_model": None, "hosted_tools_allowed": None}


def configure(models_directory: "Callable[[], str | None] | None" = None,
              template_directory: "Callable[[], str] | None" = None,
              properties: "Callable[[], Any] | None" = None,
              fallback_models: "dict[str, str] | None" = None,
              on_discovered_model: "Callable[[Any], None] | None" = None) -> None:
    """ what the program gives the package; an argument None keeps the current value.
        models_directory() -> the folder of the models files (None / "" = not set yet: only the fake models);
        template_directory() -> the folder of the files a new provider starts from (default: CATALOG_DIRECTORY);
        properties() -> the program's settings (getProperty / getPropertyInt(section, key, default), like
            romlib.ini.RomProperties; None = the defaults): [Global] MAX_CHAT_RETRY, CHAT_RETRY_DELAY_SECS,
            BACKOFF_FACTOR, ollama_api_timeout_secs;
        fallback_models: {provider: model} the model a provider falls back to when it is configured;
        on_discovered_model(model): called when a discovered Ollama model is created (once the models folder is set) """
    given: dict[str, Any] = {"models_directory": models_directory, "template_directory": template_directory,
                             "properties": properties, "fallback_models": fallback_models,
                             "on_discovered_model": on_discovered_model}
    for name, value in given.items():
        if value is not None:
            _settings[name] = value


def set_hosted_tools_check(check: "Callable[[], bool] | None") -> None:
    """ check(), asked at every request: False = no request asks for a tool run by the provider (tools = websearch, the
        api. parameters of HOSTED_TOOL_PARAMS). None = always allowed, as without this call """
    _settings["hosted_tools_allowed"] = check


def models_directory() -> "str | None":
    """ the folder of the models files; None when the program has not set it (yet) """
    function = _settings["models_directory"]
    result: "str | None" = function() if function is not None else None
    return result


def template_directory() -> str:
    """ the folder of the models files a new provider starts from """
    function = _settings["template_directory"]
    result: str = function() if function is not None else CATALOG_DIRECTORY
    return result


def properties() -> Any:
    """ the program's settings (None: the defaults) """
    function = _settings["properties"]
    result: Any = function() if function is not None else None
    return result


def fallback_models() -> "dict[str, str]":
    result: dict[str, str] = _settings["fallback_models"]
    return result


def hosted_tools_allowed() -> bool:
    """ may a request ask for a tool run by the provider (web search) """
    function = _settings["hosted_tools_allowed"]
    result: bool = function() if function is not None else True
    return result


def discovered_model(model: Any) -> None:
    """ a discovered Ollama model was created: given to the program's hook, if any """
    hook = _settings["on_discovered_model"]
    if hook is not None:
        hook(model)
