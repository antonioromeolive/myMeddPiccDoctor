# ------------------------------------------------------------------------------
# File:          _ini.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.91
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
Models defined in INI files: one file per provider, <provider>.models.ini in the models folder of the home folder
(the folder of configure(models_directory=); a new folder gets a copy of the catalog, romlib/aimodel/models), one section per model, the section name is the
name /model takes. Each section becomes a class built at run time with type() on the provider base class
(AIModelAzure, AIModelClaude, AIModelOllama): the factory uses it like any model class (classmethods on the class,
model_class() with no arguments).

  [provider]            the provider itself: enabled = true|false (false: none of its models is configured anywhere;
                        Ollama: its server is never contacted). No [provider] = enabled. pricing_url / pricing_date:
                        where the prices of the file come from and when they were checked (Help › Model pricing).
  [defaults]            every key with its default value for the provider: a model section lists only what differs.
                        Identity keys (friendly_name, deployment, model_id, model_name) are not allowed there.
  base = <model>        inherit from another model of the same file instead of [defaults]
  key = $NAME           the value of the env var NAME (the whole value; $$ at the start = a literal $). Env var not set:
                        a connection key makes the model not configured (read when used), an identity key skips
                        the model, any other key counts as not written.
  api.<name> = <value>  sent to the API as it is (JSON when valid, else the string): extra_body of the openai /
                        anthropic SDK call, options of the Ollama call. It replaces a parameter set by the program.
  enabled = true|false  false: the model is not configured, whatever its variables.
  tools_enabled = true|false  false: the tools of the chat are never offered to the model, whatever its tool use.
