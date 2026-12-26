# ------------------------------------------------------------------------------
# File:          _files.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.91
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
The models files written by the program: <provider>.models.ini of the models folder (configure(models_directory=)),
never the catalog of the package. Every change is checked with the rules of the loader first (_ini.setting_problem():
a bad value is never written), then written line by line (romlib.ini: comments and alignment stay, atomic write),
then the file is read again (AIModelFactory.reload_provider()).
"""
import datetime
import logging
import os
import re
from typing import Callable

from .. import ini as ril
from . import _const as const
from . import _ini as AIModelIni
from . import _settings
from ._factory import AIModelFactory

logger = logging.getLogger(__name__)

# the key naming the model in a new section, per API (with friendly_name)
IDENTITY_KEY: dict[str, str] = {"azure": "deployment", "openai": "model", "anthropic": "model_id", "ollama": "model_name"}
FRIENDLY_PREFIX: dict[str, str] = {"azure": "Azure", "claude": "Claude", "claude-azure": "Claude (Azure)",
                                   "ollama": "Ollama", "openai": "OpenAI"}
# the shipped file whose [defaults] a new provider of an API starts with
TEMPLATE_PROVIDER: dict[str, str] = {"azure": "azure", "openai": "openai", "anthropic": "claude", "ollama": "ollama"}
RESERVED_PROVIDERS: tuple[str, ...] = ("fake", "provider", "defaults", "template")

_SECTION_NAME = re.compile(r"[^\[\]\r\n;#]+")


def identity_key(provider: str) -> str:
    """ the key naming the model of a provider in a new section (azure deployment, openai model, anthropic model_id,
        ollama model_name) """
    result: str = IDENTITY_KEY[AIModelIni.api_of(provider)]
    return result


def file_providers() -> list[str]:
    """ the providers of the models files of the models folder (the shipped ones when it is not set) """
    directory = _settings.models_directory()
    result: list[str] = AIModelIni.provider_files(directory) if directory else list(AIModelIni.DEFAULT_APIS)
    return result


def models_path(provider: str) -> str:
    """ the models file of the provider in the models folder ("" when the models folder is not set) """
    directory = _settings.models_directory()
    result: str = os.path.join(directory, provider.lower() + const.MODELS_FILE_EXTENSION) if directory else ""
    return result


def _change(provider: str, change: Callable[[ril.IniLines], None]) -> None:
    """ apply change() to the lines of the provider's file (read again just before), write it, read the models again;
        raises OSError when the file is missing or cannot be written """
    path = models_path(provider)
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(f"no models file for {provider} ({path or 'models folder not set'})")
    ril.update_file(path, ril.MODELS, change)
    AIModelFactory.reload_provider(provider)


def _checked(provider: str, section: str, key: str, written: str) -> None:
    problem = AIModelIni.setting_problem(provider, section, key, written)
    if problem:
        raise ValueError(problem)


def _provider_section(lines: ril.IniLines) -> None:
    lines.add_section(AIModelIni.PROVIDER_SECTION, first=True)



# ------------------------------------------------------------------ the provider

def set_provider_enabled(provider: str, enabled: bool) -> None:
    """ [provider] enabled of the provider's file """
    def change(lines: ril.IniLines) -> None:
        _provider_section(lines)
        lines.set(AIModelIni.PROVIDER_SECTION, "enabled", "true" if enabled else "false")
    _change(provider, change)


def set_default(provider: str, key: str, written: str) -> None:
    """ key = written in [defaults] (written "" removes the key); raises ValueError when it cannot be written there """
    if written:
        _checked(provider, AIModelIni.DEFAULTS_SECTION, key, written)

    def change(lines: ril.IniLines) -> None:
        if written:
            lines.set(AIModelIni.DEFAULTS_SECTION, key, written)
        else:
            lines.remove(AIModelIni.DEFAULTS_SECTION, key)
    _change(provider, change)


def defaults_of(provider: str) -> list[tuple[str, str]]:
    """ the keys of [defaults] as written, in file order (empty when there is no file) """
    path = models_path(provider)
    lines = ril.read_file(path, ril.MODELS) if path else ril.IniLines("", ril.MODELS)
    result: list[tuple[str, str]] = []
    for key in lines.keys(AIModelIni.DEFAULTS_SECTION):
        result.append((key, lines.get(AIModelIni.DEFAULTS_SECTION, key) or ""))
    return result


