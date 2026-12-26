# ------------------------------------------------------------------------------
# File:          _factory.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
Factory class to create instances of AIModel subclasses based on model name and provider.
"""
import re
import threading
from decimal import Decimal
import logging

from ..console.rom_printing_utils import printColor
from ..console import rom_messages as rm
from ..console.rom_exceptions import ModelNotSupported
from ..console.rom_exceptions import ProviderNotSupported
from ..console.rom_exceptions import ModelNotConfigured
from . import _const as const
from . import _ini
from . import _settings
from ._model import AIModel
from ._fake import (AIModelFakeUnconfigured, AIModelFake, AIModelFakeNotWorking, AIModelFakeStreaming,
                    AIModelFakeReasoning, AIModelFakeTools, AIModelFakeMcp, AIModelFakeSmall)

logger = logging.getLogger(__name__)


# Factory with a nested registry and additional methods.
class AIModelFactory:

    # Nested registry mapping providers to their supported AI models.
    _registry = {
        "azure": {},          # azure, ollama, claude, claude-azure: the models of the INI files (load_model_files())
        "ollama": {},         # and the discovered Ollama models. The order of the providers is the fallback order
        "claude": {},         # of get_default_provider_and_model()
        "claude-azure": {},
        "fake": {
            "fake": AIModelFake,
            "fakeunconfigured": AIModelFakeUnconfigured,
            "fakenotworking": AIModelFakeNotWorking,
            "fakestreaming": AIModelFakeStreaming,
            "fakereasoning": AIModelFakeReasoning,
            "faketools": AIModelFakeTools,
            "fakemcp": AIModelFakeMcp,
            "fake_small": AIModelFakeSmall
        }
    }

    _ollama_discovered: bool = False
    _ollama_skip: bool = False
    _model_files_loaded: bool = False
    _provider_settings: dict = {}             # [provider] of each models file read: {provider: {"enabled": bool}}
    _instances_discovered: dict = {}          # the Ollama providers other than ollama: {provider: discovered}
    # one discovery at a time: the window's thread (Settings) and the CLI thread may both ask for a provider not
    # discovered yet; the second one waits, then finds it discovered (RLock: a discovery may read the registry again)
    _discovery_lock = threading.RLock()

    @staticmethod
    def model_sort_key(name: str) -> list:
        """ the key of a model list shown to the user: by name ignoring case, the numbers by value (gpt-5 before gpt-10,
            qwen3.5 before qwen3.10). re.split() gives text and numbers in turn, so two keys compare text with text """
        result: list = []
        for index, part in enumerate(re.split(r"(\d+)", name.lower())):
            result.append(int(part) if index % 2 else part)
        return result

    # --- Models defined in INI files (_ini.py) ---

    @classmethod
    def load_model_files(cls) -> None:
        """
        Register the models of the INI files of _settings.models_directory() (set by
        rom_util.ensure_home_directory(); None = only the fake models), once the folder is set. Called before every
        use of the registry.
        """
        directory = _settings.models_directory()
        if cls._model_files_loaded or not directory:   # no folder yet: loaded at the first use after it is set
            return
        cls._model_files_loaded = True
        for provider, models in _ini.load_model_files(directory, cls._provider_settings).items():
            cls._registry.setdefault(provider, {}).update(models)
        if not cls.is_provider_enabled("ollama"):
            cls.skip_ollama_discovery()

    @classmethod
    def is_provider_enabled(cls, provider: str) -> bool:
        """ enabled of [provider] in the models file of the provider (no [provider]: on; no file: on, except Ollama,
            off as OLLAMA_CHECK was by default: its server is never asked without a file saying so) """
        cls.load_model_files()
        no_file: bool = provider.lower() != "ollama"
        result: bool = bool(cls._provider_settings.get(provider.lower(), {}).get("enabled", no_file))
        return result

    @classmethod
    def pricing_source(cls, provider: str) -> "tuple[str, str]":
        """ (pricing_url, pricing_date) of [provider] in the models file of the provider: where its prices come from
            and when they were checked ("" = not written) """
        cls.load_model_files()
        settings: dict = cls._provider_settings.get(provider.lower(), {})
        result: tuple[str, str] = (settings.get("pricing_url", ""), settings.get("pricing_date", ""))
        return result

    @classmethod
    def price_rows(cls, provider: str) -> "list[dict]":
        """ the prices of the models of a provider, as in its models file (USD per 1,000 tokens), sorted like /models:
            Help › Model pricing. configured = usable now; the prices at peak hours whatever the time, the off-peak
            ones apart (off_peak: None = written none, else each one or None, outside peak_hours) """
        configured: list[str] = cls.configured_model_list(provider)
        result: list[dict] = []
        for name in sorted(cls.supported_models_list(provider), key=cls.model_sort_key):
            model_class = cls._registry[provider.lower()][name]
            off_peak: "dict | None" = None
            if model_class._PEAK_HOURS_UTC:
                prices = {"prompt": model_class._OFF_PEAK_PRICE_X_1000_PROMPT_TOKENS,
                          "cached": model_class._OFF_PEAK_PRICE_X_1000_CACHED_PROMPT_TOKENS,
                          "completion": model_class._OFF_PEAK_PRICE_X_1000_COMPLETION_TOKENS}
                if any(price is not None for price in prices.values()):
                    off_peak = prices
            result.append({"model": name, "configured": name in configured,
                           "prompt": model_class._PRICE_X_1000_PROMPT_TOKENS,
                           "cached": model_class._PRICE_X_1000_CACHED_PROMPT_TOKENS,
                           "completion": model_class._PRICE_X_1000_COMPLETION_TOKENS,
                           "reasoning": model_class._PRICE_X_1000_REASONING_TOKENS,
                           "long_limit": model_class.get_short_context_limit(),
                           "long_prompt": model_class.get_long_context_price_x_1000_prompt_tokens(),
                           "off_peak": off_peak, "peak_hours": model_class._PEAK_HOURS_UTC or ""})
        return result

    @classmethod
    def same_model_elsewhere(cls, model: AIModel) -> "list[tuple[str, str, Decimal, Decimal]]":
        """ (provider, model, prompt price, completion price) of every configured model of another provider running
            the same model as model (get_same_model_id(): same_model of the models file, else the API model id; any
            case) with the same hosted tools (websearch). Only the models registered now: no Ollama discovery is
            started for it """
        cls.load_model_files()
        model_id: str = model.get_same_model_id()
        result: list[tuple[str, str, Decimal, Decimal]] = []
        if model_id:
            for provider, models in cls._registry.items():
                if provider != model.get_provider().lower():
                    for name, model_class in models.items():
                        if (model_class.get_same_model_id() == model_id and model_class._TOOLS == model.get_tools()
                                and model_class.is_configured()):
                            result.append((provider, name, model_class.get_price_x_1000_prompt_tokens(),
                                           model_class.get_price_x_1000_completion_tokens()))
        return result

    @staticmethod
    def request_cost(price_prompt: Decimal, price_completion: Decimal, prompt_tokens: int, answer_tokens: int) -> Decimal:
        """ the estimate of a request: the prompt and the answer at the prices per 1,000 tokens """
        result: Decimal = (price_prompt * prompt_tokens + price_completion * answer_tokens) / Decimal(1000)
        return result

    @classmethod
    def cheaper_models(cls, alternatives: "list[tuple[str, str, Decimal, Decimal]]", own_cost: Decimal,
                       prompt_tokens: int, answer_tokens: int) -> "list[tuple[str, str, Decimal]]":
        """ (provider, model, estimate) of the alternatives of same_model_elsewhere() whose estimate for the request is
            lower than own_cost, the cheapest first """
        result: list[tuple[str, str, Decimal]] = []
        for provider, name, price_prompt, price_completion in alternatives:
            cost: Decimal = cls.request_cost(price_prompt, price_completion, prompt_tokens, answer_tokens)
            if cost < own_cost:
                result.append((provider, name, cost))
        result.sort(key=lambda row: row[2])
        return result

    @classmethod
    def forget_provider(cls, provider: str) -> None:
        """ a provider whose models file was removed: none of its models is listed any more """
        cls._registry.pop(provider.lower(), None)
        cls._provider_settings.pop(provider.lower(), None)
        cls._instances_discovered.pop(provider.lower(), None)
        _ini.PROVIDER_APIS.pop(provider.lower(), None)

    @classmethod
    def reload_provider(cls, provider: str) -> None:
        """ read the models file of the provider again after a change: its classes replace the old ones in the registry
            (a chat keeps the model instance it has, the next /model sees the new class); Ollama: discovered again at
            the next use, or never contacted when the provider is off """
        directory = _settings.models_directory()
        if directory:
            cls.load_model_files()
            provider = provider.lower()
            settings: dict = {}
            models = _ini.load_model_files(directory, settings, only=provider)
            cls._provider_settings.update(settings)
            cls._registry[provider] = models.get(provider, {})
            if provider == "ollama":
                if cls.is_provider_enabled("ollama"):
                    cls._ollama_skip = False
                    cls._ollama_discovered = False
                else:
                    cls.skip_ollama_discovery()
            elif _ini.api_of(provider) == "ollama":
                cls._instances_discovered[provider] = False     # discovered again at its next use (none when off)
            logger.info("Models file of %s read again: %s models", provider, len(cls._registry[provider]))

    # --- Ollama Auto-Discovery ---

    @classmethod
    def is_ollama_provider(cls, provider: str) -> bool:
        """ True when the models of the provider run on an Ollama server """
        cls.load_model_files()
        result: bool = provider.lower() == "ollama" or _ini.PROVIDER_APIS.get(provider.lower()) == "ollama"
        return result

    @classmethod
    def check_provider_again(cls, provider: str) -> None:
        """ the program wants a model of the provider that was not available: when it is an Ollama provider that is on
            and its server answers now (within OLLAMA_CHECK_TIMEOUT_SECS), what was known of the Ollama servers is
            forgotten and its models are discovered again at the next use. The other providers need nothing: their
            variables are read at every use """
        name: str = provider.lower()
        if cls.is_ollama_provider(name) and cls.is_provider_enabled(name) and not (name == "ollama" and cls._ollama_skip):
            from ._ollama import AIModelOllama   # pylint: disable=import-outside-toplevel  # only with an Ollama provider
            settings: dict = cls._provider_settings.get(name, {})
            server: str = (settings.get("server") or const.OLLAMA_DEFAULT_API_BASE).strip()
            if AIModelOllama.server_answers(server, settings.get("key_variable", "")):
                AIModelOllama.forget_servers()
                if name == "ollama":
                    cls._ollama_discovered = False
                else:
                    cls._instances_discovered[name] = False

    @classmethod
    def skip_ollama_discovery(cls) -> None:
        """Mark Ollama as already discovered (no server available), skipping any ping."""
        if not cls._ollama_skip:
            logger.info("Ollama discovery disabled: the ollama provider is off")
        cls._ollama_skip = True
        cls._ollama_discovered = True

    @classmethod
    def _discover_if_needed(cls, provider: "str | None") -> None:
        """ the models of an Ollama provider, discovered at its first use (the ollama provider: its two flags; every
            Ollama provider when provider is empty) """
        cls.load_model_files()
        name = (provider or "").strip().lower()
        if not name:
            for each in list(cls._registry):
                if each:
                    cls._discover_if_needed(each)
        elif name == "ollama":
            if not cls._ollama_discovered and cls.is_provider_enabled("ollama"):
                cls.discover_ollama_models()
        elif _ini.api_of(name) == "ollama" and not cls._instances_discovered.get(name, False):
            cls.discover_ollama_models(name)

    @classmethod
    def _mark_discovered(cls, provider: str) -> None:
        if provider == "ollama":
            cls._ollama_discovered = True
        else:
            cls._instances_discovered[provider] = True

    @classmethod
    def _is_discovered(cls, provider: str) -> bool:
        if provider == "ollama":
            result: bool = cls._ollama_discovered
        else:
            result = cls._instances_discovered.get(provider, False)
        return result

    @classmethod
    def discover_ollama_models(cls, provider: str = "ollama") -> None:
        """
        Query the Ollama server of an Ollama provider (the endpoint of its [defaults]; ollama: else the default
        server) for installed models and register any that are not already in the static
        registry of the provider.  Uses the `ollama` Python package for structured access to capabilities and model info.

        Also populates the shared installed-models cache of that server so that
        is_configured() does not need to re-query the server independently.

        One discovery at a time (_discovery_lock); a provider discovered already (also while this thread waited for
        the lock) is not asked again.
        """
        with cls._discovery_lock:
            if not cls._is_discovered(provider):
                cls._discover(provider)

    @classmethod
    def _discover(cls, provider: str) -> None:
        """ the discovery of discover_ollama_models(), under its lock """
        cls.load_model_files()   # INI Ollama models count as static: discovery skips them

        from ._ollama import AIModelOllama   # pylint: disable=import-outside-toplevel  # only with an Ollama provider
        settings = cls._provider_settings.get(provider, {})
        fallback: str = settings.get("fallback_server", "")      # its fallback_endpoint ("" = none)
        # The server of the provider: the endpoint of its [defaults] (ollama: else the default), or the fallback
        # server used in its place
        if provider == "ollama":
            ollama_api_base = AIModelOllama._get_ollama_api_base()
        elif cls.is_provider_enabled(provider) and settings.get("server"):
            ollama_api_base = AIModelOllama.resolve_server(settings["server"].strip(), fallback)
        else:
            ollama_api_base = ""
        if not ollama_api_base:
            logger.debug("Ollama auto-discovery of %s skipped: no server URL configured, or the provider is off", provider)
            cls._mark_discovered(provider)
            return

        try:
            import ollama  # noqa: F401  (is the package installed)
        except ImportError:
            rm.warning(logger, "FAC-001", "The Ollama models are not available: the 'ollama' package is not installed",
                       "Install it with: pip install ollama")
            cls._mark_discovered(provider)
            return

        from ._ollama_generic import OllamaModelClassFactory   # pylint: disable=import-outside-toplevel

        # Known reasoning families
        REASONING_FAMILIES = {"deepseek", "deepseek2"}
        REASONING_NAME_PATTERNS = {"qwen3", "deepseek"}

        try:
            client = AIModelOllama.make_client(ollama_api_base, settings.get("key_variable", ""))
            installed_models = client.list()
            logger.debug("Ollama discovery: client.list() returned type=%s", type(installed_models).__name__)
            AIModelOllama.remember_cloud_copies(installed_models)

            # Use shared robust extraction (handles all ollama package versions)
            all_full_names = AIModelOllama._extract_model_names(installed_models)
            logger.debug("Ollama discovery: extracted %s model names: %s", len(all_full_names), all_full_names)
            # their names in the app (ollama.com: the cloud names) -> the listed names
            app_names = AIModelOllama.app_names(all_full_names, ollama_api_base)

            # Populate the shared _installed_models cache on AIModelOllama base class
            # so is_configured() won't need to re-query the server
            installed_short_names = set()
            for fn in app_names:
                installed_short_names.add(AIModelOllama.installed_key(fn))
            if provider == "ollama":
                AIModelOllama._installed_models = installed_short_names
            else:
                AIModelOllama._other_servers[ollama_api_base] = installed_short_names
            logger.debug("Ollama discovery: populated installed models cache: %s", installed_short_names)

            # Capture static registry names before the loop so collisions with
            # dynamically discovered models can be detected independently.
            static_ollama_names = set(cls._registry.get(provider, {}).keys())
            # A cloud model is defined by the full model_name of its section (its price and context are there)
            static_cloud_names = set()
            for model_class in cls._registry.get(provider, {}).values():
                if AIModelOllama.is_cloud_name(model_class._OLLAMA_MODEL_NAME):
                    static_cloud_names.add(model_class._OLLAMA_MODEL_NAME.lower())

            discovered_count = 0
            unpriced: list[tuple[str, type]] = []      # cloud models without a section: (registry name, class)
            for server_name in all_full_names:
                # its names in the app: the first one is its own (ollama.com: name:cloud also for a model listed
                # with one tag only, the name of its section)
                aliases = [app_name for app_name, listed in app_names.items() if listed == server_name]
                full_name = aliases[0]

                # Normalize: strip tag for base registry key
                base_name = full_name.split(":")[0].lower()
                is_cloud = AIModelOllama.is_cloud_name(full_name)
                if is_cloud:
                    defined = any(alias.lower() in static_cloud_names for alias in aliases)
                else:   # a section of the family (qwen3.5) or of the model itself (qwen3.5:4b, freeze_discovered_model())
                    defined = base_name in static_ollama_names or full_name.lower() in static_ollama_names

                # Skip if already defined in the INI file
                if defined:
                    logger.debug("Ollama discovery: '%s' already defined in the INI file", full_name)
                    continue

                # Query capabilities from the server
                capabilities = {}
                caps_list = []
                try:
                    show_info = client.show(server_name)

                    # Extract capabilities list
                    caps_list = []
                    if isinstance(show_info, dict):
                        caps_list = show_info.get("capabilities", [])
                        model_info_dict = show_info.get("model_info") or show_info.get("modelinfo") or {}
                        details = show_info.get("details", {})
                    else:
                        caps_list = getattr(show_info, "capabilities", []) or []
                        # the ollama package names it modelinfo (model_info in the REST API)
                        model_info_dict = getattr(show_info, "modelinfo", None) or getattr(show_info, "model_info", None) or {}
                        details = getattr(show_info, "details", {}) or {}
                        if hasattr(details, "family"):
                            details = {"family": getattr(details, "family", ""), "parameter_size": getattr(details, "parameter_size", "")}

                    # Vision support
                    if caps_list and "vision" in caps_list:
                        capabilities["is_vision_supported"] = True

                    # Completion support
                    if caps_list and "completion" in caps_list:
                        capabilities["is_completion_supported"] = True

                    # Context length from model_info
                    if isinstance(model_info_dict, dict):
                        for key, val in model_info_dict.items():
                            if "context_length" in key and isinstance(val, (int, float)):
                                # capped: Ollama keeps only num_ctx tokens (see const.OLLAMA_MAX_CONTEXT_TOKENS),
                                # except a cloud model, which does not run on this PC
                                if is_cloud:
                                    capabilities["max_total_tokens"] = int(val)
                                else:
                                    capabilities["max_total_tokens"] = min(int(val), const.OLLAMA_MAX_CONTEXT_TOKENS)
                                break

                    # Reasoning support: the server's thinking capability, else family or model name
                    family = details.get("family", "").lower() if isinstance(details, dict) else ""
                    if caps_list and "thinking" in caps_list:
                        capabilities["is_reasoning_supported"] = True
                    elif family in REASONING_FAMILIES:
                        capabilities["is_reasoning_supported"] = True
                    else:
                        for pattern in REASONING_NAME_PATTERNS:
                            if pattern in base_name:
                                capabilities["is_reasoning_supported"] = True
                                break

                except Exception as e:
                    rm.warning(logger, "FAC-002", f"Cannot read the details of the Ollama model {full_name}: its "
                               f"capabilities are guessed from its name ({e})",
                               f"Check the model on the server: ollama show {full_name}")

                # Not a chat model (e.g. an embedding model): /api/chat refuses it. A server that reports
                # no capabilities (older Ollama) keeps every model.
                if caps_list and "completion" not in caps_list:
                    logger.debug("Ollama discovery: '%s' skipped, not a chat model (capabilities: %s)", full_name, caps_list)
                    continue

                # The registry key: its full name, tag included (qwen3.5:4b), as ollama list shows it; a name saved
                # without tag finds it with resolve_model_name()
                registry_name = full_name.lower()

                # Create dynamic class with discovered capabilities
                dynamic_class = OllamaModelClassFactory.create_model_class(
                    full_name, capabilities=capabilities
                )
                if is_cloud:            # no price: a section of its own is added below, one message for all
                    unpriced.append((registry_name, dynamic_class))

                if provider != "ollama":        # an instance: its server, its name, its fallback
                    dynamic_class._OLLAMA_HOST = settings["server"].strip()
                    dynamic_class._MODELS_PROVIDER = provider
                    dynamic_class._FALLBACK_SERVER = fallback
                # Register into the provider
                if provider not in cls._registry:
                    cls._registry[provider] = {}
                cls._registry[provider][registry_name] = dynamic_class
                discovered_count += 1
                logger.info(
                    "Ollama discovery: registered '%s' (vision=%s, reasoning=%s, context=%s)",
                    registry_name,
                    capabilities.get('is_vision_supported', False),
                    capabilities.get('is_reasoning_supported', False),
                    capabilities.get('max_total_tokens', 'default')
                )

            if unpriced:
                cls._add_unpriced_sections(provider, unpriced)
            logger.info("Ollama auto-discovery complete: %s new models registered", discovered_count)
            # Mark as discovered only after success: this provider, not always ollama
            cls._mark_discovered(provider)

        except Exception as e:
            rm.warning(logger, "FAC-003", f"Ollama discovery failed: the installed Ollama models are not available ({e})",
                       "Start Ollama, or fix the endpoint of the models file (/show env)")
            printColor(f"Ollama server: {ollama_api_base}", "cyan")   # on screen only: no endpoint in the log
            cls._mark_discovered(provider)

    @staticmethod
    def _add_unpriced_sections(provider: str, unpriced: "list[tuple[str, type]]") -> None:
        """ the Ollama cloud models discovered without a section: a section each in the provider's models file (price
            0, a comment says it is not their price), so that they are reported once; one message for all of them """
        from . import _files   # pylint: disable=import-outside-toplevel  # _files imports this module
        names = ", ".join(name for name, _model_class in unpriced)
        file_name = f"{provider}{const.MODELS_FILE_EXTENSION}"
        try:
            _files.add_unpriced_models(provider, unpriced)
            text = (f"{len(unpriced)} Ollama cloud model(s) had no section in {file_name}: added there with the "
                    f"price 0, which is NOT their price (their cost is counted as 0): {names}")
            action = (f"Set their prices from ollama.com/pricing in {file_name} (a comment marks each one), or leave "
                      "them at 0: this message does not come again")
        except (OSError, ValueError) as exc:
            text = (f"{len(unpriced)} Ollama cloud model(s) have no section in {file_name}, their cost is counted "
                    f"as 0: {names} (sections not added: {exc})")
            action = f"Add a section with its model_name, prices and max_total_tokens for each to {file_name}"
        rm.warning(logger, "FAC-005", text, action)

    @classmethod
    def create(cls, model_name: str = const.DEFAULT_MODEL, model_provider: str = const.DEFAULT_PROVIDER) -> AIModel:
        """
        Create a model instance.
        """
        # Discover local models only when creating an Ollama model.
        cls._discover_if_needed(model_provider)
        model_name = cls.resolve_model_name(model_name, model_provider)

        #check if the provider exists in the registry:
        if model_provider.lower() not in cls._registry:
            raise ProviderNotSupported(model_provider, f"Provider '{model_provider}' is not supported.")

        #check if model is in the registry for the provider
        if model_name.lower() not in cls._registry[model_provider.lower()]:
            raise ModelNotSupported(model_name, f"Model '{model_name}' is not supported for provider '{model_provider}'.")

        # Normalize the provider and model names to lowercase
        try:
            model_class = cls._registry[model_provider.lower()][model_name.lower()]
            
            # Verifica se il modello è configurato
            if not model_class.is_configured():
                raise ModelNotConfigured(model_name, model_provider, f"The model '{model_name}' for provider '{model_provider}' is not configured properly.")
            
            # Istanzia il modello
            model_instance = model_class()
            # Ensure registry name matches the factory key (the name users type with /model)
            # This handles cases where the env-var-derived MODEL name differs from the factory key
            # (e.g. factory key "o3-mini" but env var MODEL = "o3mini")
            if hasattr(model_instance, '_REGISTRY_NAME') and model_instance._REGISTRY_NAME != model_name.lower():
                model_instance._REGISTRY_NAME = model_name.lower()
        except KeyError as exc:
            raise ValueError(f"Unsupported provider or model: {model_provider}, {model_name}") from exc

        return model_instance

    @classmethod
    def get_model(cls, model_name: str = const.DEFAULT_MODEL, model_provider: str = const.DEFAULT_PROVIDER) -> AIModel:
        return cls.create(model_name, model_provider)

    @classmethod
    def resolve_model_name(cls, model_name: str, the_provider: str) -> str:
        """ the name a model is registered under: model_name itself, or, for an Ollama provider, a name saved before
            the models took the names of ollama list: a section of format 1 (gpt-oss-20b-cloud ->
            gpt-oss:20b-cloud, phi4 -> phi4:latest, AIModelUpdate), or a name without tag (qwen3.5 -> qwen3.5:4b): name:latest, as
            Ollama reads a name without tag, else the only local model of that name. Never a cloud model (billed). """
        cls._discover_if_needed(the_provider)
        models: dict = cls._registry.get(the_provider.lower(), {})
        asked: str = model_name.lower()
        result: str = model_name
        is_ollama: bool = asked not in models and _ini.api_of(the_provider.lower()) == "ollama"
        from ._update import OLLAMA_SECTIONS_FORMAT_2   # pylint: disable=import-outside-toplevel  # it imports _ini
        if is_ollama and OLLAMA_SECTIONS_FORMAT_2.get(asked) in models:
            result = OLLAMA_SECTIONS_FORMAT_2[asked]
        elif is_ollama and ":" not in asked:
            from ._ollama import AIModelOllama   # pylint: disable=import-outside-toplevel  # only with an Ollama provider
            tagged: list[str] = []
            for name in models:
                if name.split(":")[0] == asked and not AIModelOllama.is_cloud_name(name):
                    tagged.append(name)
            if f"{asked}:latest" in models:
                result = f"{asked}:latest"
            elif len(tagged) == 1:
                result = tagged[0]
        return result


    @classmethod
    def supported_providers_list(cls) -> list[str]:
        """
        Returns a list of supported AI Providers.
        """
        cls.load_model_files()
        return list(cls._registry.keys())

    @classmethod
    def supported_models_list(cls, the_provider:str=const.DEFAULT_PROVIDER) -> list[str]:
        """
        Returns a list of supported model types for a given provider.
        if the_provider iys not provide default to "azure"
        if the_provider is None or "" then return a list of ALL models for ALL Providers.
        """
        cls._discover_if_needed(the_provider)
        result: list[str]   = []

        if the_provider is None or the_provider.strip() == "":
            for provider, models in cls._registry.items():
                for model_name in models:
                    result.append(model_name)
        elif the_provider.lower() in cls._registry:
            for model_name in cls._registry[the_provider.lower()]:
                result.append(model_name)
        else:
            pass
       
        return result
    
    @classmethod
    def is_model_configured(cls, model: str, the_provider: str=const.DEFAULT_PROVIDER) -> bool:
        """
        Checks if the given model is configured for the specified provider 
        """
        conf_model_list = cls.configured_model_list(the_provider)
        result = cls.resolve_model_name(model, the_provider) in conf_model_list
        return result

    @classmethod
    def is_model_local(cls, model: str, the_provider: str) -> bool:
        """ True when the model is configured and what is sent to it stays on this machine or its private network
            (AIModel.is_local()) """
        name: str = cls.resolve_model_name(model, the_provider).lower()
        result: bool = name in cls.configured_model_list(the_provider) and cls._registry[the_provider.lower()][name].is_local()
        return result

    @classmethod
    def local_models(cls) -> list[tuple[str, str]]:
        """ the (provider, model) of the configured Ollama models that are local (is_model_local()) """
        result: list[tuple[str, str]] = []
        for provider in cls.supported_providers_list():
            if cls.is_ollama_provider(provider) and cls.is_provider_enabled(provider):
                for model in sorted(cls.configured_model_list(provider), key=cls.model_sort_key):
                    if cls.is_model_local(model, provider):
                        result.append((provider, model))
        return result

    @classmethod
    def disabled_model_list(cls, the_provider: str) -> list[str]:
        """ The models of the provider disabled in their file (enabled = false) """
        cls.load_model_files()
        result: list[str] = []
        for model_name, model_class in cls._registry.get(the_provider.lower(), {}).items():
            if not model_class.is_enabled():
                result.append(model_name)
        return result

    @classmethod
    def not_configured_action(cls, model: str, the_provider: str = const.DEFAULT_PROVIDER) -> str:
        """ The action of a "model not configured" message: enable it in its file, or set its variables """
        cls.load_model_files()
        model_class = cls._registry.get(the_provider.lower(), {}).get(model.lower())
        if not cls.is_provider_enabled(the_provider):
            result = f"Turn the provider on: /providers {the_provider.lower()} on (Settings › Providers)"
        elif model_class is not None and not model_class.is_enabled():
            result = f"Turn it on: /models {the_provider.lower()} on {model.lower()} (Settings › Providers)"
        else:
            result = f"Set the variables of {model} (/show env)"
        return result

    @classmethod
    def configured_model_list(cls, the_provider:str = const.DEFAULT_PROVIDER) -> list[str]:
        cls._discover_if_needed(the_provider)
        result: list[str] = []

        if the_provider.lower() in cls._registry:
            for model_name in cls._registry[the_provider.lower()]:
                if cls._registry[the_provider.lower()][model_name].is_configured():
                    result.append(model_name)

        return result
    
    
    @classmethod
    def configured_models_supporting(cls, capability: str) -> list[tuple[str, str]]:
        """(provider, model) of every configured model whose class supports capability: "vision" or "file" """
        result: list[tuple[str, str]] = []
        for provider in cls.supported_providers_list():
            for model_name in cls.configured_model_list(provider):
                if getattr(cls._registry[provider][model_name], f"is_{capability}_supported")():
                    result.append((provider, model_name))
        return result

    @classmethod
    def get_fallback_model_name(cls, the_provider: str = const.DEFAULT_PROVIDER) -> "str | None":
        """
        Returns the fallback model of the provider (configure(fallback_models=)) when it is configured, else the first
        configured model name for the given provider, or None if none are configured.
        """
        configured_models: list[str] = cls.configured_model_list(the_provider)
        fallback: str = cls.resolve_model_name(_settings.fallback_models().get(the_provider.lower(), ""), the_provider)
        result: "str | None" = None
        if fallback in configured_models:
            result = fallback
        elif configured_models:
            result = configured_models[0]
        return result

    @classmethod
    def available_model(cls, provider: str, preferred_model: str = const.DEFAULT_MODEL) -> "tuple[str, str]":
        """
        The (provider, model) to use in place of a model of provider that is not configured on this host: the same
        provider first, then the other providers (registry order: azure, ollama, claude, ...), then fake/fake (it needs
        no configuration). Within a provider preferred_model when it is configured, else its fallback model
        (get_fallback_model_name()).
        """
        result: tuple[str, str] = ("fake", "fake")
        found: bool = False
        for a_provider in [provider] + [p for p in cls.supported_providers_list() if p != provider]:
            if not found:
                a_model: "str | None" = (preferred_model if cls.is_model_configured(preferred_model, a_provider)
                                         else cls.get_fallback_model_name(a_provider))
                if a_model is not None:
                    result = (a_provider, a_model)
                    found = True
        return result

    @classmethod
    def get_model_environment_variables(cls, the_model:str = const.ALL_MODELS, the_provider:str = const.ALL_PROVIDERS,
                                        enabled_only: bool = False) ->list[str]:
        """
        Returns a list of supported environment variables for the specified model size.
        enabled_only: only the variables of the models not disabled in their file (enabled = false).
        """
        cls.load_model_files()
        result: list[str] = []
        for provider, models in cls._registry.items():
            for model_name, model_class in models.items():
                if (the_model == const.ALL_MODELS or the_model.lower() == model_name.lower()) and \
                   (the_provider == const.ALL_PROVIDERS or the_provider.lower() == provider.lower()) and \
                   (not enabled_only or model_class.is_enabled()):
                    # Check if the model class has the method to get environment variables
                    if hasattr(model_class, "get_required_variables"):
                        env_vars = model_class.get_required_variables()
                        if isinstance(env_vars, list):
                            result.extend(env_vars)
        # Remove duplicates
        result = list(set(result))

        return result



# Example usage:

if __name__ == "__main__":
    print("This script is not intended to be executed directly... running some test while we are here....")
    provider_choice = "Azure"  # could be input from a user or another part of your application
    model_choice = const.DEFAULT_MODEL  # could be input from a user or another part of your application
    animal:AIModel = AIModelFactory.create(model_choice, provider_choice)
    
    # Using the method implemented in the base class
    print("******************************************")
    print("The DEFAULT MODEL NAME IS: " + animal.get_model_name())
    
    
    supported_providers:list[str] = AIModelFactory.supported_providers_list()
    #list supported providers and models
    print(f"Supported providers: {supported_providers}")
        
    for current_provider in supported_providers:
        model_list: list[str] = AIModelFactory.supported_models_list(current_provider)
        print(f"Supported models for {current_provider}:", model_list)

        for current_model in model_list:

            if AIModelFactory.is_model_configured(current_model, current_provider):
                the_model_obj:AIModel = AIModelFactory.create(current_model, current_provider)
                print(f"I just Instantiated the {current_provider}/{current_model} object. here is the name: {the_model_obj.get_model_name()}")
            else:
                print(f"I just SKIPPED the {current_provider}/{current_model} object because it is NOT configured on this machine")


    print(f"Now this should NOT work because AIModelUnconfigured is...{AIModelFakeUnconfigured.is_configured()}")

    try:
        the_model_obj:AIModel = AIModelFactory.create("fakeunconfigured", "fake")
    except Exception as e:
        print(f"An exception occurred: {e}")

    print("That's all folks")
    
    #cycle and instantiate all models for all supported providers and print model names