No secret in the files: api_key, endpoint and the api. keys whose name contains key, token, secret or password must
be written as $NAME. A model with an error (bad value, missing identity key...) is skipped with a red message, the
others load; an unknown key is only ignored (with the closest known key in the message); a key written twice in a
section, or a section written twice, counts once: the first one, the next ones are ignored with their line number.
Logs and messages show env var names, never their values.
"""
import configparser
import datetime
import difflib
import json
import logging
import os
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

from ..console import rom_messages as rm
from ..console.env_refs import SECRET_NAME_PARTS, resolve as _resolve
from ..aiconversation import check_attachment_rule
from . import _const as const
from ._model import parse_peak_hours
from ._azure import AIModelAzure
from ._claude import AIModelClaude
from ._ollama import AIModelOllama

logger = logging.getLogger(__name__)

DEFAULTS_SECTION: str = "defaults"
PROVIDER_SECTION: str = "provider"

# the format of the models files this program reads: the first line of a file (no format line = 1). Raised with a
# migration step of AIModelUpdate.MIGRATIONS; a file of a higher format is not loaded (a newer program wrote it)
MODELS_FORMAT: int = 2
FORMAT_LINE: str = "; myLocalChat models file, format {format} (written by the program: do not change this line)"
_FORMAT_PATTERN = re.compile(r"[;#]\s*myLocalChat models file, format (\d+)")
BASE_KEY: str         = "base"
API_PARAM_PREFIX: str = "api."
#SECRET_NAME_PARTS (imported above): an api.<name> containing one of them must be $NAME
ENV_VAR_ONLY_KEYS: tuple[str, ...] = ("api_key", "endpoint")

# the API a provider speaks ([provider] api =): its base class, and how its keys are read (the tables below)
API_BASE_CLASSES: dict[str, type] = {
    "azure":     AIModelAzure,      # Azure OpenAI / Azure AI Foundry
    "openai":    AIModelAzure,      # OpenAI and the OpenAI-compatible servers (_API_KIND = openai)
    "anthropic": AIModelClaude,
    "ollama":    AIModelOllama,
}
# the providers shipped in DAT/models: their API when [provider] has no api = (files of before step 2)
DEFAULT_APIS: dict[str, str] = {"azure": "azure", "claude": "anthropic", "claude-azure": "anthropic", "ollama": "ollama",
                                "openai": "openai"}
PROVIDER_BASE_CLASSES: dict[str, type] = {provider: API_BASE_CLASSES[api] for provider, api in DEFAULT_APIS.items()}
PROVIDER_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")       # the name of a provider = the name of its file
# the API of every provider read (load_model_files()), so that a provider instance (azure-work) reads its keys
PROVIDER_APIS: dict[str, str] = {}


def api_of(provider: str) -> str:
    """ the API of a provider: its [provider] api, else the one of a shipped provider of that name """
    result: str = PROVIDER_APIS.get(provider.lower()) or DEFAULT_APIS.get(provider.lower(), "")
    return result


def _to_bool(value: str) -> bool:
    if value.lower() not in configparser.ConfigParser.BOOLEAN_STATES:
        raise ValueError("expected true or false")
    return configparser.ConfigParser.BOOLEAN_STATES[value.lower()]


def _to_decimal(value: str) -> Decimal:
    try:
        return Decimal(value)
    except InvalidOperation:
        raise ValueError("expected a number") from None


def _to_optional_decimal(value: str) -> "Decimal | None":
    result: "Decimal | None" = None
    if value.lower() not in ("", "none"):
        result = _to_decimal(value)
    return result


def _to_peak_hours(value: str) -> "str | None":
    """ peak_hours_utc: checked (AIModel.parse_peak_hours()), kept as written; empty / none = no peak hours """
    result: "str | None" = None
    if value.lower() not in ("", "none"):
        parse_peak_hours(value)
        result = value.strip().lower()
    return result


def _to_optional_float(value: str) -> "float | None":
    return None if value.lower() in ("", "none") else float(value)


def _to_optional_str(value: str) -> "str | None":
    return value if value else None


def _choice(values: dict[str, Any]) -> Callable[[str], Any]:
    def convert(value: str) -> Any:
        if value not in values:
            raise ValueError("expected one of: " + ", ".join(values))
        return values[value]
    return convert


def _same(*values: str) -> dict[str, str]:
    return {value: value for value in values}


def _to_efforts(value: str) -> tuple[str, ...]:
    """ reasoning_efforts: the efforts a model accepts, separated by spaces (empty = min..max), kept weakest first """
    efforts: list[str] = []
    for effort in value.replace(",", " ").split():
        if effort not in const.REASONING_EFFORT_ORDER:
            raise ValueError("expected efforts among: " + " ".join(const.REASONING_EFFORT_ORDER))
        if effort not in efforts:
            efforts.append(effort)
    result = tuple(sorted(efforts, key=const.REASONING_EFFORT_ORDER.index))
    return result


# key -> (class attribute, converter of the written value), for every provider
COMMON_KEYS: dict[str, tuple[str, Callable[[str], Any]]] = {
    "friendly_name":              ("_FRIENDLY_NAME", str),
    "price_prompt":               ("_PRICE_X_1000_PROMPT_TOKENS", _to_decimal),
    "price_cached_prompt":        ("_PRICE_X_1000_CACHED_PROMPT_TOKENS", _to_decimal),
    "price_completion":           ("_PRICE_X_1000_COMPLETION_TOKENS", _to_decimal),
    "price_reasoning":            ("_PRICE_X_1000_REASONING_TOKENS", _to_decimal),
    "peak_hours_utc":             ("_PEAK_HOURS_UTC", _to_peak_hours),
    "off_peak_price_prompt":      ("_OFF_PEAK_PRICE_X_1000_PROMPT_TOKENS", _to_optional_decimal),
    "off_peak_price_cached_prompt": ("_OFF_PEAK_PRICE_X_1000_CACHED_PROMPT_TOKENS", _to_optional_decimal),
    "off_peak_price_completion":  ("_OFF_PEAK_PRICE_X_1000_COMPLETION_TOKENS", _to_optional_decimal),
    "off_peak_price_reasoning":   ("_OFF_PEAK_PRICE_X_1000_REASONING_TOKENS", _to_optional_decimal),
    "short_context_limit_tokens": ("_SHORT_CONTEXT_LIMIT_TOKENS", int),
    "long_context_price_prompt":  ("_LONG_CONTEXT_PRICE_X_1000_PROMPT_TOKENS", _to_decimal),
    "vision":                     ("_IS_VISION_SUPPORTED", _to_bool),
    "file":                       ("_IS_FILE_SUPPORTED", _to_bool),
    "image_tokens":               ("_IMAGE_TOKENS", lambda value: check_attachment_rule(value, "image")),
    "file_tokens":                ("_FILE_TOKENS", lambda value: check_attachment_rule(value, "file")),
    "reasoning":                  ("_IS_REASONING_SUPPORTED", _to_bool),
    "reasoning_summary":          ("_HAS_REASONING_SUMMARY", _to_bool),
    "min_reasoning_effort":       ("_MIN_REASONING_EFFORT", _choice(_same(*const.REASONING_EFFORT_ORDER))),
    "max_reasoning_effort":       ("_MAX_REASONING_EFFORT", _choice(_same(*const.REASONING_EFFORT_ORDER))),
    "reasoning_efforts":          ("_REASONING_EFFORTS", _to_efforts),
    "structured_output":          ("_IS_STRUCTURED_OUTPUT_SUPPORTED", _to_bool),
    "tool_use":                   ("_IS_TOOL_USE_SUPPORTED", _to_bool),
    "tools_enabled":              ("_TOOLS_ENABLED", _to_bool),
    "chat_api":                   ("_IS_CHAT_SUPPORTED", _to_bool),
    "completion_api":             ("_IS_COMPLETION_SUPPORTED", _to_bool),
    "response_api":               ("_IS_RESPONSE_SUPPORTED", _to_bool),
    "max_total_tokens":           ("_MAX_TOTAL_TOKENS", int),
    "default_response_tokens":    ("_DEFAULT_RESPONSE_TOKENS", int),
    "max_response_tokens":        ("_MAX_RESPONSE_TOKENS", int),
    "max_token_parameter":        ("_MAX_TOKEN_PARAMETER_NAME", _choice(_same(const.OAI_MAX_TOKENS_NAME_DEFAULT, const.OAI_NEW_MAX_TOKEN_NAME))),
    "temperature_supported":      ("_IS_TEMPERATURE_SUPPORTED", _to_bool),
    "top_p_supported":            ("_IS_TOP_P_SUPPORTED", _to_bool),
    "stop_supported":             ("_IS_STOP_SUPPORTED", _to_bool),
    "temperature":                ("_FIXED_TEMPERATURE", _to_optional_float),
    "tools":                      ("_TOOLS", _choice({"none": None, "websearch": const.TOOL_DEFAULT_WEBSEARCH})),
    "system_role":                ("_SYSTEM_ROLE", _choice(_same(const.ROLE_SYSTEM, const.ROLE_DEVELOPER, const.ROLE_USER))),
    "default_temperature":        ("_DEFAULT_TEMPERATURE", float),
    "default_top_p":              ("_DEFAULT_TOP_P", float),
    "default_stop":               ("_DEFAULT_STOP", _to_optional_str),
    "same_model":                 ("_SAME_MODEL", str),
}
# same_model = <id>: the model it is, for the cheaper model warning, when its id differs from the one of the same model
# on another provider (AIModel.get_same_model_id()); a model section only
SAME_MODEL_KEY: str = "same_model"

# enabled = false: the model is not configured, whatever its variables (no per-model variable needed as a switch)
ENABLED_KEY: dict[str, tuple[str, Callable[[str], Any]]] = {"enabled": ("_IS_ENABLED", _to_bool)}

def _api_name(value: str) -> str:
    if value.strip().lower() not in API_BASE_CLASSES:
        raise ValueError(f"expected one of {', '.join(API_BASE_CLASSES)}")
    result: str = value.strip().lower()
    return result


def _env_var_only(value: str) -> str:
    """ a server url of [provider]: only as $NAME (no endpoint in the files), its value read when used """
    if not value.strip().startswith("$") or value.strip().startswith("$$"):
        raise ValueError("must be written as $NAME (no endpoint in the file)")
    result: str = value.strip()
    return result


def _web_address(value: str) -> str:
    """ a public page: http:// or https:// """
    if not value.strip().lower().startswith(("https://", "http://")):
        raise ValueError("expected a web address starting with https://")
    result: str = value.strip()
    return result


