# ------------------------------------------------------------------------------
# File:          _model.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

import os
import datetime
import logging
import json
import mimetypes
import threading
from typing import Any
from decimal import Decimal
from abc import ABC, abstractmethod

from ..console.rom_printing_utils import printColor
from ..console import rom_messages as rm
from ..aiconversation import DEFAULT_FILE_RULE, DEFAULT_IMAGE_RULE, AIConversation, count_tokens
from . import _const as const
from . import _settings

def _filename_from_data_url(url: str) -> str:
    """file_data requires a filename: fallback for messages saved before the original name was stored."""
    mime_type = url[5:].split(";", 1)[0]
    return "attachment" + (mimetypes.guess_extension(mime_type) or "")

logger = logging.getLogger(__name__)

#every model call since the program started, all chats, models and agents together (AIModel.session_usage()):
#tokens by kind, the cost at the prices of each model, the same per "provider/model"
_session: dict[str, Any] = {"calls": 0, "prompt": 0, "cached": 0, "response": 0, "reasoning": 0, "cost": Decimal("0"),
                            "models": {}}
_session_lock = threading.Lock()

WEEKDAYS: tuple[str, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def conversation_text_only(convers: list[dict[str, Any]]) -> str:
    """ Return only the text the AI actually reads from a conversation payload: no role /
        type / content wrappers, no image or file parts. "content" can be a plain string or
        the list-of-parts form used by the vision and responses APIs. Use this before
        counting tokens: str(payload) would bill the dict punctuation and the key names too.
    """
    text_parts: list[str] = []
    for message in convers:
        if not isinstance(message, dict):
            continue
        the_content: Any = message.get("content", "")
        if isinstance(the_content, str):
            text_parts.append(the_content)
        elif isinstance(the_content, list):
            for a_part in the_content:
                if isinstance(a_part, dict) and a_part.get("text"):
                    text_parts.append(str(a_part["text"]))
    return " ".join(text_parts)


def parse_peak_hours(text: str) -> "tuple[int, int, int, int]":
    """ peak_hours_utc of the models files, '<day>[-<day>] <HH:MM>-<HH:MM>' (mon-fri 12:00-18:00): (first day, last
        day, first minute, end minute), days as datetime.weekday(). ValueError when it is not written so """
    days, _, hours = text.strip().lower().partition(" ")
    first_day, _, last_day = days.partition("-")
    start, _, end = hours.strip().partition("-")
    if first_day not in WEEKDAYS or (last_day or first_day) not in WEEKDAYS:
        raise ValueError("expected <day>[-<day>] <HH:MM>-<HH:MM>, days " + " ".join(WEEKDAYS))
    minutes: list[int] = []
    for written in (start, end):
        hour, colon, minute = written.strip().partition(":")
        if not (colon and hour.isdigit() and minute.isdigit() and int(hour) < 24 and int(minute) < 60):
            raise ValueError(f"expected a time HH:MM, not '{written.strip()}'")
        minutes.append(int(hour) * 60 + int(minute))
    if minutes[0] >= minutes[1]:
        raise ValueError("the peak hours must end after they start, on the same day")
    result = (WEEKDAYS.index(first_day), WEEKDAYS.index(last_day or first_day), minutes[0], minutes[1])
    return result


def _utc_now() -> datetime.datetime:
    """ the time the off-peak prices are chosen by (a function: the tests set it) """
    result: datetime.datetime = datetime.datetime.now(datetime.timezone.utc)
    return result


class AIModel(ABC):
    """
    AIModel is the abstract base class for all AI model providers.
    It defines the interface that all providers must implement, and provides
    shared logic for capabilities, pricing, token tracking, and cost estimation.

    Provider-specific subclasses (AIModelAzure, AIModelOllamaGeneric, etc.)
    implement get_answer_from_messages() with their own API call logic.

    Expected behaviour of each implementation:
    if the child class method is_configured() returns False, an error is raised in the constructor.
    There is no fallback mechanism. the AIModelFactory MUST put the creation in a try/catch
    or check is_configured() before creating the model.
    """
    _PRICE_X_1000_PROMPT_TOKENS: Decimal        = Decimal('0.0')
    _PRICE_X_1000_CACHED_PROMPT_TOKENS: Decimal = Decimal('0.0')
    #how its images and files are estimated before they are sent (image_tokens / file_tokens of the models files,
    #romlib.aiconversation rules; "" = the package's default)
    _IMAGE_TOKENS: str = ""
    _FILE_TOKENS: str = ""
    _PRICE_X_1000_COMPLETION_TOKENS: Decimal    = Decimal('0.0')
    _PRICE_X_1000_REASONING_TOKENS: Decimal     = Decimal('0.0')
    #peak_hours_utc and off_peak_price_* of the models file: outside the peak hours (UTC) an off-peak price written
    #replaces its price (None = not written: the price at every hour)
    _PEAK_HOURS_UTC: "str | None"                                = None
    _OFF_PEAK_PRICE_X_1000_PROMPT_TOKENS: "Decimal | None"        = None
    _OFF_PEAK_PRICE_X_1000_CACHED_PROMPT_TOKENS: "Decimal | None" = None
    _OFF_PEAK_PRICE_X_1000_COMPLETION_TOKENS: "Decimal | None"    = None
    _OFF_PEAK_PRICE_X_1000_REASONING_TOKENS: "Decimal | None"     = None

    #CHILD classes should ONLY redefine values if different from this default....
    _IS_VISION_SUPPORTED: bool     = True
    _IS_AUDIO_SUPPORTED: bool      = False
    _IS_FILE_SUPPORTED: bool       = False
    _IS_REASONING_SUPPORTED: bool  = False
    _HAS_REASONING_SUMMARY: bool   = False
    _MIN_REASONING_EFFORT: str     = const.LOW_REASONING_EFFORT    #lowest effort this model accepts; only lowered to const.NONE_REASONING_EFFORT for models that accept "none" (e.g. gpt-5.1, gpt-5.2)
    _MAX_REASONING_EFFORT: str     = const.HIGH_REASONING_EFFORT   #highest effort this model accepts; only raised to const.MAX_REASONING_EFFORT for models that support xhigh/max (e.g. gpt-6-astra)
    _REASONING_EFFORTS: tuple[str, ...] = ()                    #the efforts accepted when they are no range (reasoning_efforts, e.g. none high max); empty = min..max
    _IS_STRUCTURED_OUTPUT_SUPPORTED: bool = False
    _IS_TOOL_USE_SUPPORTED: bool   = False
    _TOOLS_ENABLED: bool           = True   #tools_enabled = false in the models file: the tools of the chat are never offered
    _SAME_MODEL: str               = ""     #same_model = <id> in the models file: the model it is, for the cheaper model warning
    _IS_CHAT_SUPPORTED: bool       = True   #can't use the chat if False. use completion instead.
    _IS_COMPLETION_SUPPORTED: bool = False   #if False, the model does not support completion API
    _IS_RESPONSE_SUPPORTED: bool   = False   #if False, the model does not support response API
    _IS_DYNAMIC: bool              = False   #True only for classes created at runtime (no dedicated leaf class)

    _MAX_TOTAL_TOKENS: int        = 128000
    _DEFAULT_RESPONSE_TOKENS: int = 4096
    _MAX_RESPONSE_TOKENS: int     = 4096
    _SHORT_CONTEXT_LIMIT_TOKENS: int = 0   #0 = model has a single price tier. If >0, requests above this size are billed at long context rates
    _LONG_CONTEXT_PRICE_X_1000_PROMPT_TOKENS: Decimal = Decimal('0.0')   #only shown in the short context warning, NOT used for cost accounting

    _IS_TEMPERATURE_SUPPORTED: bool = True
    _IS_TOP_P_SUPPORTED: bool     = True
    _IS_STOP_SUPPORTED: bool      = True
    _MAX_TOKEN_PARAMETER_NAME: str = const.OAI_MAX_TOKENS_NAME_DEFAULT

    _SYSTEM_ROLE: str                  = const.ROLE_SYSTEM
    _DEFAULT_TEMPERATURE: float        = const.OAI_TEMPERATURE_DEFAULT
    _DEFAULT_TOP_P: float              = const.OAI_TOP_P_DEFAULT
    _DEFAULT_STOP: "str | None"        = const.OAI_STOP_DEFAULT
    _FIXED_TEMPERATURE: "float | None" = None   #sent instead of the chat temperature (None = not fixed)
    _TOOLS: "list[dict[str, str]] | None" = None
    _API_PARAMS: dict[str, Any]        = {}     #INI models: api.<name> parameters sent to the API as they are
    _OWN_API_PARAMS: dict[str, str]    = {}     #INI models: the api.<name> of the model's own section, as written
    _WRITTEN_VALUES: dict[str, str]    = {}     #INI models: every key of the model as written ([defaults], base, own)
    _CONNECTION: "dict[str, tuple[str | None, str]] | None" = None   #INI models: connection key -> (env var of a $NAME value else None, written value). None = no connection keys (fake models, discovered Ollama models)
    _IS_ENABLED: bool                  = True   #enabled = false in the models file: not configured, whatever its variables
    _PROVIDER_ENABLED: bool            = True   #enabled = false in [provider] of the models file: no model of it is configured
    _MODELS_FILE: str                  = ""     #INI models: the name of their file, for the messages
    _MODELS_PROVIDER: str              = ""     #INI models: the provider of their file
    _SECTION_NAME: str                 = ""     #INI models: their section in the file (lower case)
    _offered_tools: "list[dict[str, Any]]" = []   #replaced (never changed in place) by set_offered_tools()

    def __init__(self):
        self._MODEL_NAME: str              = ""
        self._MODEL_FRIENDLY_NAME: str     = ""
        self._REGISTRY_NAME: str           = ""
        self._PROVIDER: str                = ""
        self._REASONING_EFFORT: str        = const.DEFAULT_REASONING_EFFORT

        self._USERDEFINED_RESPONSE_TOKENS: int = AIModel._DEFAULT_RESPONSE_TOKENS

        # Per-instance API parameters (can be overridden by AITalker per-conversation)
        self._temperature: float = self.__class__._get_default_temperature()
        self._top_p: float       = self.__class__._get_default_top_p()
        self._stop: "str | None"          = self.__class__._get_default_stop()

        # Conversation binding for parameter persistence (set by bind_to_conversation())
        self._section: str | None = None
        self._properties    = None   # RomProperties instance

        self._PROMPT_COST: Decimal          = Decimal('0.0')
        self._RESPONSE_COST: Decimal        = Decimal('0.0')
        self._REASONING_COST: Decimal       = Decimal('0.0')
        self._PROMPT_TOKENS: int            = 0
        self._REASONING_TOKENS: int         = 0
        self._COMPLETION_TOKENS: int        = 0
        self._TOTAL_TOKENS: int             = 0
        self._CACHED_TOKENS: int            = 0     #the prompt tokens the providers read from their cache
        self._last_call_prompt_tokens: int  = 0
        self._last_call_cached_tokens: int  = 0     #part of the prompt tokens, at the cached price
        self._last_call_response_tokens: int = 0
        self._last_call_reasoning_tokens: int = 0
        self._last_call_total_tokens: int    = 0

        self._last_reasoning_summary: str | None = ""
        self._last_error_message: str = ""
        self._last_tool_messages: list[dict[str, str]] = []
        self._offered_tools: list[dict[str, Any]] = []      #set_offered_tools(): the tools of the next calls
        self._last_tool_calls: list[dict[str, str]] = []    #get_last_tool_calls(): the calls the last answer asked for


    def _reset_last_call_state(self) -> None:
        """Clear per-request metadata without changing cumulative usage totals."""
        self._last_call_prompt_tokens = 0
        self._last_call_cached_tokens = 0
        self._last_call_response_tokens = 0
        self._last_call_reasoning_tokens = 0
        self._last_call_total_tokens = 0
        self._last_reasoning_summary = None
        self._last_error_message = ""
        self._last_tool_messages = []
        self._last_tool_calls = []

    def set_offered_tools(self, tools: "list[dict[str, Any]] | None") -> None:
        """The tools offered to the model by the next calls (AITalker, from the tools of the chat), in a form no API
        uses as it is: {"name", "description", "parameters" (JSON schema)}; each provider converts them. None or []
        = no tool. Offered only to a model with tool use and tools enabled (get_no_tools_reason())."""
        self._offered_tools = list(tools) if tools and not self.get_no_tools_reason() else []

    def get_no_tools_reason(self) -> str:
        """Why the tools of a chat are not offered to this model, "" = they are: tools_enabled = false in its models
        file (checked first: the user's choice, whatever the model can do), or no tool use (is_tool_use_supported())."""
        result: str = ""
        if not self._TOOLS_ENABLED:
            result = f"tools_enabled = false in {self._MODELS_FILE or 'its models file'}"
        elif not self.is_tool_use_supported():
            result = "it has no tool use"
        return result

    def get_offered_tools(self) -> list[dict[str, Any]]:
        return self._offered_tools

    def get_last_tool_calls(self) -> list[dict[str, str]]:
        """The tools the last answer asked to run, in order: {"id", "name", "arguments" (JSON text)}. Empty = the
        answer is final. AITalker runs them, records the calls and results, and calls the model again."""
        return self._last_tool_calls

    def get_last_tool_messages(self) -> list[dict[str, str]]:
        """The tool calls and tool results of the last call, in order, for the conversation (AITalker records them
        before the answer, one tool call chain): {"role", "type" (const.AIC_TYPE_TOOL_CALL / _RESULT), "text",
        "tool_call_id", "tool_name"}. Empty for a model that ran no tool (today only faketools runs some)."""
        return self._last_tool_messages

    def _report_retry(self, cause: str, attempt: int, max_attempts: int, delay: int, detail: str = "") -> None:
        """A failed attempt that will be retried: a gray progress line, and the cause in the log (INFO). The final
        failure is an error of the provider (rom_messages)."""
        printColor(f"{cause}: attempt {attempt} of {max_attempts} failed, retrying in {delay} s "
                   "(SPACE to skip the wait)...", "gray")
        logger.info("%s/%s: %s, attempt %s/%s failed, retrying in %s s: %s", self._PROVIDER, self.get_model_name(),
                    cause, attempt, max_attempts, delay, detail, stacklevel=2)

    @staticmethod
    def _retry_settings(properties: Any) -> "tuple[int, int, int]":
        """(max retries, delay in seconds, backoff factor) of a failed call: [Global] MAX_CHAT_RETRY,
        CHAT_RETRY_DELAY_SECS, BACKOFF_FACTOR of the properties given, the defaults without properties."""
        if properties is not None:
            result: tuple[int, int, int] = (
                properties.getPropertyInt("Global", "MAX_CHAT_RETRY",        const.MAX_CHAT_RETRY_DEFAULT),
                properties.getPropertyInt("Global", "CHAT_RETRY_DELAY_SECS", const.CHAT_RETRY_DELAY_SECS_DEFAULT),
                properties.getPropertyInt("Global", "BACKOFF_FACTOR",        const.BACKOFF_FACTOR_DEFAULT))
        else:
            result = (const.MAX_CHAT_RETRY_DEFAULT, const.CHAT_RETRY_DELAY_SECS_DEFAULT, const.BACKOFF_FACTOR_DEFAULT)
        return result

    def _model_label(self) -> str:
        """provider/model, as the user chooses it (/provider, /model)"""
        return f"{self._PROVIDER}/{self.get_model_registry_name()}"

    # --- Abstract methods that each provider MUST implement ---

    @classmethod
    @abstractmethod
    def get_required_variables(cls) -> list[str]:
        """Return a list of required environment variables for the model."""

    @abstractmethod
    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True) -> str:
        """Send a conversation to the provider and return the answer string.
        Returns NOANSWER_STRING if no answer has been received.
        print_output controls answer display only in non-streaming mode.
        Streaming always displays text as it arrives. Logging and diagnostics are unaffected.
        """

    # --- Structured output support ---
    # COMPLETELY UNTESTED against live providers. The validation/fallback contract has unit tests,
    # but native Azure/Claude/Ollama API mappings still need real model calls before relying on them.

    @staticmethod
    def normalize_output_format(output_format: dict) -> dict:
        """Validate and normalize a structured-output format request.

        Canonical accepted forms:
          - {"type": "json_object"}
          - {"type": "json_schema", "json_schema": {"name": str, "strict": bool, "schema": dict}}
          - {"type": "json_schema", "name": str, "strict": bool, "schema": dict}
        """
        if not isinstance(output_format, dict):
            raise ValueError("output_format must be a dict")

        fmt_type = output_format.get("type")
        if fmt_type == "json_object":
            return {"type": "json_object"}

        if fmt_type != "json_schema":
            raise ValueError("output_format.type must be 'json_object' or 'json_schema'")

        if "json_schema" in output_format:
            schema_wrapper = output_format.get("json_schema")
            if not isinstance(schema_wrapper, dict):
                raise ValueError("output_format.json_schema must be a dict")
        else:
            schema_wrapper = {
                "name": output_format.get("name"),
                "strict": output_format.get("strict", True),
                "schema": output_format.get("schema"),
            }

        name = schema_wrapper.get("name")
        strict = schema_wrapper.get("strict", True)
        schema = schema_wrapper.get("schema")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("json_schema.name must be a non-empty string")
        if not isinstance(strict, bool):
            raise ValueError("json_schema.strict must be a bool")
        if not isinstance(schema, dict):
            raise ValueError("json_schema.schema must be a dict")
        if schema.get("type") != "object":
            raise ValueError("json_schema.schema.type must be 'object'")
        if not isinstance(schema.get("properties"), dict):
            raise ValueError("json_schema.schema.properties must be a dict")
        if "required" in schema and not isinstance(schema.get("required"), list):
            raise ValueError("json_schema.schema.required must be a list when present")
        if strict and schema.get("additionalProperties") is not False:
            raise ValueError("strict json_schema requires schema.additionalProperties to be False")

        return {
            "type": "json_schema",
            "json_schema": {
                "name": name.strip(),
                "strict": strict,
                "schema": schema,
            },
        }

    @staticmethod
    def output_format_to_responses_format(output_format: dict) -> dict:
        normalized = AIModel.normalize_output_format(output_format)
        if normalized.get("type") == "json_object":
            return normalized
        nested = normalized["json_schema"]
        return {"type": "json_schema", **nested}

    @staticmethod
    def output_format_to_ollama_format(output_format: dict):
        normalized = AIModel.normalize_output_format(output_format)
        if normalized.get("type") == "json_object":
            return "json"
        return normalized["json_schema"]["schema"]

    @staticmethod
    def output_format_to_claude_format(output_format: dict) -> dict:
        normalized = AIModel.normalize_output_format(output_format)
        if normalized.get("type") == "json_object":
            return {"type": "json_schema", "schema": {"type": "object", "additionalProperties": True}}
        return {
            "type": "json_schema",
            "schema": normalized["json_schema"]["schema"],
        }

    def _messages_with_structured_output_instruction(self, l_chat_memory: list[dict[str, str]], output_format: dict) -> list[dict[str, str]]:
        normalized = self.normalize_output_format(output_format)
        fallback_messages = [dict(msg) for msg in l_chat_memory]
        if normalized.get("type") == "json_object":
            instruction = "Return only valid JSON. Do not include markdown fences or explanatory text."
        else:
            schema = normalized["json_schema"]["schema"]
            instruction = (
                "Return only JSON matching this JSON Schema. "
                "Do not include markdown fences or explanatory text.\n"
                + json.dumps(schema, ensure_ascii=False, sort_keys=True)
            )

        if fallback_messages and fallback_messages[-1].get("role") == const.ROLE_USER and isinstance(fallback_messages[-1].get("content"), str):
            fallback_messages[-1]["content"] = fallback_messages[-1]["content"] + "\n\n" + instruction
        else:
            fallback_messages.append({"role": const.ROLE_USER, "content": instruction})
        return fallback_messages

    def get_structured_answer_from_messages(
        self,
        l_chat_memory: list[dict[str, str]],
        output_format: dict,
        oai_streaming_mode: bool = False,
        print_output: bool = True,
        fallback_to_prompt: bool = True,
    ) -> str:
        """Request a structured answer, falling back to prompt-only JSON instructions when unsupported."""
        normalized = self.normalize_output_format(output_format)
        if not self.__class__.is_structured_output_supported():
            if not fallback_to_prompt:
                raise ValueError(f"Structured output is not supported by {self.__class__.__name__}")
            fallback_messages = self._messages_with_structured_output_instruction(l_chat_memory, normalized)
            return self.get_answer_from_messages(fallback_messages, oai_streaming_mode, print_output)

        return self._get_structured_answer_from_messages(
            l_chat_memory,
            normalized,
            oai_streaming_mode=oai_streaming_mode,
            print_output=print_output,
            fallback_to_prompt=fallback_to_prompt,
        )

    def _get_structured_answer_from_messages(
        self,
        l_chat_memory: list[dict[str, str]],
        output_format: dict,
        oai_streaming_mode: bool = False,
        print_output: bool = True,
        fallback_to_prompt: bool = True,
    ) -> str:
        if not fallback_to_prompt:
            raise NotImplementedError(f"{self.__class__.__name__} does not implement native structured output")
        fallback_messages = self._messages_with_structured_output_instruction(l_chat_memory, output_format)
        return self.get_answer_from_messages(fallback_messages, oai_streaming_mode, print_output)

    # --- Capability queries ---

    def is_tool_use_supported(self) -> bool:
        return self._IS_TOOL_USE_SUPPORTED

    def get_tools(self) -> list[dict[str, str]] | None:
        """The tools run by the provider (web search). By default tools will not be used; none when the program does not
        allow them (set_hosted_tools_check())."""
        result: "list[dict[str, str]] | None" = self._TOOLS if _settings.hosted_tools_allowed() else None
        return result

    def _add_api_params(self, params: dict[str, Any]) -> None:
        """Add the API parameters of the model (get_api_params()) to an openai / anthropic SDK request as extra_body
        (the SDKs reject unknown arguments; extra_body is merged into the JSON body and replaces a field with the same
        name)."""
        api_params = self.get_api_params()
        if api_params:
            replaced = sorted(set(api_params) & set(params))
            if replaced:
                logger.debug("api. parameters replace %s", replaced)
            params["extra_body"] = api_params

    def get_api_params(self) -> dict[str, Any]:
        """The parameters sent to the API as they are: the api.<name> keys of the models file ([defaults], base, then
        the model's own section, which replaces one with the same name). A value is JSON when valid, else the string.
        Without the ones asking for a tool run by the provider (HOSTED_TOOL_PARAMS) when the program does not allow
        them (set_hosted_tools_check())."""
        result: dict[str, Any] = dict(self.__class__._API_PARAMS)
        if not _settings.hosted_tools_allowed():
            for name in const.HOSTED_TOOL_PARAMS:
                result.pop(name, None)
        return result

    def get_custom_api_params(self) -> dict[str, str]:
        """The custom API parameters of this model, for every chat (/parameters set api.NAME=V): the api.<name> keys of
        its own section of the models file, {name: value as written}."""
        result: dict[str, str] = dict(self.__class__._OWN_API_PARAMS)
        return result

    def set_custom_api_param(self, name: str, written: str) -> None:
        """Set a custom API parameter of this model for every chat (written = the value as typed: JSON, else a
        string), or remove it (written = ""): api.NAME in its section of the models file (raises ValueError when it
        cannot be written there, OSError when the file cannot be written). The chats using the model see it at once."""
        from . import _files   # pylint: disable=import-outside-toplevel  # _files imports this module
        _files.set_model_api_param(self.__class__, name, written)

    @classmethod
    def _get_connection_setting(cls, key: str) -> "tuple[str | None, str]":
        """(env var, value) of a connection key of an INI model: the env var is None for a written value;
        (None, "") when the key is not written."""
        env_var, value = (cls._CONNECTION or {}).get(key, (None, ""))
        if env_var:
            value = os.getenv(env_var, "")
        return env_var, value

    @classmethod
    def get_is_dynamic(cls) -> bool:
        return cls._IS_DYNAMIC

    @classmethod
    def has_models_file(cls) -> bool:
        """ the model has a section in a models file, or gets one at its first change (a discovered Ollama model) """
        result: bool = bool(cls._SECTION_NAME) or cls._IS_DYNAMIC
        return result

    @classmethod
    def get_connection_rows(cls) -> list[tuple[str, str, str]]:
        """ the connection keys of the model as written: (key, $NAME or the written value, "set" / "not set" for an
            env var, "" for a written value). Never the value of an env var: only whether it is set """
        result: list[tuple[str, str, str]] = []
        for key, (env_var, written) in (cls._CONNECTION or {}).items():
            if env_var:
                result.append((key, f"${env_var}", "set" if os.getenv(env_var) else "not set"))
            else:
                result.append((key, written, ""))
        return result

    @classmethod
    def get_max_total_tokens(cls) -> int:
        return cls._MAX_TOTAL_TOKENS

    @classmethod
    def get_short_context_limit(cls) -> int:
        return cls._SHORT_CONTEXT_LIMIT_TOKENS

    @classmethod
    def get_max_response_tokens(cls) -> int:
        return cls._MAX_RESPONSE_TOKENS

    @classmethod
    def get_default_response_tokens(cls) -> int:
        return cls._DEFAULT_RESPONSE_TOKENS

    @classmethod
    def is_off_peak(cls) -> bool:
        """ True outside the peak hours of the model (peak_hours_utc), now; False for a model without them """
        result: bool = False
        if cls._PEAK_HOURS_UTC:
            first_day, last_day, start, end = parse_peak_hours(cls._PEAK_HOURS_UTC)
            now = _utc_now()
            day: int = now.weekday()
            if first_day <= last_day:
                peak_day = first_day <= day <= last_day
            else:
                peak_day = day >= first_day or day <= last_day
            minute: int = now.hour * 60 + now.minute
            result = not (peak_day and start <= minute < end)
        return result

    @classmethod
    def _price_now(cls, price: Decimal, off_peak_price: "Decimal | None") -> Decimal:
        """ the off-peak price when one is written and it is off-peak now, else the price """
        result: Decimal = price
        if off_peak_price is not None and cls.is_off_peak():
            result = off_peak_price
        return result

    @classmethod
    def get_price_x_1000_prompt_tokens(cls) -> Decimal:
        result: Decimal = cls._price_now(cls._PRICE_X_1000_PROMPT_TOKENS, cls._OFF_PEAK_PRICE_X_1000_PROMPT_TOKENS)
        return result

    @classmethod
    def get_long_context_price_x_1000_prompt_tokens(cls) -> Decimal:
        return cls._LONG_CONTEXT_PRICE_X_1000_PROMPT_TOKENS

    @classmethod
    def get_price_x_1000_completion_tokens(cls) -> Decimal:
        result: Decimal = cls._price_now(cls._PRICE_X_1000_COMPLETION_TOKENS, cls._OFF_PEAK_PRICE_X_1000_COMPLETION_TOKENS)
        return result

    @classmethod
    def get_price_x_1000_reasoning_tokens(cls) -> Decimal:
        result: Decimal = cls._price_now(cls._PRICE_X_1000_REASONING_TOKENS, cls._OFF_PEAK_PRICE_X_1000_REASONING_TOKENS)
        return result

    @classmethod
    def get_image_tokens_rule(cls) -> str:
        """ the rule its images are estimated with (image_tokens), the package's default without one """
        result: str = cls._IMAGE_TOKENS or DEFAULT_IMAGE_RULE
        return result

    @classmethod
    def get_file_tokens_rule(cls) -> str:
        """ the rule its files are estimated with (file_tokens), the package's default without one """
        result: str = cls._FILE_TOKENS or DEFAULT_FILE_RULE
        return result

    @classmethod
    def get_price_x_1000_cached_prompt_tokens(cls) -> Decimal:
        """ the price of the prompt tokens read from the cache (price_cached_prompt; 0 = not given) """
        result: Decimal = cls._price_now(cls._PRICE_X_1000_CACHED_PROMPT_TOKENS,
                                         cls._OFF_PEAK_PRICE_X_1000_CACHED_PROMPT_TOKENS)
        return result

    @classmethod
    def is_chat_supported(cls) -> bool:
        return cls._IS_CHAT_SUPPORTED

    @classmethod
    def is_completion_supported(cls) -> bool:
        return cls._IS_COMPLETION_SUPPORTED

    @classmethod
    def is_response_supported(cls) -> bool:
        return cls._IS_RESPONSE_SUPPORTED

    @classmethod
    def is_configured(cls) -> bool:
        result: bool = cls.is_enabled()
        required_vars: list[str] = cls.get_required_variables()
        for var in required_vars:
            result = result and bool(os.getenv(var))
        return result

    @classmethod
    def is_enabled(cls) -> bool:
        """ the model is on in its file, and so is its provider ([provider] enabled) """
        result: bool = cls._IS_ENABLED and cls._PROVIDER_ENABLED
        return result

    @classmethod
    def is_local(cls) -> bool:
        """ the messages sent to the model stay on this machine or on its private network (an Ollama model with its
            weights on such a server, the fake models); False when it is not known """
        result: bool = False
        return result

    @classmethod
    def is_provider_enabled(cls) -> bool:
        return cls._PROVIDER_ENABLED

    @classmethod
    def is_vision_supported(cls) -> bool:
        return cls._IS_VISION_SUPPORTED

    @classmethod
    def is_file_supported(cls) -> bool:
        return cls._IS_FILE_SUPPORTED

    @classmethod
    def is_reasoning_supported(cls) -> bool:
        return cls._IS_REASONING_SUPPORTED

    @classmethod
    def has_reasoning_summary(cls) -> bool:
        return cls._HAS_REASONING_SUMMARY

    @classmethod
    def get_min_reasoning_effort(cls) -> str:
        if cls._REASONING_EFFORTS:
            result = cls._REASONING_EFFORTS[0]
        else:
            result = cls._MIN_REASONING_EFFORT
        return result

    @classmethod
    def get_max_reasoning_effort(cls) -> str:
        if cls._REASONING_EFFORTS:
            result = cls._REASONING_EFFORTS[-1]
        else:
            result = cls._MAX_REASONING_EFFORT
        return result

    @classmethod
    def get_reasoning_efforts(cls) -> list[str]:
        """ the efforts this model accepts, weakest first: reasoning_efforts of its models file when written (a set
            with gaps, e.g. none high max), else every effort from get_min_reasoning_effort() to the max """
        if cls._REASONING_EFFORTS:
            result = list(cls._REASONING_EFFORTS)
        else:
            order = const.REASONING_EFFORT_ORDER
            result = order[order.index(cls.get_min_reasoning_effort()):order.index(cls.get_max_reasoning_effort()) + 1]
        return result

    @classmethod
    def is_structured_output_supported(cls) -> bool:
        return cls._IS_STRUCTURED_OUTPUT_SUPPORTED

    @classmethod
    def is_temperature_supported(cls) -> bool:
        return cls._IS_TEMPERATURE_SUPPORTED

    @classmethod
    def is_top_p_supported(cls) -> bool:
        return cls._IS_TOP_P_SUPPORTED

    @classmethod
    def is_stop_supported(cls) -> bool:
        return cls._IS_STOP_SUPPORTED

    @classmethod
    def get_maxtokens_parameter_name(cls) -> str:
        return cls._MAX_TOKEN_PARAMETER_NAME

    # --- Token tracking (last call + cumulative) ---

    def get_last_call_prompt_tokens(self) -> int:
        return self._last_call_prompt_tokens

    def get_last_call_response_tokens(self) -> int:
        return self._last_call_response_tokens

    def get_last_call_reasoning_tokens(self) -> int:
        return self._last_call_reasoning_tokens

    def get_last_call_total_tokens(self) -> int:
        return self._last_call_total_tokens

    def get_cumulative_prompt_tokens(self) -> int:
        return self._PROMPT_TOKENS

    def get_cumulative_completion_tokens(self) -> int:
        return self._COMPLETION_TOKENS

    def get_cumulative_reasoning_tokens(self) -> int:
        return self._REASONING_TOKENS

    def get_cumulative_total_tokens(self) -> int:
        return self._TOTAL_TOKENS

    def get_last_call_cached_tokens(self) -> int:
        return self._last_call_cached_tokens

    def get_cumulative_cached_tokens(self) -> int:
        return self._CACHED_TOKENS

    def call_cost(self, prompt_tokens: int, response_tokens: int, reasoning_tokens: int = 0,
                  cached_tokens: int = 0) -> Decimal:
        """ the cost of these tokens at the prices of the model, to the token (the estimate_*_cost_by_tokens() round
            each count up to the next 1,000 tokens). cached_tokens are part of prompt_tokens, at the cached price (the
            prompt price when the model has none) """
        cached_price: Decimal = self.get_price_x_1000_cached_prompt_tokens() or self.get_price_x_1000_prompt_tokens()
        result: Decimal = (self.get_price_x_1000_prompt_tokens() * (prompt_tokens - cached_tokens)
                           + cached_price * cached_tokens
                           + self.get_price_x_1000_completion_tokens() * response_tokens
                           + self.get_price_x_1000_reasoning_tokens() * reasoning_tokens) / Decimal(1000)
        return result

    def _add_call_to_totals(self) -> None:
        """ the tokens of the call just made (_last_call_*), added to the totals of this model and of the session """
        self._PROMPT_TOKENS     += self._last_call_prompt_tokens
        self._COMPLETION_TOKENS += self._last_call_response_tokens
        self._REASONING_TOKENS  += self._last_call_reasoning_tokens
        self._TOTAL_TOKENS      += self._last_call_total_tokens
        self._CACHED_TOKENS     += self._last_call_cached_tokens
        cost: Decimal = self.call_cost(self._last_call_prompt_tokens, self._last_call_response_tokens,
                                       self._last_call_reasoning_tokens, self._last_call_cached_tokens)
        label: str = f"{self.get_provider()}/{self.get_model_registry_name()}"
        with _session_lock:
            for totals in (_session, _session["models"].setdefault(label, {"calls": 0, "prompt": 0, "cached": 0,
                                                                           "response": 0, "reasoning": 0,
                                                                           "cost": Decimal("0")})):
                totals["calls"]     += 1
                totals["prompt"]    += self._last_call_prompt_tokens
                totals["cached"]    += self._last_call_cached_tokens
                totals["response"]  += self._last_call_response_tokens
                totals["reasoning"] += self._last_call_reasoning_tokens
                totals["cost"]      += cost

    @staticmethod
    def session_usage() -> dict[str, Any]:
        """ a copy of the totals of the session: calls, prompt (cached: the part of them read from the cache) /
            response / reasoning tokens, cost, and the same for each "provider/model" in "models" """
        with _session_lock:
            result: dict[str, Any] = dict(_session)
            result["models"] = {label: dict(totals) for label, totals in _session["models"].items()}
        return result

    # --- Identity and configuration ---

    def get_provider(self) -> str:
        return self._PROVIDER

    def get_model_registry_name(self) -> str:
        return self._REGISTRY_NAME

    def get_model_name(self) -> str:
        return self._MODEL_NAME

    @classmethod
    def get_api_model_id(cls) -> str:
        """ the model the provider runs, as its API names it, without creating the model: two providers with the same
            id run the same model (AIModelFactory.same_model_elsewhere()). "" = unknown, never compared """
        result: str = ""
        return result

    @classmethod
    def get_same_model_id(cls) -> str:
        """ the id compared with the models of the other providers (cheaper model warning): same_model of its
            section when written (a tag or a name the other providers do not use), else get_api_model_id() """
        result: str = (cls._SAME_MODEL or cls.get_api_model_id()).strip().lower()
        return result

    @classmethod
    def get_required_variables_as_string(cls) -> str:
        return ", ".join(cls.get_required_variables())

    # --- Model parameters with defaults (overrideable by subclasses) ---

    @classmethod
    def get_system_role(cls) -> str:
        """Return the system role for the model.
        New models may have a different system role than the default one (like "user" or "developer").
        """
        return cls._SYSTEM_ROLE

    @classmethod
    def _get_default_stop(cls) -> "str | None":
        return cls._DEFAULT_STOP

    @classmethod
    def _get_default_top_p(cls) -> float:
        return cls._DEFAULT_TOP_P

    @classmethod
    def _get_default_temperature(cls) -> float:
        return cls._DEFAULT_TEMPERATURE

    def get_temperature(self) -> float:
        if self._FIXED_TEMPERATURE is not None:
            return self._FIXED_TEMPERATURE
        return self._temperature

    def set_temperature(self, value: float) -> bool:
        if not (0.0 <= value <= 2.0):
            rm.warning(logger, "MOD-001", f"Invalid temperature {value}: {self._temperature} kept",
                       "Use a value from 0.0 to 2.0 (/parameters set temperature=...)", screen=False)
            return False
        self._temperature = value
        return True

    def get_top_p(self) -> float:
        return self._top_p

    def set_top_p(self, value: float) -> bool:
        if not (0.0 <= value <= 1.0):
            rm.warning(logger, "MOD-002", f"Invalid top_p {value}: {self._top_p} kept",
                       "Use a value from 0.0 to 1.0 (/parameters set top_p=...)", screen=False)
            return False
        self._top_p = value
        return True

    def get_stop(self) -> "str | None":
        return self._stop

    def set_stop(self, value: str) -> bool:
        self._stop = str(value) if value is not None else const.OAI_STOP_DEFAULT
        return True

    def get_reasoning_effort(self) -> str:
        return self._REASONING_EFFORT

    def set_reasoning_effort(self, new_value: str) -> str:
        """
        - Models that don't support reasoning at all (is_reasoning_supported() False) ignore this call.
        - An unrecognized value is ignored, keeping the previous effort.
        - A recognized value the model does not accept (get_reasoning_efforts()) becomes the next stronger one it
          accepts (below the floor: the floor; a gap, e.g. low with none high max: high), or its strongest one
          when there is none stronger (above the ceiling).
        """
        if not self.__class__.is_reasoning_supported():
            logger.debug("Reasoning effort not supported by %s; ignoring '%s'", self.__class__.__name__, new_value)
        elif new_value not in const.REASONING_EFFORT_ORDER:
            rm.warning(logger, "MOD-003", f"Invalid reasoning effort {new_value}: {self._REASONING_EFFORT} kept",
                       f"Use one of {', '.join(const.REASONING_EFFORT_ORDER)} (/reasoningeffort)", screen=False)
        else:
            accepted = self.__class__.get_reasoning_efforts()
            effort = new_value
            if effort not in accepted:
                wanted = const.REASONING_EFFORT_ORDER.index(new_value)
                effort = accepted[-1]
                index = len(accepted) - 1
                while index >= 0 and const.REASONING_EFFORT_ORDER.index(accepted[index]) > wanted:
                    effort = accepted[index]
                    index -= 1
                logger.debug("Reasoning effort %s not accepted by %s (%s): %s", new_value, self.__class__.__name__,
                             " ".join(accepted), effort)
            logger.debug("Setting reasoning effort to %s", effort)
            self._REASONING_EFFORT = effort
        return self._REASONING_EFFORT

    def get_last_reasoning_summary(self) -> str:
        result: str = ""
        if self.__class__.has_reasoning_summary():
            result = self._last_reasoning_summary or ""
        return result

    def get_last_error_message(self) -> str:
        return self._last_error_message

    def get_user_defined_response_tokens(self) -> int:
        return self._USERDEFINED_RESPONSE_TOKENS

    def set_user_defined_response_tokens(self, new_value: int) -> int:
        result: int = new_value
        if result < 1 or result > self.get_max_response_tokens():
            result = self.get_default_response_tokens()
            logger.debug("User-defined response tokens %s is out of range. Setting to MAX default %s", new_value, result)
        else:
            logger.debug("Setting user-defined response tokens to %s", new_value)

        self._USERDEFINED_RESPONSE_TOKENS = result

        return result

    # --- Parameter list (for persistence and UI) ---

    def get_parameter_list(self) -> list[dict]:
        """Return a list of model-specific tunable parameters with name, type, and current value.
        Subclasses should call super().get_parameter_list() and append their own.
        Excluded intentionally (managed at chat level via flat keys):
          - user_defined_response_tokens  (flat: chat_user_defined_response_tokens)
          - reasoning_effort              (flat: reasoning_effort)
        These are shown sepa    ly in /show parameters."""
        return [
            {"name": "temperature", "type": "float", "value": self._temperature},
            {"name": "top_p",       "type": "float", "value": self._top_p},
            {"name": "stop",        "type": "str",   "value": self._stop},
        ]

    def get_default_parameter_list(self) -> list[dict]:
        """Return a list of model-specific parameters with their CLASS-DEFAULT values.
        Subclasses should call super().get_default_parameter_list() and append their own.
        Used by reset_parameters() to restore factory defaults."""
        return [
            {"name": "temperature", "type": "float", "value": self.__class__._get_default_temperature()},
            {"name": "top_p",       "type": "float", "value": self.__class__._get_default_top_p()},
            {"name": "stop",        "type": "str",   "value": self.__class__._get_default_stop()},
        ]

    def reset_parameters(self) -> None:
        """Reset all model-specific parameters to their class defaults: the overrides of the chat are removed from
        its properties section (the chat then follows the defaults of the model)."""
        for param in self.get_default_parameter_list():
            self._apply_parameter(param["name"], param["type"], param["value"])
            if self._properties is not None and self._section:
                self._properties.removeProperty(self._section, self._make_model_param_key(param["name"]))

    def _apply_parameter(self, parameter_name: str, parameter_type: str, parameter_value) -> bool:
        """Apply a parameter value in-memory without persistence.
        Subclasses should override, handle their own parameters, then call super()._apply_parameter().
        Returns True if the parameter was recognised AND the value was valid, False otherwise."""
        if parameter_name == "temperature":
            return self.set_temperature(float(parameter_value))
        elif parameter_name == "top_p":
            return self.set_top_p(float(parameter_value))
        elif parameter_name == "stop":
            return self.set_stop(str(parameter_value))
        elif parameter_name == "user_defined_response_tokens":
            return self.set_user_defined_response_tokens(int(parameter_value)) > 0
        else:
            return False

    def set_parameter(self, parameter_name: str, parameter_type: str, parameter_value) -> bool:
        """Set a parameter by name and auto-save to properties if bound to a conversation.
        Returns True if the parameter was found and set, False otherwise."""
        handled = self._apply_parameter(parameter_name, parameter_type, parameter_value)
        if handled and self._properties is not None and self._section:
            self._save_single_param(parameter_name)
        return handled

    def set_parameter_list(self, params: list[dict]) -> None:
        """Apply a list of parameters. Each entry is {"name": str, "type": str, "value": any}.
        Unknown or unsupported parameters are silently ignored with a debug log.
        Invalid values are ignored with a debug log, keeping the model's default."""
        for param in params:
            name = param.get("name", "")
            ptype = param.get("type", "str")
            value = param.get("value")
            try:
                accepted = self.set_parameter(name, ptype, value)
                if not accepted:
                    rm.warning(logger, "MOD-004", f"Saved parameter {name}={value} not applied by "
                               f"{self._model_label()}: the default is kept",
                               f"Set it again with /parameters set {name}=..., or /parameters reset")
            except (ValueError, TypeError) as e:
                rm.warning(logger, "MOD-005", f"Saved parameter {name}={value} is not valid for {self._model_label()}: "
                           f"the default is kept ({e})", f"Set it again with /parameters set {name}=..., or /parameters reset")

    # --- Conversation binding for model-specific parameter persistence ---

    def _make_model_param_key(self, param_name: str) -> str:
        """Build a property key like 'azure.gpt-4o.temperature' for the current model."""
        return f"{self._PROVIDER}.{self._REGISTRY_NAME}.{param_name}"

    def _save_single_param(self, param_name: str) -> None:
        """Write a single model parameter to the bound properties section."""
        if self._properties is None or not self._section:
            return
        for param in self.get_parameter_list():
            if param["name"] == param_name:
                key   = self._make_model_param_key(param_name)
                value = param["value"]
                if value is None:
                    self._properties.setProperty(self._section, key, "None")
                elif param["type"] == "float":
                    self._properties.setPropertyFloat(self._section, key, float(value))
                elif param["type"] == "int":
                    self._properties.setPropertyInt(self._section, key, int(value))
                else:
                    self._properties.setProperty(self._section, key, str(value))
                break

    def bind_to_conversation(self, section: str, properties) -> None:
        """Bind this model to a conversation section for model-specific parameter persistence.
        Reads existing values from the properties file and applies them (keeping class defaults
        for any key not yet present). Only the overrides are written: a parameter set by a command.
        After this call, set_parameter() auto-saves on every change."""
        if not section or properties is None:
            return

        # Load existing values — _properties is still None so set_parameter() won't auto-save
        params_to_load: list[dict] = []
        for param in self.get_parameter_list():
            key = self._make_model_param_key(param["name"])
            if not properties.has_property(section, key):
                continue
            stored = properties.getProperty(section, key, "")
            if not stored:
                continue
            if stored == "None":
                params_to_load.append({"name": param["name"], "type": param["type"], "value": None})
            elif param["type"] == "float":
                params_to_load.append({"name": param["name"], "type": param["type"], "value": float(stored)})
            elif param["type"] == "int":
                params_to_load.append({"name": param["name"], "type": param["type"], "value": int(stored)})
            else:
                params_to_load.append({"name": param["name"], "type": param["type"], "value": stored})

        self.set_parameter_list(params_to_load)   # no auto-save: _properties still None

        # Enable auto-save for future set_parameter() calls
        self._section    = section
        self._properties = properties

    # --- Cost estimation ---

    def estimate_prompt_cost_by_tokens(self, the_prompt_tokens: int) -> Decimal:
        thousands_tokens = int(the_prompt_tokens / 1000) + 1
        return self.get_price_x_1000_prompt_tokens() * Decimal(str(thousands_tokens))

    def estimate_response_cost_by_tokens(self, the_response_tokens: int) -> Decimal:
        thousands_tokens = int(the_response_tokens / 1000) + 1
        return self.get_price_x_1000_completion_tokens() * Decimal(str(thousands_tokens))

    def estimate_reasoning_cost_by_tokens(self, the_reasoning_tokens: int) -> Decimal:
        thousands_tokens = int(the_reasoning_tokens / 1000) + 1
        return self.get_price_x_1000_reasoning_tokens() * Decimal(str(thousands_tokens))

    # --- Azure-specific getters (backward-compat stubs for non-Azure providers) ---
    # These return empty/None for non-Azure models. Callers that use them
    # (rom_util_AI.py, AITalker.py) only invoke them when an Azure model is active.

    def get_azure_endpoint(self) -> str:
        return ""

    def get_azure_key(self) -> str:
        return ""

    def get_azure_api_version(self) -> str:
        return ""

    def get_azure_url(self) -> str:
        return ""

    def get_azureclient(self) -> Any:
        return None

    def get_model_deployment_name(self) -> str:
        return self._MODEL_NAME

    # --- Utility methods ---

    def messages_to_prompt(self, messages: list[dict]) -> str:
        """Convert a list of chat messages to a prompt string for completions.create."""
        prompt_lines = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                prompt_lines.append(f"[SYSTEM]: {content}")
            elif role == "assistant":
                prompt_lines.append(f"Assistant: {content}")
            else:
                prompt_lines.append(f"User: {content}")
        return "\n".join(prompt_lines) + "\nAssistant:"

    def messages_to_responses_input(self, messages: list[dict]) -> list[dict]:
        """Convert Chat Completions format messages to Responses API input format.

        Responses API uses different content block type names:
          user   text      -> "input_text"
          user   image_url -> "input_image"  (image_url flattened to a direct string)
          user   file      -> "input_file"   (file_data + filename for base64, file_url for http)
          asst   text      -> "output_text"
          system           -> kept as string content
          tool calls / results -> "function_call" / "function_call_output" items
        """
        result = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if msg.get("tool_calls"):
                #tool calls and their results are items of their own
                for call in msg["tool_calls"]:
                    result.append({"type": "function_call", "call_id": call["id"], "name": call["function"]["name"],
                                   "arguments": call["function"]["arguments"] or "{}"})
            elif role == const.ROLE_TOOL:
                result.append({"type": "function_call_output", "call_id": msg.get("tool_call_id", ""),
                               "output": content if isinstance(content, str) else str(content)})
            else:
                if role in ("system", "developer"):
                    if not isinstance(content, str):
                        #memory content is a list of blocks: keep their text, it is the whole system prompt
                        content = "\n".join(block.get("text", "") for block in content if block.get("type") == "text")
                    result.append({"role": "system", "content": content})
                    continue

                if role == "internal":
                    continue

                api_role = "assistant" if role == "assistant" else "user"

                if isinstance(content, str):
                    block_type = "output_text" if api_role == "assistant" else "input_text"
                    converted = [{"type": block_type, "text": content}]
                else:
                    converted = []
                    for block in content:
                        btype = block.get("type", "")
                        if btype == "text":
                            block_type = "output_text" if api_role == "assistant" else "input_text"
                            converted.append({"type": block_type, "text": block.get("text", "")})
                        elif btype == "image_url":
                            url = block.get("image_url", {}).get("url", "")
                            converted.append({"type": "input_image", "image_url": url})
                        elif btype in (const.AIC_TYPE_FILE, "file_url"):
                            url = block.get("file_url", {}).get("url", "")
                            if url.startswith("data:"):
                                filename = block.get("file_url", {}).get("filename") or _filename_from_data_url(url)
                                converted.append({"type": "input_file", "filename": filename, "file_data": url})
                            else:
                                converted.append({"type": "input_file", "file_url": url})

                result.append({"role": api_role, "content": converted})
        return result

    def get_strip_types(self) -> set[str]:
        """Return the AIConversation content types this model cannot accept.

        Handed straight to AIConversation.get_memory_messages_for_ai(strip_types=...) by
        get_messages_for_ai(): AIConversation owns HOW a content type is degraded, this class
        owns WHICH types to degrade, and neither needs to know the other's business.

        The default answers from the capability flags this class already declares, so a model
        supporting everything strips nothing and no subclass has to say a word. Override only
        for a rule the flags cannot express.
        """
        strip_types: set[str] = set()

        if not self.is_vision_supported():
            strip_types.add(const.AIC_TYPE_IMAGE_URL)

        if not self.is_file_supported():
            strip_types.add(const.AIC_TYPE_FILE)

        #tool calls and results go as they are only in a request offering tools (each provider converts them);
        #otherwise as text: Anthropic refuses them in a request without tools
        if not self._offered_tools:
            strip_types.add(const.AIC_TYPE_TOOL_CALL)
            strip_types.add(const.AIC_TYPE_TOOL_RESULT)

        return strip_types

    def get_messages_for_ai(self, conversation: AIConversation, add_sticky: bool = True, add_reasoning: bool = False) -> list[dict[str, Any]]:
        """Return the messages array to send to THIS model, degraded to what it can accept.

        Every provider shares this one implementation; what varies between them is
        get_strip_types(). The conversation is never modified: stripping produces substitutes.

        add_reasoning is passed straight through: whether to feed a model back its own stored
        reasoning is a user preference (/sendreasoning), not a model capability, so this class
        has no opinion on it.
        """
        return conversation.get_memory_messages_for_ai(add_sticky=add_sticky,
                                                       add_reasoning=add_reasoning,
                                                       strip_types=self.get_strip_types())

    def strip_unsupported_blocks_for_chat(self, messages: list[dict]) -> list[dict]:
        """Return a new message list safe for the Chat Completions API on this model.

        Replaces content blocks the current model can't accept with short text
        placeholders so the request is well-formed and the user's question text
        is preserved:
          - 'file' / 'file_url' blocks  -> placeholder, when not is_file_supported()
          - 'image_url'         blocks  -> placeholder, when not is_vision_supported()
        Supported file blocks are rewritten to the Chat Completions schema:
          - base64 file -> {"type": "file", "file": {"filename", "file_data"}}
          - http   file -> text placeholder (Chat Completions has no file URL input)
        The input list and its message dicts are not mutated.
        """
        drop_files  = not self.is_file_supported()
        drop_images = not self.is_vision_supported()

        file_placeholder  = {"type": "text", "text": "[file attachment omitted: current model does not support file input]"}
        image_placeholder = {"type": "text", "text": "[image omitted: current model does not support image input]"}

        out: list[dict] = []
        for msg in messages:
            content = msg.get("content")
            if not isinstance(content, list):
                out.append(msg)
                continue
            new_content = []
            for block in content:
                btype = block.get("type", "") if isinstance(block, dict) else ""
                if drop_files and btype in ("file", "file_url"):
                    new_content.append(file_placeholder)
                elif btype in ("file", "file_url"):
                    url = block.get("file_url", {}).get("url", "")
                    if url.startswith("data:"):
                        filename = block.get("file_url", {}).get("filename") or _filename_from_data_url(url)
                        new_content.append({"type": "file", "file": {"filename": filename, "file_data": url}})
                    else:
                        new_content.append({"type": "text", "text": f"[file attachment omitted: Chat Completions API does not accept file URLs: {url}]"})
                elif drop_images and btype == "image_url":
                    new_content.append(image_placeholder)
                else:
                    new_content.append(block)
            out.append({**msg, "content": new_content})
        return out

    def get_token_count(self, the_string: str) -> int:
        """Return num of tokens from a string. Estimates always use the single representative
        model (const.AIC_MODEL_NAME_FOR_TOKEN_COUNT) rather than the current model name: most model
        names are unknown to tiktoken and would silently fall back to a different encoding,
        so the same text would be counted differently depending on the calling path."""
        num_tokens = count_tokens(the_string or " ", const.AIC_MODEL_NAME_FOR_TOKEN_COUNT)
        return num_tokens

if __name__ == "__main__":
    print("AIModel.py - This is an abstract base class and cannot be instantiated directly.")