def provider_name_problem(name: str) -> str:
    """ why name cannot be the name of a new provider, "" when it can """
    result: str = ""
    if not AIModelIni.PROVIDER_NAME.fullmatch(name):
        result = "a provider name has lower case letters, digits, - and _ (it is the name of its file)"
    elif name in RESERVED_PROVIDERS:
        result = f"{name} is reserved"
    elif models_path(name) and os.path.exists(models_path(name)):
        result = f"{name} exists (/providers lists the providers)"
    return result


def new_provider_defaults(api: str, copy_from: str = "") -> list[tuple[str, str]]:
    """ the [defaults] add_provider() writes: every key of copy_from as written (its key and endpoint too, as $NAME),
        else those of the shipped file of the API without its connection keys and endpoint (Ollama: its api_key kept,
        the $NAME of the key of ollama.com, sent only there) """
    if copy_from:
        result: list[tuple[str, str]] = defaults_of(copy_from)
    else:
        template = ril.read_file(os.path.join(_settings.template_directory(),
                                              TEMPLATE_PROVIDER[api] + const.MODELS_FILE_EXTENSION), ril.MODELS)
        result = []
        for key in template.keys(AIModelIni.DEFAULTS_SECTION):
            ollama_key: bool = api == "ollama" and key == "api_key"
            if ollama_key or (key not in AIModelIni.CONNECTION_KEYS[api] and key != "endpoint"):
                result.append((key, template.get(AIModelIni.DEFAULTS_SECTION, key) or ""))
    return result


def add_provider(name: str, api: str, copy_from: str = "") -> None:
    """ a new provider: <name>.models.ini with [provider] (on, its API), its [defaults] (new_provider_defaults():
        those of copy_from, else of the shipped file of its API without its connection keys: set them with
        set_default(), $NAME) and the models of copy_from (a provider of the same API) when given; raises ValueError
        for a bad name, API or copy_from """
    name, api = name.strip().lower(), api.strip().lower()
    problem = provider_name_problem(name)
    if not problem and api not in AIModelIni.API_BASE_CLASSES:
        problem = f"the API is one of {', '.join(AIModelIni.API_BASE_CLASSES)}"
    if not problem and copy_from and (copy_from not in file_providers() or AIModelIni.api_of(copy_from) != api):
        problem = f"{copy_from} is not a provider of the {api} API"
    if not problem and not models_path(name):
        problem = "the models folder is not set"
    if problem:
        raise ValueError(problem)
    lines = ril.IniLines(AIModelIni.FORMAT_LINE.format(format=AIModelIni.MODELS_FORMAT) + "\n"
                         f"# {name} models ({api} API): one section per model, the section name is the name /model takes.\n"
                         "# Written by /providers add; every key: see the TEMPLATE of the shipped file of its API.\n", ril.MODELS)
    lines.new_section(AIModelIni.PROVIDER_SECTION, [("enabled", "true"), ("api", api)])
    lines.new_section(AIModelIni.DEFAULTS_SECTION, new_provider_defaults(api, copy_from))
    if copy_from:
        source = ril.read_file(models_path(copy_from), ril.MODELS)
        for section in source.sections():
            if section.strip().lower() not in (AIModelIni.PROVIDER_SECTION, AIModelIni.DEFAULTS_SECTION):
                lines.append_block(source.section_block(section))
    ril.write_file(models_path(name), lines)
    AIModelIni.PROVIDER_APIS[name] = api
    AIModelFactory.reload_provider(name)
    logger.info("Provider %s added (%s API%s)", name, api, f", the models of {copy_from}" if copy_from else "")


def remove_provider(name: str) -> str:
    """ the models file of the provider renamed to <file>.removed (restore = rename it back): its models are no longer
        used. Returns the new file name; raises ValueError when there is no such provider """
    path = models_path(name)
    if not path or not os.path.isfile(path):
        raise ValueError(f"no provider {name} (/providers lists them)")
    target = path + ".removed"
    number = 1
    while os.path.exists(target):
        number += 1
        target = f"{path}.{number}.removed"
    os.replace(path, target)
    AIModelFactory.forget_provider(name)
    logger.info("Provider %s removed: %s", name, os.path.basename(target))
    result: str = os.path.basename(target)
    return result


# ------------------------------------------------------------------ the models

def model_sections(provider: str) -> list[str]:
    """ the model sections of the provider's file (lower case, file order) """
    path = models_path(provider)
    lines = ril.read_file(path, ril.MODELS) if path else ril.IniLines("", ril.MODELS)
    result: list[str] = []
    for section in lines.sections():
        name = section.strip().lower()
        if name not in (AIModelIni.PROVIDER_SECTION, AIModelIni.DEFAULTS_SECTION):
            result.append(name)
    return result