def _iso_date(value: str) -> str:
    """ a date written YYYY-MM-DD """
    try:
        result: str = datetime.date.fromisoformat(value.strip()).isoformat()
    except ValueError:
        raise ValueError("expected a date written YYYY-MM-DD") from None
    return result


# the keys of [provider]: name -> (setting, convert)
PROVIDER_SECTION_KEYS: dict[str, tuple[str, Callable[[str], Any]]] = {
    "enabled":           ("enabled", _to_bool),
    "api":               ("api", _api_name),                    #the API it speaks (API_BASE_CLASSES)
    "fallback_endpoint": ("fallback_endpoint", _env_var_only),  #Ollama: the server used when its own does not answer
    "pricing_url":       ("pricing_url", _web_address),         #the page the prices of the file come from
    "pricing_date":      ("pricing_date", _iso_date),           #when they were checked against it
}

_CLAUDE_KEYS: dict[str, tuple[str, Callable[[str], Any]]] = {
    "model_id": ("_ANTHROPIC_MODEL_ID", str),
    "thinking": ("_THINKING_TYPE", _choice(_same("adaptive", "budget"))),   #what the model accepts: AIModelClaude._thinking_params()
    **ENABLED_KEY,
}

_AZURE_KEYS: dict[str, tuple[str, Callable[[str], Any]]] = {
    "use_v1_client": ("_USE_OPENAI_V1_CLIENT", _to_bool),
    "api_mode":      ("_API_MODE", _choice({"auto": None, "responses": "responses", "completions": "completions", "chat": "chat"})),
    **ENABLED_KEY,
}

