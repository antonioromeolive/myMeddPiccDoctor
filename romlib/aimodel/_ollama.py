# ------------------------------------------------------------------------------
# File:          _ollama.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
Intermediate base class for all Ollama models, called through the ollama package (Ollama's /api/chat).
Handles: Ollama client calls, server URL configuration, streaming,
and token tracking.

Leaf subclasses only need to set class-level variables:
    _OLLAMA_MODEL_NAME  - e.g. "phi4"
    _FRIENDLY_NAME      - e.g. "Ollama Phi4"
Plus optional capability/token-limit overrides inherited from AIModel.

The Ollama server URL is resolved in priority order (no variable is read by name: only the $NAME of the files):
  1. Per-model _OLLAMA_HOST class var (the endpoint key of the model in its models file)
  2. the endpoint of the [defaults] of the ollama provider's file
  3. OLLAMA_DEFAULT_API_BASE ("http://localhost:11434")

ollama.com as the server (endpoint = https://ollama.com, the key in the $NAME of api_key): it runs the cloud
models without a local Ollama. It lists and calls them without the cloud tag (gpt-oss:120b): in the app they keep the
name the local server gives them (gpt-oss:120b-cloud, kimi-k3:cloud; cloud_names()), so the cloud sections of
ollama.models.ini match on both servers; the name of the server is used only in its requests (_server_model_name()).

Fallback server ([provider] fallback_endpoint of the file, e.g. https://ollama.com): when a server does not answer, the fallback one is
used in its place for the session (resolve_server(), decided once per server): a server back on is used again at the
next start.
"""
import ipaddress
import itertools
import json
import logging
import os
import re
import socket
import sys
import urllib.parse
import uuid
from decimal import Decimal
from typing import Any
import httpx
import ollama
from ..console import rom_messages as rm
from ..console.rom_printing_utils import (printColor, printColorSameLine, ThinkStreamPrinter,
                                          sleep_with_counter_interrupt_with_space)
from ._model import AIModel
from . import _const as const
from . import _ollama_configs as ou
from . import _settings

logger = logging.getLogger(__name__)


class AIModelOllama(AIModel):
    """
    Intermediate base class for all Ollama models.
    Mirrors AIModelAzure but for self-hosted Ollama models via the ollama package.

    Leaf subclasses only set:
        _OLLAMA_MODEL_NAME   = "phi4"
        _FRIENDLY_NAME       = "Ollama Phi4"
    Plus optional capability/pricing/token overrides.
    """

    _OLLAMA_MODEL_NAME: str = ""
    _FRIENDLY_NAME: str = ""
    _OLLAMA_HOST: "str | None" = None      # optional per-model server URL override
    _FALLBACK_SERVER: str = ""             # [provider] fallback_endpoint of its file ("" = no fallback)

    # Class-level cache of the installed models of the ollama provider's server, keys of installed_key() (None = not yet queried)
    _installed_models: "set | None" = None
    # ... of the other servers, set by the endpoint key of a model: server -> keys of installed_key()
    _other_servers: dict[str, set] = {}
    # The models of ollama.com: name in the app, lower case (gpt-oss:120b-cloud) -> name on the server (gpt-oss:120b)
    _cloud_names: dict[str, str] = {}
    # The server used in this session for each server (resolve_server()): itself, or the fallback server
    _server_choice: dict[str, str] = {}
    # The models listed without their weights: cloud models copied under a name without the cloud tag (ollama cp)
    _cloud_copies: set[str] = set()
    # The servers found on this machine or on its private network (is_private_server())
    _private_servers: set[str] = set()

    # The server lists "thinking" among the model's capabilities (None = not yet queried, see _supports_thinking())
    _OLLAMA_THINKING: "bool | None" = None
    # ... and "tools" (None = not yet queried, see _supports_tools())
    _OLLAMA_TOOLS: "bool | None" = None

    # --- Ollama models are self-hosted = free ---
    _PRICE_X_1000_PROMPT_TOKENS: Decimal = Decimal('0.0')
    _PRICE_X_1000_COMPLETION_TOKENS: Decimal = Decimal('0.0')
    _PRICE_X_1000_REASONING_TOKENS: Decimal = Decimal('0.0')

    # --- Default capabilities (overrideable by leaf classes) ---
    _IS_VISION_SUPPORTED: bool = False
    _IS_AUDIO_SUPPORTED: bool = False
    _IS_REASONING_SUPPORTED: bool = False
    _HAS_REASONING_SUMMARY: bool = False
    _IS_STRUCTURED_OUTPUT_SUPPORTED: bool = True
    _IS_CHAT_SUPPORTED: bool = True
    _IS_COMPLETION_SUPPORTED: bool = False
    _IS_RESPONSE_SUPPORTED: bool = False

    # --- Default token limits (overrideable by leaf classes) ---
    _MAX_TOTAL_TOKENS: int = 8192
    _DEFAULT_RESPONSE_TOKENS: int = 2048
    _MAX_RESPONSE_TOKENS: int = 4096

    def __init__(self) -> None:
        if not self.__class__.is_configured():
            model_name = self.__class__._OLLAMA_MODEL_NAME or "(base)"
            raise ValueError(
                f"Ollama model '{model_name}' not available. "
                f"Check that your Ollama server is running and the model is installed. "
                + self.__class__.get_required_variables_as_string()
            )

        super().__init__()

        # --- Provider ---
        self._PROVIDER: str = self.__class__._MODELS_PROVIDER or "ollama"

        # --- Server URL: per-model override > env var > default ---
        self._OLLAMA_API_BASE: str = self.__class__._get_server()

        # --- Model name from leaf class var ---
        self._MODEL_NAME: str = self.__class__._OLLAMA_MODEL_NAME
        self._MODEL_FRIENDLY_NAME: str = self.__class__._FRIENDLY_NAME
        # Registry name is the short name without tag (matches factory key)
        self._REGISTRY_NAME: str = self._MODEL_NAME.split(":")[0].lower()

        # --- Apply model-specific config from ollama_utils ---
        self._apply_model_config()

        # --- Response tokens ---
        self._USERDEFINED_RESPONSE_TOKENS: int = self.__class__._DEFAULT_RESPONSE_TOKENS

        # Ollama-specific parameters
        self._top_k: int | None = None
        self._repeat_penalty: float | None = None

        logger.debug("Initialized Ollama model: %s", self._MODEL_NAME)

    def _apply_model_config(self) -> None:
        """Apply model-specific configuration from ollama_utils config table."""
        model_config = ou.get_ollama_config(self._MODEL_NAME)

        # Only apply config values if the leaf class hasn't already overridden them
        # (i.e. only apply if still at the AIModelOllama default)
        # Write to the class (not instance) so classmethods like get_max_total_tokens() can read them
        if self.__class__._MAX_TOTAL_TOKENS == AIModelOllama._MAX_TOTAL_TOKENS:
            self.__class__._MAX_TOTAL_TOKENS = model_config.get("max_total_tokens", self.__class__._MAX_TOTAL_TOKENS)
        if self.__class__._MAX_RESPONSE_TOKENS == AIModelOllama._MAX_RESPONSE_TOKENS:
            self.__class__._MAX_RESPONSE_TOKENS = model_config.get("max_response_tokens", self.__class__._MAX_RESPONSE_TOKENS)
        if self.__class__._DEFAULT_RESPONSE_TOKENS == AIModelOllama._DEFAULT_RESPONSE_TOKENS:
            self.__class__._DEFAULT_RESPONSE_TOKENS = model_config.get("default_response_tokens", self.__class__._DEFAULT_RESPONSE_TOKENS)
        if self.__class__._IS_VISION_SUPPORTED == AIModelOllama._IS_VISION_SUPPORTED:
            self.__class__._IS_VISION_SUPPORTED = model_config.get("supports_vision", self.__class__._IS_VISION_SUPPORTED)
        if self.__class__._IS_REASONING_SUPPORTED == AIModelOllama._IS_REASONING_SUPPORTED:
            self.__class__._IS_REASONING_SUPPORTED = model_config.get("supports_reasoning", self.__class__._IS_REASONING_SUPPORTED)

        # Ollama keeps only num_ctx tokens of context (sent with every request): cap the context and the response.
        # A cloud model runs on ollama.com, not on this PC: its context is the one of its section, never capped.
        if not AIModelOllama.is_cloud_name(self._MODEL_NAME):
            self.__class__._MAX_TOTAL_TOKENS = min(self.__class__._MAX_TOTAL_TOKENS, const.OLLAMA_MAX_CONTEXT_TOKENS)
        self.__class__._MAX_RESPONSE_TOKENS = min(self.__class__._MAX_RESPONSE_TOKENS, self.__class__._MAX_TOTAL_TOKENS)

        # A discovered model with settings kept in the properties file (format 1): they move to its own section
        self._apply_persisted_token_overrides()

        logger.debug(
            "Applied config for %s: tokens=%s, vision=%s, reasoning=%s",
            self._MODEL_NAME, self._MAX_TOTAL_TOKENS,
            self._IS_VISION_SUPPORTED, self._IS_REASONING_SUPPORTED
        )

    def _apply_persisted_token_overrides(self) -> None:
        """A discovered model, once the models folder is set: given to the program's hook (configure(
        on_discovered_model=)), which may move settings it kept elsewhere to a section of its own in the models file."""
        if self.__class__._IS_DYNAMIC and _settings.models_directory():
            _settings.discovered_model(self)

    @classmethod
    def get_connection_rows(cls) -> list[tuple[str, str, str]]:
        """ the server (its endpoint as written), then the key of ollama.com; names only """
        written = cls._WRITTEN_VALUES.get("endpoint", "")
        if not written:
            endpoint = ("endpoint", "", f"not written: {const.OLLAMA_DEFAULT_API_BASE}")
        elif written.startswith("$") and not written.startswith("$$"):
            state = "set" if os.getenv(written[1:]) else f"not set: {const.OLLAMA_DEFAULT_API_BASE}"
            endpoint = ("endpoint", written, state)
        else:
            endpoint = ("endpoint", written, "")
        result: list[tuple[str, str, str]] = [endpoint] + super().get_connection_rows()
        return result

    def persist_max_total_tokens(self, value: int) -> None:
        """Set this model's max total (context) tokens, in its section of the models file (raises ValueError /
        OSError when it cannot be written)."""
        from . import _files   # pylint: disable=import-outside-toplevel  # _files imports this module
        _files.set_model_tokens(self.__class__, "max_total_tokens", value)

    def persist_max_response_tokens(self, value: int) -> None:
        """Set this model's max response tokens, in its section of the models file (raises ValueError / OSError)."""
        from . import _files   # pylint: disable=import-outside-toplevel  # _files imports this module
        _files.set_model_tokens(self.__class__, "max_response_tokens", value)

    # --- Response parsing helpers ---

    def _get_structured_answer_from_messages(
        self,
        l_chat_memory: list[dict[str, str]],
        output_format: dict,
        oai_streaming_mode: bool = False,
        print_output: bool = True,
        fallback_to_prompt: bool = True,
    ) -> str:
        # COMPLETELY UNTESTED against live Ollama providers.
        return self.get_answer_from_messages(
            l_chat_memory,
            oai_streaming_mode=oai_streaming_mode,
            print_output=print_output,
            output_format=output_format,
        )

    @staticmethod
    def _extract_model_names(list_response) -> list[str]:
        """Extract full model names (e.g. 'phi4:latest') from client.list() response.
        Handles dict, Pydantic model, plain list, and various ollama package versions."""
        # Step 1: get the iterable of model items
        model_list = []
        if isinstance(list_response, dict):
            model_list = list_response.get("models", [])
        elif hasattr(list_response, "models"):
            models_attr = list_response.models
            model_list = models_attr if models_attr else []
        elif isinstance(list_response, (list, tuple)):
            model_list = list_response
        else:
            logger.debug("Ollama: unexpected list() response type: %s, trying iteration", type(list_response))
            try:
                model_list = list(list_response)
            except TypeError:
                logger.debug("Ollama: response is not iterable: %r", list_response)
                return []

        # Step 2: extract name from each item
        names = []
        for m in model_list:
            name = ""
            if isinstance(m, str):
                name = m
            elif isinstance(m, dict):
                name = m.get("name", "") or m.get("model", "")
            else:
                # Object — try 'name' then 'model' (ollama package changed attribute names across versions)
                name = getattr(m, "name", "") or getattr(m, "model", "")
            if name:
                names.append(name)

        if not names and model_list:
            # We got items but couldn't extract names — log the first item for debugging
            first = model_list[0] if model_list else None
            logger.debug("Ollama: got %s model items but extracted 0 names. First item type=%s, repr=%r", len(model_list), type(first), first)

        return names

    # --- Configuration ---

    @classmethod
    def get_required_variables(cls) -> list[str]:
        """the $NAME of its endpoint; with ollama.com as the server also the one of its key"""
        written: str = cls._WRITTEN_VALUES.get("endpoint", "")
        result: list[str] = []
        if written.startswith("$") and not written.startswith("$$"):
            result.append(written[1:])
        if AIModelOllama.is_ollama_com(cls._get_server()) and cls._get_key_variable():
            result.append(cls._get_key_variable())
        return result

    @staticmethod
    def _provider_settings(provider: str) -> dict:
        """ the settings of the models file of an Ollama provider (AIModelIni: "server", "key_variable",
            "fallback_server"...); {} before the files are read """
        from ._factory import AIModelFactory   # pylint: disable=import-outside-toplevel  # it imports this module
        result: dict = AIModelFactory._provider_settings.get(provider, {})
        return result

    @classmethod
    def _get_ollama_api_base(cls) -> str:
        """The server of the ollama provider: the endpoint of the [defaults] of its file, else OLLAMA_DEFAULT_API_BASE;
        or the fallback server used in its place (resolve_server(), its fallback_endpoint), never asked while the
        provider is off. Always strips whitespace to avoid port-parsing errors (e.g. '11434 ')."""
        from ._factory import AIModelFactory   # pylint: disable=import-outside-toplevel  # it imports this module
        settings: dict = AIModelOllama._provider_settings("ollama")
        url: str = (settings.get("server") or const.OLLAMA_DEFAULT_API_BASE).strip()
        if AIModelFactory._ollama_skip:
            result: str = url
        else:
            result = AIModelOllama.resolve_server(url, settings.get("fallback_server", ""))
        return result

    @classmethod
    def _get_server(cls) -> str:
        """The server of the model: its endpoint key (or the fallback server used in its place, resolve_server(); not
        asked while the model is off), else the server of the ollama provider"""
        if not cls._OLLAMA_HOST:
            result: str = cls._get_ollama_api_base()
        elif cls.is_enabled():
            result = AIModelOllama.resolve_server(cls._OLLAMA_HOST.strip(), cls._FALLBACK_SERVER)
        else:
            result = cls._OLLAMA_HOST.strip()
        return result

    @classmethod
    def _get_key_variable(cls) -> str:
        """The env var holding the key of ollama.com: the api_key of the model, else the one of the [defaults] of its
        provider's file (a discovered model); "" = no key"""
        env_var = cls._get_connection_setting("api_key")[0]
        if env_var:
            result: str = env_var
        else:
            result = AIModelOllama._provider_settings(cls._MODELS_PROVIDER or "ollama").get("key_variable", "")
        return result

    @classmethod
    def _has_ollama_server(cls) -> bool:
        """True if an Ollama server URL is available (the ollama provider's endpoint or the default)."""
        api_base = cls._get_ollama_api_base()
        return bool(api_base and api_base.strip())

    @staticmethod
    def resolve_server(server: str, fallback_server: str = "") -> str:
        """The server used for server in this session: itself, or the fallback server (fallback_server: the value of
        the [provider] fallback_endpoint of its file) when one is set and server does not answer within
        OLLAMA_CHECK_TIMEOUT_SECS (reported once). Decided once per server and session: a server back on is used again
        at the next start. Without a fallback nothing is checked."""
        if server not in AIModelOllama._server_choice:
            fallback: str = (fallback_server or "").strip()
            choice: str = server
            if fallback and fallback != server:
                try:
                    AIModelOllama.make_client(server, timeout=const.OLLAMA_CHECK_TIMEOUT_SECS).list()
                except Exception as e:
                    choice = fallback
                    rm.warning(logger, "OL-015", f"The Ollama server does not answer ({e}): the fallback server "
                               "(fallback_endpoint of the models file) is used for this session (on ollama.com the "
                               "models are billed)", "Start the Ollama server (the endpoint of the models file), then "
                               "restart the program to use it again")
                    printColor(f"Ollama server: {server} -> {fallback}", "cyan")   # on screen only: no endpoint in the log
            AIModelOllama._server_choice[server] = choice
        result: str = AIModelOllama._server_choice[server]
        return result

    @staticmethod
    def server_answers(server: str, key_variable: str = "") -> bool:
        """True when the Ollama server lists its models within OLLAMA_CHECK_TIMEOUT_SECS. Nothing is reported"""
        result: bool = True
        try:
            AIModelOllama.make_client(server, key_variable, timeout=const.OLLAMA_CHECK_TIMEOUT_SECS).list()
        except Exception as e:
            logger.debug("The Ollama server does not answer: %s", type(e).__name__)
            result = False
        return result

    @staticmethod
    def forget_servers() -> None:
        """Forget what the Ollama servers answered (their models, the fallback server in use): asked again at the next use"""
        AIModelOllama._installed_models = None
        AIModelOllama._other_servers.clear()
        AIModelOllama._server_choice.clear()
        AIModelOllama._cloud_copies.clear()
        AIModelOllama._private_servers.clear()

    @staticmethod
    def fallback_in_use() -> bool:
        """True when a server did not answer and the fallback server is used in its place in this session"""
        result: bool = False
        for server, choice in AIModelOllama._server_choice.items():
            result = result or choice != server
        return result

    @staticmethod
    def is_ollama_com(server: str) -> bool:
        """True when the server is ollama.com: the cloud models without a local Ollama"""
        parsed = urllib.parse.urlparse(server if "://" in server else "//" + server)
        host: str = (parsed.hostname or "").lower()
        result: bool = host == const.OLLAMA_CLOUD_HOST or host.endswith("." + const.OLLAMA_CLOUD_HOST)
        return result

    @staticmethod
    def is_private_server(server: str) -> bool:
        """True when every address of the server is of this machine or of a private network. A server whose name is not
        found: False"""
        if server not in AIModelOllama._private_servers:
            parsed = urllib.parse.urlparse(server if "://" in server else "//" + server)
            addresses: list[str] = []
            try:
                if parsed.hostname:
                    for found in socket.getaddrinfo(parsed.hostname, None):
                        addresses.append(str(found[4][0]).partition("%")[0])
            except (OSError, UnicodeError) as e:
                logger.debug("The name of the Ollama server is not found: %s", type(e).__name__)
            private: bool = bool(addresses)
            for address in addresses:
                private = private and not ipaddress.ip_address(address).is_global
            if private:
                AIModelOllama._private_servers.add(server)
        result: bool = server in AIModelOllama._private_servers
        return result

    @staticmethod
    def remember_cloud_copies(list_response: Any) -> None:
        """Keep the names of the models listed without their weights (OLLAMA_MIN_LOCAL_BYTES): the cloud models, also
        when copied under a name without the cloud tag"""
        for listed in getattr(list_response, "models", None) or []:
            size: Any = getattr(listed, "size", None)
            if isinstance(size, int) and size < const.OLLAMA_MIN_LOCAL_BYTES:
                for name in AIModelOllama._extract_model_names([listed]):
                    AIModelOllama._cloud_copies.add(name.lower())

    @classmethod
    def is_local(cls) -> bool:
        """The model runs on a server of this machine or of its private network: not a cloud model (its tag, or no
        weights on the server), nor a server or a fallback server elsewhere (ollama.com)"""
        name: str = cls._OLLAMA_MODEL_NAME.lower()
        server: str = cls._get_server() if cls.is_enabled() else ""
        result: bool = False
        if name and server and not AIModelOllama.is_cloud_name(name) and AIModelOllama.is_private_server(server):
            AIModelOllama.query_installed_models(server=server, key_variable=cls._get_key_variable())   # its list is read
            full_name: str = name if ":" in name else f"{name}:latest"
            result = full_name not in AIModelOllama._cloud_copies
        return result

    @staticmethod
    def make_client(server: str, key_variable: str = "", **kwargs: Any) -> Any:
        """An ollama client for the server. The key of ollama.com (the env var key_variable, "" = none) is sent only
        there: the ollama package sends OLLAMA_API_KEY to any server by itself, its header is removed when no key is
        sent."""
        key: str = os.getenv(key_variable, "") if key_variable and AIModelOllama.is_ollama_com(server) else ""
        headers = {"Authorization": f"Bearer {key}"} if key else None
        result = ollama.Client(host=server, headers=headers, **kwargs)
        http_client = getattr(result, "_client", None)   # the httpx client inside the ollama client
        if not key and http_client is not None:
            http_client.headers.pop("authorization", None)
        return result

    @staticmethod
    def cloud_names(listed: list[str]) -> dict[str, str]:
        """The models listed by ollama.com under the name the local server gives them: name -> name:cloud,
        name:tag -> name:tag-cloud; also name:cloud for a model listed with one tag only (deepseek-v4-pro:0813),
        the name of its section. Returns {name in the app: name on ollama.com}."""
        result: dict[str, str] = {}
        tags: dict[str, list[str]] = {}   # model -> its listed names
        for name in listed:
            model, _, tag = name.partition(":")
            if tag:
                result[f"{model}:{tag}-cloud"] = name
            else:
                result[f"{model}:cloud"] = name
            tags.setdefault(model, []).append(name)
        for model, names in tags.items():
            if len(names) == 1 and f"{model}:cloud" not in result:
                result[f"{model}:cloud"] = names[0]
        return result

    @staticmethod
    def app_names(listed: list[str], server: str) -> dict[str, str]:
        """The models listed by a server under their name in the app: {name in the app: listed name}. The same
        names, except on ollama.com (cloud_names(), kept in _cloud_names for the requests)."""
        result: dict[str, str] = {}
        if AIModelOllama.is_ollama_com(server):
            result = AIModelOllama.cloud_names(listed)
            for app_name, server_name in result.items():
                AIModelOllama._cloud_names[app_name.lower()] = server_name
        else:
            for name in listed:
                result[name] = name
        return result

    @classmethod
    def query_installed_models(cls, force_refresh: bool = False, server: "str | None" = None,
                               key_variable: str = "") -> set:
        """Query an Ollama server (default: the ollama provider's) for its models: keys of installed_key() of their names in
        the app (app_names()). Results are cached on AIModelOllama (shared across all subclasses), one set per server."""
        main_server: str = cls._get_ollama_api_base()
        server = server or main_server
        # Always check/store on the base class so ALL subclasses share one cache
        if server == main_server:
            installed = AIModelOllama._installed_models
        else:
            installed = AIModelOllama._other_servers.get(server)

        if installed is None or force_refresh:
            installed = set()
            # Respect the skip flag of the ollama provider (off): its main server is never asked
            from ._factory import AIModelFactory   # pylint: disable=import-outside-toplevel  # it imports this module
            if server and not (AIModelFactory._ollama_skip and server == main_server):
                try:
                    listed = AIModelOllama.make_client(server, key_variable).list()
                    logger.debug("Ollama client.list() returned type=%s", type(listed).__name__)
                    AIModelOllama.remember_cloud_copies(listed)
                    for full_name in AIModelOllama.app_names(AIModelOllama._extract_model_names(listed), server):
                        installed.add(AIModelOllama.installed_key(full_name))
                    logger.debug("Ollama installed models: %s", installed)
                except Exception as e:
                    rm.warning(logger, "OL-002", f"Cannot reach the Ollama server: its models are not available ({e})",
                               "Start Ollama, or fix the endpoint of the models file (/show env)")
                    printColor(f"Ollama server: {server}", "cyan")   # on screen only: no endpoint in the log
            if server == main_server:
                AIModelOllama._installed_models = installed
            else:
                AIModelOllama._other_servers[server] = installed

        return installed

    @classmethod
    def is_configured(cls) -> bool:
        """
        An Ollama model is configured if:
        1. A server URL is available (its endpoint, the ollama provider's or the default)
        2. For leaf classes: the model is installed on that server (on ollama.com: listed there, and its key is set)
        For the base class (no _OLLAMA_MODEL_NAME): just check server availability.
        """
        server: str = cls._get_server() if cls.is_enabled() else ""
        if not server:                      # off in the models file (the model or the provider): no server asked
            result: bool = False
        elif cls._OLLAMA_MODEL_NAME and AIModelOllama.is_ollama_com(server) and \
             not (cls._get_key_variable() and os.getenv(cls._get_key_variable())):
            result = False
        elif not cls._OLLAMA_MODEL_NAME:
            result = True
        else:
            # uses the shared base-class cache
            installed = AIModelOllama.query_installed_models(server=server, key_variable=cls._get_key_variable())
            result = AIModelOllama.installed_key(cls._OLLAMA_MODEL_NAME) in installed
        return result

    @classmethod
    def get_api_model_id(cls) -> str:
        """ the model name without the tag naming where it runs: gpt-oss:120b-cloud -> gpt-oss:120b,
            deepseek-v4-pro:cloud and deepseek-v4-pro:latest -> deepseek-v4-pro """
        name, _, tag = cls._OLLAMA_MODEL_NAME.partition(":")
        if tag.endswith("-cloud"):
            tag = tag[:-len("-cloud")]
        elif tag in ("cloud", "latest"):
            tag = ""
        result: str = f"{name}:{tag}" if tag else name
        return result

    @staticmethod
    def is_cloud_name(model_name: str) -> bool:
        """True for an Ollama cloud model: its tag ends with 'cloud' (gemma4:cloud, gpt-oss:120b-cloud)."""
        result = model_name.lower().partition(":")[2].endswith("cloud")
        return result

    @staticmethod
    def installed_key(model_name: str) -> str:
        """Key of a model in the installed models cache: the full name of a cloud model (a local model of the same
        family is another model), the name without tag of a local one."""
        if AIModelOllama.is_cloud_name(model_name):
            result = model_name.lower()
        else:
            result = model_name.split(":")[0].lower()
        return result

    def get_ollama_api_base(self) -> str:
        return self._OLLAMA_API_BASE

    def _make_client(self, **kwargs: Any) -> Any:
        """an ollama client for the server of the model, with its key on ollama.com"""
        result = AIModelOllama.make_client(self._OLLAMA_API_BASE, self.__class__._get_key_variable(), **kwargs)
        return result

    def _server_model_name(self) -> str:
        """The name of the model on its server: on ollama.com without the cloud tag (cloud_names(); gpt-oss:120b-cloud
        -> gpt-oss:120b, kimi-k3:cloud -> kimi-k3), the name in the app on the others"""
        result: str = self._MODEL_NAME
        if AIModelOllama.is_ollama_com(self._OLLAMA_API_BASE):
            model, _, tag = result.partition(":")
            if tag.lower() == "cloud":
                without_tag = model
            elif tag.lower().endswith("-cloud"):
                without_tag = f"{model}:{tag[:-len('-cloud')]}"
            else:
                without_tag = result
            result = AIModelOllama._cloud_names.get(result.lower(), without_tag)
        return result

    # --- Thinking (reasoning effort) ---

    @classmethod
    def get_min_reasoning_effort(cls) -> str:
        # "none" turns thinking off; gpt-oss always thinks (it rejects "none" and ignores false)
        return const.LOW_REASONING_EFFORT if cls._OLLAMA_MODEL_NAME.startswith("gpt-oss") else const.NONE_REASONING_EFFORT

    def _read_capabilities(self) -> None:
        """Ask the server the capabilities of this model, once per model: "thinking" (_OLLAMA_THINKING) and "tools"
        (_OLLAMA_TOOLS). When they cannot be read they stay None (reported), asked again at the next request."""
        try:
            info = self._make_client().show(self._server_model_name())
            caps = info.get("capabilities") if isinstance(info, dict) else getattr(info, "capabilities", None)
            self.__class__._OLLAMA_THINKING = "thinking" in (caps or [])
            self.__class__._OLLAMA_TOOLS = "tools" in (caps or [])
        except Exception as e:
            rm.warning(logger, "OL-003", f"Cannot read the capabilities of {self._model_label()}: thinking and tools "
                       f"stay off for this request ({e})", "Check that the Ollama server is running")

    def _supports_thinking(self) -> bool:
        """True if the server lists "thinking" among this model's capabilities (asked once per model).
        Only these models accept the think flag: the others fail with 'does not support thinking'."""
        if self.__class__._OLLAMA_THINKING is None:
            self._read_capabilities()
        result: bool = bool(self.__class__._OLLAMA_THINKING)
        return result

    def _supports_tools(self) -> bool:
        """True if the server lists "tools" among this model's capabilities (asked once per model): the others
        fail with 'does not support tools'."""
        if self.__class__._OLLAMA_TOOLS is None:
            self._read_capabilities()
        result: bool = bool(self.__class__._OLLAMA_TOOLS)
        return result

    def is_tool_use_supported(self) -> bool:
        """For Ollama the server tells: "tools" among the capabilities of the model (tool_use of the models file is
        not read)"""
        result: bool = self._supports_tools()
        return result

    def _tool_definitions(self) -> list[dict[str, Any]]:
        """the offered tools as Ollama's /api/chat takes them (the OpenAI function format)"""
        result: list[dict[str, Any]] = []
        for tool in self._offered_tools:
            result.append({"type": "function", "function": {"name": tool["name"], "description": tool["description"],
                                                             "parameters": tool["parameters"]}})
        return result

    def _collect_tool_calls(self, tool_calls: Any) -> None:
        """the tool calls of an answer into _last_tool_calls: Ollama gives no id (one is made) and the arguments as
        a dict (kept as JSON text)"""
        for tool_call in tool_calls or []:
            function = getattr(tool_call, "function", None)
            if function is not None:
                self._last_tool_calls.append({"id": f"call_{uuid.uuid4().hex[:12]}", "name": function.name,
                                              "arguments": json.dumps(dict(function.arguments or {}))})

    # --- Ollama-specific API parameters ---

    def get_top_k(self) -> int | None:
        return self._top_k

    def set_top_k(self, value: int | None) -> bool:
        if value is not None and value < 1:
            rm.warning(logger, "OL-004", f"Invalid top_k {value}: {self._top_k} kept",
                       "Use an integer of 1 or more (/parameters set top_k=...)", screen=False)
            return False
        self._top_k = value
        return True

    def set_repeat_penalty(self, value: float | None) -> bool:
        if value is not None and value <= 0.0:
            rm.warning(logger, "OL-005", f"Invalid repeat_penalty {value}: {self._repeat_penalty} kept",
                       "Use a number above 0 (/parameters set repeat_penalty=...)", screen=False)
            return False
        self._repeat_penalty = value
        return True

    # --- Parameter list (extends base) ---

    def get_parameter_list(self) -> list[dict]:
        params = super().get_parameter_list()
        params.extend([
            {"name": "top_k",           "type": "int",   "value": self._top_k},
            {"name": "repeat_penalty",  "type": "float", "value": self._repeat_penalty},
        ])
        return params

    def get_default_parameter_list(self) -> list[dict]:
        params = super().get_default_parameter_list()
        params.extend([
            {"name": "top_k",          "type": "int",   "value": None},
            {"name": "repeat_penalty", "type": "float", "value": None},
        ])
        return params

    def _apply_parameter(self, parameter_name: str, parameter_type: str, parameter_value) -> bool:
        if parameter_name == "top_k":
            return self.set_top_k(int(parameter_value) if parameter_value is not None else None)
        elif parameter_name == "repeat_penalty":
            return self.set_repeat_penalty(float(parameter_value) if parameter_value is not None else None)
        else:
            return super()._apply_parameter(parameter_name, parameter_type, parameter_value)

    # --- The main API call method ---

    @staticmethod
    def _to_ollama_messages(l_chat_memory: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Convert OpenAI-style messages to Ollama's: content = the text parts joined, images = their base64 data
        (a data: URL without its prefix). Other parts (files) are not sent: Ollama has no field for them."""
        messages = []
        tool_names: dict[str, str] = {}   #call id -> tool name: Ollama names the tool of a result, not its call
        for msg in l_chat_memory:
            content = msg.get("content")
            ollama_msg: dict[str, Any] = {"role": msg.get("role")}
            if msg.get("tool_calls"):
                ollama_msg["content"] = ""
                ollama_msg["tool_calls"] = []
                for call in msg["tool_calls"]:
                    tool_names[call["id"]] = call["function"]["name"]
                    ollama_msg["tool_calls"].append({"function": {"name": call["function"]["name"],
                                                                  "arguments": json.loads(call["function"]["arguments"] or "{}")}})
            elif msg.get("role") == const.ROLE_TOOL:
                ollama_msg["content"] = content or ""
                ollama_msg["tool_name"] = tool_names.get(msg.get("tool_call_id", ""), "")
            elif isinstance(content, list):
                ollama_msg["content"] = "".join(part.get("text") or "" for part in content)
                images = [part["image_url"]["url"].split("base64,", 1)[-1]
                          for part in content if part.get("type") == const.AIC_TYPE_IMAGE_URL]
                if images:
                    ollama_msg["images"] = images
            else:
                ollama_msg["content"] = content or ""
            messages.append(ollama_msg)
        # A final assistant turn would be continued by Ollama instead of answered
        if messages and messages[-1].get("role") == "assistant":
            messages.append({"role": "user", "content": ""})
            logger.debug("Added an empty user turn for a trailing assistant message")
        return messages

    def _get_think(self) -> "bool | str | None":
        """Ollama's think flag for the reasoning effort; None (not sent) for the models that cannot think,
        which fail with 'does not support thinking'. gpt-oss takes the level, the others on/off."""
        if not self._supports_thinking():
            return None
        effort = self.get_reasoning_effort()
        if self._MODEL_NAME.startswith("gpt-oss"):
            return effort
        return effort != const.NONE_REASONING_EFFORT

    def get_answer_from_messages(
        self,
        l_chat_memory: list[dict[str, Any]],
        oai_streaming_mode: bool = False,
        print_output: bool = True,
        output_format: dict | None = None
    ) -> str:
        """
        Get answer from Ollama model through the ollama package (Ollama's /api/chat).
        Returns AITALKER_NOANSWER_STRING if no answer received.
        print_output controls answer display only in non-streaming mode.
        Streaming always displays text as it arrives. Logging and diagnostics are unaffected.
        """
        self._reset_last_call_state()
        logger.debug("Querying Ollama model '%s'...", self._MODEL_NAME)

        answer = const.NO_ANSWER_STRING

        props = _settings.properties()
        timeout_secs = props.getPropertyInt("GLOBAL", "ollama_api_timeout_secs", const.OLLAMA_API_TIMEOUT_SECS) if props else const.OLLAMA_API_TIMEOUT_SECS

        max_retries, g_delay, backoff_factor = self._retry_settings(props)

        options: dict[str, Any] = {
            "num_predict": self.get_user_defined_response_tokens(),
            "temperature": self.get_temperature(),
            "top_p": self.get_top_p(),
            # the context Ollama keeps: the same the app counts on (else Ollama uses its own default)
            "num_ctx": self.get_max_total_tokens(),
        }

        stop_sequences = self.get_stop()
        if stop_sequences and stop_sequences != "None":
            options["stop"] = [stop_sequences]

        if self._top_k is not None:
            options["top_k"] = self._top_k

        if self._repeat_penalty is not None:
            options["repeat_penalty"] = self._repeat_penalty

        # the API parameters (INI file, then custom): Ollama model options, they replace an option with the same name
        api_params = self.get_api_params()
        if api_params:
            replaced = sorted(set(api_params) & set(options))
            if replaced:
                logger.debug("api. parameters replace %s", replaced)
            options.update(api_params)

        request: dict[str, Any] = {
            "model": self._server_model_name(),
            "messages": self._to_ollama_messages(l_chat_memory),
            "options": options,
            "stream": oai_streaming_mode,
            "think": self._get_think(),
        }
        if self._offered_tools:
            request["tools"] = self._tool_definitions()

        if output_format is not None:
            # COMPLETELY UNTESTED against live Ollama providers.
            request["format"] = self.output_format_to_ollama_format(output_format)

        logger.debug(
            "Ollama params: model=%s, num_predict=%s, temperature=%s, top_p=%s, think=%s",
            request['model'], options['num_predict'],
            options['temperature'], options['top_p'], request['think']
        )

        client = self._make_client(timeout=timeout_secs)
        current_retry: int = 0

        while current_retry < max_retries:
            try:
                current_retry += 1

                response = client.chat(**request)

                if not oai_streaming_mode:
                    answer = self._process_non_streaming_response(response, print_output)
                else:
                    # the request is sent when the first chunk is read: read it here, so its errors are retried
                    first_chunk = next(response, None)
                    chunks = itertools.chain([first_chunk] if first_chunk is not None else [], response)
                    answer = self._process_streaming_response(chunks, print_output)

                sys.stdout.flush()

                if answer and answer != const.NO_ANSWER_STRING:
                    self._last_error_message = ""
                return answer

            # --- Transient errors: retry with backoff ---

            except httpx.TimeoutException as e:
                self._last_error_message = str(e)
                if current_retry < max_retries:
                    self._report_retry("Timeout", current_retry, max_retries, g_delay, str(e))
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "OL-006", f"No answer from {self._model_label()}: the request timed out "
                             f"(attempts: {current_retry}) ({e})",
                             "Retry with /submit (a large model may need minutes to load), or raise "
                             "ollama_api_timeout_secs in the [GLOBAL] section of the properties file")
                continue

            # ollama raises ConnectionError when the server cannot be reached; httpx errors once connected
            except (ConnectionError, httpx.TransportError) as e:
                self._last_error_message = str(e)
                if current_retry < max_retries:
                    self._report_retry("Connection error", current_retry, max_retries, g_delay, str(e))
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "OL-007", f"Cannot reach the Ollama server of {self._model_label()} ({e})",
                             "Start Ollama, or fix the endpoint of the models file (/show env), then /submit")
                continue

            except ollama.ResponseError as e:
                self._last_error_message = str(e)

                if e.status_code == 429:
                    if current_retry < max_retries:
                        self._report_retry("Rate limit", current_retry, max_retries, g_delay, str(e))
                        sleep_with_counter_interrupt_with_space(g_delay)
                        g_delay *= backoff_factor
                        printColor("Retrying...", "blue")
                    else:
                        rm.error(logger, "OL-008", f"Rate limit of {self._model_label()} reached (attempts: "
                                 f"{current_retry}) ({e})", "Wait a minute and /submit, or choose another model with /model")
                    continue

                if e.status_code >= 500:
                    server_error_delay: int = 5  # fixed short delay — exponential backoff is pointless for server-side errors
                    if current_retry < max_retries:
                        self._report_retry("Server error", current_retry, max_retries, server_error_delay, str(e))
                        sleep_with_counter_interrupt_with_space(server_error_delay)
                        printColor("Retrying...", "blue")
                    else:
                        rm.error(logger, "OL-009", f"The Ollama server failed (attempts: {current_retry}) for "
                                 f"{self._model_label()} ({e})",
                                 "Retry with /submit (the model may not fit in memory), or choose another model with /model")
                    continue

                # --- Non-retryable errors (bad request, unknown model, no access): bail immediately ---
                if "does not support chat" in str(e):
                    action = "Choose a chat model with /model (this one is an embedding model)"
                elif e.status_code in (401, 403) and AIModelOllama.is_ollama_com(self._OLLAMA_API_BASE):
                    action = f"Set {self.__class__._get_key_variable()} to your ollama.com API key (/show env)"
                elif e.status_code == 404:
                    action = f"Install it with: ollama pull {self._MODEL_NAME}, or choose another model with /model"
                else:
                    action = "Check the model parameters (/show parameters), or choose another model with /model"
                rm.error(logger, "OL-010", f"{self._model_label()} refused the request ({e})", action)
                break

            # --- Catch-all: no retry ---

            except Exception as e:
                error_msg = f"Error calling Ollama model '{self._MODEL_NAME}': {e}"
                self._last_error_message = error_msg
                rm.error(logger, "OL-011", f"Unexpected error calling {self._model_label()}: {type(e).__name__}: {e}",
                         "Retry with /submit; if it repeats, report it with the log file", exc=e)
                break

        # every failed attempt has been reported; no attempt at all only with MAX_CHAT_RETRY < 1
        if current_retry == 0:
            self._last_error_message = f"MAX_CHAT_RETRY is {max_retries}"
            rm.error(logger, "OL-014", f"No request sent to {self._model_label()}: MAX_CHAT_RETRY is {max_retries}",
                     "Set MAX_CHAT_RETRY to 1 or more in the [Global] section of the properties file")

        return answer

    @staticmethod
    def _extract_thinking_from_content(content: str) -> tuple[str, str]:
        """Extract <think>...</think> blocks from content.
        Handles cases where the opening <think> tag may be missing.
        Returns (thinking_text, clean_content) where clean_content has think blocks removed."""
        if not content:
            return "", content

        # 1. Standard case: <think>...</think>
        thinking_parts = re.findall(r'<think>(.*?)</think>', content, re.DOTALL)
        if thinking_parts:
            thinking_text = "\n".join(part.strip() for part in thinking_parts if part.strip())
            clean_content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()
            return thinking_text, clean_content

        # 2. Missing opening <think>: content starts with reasoning and ends with </think>
        if '</think>' in content:
            parts = content.split('</think>', 1)
            thinking_text = parts[0].strip()
            clean_content = parts[1].strip() if len(parts) > 1 else ""
            if thinking_text:
                return thinking_text, clean_content

        return "", content

    def _extract_reasoning(self, response, answer: str) -> str:
        """Extract reasoning/thinking from response.
        Checks Ollama's thinking field first, then falls back to <think> tags.
        Sets _last_reasoning_summary and returns cleaned answer."""
        self._last_reasoning_summary = None

        # 1. Check Ollama's thinking field
        reasoning = getattr(response.message, 'thinking', None)
        if reasoning and reasoning.strip():
            self._last_reasoning_summary = reasoning.strip()
            # Still strip any <think> tags that may remain in the content
            _, clean_answer = self._extract_thinking_from_content(answer)
            return clean_answer if clean_answer else answer

        # 2. Fall back to <think>...</think> tags in content
        thinking_text, clean_answer = self._extract_thinking_from_content(answer)
        if thinking_text:
            self._last_reasoning_summary = thinking_text
            return clean_answer

        return answer

    def _process_non_streaming_response(self, response, print_output: bool = True) -> str:
        """Process non-streaming response from Ollama."""
        if not response or not getattr(response, 'message', None):
            self._last_error_message = "empty or invalid response"
            rm.error(logger, "OL-012", f"Empty or invalid answer from {self._model_label()}",
                     "Retry with /submit, or choose another model with /model")
            return const.NO_ANSWER_STRING

        answer = response.message.content or const.NO_ANSWER_STRING
        self._collect_tool_calls(getattr(response.message, "tool_calls", None))

        # Always try to extract reasoning/thinking content
        # (Ollama models may produce <think> tags even if not pre-classified as reasoning)
        answer = self._extract_reasoning(response, answer)
        if self._last_reasoning_summary:
            self.__class__._HAS_REASONING_SUMMARY = True

        self._last_call_prompt_tokens = getattr(response, 'prompt_eval_count', None) or 0
        self._last_call_response_tokens = getattr(response, 'eval_count', None) or 0
        self._last_call_total_tokens = self._last_call_prompt_tokens + self._last_call_response_tokens

        # Update cumulative counters
        self._add_call_to_totals()

        # Display the response on screen (matching Azure behavior); a request for tools is no answer to show
        if print_output and not (self._last_tool_calls and answer == const.NO_ANSWER_STRING):
            if self._last_reasoning_summary and len(self._last_reasoning_summary.strip()) > 0:
                printColor(f"Reasoning: {self._last_reasoning_summary.strip()}", "gray")
            printColorSameLine(f"{self.__class__.__name__}:", "cyan")
            printColor(answer, "green")

        return answer

    def _process_streaming_response(self, response, print_output: bool = True) -> str:
        """Process streaming response from Ollama."""
        collected_chunks = []
        printColorSameLine(f"{self.__class__.__name__}:", "cyan")
        stream_printer = ThinkStreamPrinter()
        # Ollama streams the thinking in message.thinking, without <think> tags:
        # put it back between <think> tags, so it is printed and extracted like the tags some models write
        thinking = False
        last_chunk = None       # the last one (done) holds the counts of the call

        try:
            for chunk in response:
                last_chunk = chunk
                message = getattr(chunk, 'message', None)
                if message:
                    self._collect_tool_calls(getattr(message, 'tool_calls', None))
                    content = getattr(message, 'content', None)
                    reasoning = getattr(message, 'thinking', None)
                    text = ""
                    if reasoning:
                        text = reasoning if thinking else "<think>" + reasoning
                        thinking = True
                    if content:
                        if thinking:
                            text += "</think>"
                            thinking = False
                        text += content
                    if text:
                        stream_printer.write(text)
                        collected_chunks.append(text)
        except Exception as e:
            rm.error(logger, "OL-013", f"The answer of {self._model_label()} stopped before the end: "
                     f"{type(e).__name__}: {e}", "Send the request again with /submit", exc=e)
        if thinking:
            stream_printer.write("</think>")
            collected_chunks.append("</think>")
        stream_printer.flush()

        print()  # Newline after streaming ends
        answer = "".join(collected_chunks)

        # Always try to extract reasoning/thinking from assembled streaming content
        # (Ollama models may produce <think> tags even if not pre-classified as reasoning)
        if answer:
            thinking_text, clean_answer = self._extract_thinking_from_content(answer)
            if thinking_text:
                self._last_reasoning_summary = thinking_text
                self.__class__._HAS_REASONING_SUMMARY = True
                answer = clean_answer
            else:
                self._last_reasoning_summary = None

        # the counts of the last chunk, as in a call not streamed (0 when the stream stopped before its end)
        self._last_call_prompt_tokens = (getattr(last_chunk, 'prompt_eval_count', None) or 0) if last_chunk is not None else 0
        self._last_call_response_tokens = (getattr(last_chunk, 'eval_count', None) or 0) if last_chunk is not None else 0
        self._last_call_total_tokens = self._last_call_prompt_tokens + self._last_call_response_tokens
        self._add_call_to_totals()

        return answer if answer else const.NO_ANSWER_STRING

    # --- Utility ---

# Example usage:
if __name__ == '__main__':
    print("AIModelOllama.py - intermediate base class for all Ollama models.")
    print(f"Required variables: {AIModelOllama.get_required_variables()}")
    print(f"Is configured: {AIModelOllama.is_configured()}")