def model_name_problem(name: str) -> str:
    """ why name cannot be the section of a new model, "" when it can """
    result: str = ""
    if not _SECTION_NAME.fullmatch(name) or name != name.strip():
        result = "a model name has no [ ] ; # and no spaces around it"
    elif name.strip().lower() in (AIModelIni.PROVIDER_SECTION, AIModelIni.DEFAULTS_SECTION, "template"):
        result = f"{name} is reserved"
    return result


def copied_settings(provider: str, model: str) -> list[tuple[str, str]]:
    """ the keys of a model section a new model copies (add_model(copy_from=)), as written, in file order: all but
        friendly_name, the identity key and enabled, which the new model has of its own """
    excluded = list(AIModelIni.identity_keys(provider)) + [identity_key(provider), "enabled"]
    result: list[tuple[str, str]] = []
    for key, written in model_settings(provider, model.strip().lower()):
        if key not in excluded:
            result.append((key, written))
    return result


def add_model(provider: str, name: str, identity: str, settings: "dict[str, str] | None" = None,
              copy_from: str = "") -> None:
    """ a new model section: friendly_name, its identity key (azure deployment, claude model_id, ollama model_name),
        enabled = true, then the settings of the model copy_from (copied_settings(), a section of the same file) and
        the settings given (they win); raises ValueError for a bad name, setting or copy_from, or a model that exists """
    provider = provider.lower()
    name = name.strip().lower()
    copy_from = copy_from.strip().lower()
    problem = model_name_problem(name)
    if not problem and name in model_sections(provider):
        problem = f"{provider} already has a model {name}"
    if not problem and not identity.strip():
        problem = f"the {identity_key(provider)} of the model is missing"
    if not problem and copy_from and copy_from not in model_sections(provider):
        problem = f"{provider} has no model {copy_from} in its file to copy (/models {provider} lists them)"
    if problem:
        raise ValueError(problem)
    items: list[tuple[str, str]] = [("friendly_name", f"{FRIENDLY_PREFIX.get(provider, provider)} {name}"),
                                    (identity_key(provider), identity.strip()), ("enabled", "true")]
    added: dict[str, str] = dict(copied_settings(provider, copy_from)) if copy_from else {}
    added.update(settings or {})
    for key, written in added.items():
        _checked(provider, name, key, written)
        items.append((key, written))

    _change(provider, lambda lines: lines.new_section(name, items))


def _model_change(provider: str, name: str, change: Callable[[ril.IniLines], None]) -> None:
    if name.strip().lower() not in model_sections(provider):
        raise ValueError(f"{provider} has no model {name} in its file")
    _change(provider, change)


def set_model_enabled(provider: str, name: str, enabled: bool) -> None:
    _model_change(provider, name, lambda lines: lines.set(name.strip().lower(), "enabled", "true" if enabled else "false"))


def set_model_key(provider: str, name: str, key: str, written: str) -> None:
    """ key = written in the model's section (written "" removes the key); raises ValueError when it cannot """
    section = name.strip().lower()
    if written:
        _checked(provider, section, key, written)

    def change(lines: ril.IniLines) -> None:
        if written:
            lines.set(section, key, written)
        else:
            lines.remove(section, key)
    _model_change(provider, name, change)


def remove_model(provider: str, name: str) -> None:
    _model_change(provider, name, lambda lines: lines.remove_section(name.strip().lower()))


def model_settings(provider: str, name: str) -> list[tuple[str, str]]:
    """ the keys of a model section as written, in file order """
    path = models_path(provider)
    lines = ril.read_file(path, ril.MODELS) if path else ril.IniLines("", ril.MODELS)
    result: list[tuple[str, str]] = []
    for key in lines.keys(name):
        result.append((key, lines.get(name, key) or ""))
    return result


# ------------------------------------------------------------------ a model in use

UNPRICED_COMMENT: str = ("price not known (added by the program {date}): 0 is NOT its price, its calls cost 0 in the "
                         "session totals -> set the four prices from ollama.com/pricing (USD per 1000 tokens)")