# the keys of an API read at load time, like COMMON_KEYS (keyed by API: api_of() gives the API of a provider)
PROVIDER_KEYS: dict[str, dict[str, tuple[str, Callable[[str], Any]]]] = {
    "azure":     _AZURE_KEYS,
    "openai":    {"api_mode": _AZURE_KEYS["api_mode"], **ENABLED_KEY},
    "anthropic": _CLAUDE_KEYS,
    "ollama": {
        "model_name": ("_OLLAMA_MODEL_NAME", str),
        "endpoint":   ("_OLLAMA_HOST", str),   #not written / env var not set: the server of the ollama provider
        **ENABLED_KEY,
    },
}

# connection keys: kept in _CONNECTION as (env var, written value) and read when used (AIModel._get_connection_setting)
CONNECTION_KEYS: dict[str, tuple[str, ...]] = {
    "azure":     ("deployment", "endpoint", "api_key", "model", "api_version"),
    "openai":    ("model", "endpoint", "api_key"),     #no endpoint: api.openai.com; a server without a key: no api_key
    "anthropic": ("api_key", "endpoint"),
    "ollama":    ("api_key",),   #the key of ollama.com, sent only there (not written: OLLAMA_API_KEY)
}

# required in every model section without base =, not allowed in [defaults]
IDENTITY_KEYS: dict[str, tuple[str, ...]] = {
    "azure":     ("friendly_name", "deployment"),
    "openai":    ("friendly_name", "model"),
    "anthropic": ("friendly_name", "model_id"),
    "ollama":    ("friendly_name", "model_name"),
}


def identity_keys(provider: str) -> tuple[str, ...]:
    result: tuple[str, ...] = IDENTITY_KEYS[api_of(provider)]
    return result


def connection_keys(provider: str) -> tuple[str, ...]:
    result: tuple[str, ...] = CONNECTION_KEYS[api_of(provider)]
    return result


def known_keys(provider: str) -> list[str]:
    """ Every key a section of the provider's file may have, except base and api.<name> """
    api = api_of(provider)
    return list(IDENTITY_KEYS[api]) + [key for key in list(CONNECTION_KEYS[api]) + list(PROVIDER_KEYS[api]) + list(COMMON_KEYS)
                                       if key not in IDENTITY_KEYS[api]]


def _json_or_string(value: str) -> Any:
    try:
        return json.loads(value)
    except ValueError:
        return value


def _is_secret_key(key: str) -> bool:
    if key.startswith(API_PARAM_PREFIX):
        return any(part in key[len(API_PARAM_PREFIX):].lower() for part in SECRET_NAME_PARTS)
    return key in ENV_VAR_ONLY_KEYS


class _Settings:
    """ The keys of one section, converted: class attributes, connection keys, api. parameters, errors """

    def __init__(self, provider: str, items: dict[str, str], in_defaults: bool) -> None:
        self.attrs: dict[str, Any] = {}
        self.connection: dict[str, tuple["str | None", str]] = {}
        self.api_params: dict[str, Any] = {}
        self.api_written: dict[str, str] = {}   #the api. parameters as written ($NAME kept)
        self.written: dict[str, str] = {}       #every key as written ($NAME kept)
        self.errors: list[str] = []
        self.unknown: list[str] = []     #unknown keys: ignored, the model loads without them
        api = api_of(provider)
        keys = {**COMMON_KEYS, **PROVIDER_KEYS[api]}
        for key, written in items.items():
            if in_defaults and key in IDENTITY_KEYS[api] + (BASE_KEY, SAME_MODEL_KEY):
                self.errors.append(f"{key}: not allowed in [{DEFAULTS_SECTION}]")
                continue
            env_var, value = _resolve(written.strip())
            self.written[key] = written.strip()
            if _is_secret_key(key) and env_var is None:
                self.errors.append(f"{key}: must be written as $NAME (no secret in the file)")
            elif key in CONNECTION_KEYS[api]:
                self.connection[key] = (env_var, "" if env_var else str(value))
            elif value is None:
                if key in IDENTITY_KEYS[api]:
                    self.errors.append(f"{key}: env var {env_var} is not set")
                else:
                    logger.info("%s: env var %s is not set, key ignored", key, env_var)
            elif key.startswith(API_PARAM_PREFIX):
                self.api_params[key[len(API_PARAM_PREFIX):]] = _json_or_string(value)
                self.api_written[key[len(API_PARAM_PREFIX):]] = written.strip()
            elif key not in keys:
                self.unknown.append(key)
            else:
                attribute, convert = keys[key]
                try:
                    self.attrs[attribute] = convert(value.strip())
                except ValueError as exc:
                    shown = f"env var {env_var}" if env_var else repr(value)
                    self.errors.append(f"{key}: invalid value ({shown}): {exc}")


def _report_unknown_keys(provider: str, file_name: str, section: str, keys: list[str]) -> None:
    """ one warning per unknown key of a section, with the known key closest to it """
    for key in keys:
        closest = difflib.get_close_matches(key, known_keys(provider) + [BASE_KEY], n=1)
        hint = f" (did you mean {closest[0]}?)" if closest else ""
        rm.warning(logger, "INI-005", f"{file_name}: [{section}] {key}: unknown key{hint}: key ignored",
                   f"Correct or remove {key} in [{section}] of {file_name} (the TEMPLATE at the end of the file lists every key)")


_SECTION_LINE = re.compile(r"\[(?P<name>[^\]]+)\]")
_KEY_LINE = re.compile(r"(?P<key>[^\s;#\[=:][^=:]*?)\s*[=:]")   #a key at the start of a line, before = or :


def _first_ones_only(text: str, file_name: str) -> str:
    """ The text of a models file where a section written again, and a key written again in its section, are
    comment lines (the line numbers stay, for the messages of configparser): the first one counts. One warning each,
    naming the line to remove. """
    seen_sections: set[str] = set()
    seen_keys: dict[str, int] = {}      #key of the current section -> line of its first one
    section: str = ""
    skipping_section: bool = False
    skipping_key: bool = False          #also the indented lines that continue its value
    lines: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        section_match = _SECTION_LINE.match(line)
        key_match = _KEY_LINE.match(line)
        drop: bool = False
        if section_match:
            section = section_match.group("name").strip()
            skipping_section = section.lower() in seen_sections
            skipping_key = False
            seen_keys = {}
            seen_sections.add(section.lower())
            drop = skipping_section
            if skipping_section:
                rm.warning(logger, "INI-002", f"{file_name}: [{section}] defined twice (line {number}): the second one is ignored",
                           f"Remove or rename one of the two [{section}] sections of {file_name}")
        elif skipping_section:
            drop = True
        elif key_match:
            key = key_match.group("key").strip()
            skipping_key = key in seen_keys
            drop = skipping_key
            if skipping_key:
                rm.warning(logger, "INI-006", f"{file_name}: [{section}] {key} written twice: the first one counts "
                           f"(line {seen_keys[key]}), line {number} is ignored", f"Remove line {number} ({key}) from {file_name}")
            else:
                seen_keys[key] = number
        elif line[:1].isspace() and line.strip():
            drop = skipping_key
        lines.append(";" if drop else line)
    result: str = "\n".join(lines) + "\n"
    return result