def add_unpriced_models(provider: str, model_classes: "list[tuple[str, type]]") -> str:
    """ a section for each Ollama cloud model discovered without one, named as it is registered: the values the
        server reported (AIModelIni.FROZEN_KEYS) and the prices 0 under a comment saying they are not its prices, so
        that it is not reported again. Written without reading the file again (discovery is running: the discovered
        classes stay for this session). Returns the file written; raises OSError when there is none or it cannot be
        written, ValueError for a value the loader would refuse """
    path = models_path(provider)
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(f"no models file for {provider}")
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    for name, model_class in model_classes:
        items: list[tuple[str, str]] = [("enabled", "true"), ("friendly_name", model_class._FRIENDLY_NAME),
                                        ("model_name", model_class._OLLAMA_MODEL_NAME)]
        for key in AIModelIni.FROZEN_KEYS:
            items.append((key, AIModelIni.written_value(model_class, key)))
        for key in ("price_prompt", "price_cached_prompt", "price_completion", "price_reasoning"):
            items.append((key, "0.0"))
        for key, written in items:
            _checked(provider, name, key, written)
        sections.append((name, items))
    comment = UNPRICED_COMMENT.format(date=datetime.date.today().isoformat())

    def change(lines: ril.IniLines) -> None:
        existing = [section.strip().lower() for section in lines.sections()]
        for name, items in sections:
            if name not in existing:
                lines.new_section(name, items)
                lines.comment_above(name, "price_prompt", comment)
    ril.update_file(path, ril.MODELS, change)
    result: str = path
    return result


def _registry_name(model_class: type) -> str:
    """ the name the factory registered a discovered Ollama model under ("" when it is not registered) """
    result: str = ""
    for name, registered in AIModelFactory._registry.get("ollama", {}).items():
        if registered is model_class:
            result = name
    return result


def freeze_discovered_model(model_class: type, settings: "dict[str, str] | None" = None) -> str:
    """ a section of its own in the Ollama file for a discovered model (no section yet), with the values the server
        reported (AIModelIni.FROZEN_KEYS) and the settings given: the model then counts as defined. Returns the
        section name (the name it is registered under, so the chats keep it) """
    name = _registry_name(model_class) or model_class._OLLAMA_MODEL_NAME.lower()
    items: dict[str, str] = {"friendly_name": model_class._FRIENDLY_NAME,
                             "model_name": model_class._OLLAMA_MODEL_NAME, "enabled": "true"}
    for key in AIModelIni.FROZEN_KEYS:
        items[key] = AIModelIni.written_value(model_class, key)
    items.update(settings or {})
    for key, written in items.items():
        _checked("ollama", name, key, written)

    _change("ollama", lambda lines: lines.new_section(name, list(items.items())))
    logger.info("Discovered Ollama model %s: a section of its own in the models file", name)
    result: str = name
    return result


def refresh_model_class(model_class: type, attributes: tuple[str, ...]) -> None:
    """ copy the attributes of the class read again into the class in use: the chats using it see the change at once """
    reread = AIModelFactory._registry.get(model_class._MODELS_PROVIDER, {}).get(model_class._SECTION_NAME)
    if reread is not None and reread is not model_class:
        for attribute in attributes:
            setattr(model_class, attribute, getattr(reread, attribute))


def set_model_api_param(model_class: type, name: str, written: str) -> None:
    """ api.NAME = written in the section of the model (written "" removes it; a discovered Ollama model gets a
        section first); raises ValueError when it cannot be written, OSError when the file cannot be """
    key = AIModelIni.API_PARAM_PREFIX + name
    if not model_class._SECTION_NAME and not getattr(model_class, "_IS_DYNAMIC", False):
        raise ValueError("this model has no models file (the fake models are defined in the program)")
    if not model_class._SECTION_NAME:
        if written:
            section = freeze_discovered_model(model_class, {key: written})
            model_class._MODELS_PROVIDER, model_class._SECTION_NAME = "ollama", section
    else:
        set_model_key(model_class._MODELS_PROVIDER, model_class._SECTION_NAME, key, written)
    refresh_model_class(model_class, ("_API_PARAMS", "_OWN_API_PARAMS", "_MODELS_FILE"))


def set_model_tokens(model_class: type, key: str, value: int) -> None:
    """ max_total_tokens / max_response_tokens of the model in its section (a discovered Ollama model gets a section
        first) and in the class in use """
    if not model_class._SECTION_NAME:
        section = freeze_discovered_model(model_class, {key: str(value)})
        model_class._MODELS_PROVIDER, model_class._SECTION_NAME = "ollama", section
    else:
        set_model_key(model_class._MODELS_PROVIDER, model_class._SECTION_NAME, key, str(value))
    setattr(model_class, AIModelIni.COMMON_KEYS[key][0], value)