def _class_name(provider: str, model_name: str) -> str:
    return "AIModel" + "".join(part.capitalize() for part in re.split(r"[^0-9A-Za-z]+", f"{provider} ini {model_name}") if part)


def _read_provider_section(provider: str, parser: configparser.ConfigParser, file_name: str) -> dict[str, Any]:
    """ the settings of [provider] (defaults when it is missing); a bad or unknown key is reported and ignored. Adds
        "fallback_server" (the value of fallback_endpoint, "" = none) and, from its [defaults], "server" (the value of
        its endpoint, None when its $NAME is not set) and "key_variable" (the $NAME of its api_key, "" = none) """
    result: dict[str, Any] = {"enabled": True, "api": DEFAULT_APIS.get(provider, ""), "fallback_endpoint": "",
                              "pricing_url": "", "pricing_date": ""}
    for section in parser.sections():
        if section.strip().lower() == PROVIDER_SECTION:
            for key, written in parser[section].items():
                if key in PROVIDER_SECTION_KEYS:
                    setting, convert = PROVIDER_SECTION_KEYS[key]
                    try:
                        result[setting] = convert(written.strip())
                    except ValueError as exc:
                        rm.warning(logger, "INI-007", f"{file_name}: [{section}] {key}: invalid value ({written!r}): {exc}: key ignored",
                                   f"Fix {key} in [{section}] of {file_name}")
                else:
                    closest = difflib.get_close_matches(key, list(PROVIDER_SECTION_KEYS), n=1)
                    hint = f" (did you mean {closest[0]}?)" if closest else ""
                    rm.warning(logger, "INI-008", f"{file_name}: [{section}] {key}: unknown key{hint}: key ignored",
                               f"Correct or remove {key} in [{section}] of {file_name} (keys: {', '.join(PROVIDER_SECTION_KEYS)})")
        elif section.strip().lower() == DEFAULTS_SECTION:
            if "endpoint" in parser[section]:
                result["server"] = _resolve(parser[section]["endpoint"].strip())[1]
            if "api_key" in parser[section]:
                result["key_variable"] = _resolve(parser[section]["api_key"].strip())[0] or ""
    if result["fallback_endpoint"]:
        result["fallback_server"] = (_resolve(result["fallback_endpoint"])[1] or "").strip()
    else:
        result["fallback_server"] = ""
    return result


def _build_classes(provider: str, parser: configparser.ConfigParser, file_name: str,
                   settings: "dict[str, Any] | None" = None) -> dict[str, type]:
    """ One class per model section of a provider file; skipped models are reported and left out """
    sections: dict[str, dict[str, str]] = {}
    defaults = _Settings(provider, {}, in_defaults=True)
    for section in parser.sections():
        name = section.strip().lower()
        if name == PROVIDER_SECTION:
            pass                                    #the provider itself: _read_provider_section()
        elif name == DEFAULTS_SECTION:
            defaults = _Settings(provider, dict(parser[section]), in_defaults=True)
            for error in defaults.errors:
                rm.warning(logger, "INI-001", f"{file_name}: [{section}] {error}: key ignored",
                           f"Fix or remove the key in [{section}] of {file_name} (models folder of the home)")
            _report_unknown_keys(provider, file_name, section, defaults.unknown)
        else:   #a section written twice is already a comment (_first_ones_only())
            sections[name] = dict(parser[section])

    built: dict[str, "type | None"] = {}

    def build(name: str, chain: list[str]) -> "type | None":
        if name in built:
            return built[name]
        built[name] = None   #until built: skipped (also stops a circular base)
        items = dict(sections[name])
        base_name = items.pop(BASE_KEY, "").strip().lower()
        own = _Settings(provider, items, in_defaults=False)
        _report_unknown_keys(provider, file_name, name, own.unknown)
        errors = own.errors
        parent: "type | None" = None
        if base_name:
            if base_name in chain or base_name == name:
                errors.append(f"base = {base_name}: circular")
            elif base_name in sections:
                parent = build(base_name, chain + [name])
                if parent is None:
                    errors.append(f"base = {base_name}: that model is skipped")
            else:
                errors.append(f"base = {base_name}: unknown model")
            attrs = own.attrs
            connection = own.connection
            api_params = own.api_params
            written = own.written
            if parent is not None:
                if parent._CONNECTION is not None or connection:
                    connection = {**(parent._CONNECTION or {}), **connection}
                api_params = {**parent._API_PARAMS, **api_params}
                written = {**parent._WRITTEN_VALUES, **written}
        else:
            parent = API_BASE_CLASSES[api_of(provider)]
            errors += [f"{key}: missing" for key in identity_keys(provider) if key not in items]
            attrs = {**defaults.attrs, **own.attrs}
            connection = {**defaults.connection, **own.connection}
            api_params = {**defaults.api_params, **own.api_params}
            written = {**defaults.written, **own.written}
        if errors:
            rm.warning(logger, "INI-003", f"{file_name}: model [{name}] skipped: " + "; ".join(errors),
                       f"Fix [{name}] in {file_name} (the TEMPLATE at the end of the file lists every key)")
            return None

        api = api_of(provider)
        if CONNECTION_KEYS[api] and (not base_name or connection):
            if api == "azure" and "model" not in connection and "deployment" in connection:
                connection["model"] = connection["deployment"]
            if api == "openai" and "model" in connection:
                connection["deployment"] = connection["model"]      # AIModelAzure sends the deployment as the model
            attrs["_CONNECTION"] = connection
        attrs["_API_PARAMS"] = api_params
        attrs["_OWN_API_PARAMS"] = dict(own.api_written)
        attrs["_WRITTEN_VALUES"] = written
        attrs["_PROVIDER_ENABLED"] = bool((settings or {}).get("enabled", True))
        if api == "ollama":     # the value of its fallback_endpoint ("" = no fallback)
            written_fallback = (settings or {}).get("fallback_endpoint", "")
            attrs["_FALLBACK_SERVER"] = (_resolve(written_fallback)[1] or "") if written_fallback else ""
        attrs["_MODELS_PROVIDER"] = provider
        attrs["_SECTION_NAME"] = name
        attrs["_MODELS_FILE"] = file_name
        if api in ("azure", "openai"):
            attrs["_REGISTRY_NAME_OVERRIDE"] = name
            attrs["_API_KIND"] = api
        if API_BASE_CLASSES[api] is AIModelClaude:
            attrs["_PROVIDER_NAME"] = provider
        model_class = type(_class_name(provider, name), (parent,), attrs)
        model_class.__module__ = __name__
        built[name] = model_class
        return model_class

    result: dict[str, type] = {}
    for name in sections:
        model_class = build(name, [])
        if model_class is not None:
            result[name] = model_class
    return result


def has_format_line(line: str) -> bool:
    result: bool = bool(_FORMAT_PATTERN.match(line.strip()))
    return result


def file_format(text: str) -> int:
    """ the format of a models file, from its first line (no format line = 1) """
    match = _FORMAT_PATTERN.match(text.splitlines()[0].strip()) if text else None
    result: int = int(match.group(1)) if match else 1
    return result


def provider_files(directory: str) -> list[str]:
    """ the providers of the models files of a folder (<provider>.models.ini): the shipped ones first, in their order
        (the fallback order of the factory), then the others by name; a file whose name is no provider name is
        reported and left out """
    names: list[str] = []
    if directory and os.path.isdir(directory):
        for file_name in sorted(os.listdir(directory)):
            if file_name.endswith(const.MODELS_FILE_EXTENSION):
                name = file_name[:-len(const.MODELS_FILE_EXTENSION)]
                if PROVIDER_NAME.fullmatch(name):
                    names.append(name)
                else:
                    rm.warning(logger, "INI-012", f"{file_name}: not a provider name (lower case letters, digits, - "
                               "and _): file not read", f"Rename {file_name} in the models folder")
    result: list[str] = [name for name in DEFAULT_APIS if name in names] + [name for name in names if name not in DEFAULT_APIS]
    return result


def load_model_files(directory: str, provider_settings: "dict[str, dict[str, Any]] | None" = None,
                     only: "str | None" = None) -> dict[str, dict[str, type]]:
    """ Read <provider>.models.ini of every provider in directory (only: of that provider): {provider: {model name:
    class}}; provider_settings, when given, gets the settings of [provider] of each file read. A missing or unreadable
    file gives no models; a provider whose API is not known (no [provider] api =) neither. """
    result: dict[str, dict[str, type]] = {}
    providers: list[str] = [only] if only is not None else provider_files(directory)
    for provider in providers:
        path = os.path.join(directory, provider + const.MODELS_FILE_EXTENSION)
        if not os.path.isfile(path):
            logger.info("No model file %s: no %s models", path, provider)
            continue
        # default_section: configparser's [DEFAULT] would put its keys in every section, [defaults] is merged here
        parser = configparser.ConfigParser(interpolation=None, default_section="configparser default section (not used)",
                                           inline_comment_prefixes=(";",))
        parser.optionxform = str   # type: ignore[assignment,method-assign]  # keep the case of api.<name>
        text: str = ""
        try:
            with open(path, encoding="utf-8") as file:
                text = file.read()
            if file_format(text) <= MODELS_FORMAT:
                parser.read_string(_first_ones_only(text, os.path.basename(path)), source=path)
        except (configparser.Error, OSError) as exc:
            rm.error(logger, "INI-004", f"{path} cannot be read: no model loaded from it ({exc})",
                     "Fix the syntax of the file at the line given above")
            continue
        if file_format(text) > MODELS_FORMAT:
            rm.error(logger, "INI-009", f"{path} is of format {file_format(text)}, newer than this program "
                     f"({MODELS_FORMAT}): no model loaded from it", "Use the newer version of myLocalChat that wrote it")
        else:
            settings = _read_provider_section(provider, parser, os.path.basename(path))
            if not settings["api"]:
                rm.warning(logger, "INI-013", f"{os.path.basename(path)}: the API of the provider {provider} is not "
                           "given: no model loaded from it", f"Write [provider] api = {' | '.join(API_BASE_CLASSES)} "
                           f"in {os.path.basename(path)} (/providers add writes it)")
            else:
                PROVIDER_APIS[provider] = settings["api"]
                if provider_settings is not None:
                    provider_settings[provider] = settings
                result[provider] = _build_classes(provider, parser, os.path.basename(path), settings)
                logger.info("Model file %s: %s models: %s", path, len(result[provider]), list(result[provider]))
    return result


def setting_problem(provider: str, section: str, key: str, written: str) -> str:
    """ why key = written cannot be written in section of the provider's file, "" when it can: the rules of the loader
    (unknown key, identity key in [defaults], secret not written as $NAME, invalid value). An env var not set is no
    problem (it is read when used). """
    name = section.strip().lower()
    result: str = ""
    if name == PROVIDER_SECTION:
        if key not in PROVIDER_SECTION_KEYS:
            result = f"{key}: unknown key of [{PROVIDER_SECTION}] (keys: {', '.join(PROVIDER_SECTION_KEYS)})"
        else:
            try:
                PROVIDER_SECTION_KEYS[key][1](written.strip())
            except ValueError as exc:
                result = f"{key}: invalid value ({written!r}): {exc}"
    elif key == BASE_KEY and name != DEFAULTS_SECTION:
        result = ""
    else:
        settings = _Settings(provider, {key: written}, in_defaults=name == DEFAULTS_SECTION)
        if settings.errors:
            result = settings.errors[0]
        elif settings.unknown:
            closest = difflib.get_close_matches(key, known_keys(provider), n=1)
            result = f"{key}: unknown key" + (f" (did you mean {closest[0]}?)" if closest else "")
    return result


# the keys a discovered Ollama model gets in a section of its own (its values as the server reported them)
FROZEN_KEYS: tuple[str, ...] = ("vision", "reasoning", "reasoning_summary", "completion_api", "max_total_tokens",
                                "default_response_tokens", "max_response_tokens")


def written_value(model_class: type, key: str) -> str:
    """ the value of a common key of a model class, written as the files write it """
    value = getattr(model_class, COMMON_KEYS[key][0])
    if isinstance(value, bool):
        result: str = "true" if value else "false"
    elif value is None:
        result = "None"
    else:
        result = str(value)
    return result
