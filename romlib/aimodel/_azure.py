# ------------------------------------------------------------------------------
# File:          _azure.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.91
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

import re
import json
import logging
import httpx
from typing import Any, Mapping, cast
from urllib.parse import urlsplit, urlunsplit
from decimal import Decimal
import openai
from openai import AzureOpenAI, OpenAI

from ..console import rom_messages as rm
from ..console.rom_printing_utils import (printColor, printColorSameLine, printAnswerChunk, ThinkStreamPrinter,
                                          sleep_with_counter_interrupt_with_space)
from ._model import AIModel, conversation_text_only
from . import _const as const
from . import _openai_decoder as oad

logger = logging.getLogger(__name__)


class AIModelAzure(AIModel):
    """
    Intermediate base class for all Azure OpenAI models.
    Handles: Azure client creation and the full get_answer_from_messages() implementation using the OpenAI
    Python SDK.

    The models are defined in azure.models.ini (_ini.py), whose classes set:
        _CONNECTION       - api_key, endpoint, deployment, model, api_version (AIModel._get_connection_setting())
        _FRIENDLY_NAME    - e.g. "Azure GPT-4o"
        _REGISTRY_NAME_OVERRIDE - the section name (the name /model takes)
    Plus pricing/capability class vars inherited from AIModel.
    The endpoint is the resource root; the client mode determines the API base path.
    Existing endpoints ending in /openai/v1/ are accepted and normalized locally.
    """

    _FRIENDLY_NAME: str = ""
    _REGISTRY_NAME_OVERRIDE: "str | None" = None
    _USE_OPENAI_V1_CLIENT: bool = False   # True for models using the /openai/v1 endpoint (e.g. GPT-5.3)
    _API_MODE: str | None = None  # None selects Responses > Completions > Chat.
    _API_KIND: str = "azure"      # azure | openai ([provider] api of its models file): how the client is built

    def __init__(self) -> None:
        errors = self.__class__.get_configuration_errors()
        if errors:
            raise ValueError("Invalid Azure model configuration: " + "; ".join(errors))

        super().__init__()

        connection = self.__class__._get_connection_setting

        self._AZURE_KEY: str            = connection("api_key")[1]
        self._AZURE_ENDPOINT: str       = (self.__class__._openai_endpoint() if self.__class__._API_KIND == "openai"
                                           else self._normalize_endpoint(connection("endpoint")[1]))
        self._AZURE_DEPLOYMENT: str     = connection("deployment")[1].strip()
        self._AZURE_API_VERSION: str    = connection("api_version")[1].strip()
        self._MODEL_NAME: str           = connection("model")[1].strip()
        self._MODEL_FRIENDLY_NAME: str  = self.__class__._FRIENDLY_NAME
        self._PROVIDER: str             = self.__class__._MODELS_PROVIDER or "azure"

        if self.__class__._REGISTRY_NAME_OVERRIDE:
            self._REGISTRY_NAME: str = self.__class__._REGISTRY_NAME_OVERRIDE
        else:
            self._REGISTRY_NAME: str = self._MODEL_NAME

        self._USERDEFINED_RESPONSE_TOKENS: int = self.__class__._DEFAULT_RESPONSE_TOKENS
        self._PROMPT_COST: Decimal      = Decimal('0.0')
        self._RESPONSE_COST: Decimal    = Decimal('0.0')
        self._REASONING_COST: Decimal   = Decimal('0.0')

        timeout_val = const.OAI_OPENAI_TIMEOUT_SECS if hasattr(const, 'OAI_OPENAI_TIMEOUT_SECS') and const.OAI_OPENAI_TIMEOUT_SECS else None

        if self.__class__._API_KIND == "openai":
            # OpenAI or an OpenAI-compatible server: its endpoint as it is; a server without a key gets a placeholder
            client_kwargs: dict[str, Any] = {
                "base_url": self._AZURE_ENDPOINT,
                "api_key":  self._AZURE_KEY or const.OPENAI_NO_KEY,
            }
            if timeout_val:
                client_kwargs["timeout"] = timeout_val
            self._azureopenaiclient = OpenAI(**client_kwargs)
        elif self.__class__._USE_OPENAI_V1_CLIENT:
            client_kwargs: dict[str, Any] = {
                "base_url": self._AZURE_ENDPOINT + "/openai/v1/",
                "api_key":  self._AZURE_KEY,
            }
            if timeout_val:
                client_kwargs["timeout"] = timeout_val
            self._azureopenaiclient = OpenAI(**client_kwargs)
        else:
            client_kwargs: dict[str, Any] = {
                "api_key":        self._AZURE_KEY,
                "api_version":    self._AZURE_API_VERSION,
                "azure_endpoint": self._AZURE_ENDPOINT,
            }
            if timeout_val:
                client_kwargs["timeout"] = timeout_val
            self._azureopenaiclient = AzureOpenAI(**client_kwargs)
            self._azureopenaiclient.api_type    = self._PROVIDER      # type: ignore[attr-defined]  # legacy openai<1.0 attrs
            self._azureopenaiclient.api_key     = self._AZURE_KEY
            self._azureopenaiclient.api_base    = self._AZURE_ENDPOINT   # type: ignore[attr-defined]
            self._azureopenaiclient.api_version = self._AZURE_API_VERSION  # type: ignore[attr-defined]

        # Azure/OpenAI-specific parameters (not supported by Ollama/Claude)
        self._frequency_penalty: float = const.OAI_FREQUENCY_PENALTY_DEFAULT
        self._presence_penalty: float  = const.OAI_PRESENCE_PENALTY_DEFAULT

    @classmethod
    def _get_required_connection_keys(cls) -> list[str]:
        if cls._API_KIND == "openai":
            # the key: always for OpenAI itself (no endpoint written), else only when written (a local server has none)
            endpoint_written = "endpoint" in (cls._CONNECTION or {})
            keys = ["model"] + (["api_key"] if not endpoint_written or "api_key" in (cls._CONNECTION or {}) else [])
            if endpoint_written:
                keys.append("endpoint")
        else:
            keys = ["deployment", "endpoint", "api_key", "model"]
            if not cls._USE_OPENAI_V1_CLIENT:
                keys.append("api_version")
        return keys

    @classmethod
    def _openai_endpoint(cls) -> str:
        """ the base URL of an OpenAI-compatible server as written (no endpoint: OpenAI itself); raises ValueError for
            a URL that is not one """
        written = cls._get_connection_setting("endpoint")[1].strip() or const.OPENAI_DEFAULT_API_BASE
        parsed = urlsplit(written)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname or any(char.isspace() for char in written)
                or parsed.username is not None or parsed.password is not None or "?" in written or "#" in written):
            raise ValueError("expected the base URL of the server, e.g. http://localhost:1234/v1 (no credentials, "
                             "query or fragment)")
        result: str = written.rstrip("/")
        return result

    @classmethod
    def _streams_usage(cls) -> bool:
        """ the server sends the usage at the end of a chat stream when asked (stream_options): Azure and OpenAI
            itself. An OpenAI-compatible server might refuse the parameter: not asked there, its usage is estimated """
        result: bool = cls._API_KIND == "azure" or cls._openai_endpoint() == const.OPENAI_DEFAULT_API_BASE.rstrip("/")
        return result

    @classmethod
    def get_required_variables(cls) -> list[str]:
        # dict.fromkeys: once each, in order (an INI model without a model key reads the deployment env var twice)
        return list(dict.fromkeys(env_var for key in cls._get_required_connection_keys() if (env_var := cls._get_connection_setting(key)[0])))

    @staticmethod
    def _normalize_endpoint(value: str) -> str:
        """Validate URL syntax and return the resource root, without network access."""
        value = value.strip()
        try:
            parsed = urlsplit(value)
            port = parsed.port  # Validate a supplied port before constructing a client.
        except ValueError:
            raise ValueError("expected a valid absolute HTTP(S) resource URL") from None
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or any(char.isspace() for char in value)
            or "\\" in value
            or (port is not None and port == 0)
        ):
            raise ValueError("expected a valid absolute HTTP(S) resource URL")
        if parsed.username is not None or parsed.password is not None or "?" in value or "#" in value:
            raise ValueError("resource URL must not contain credentials, a query string, or a fragment")
        if parsed.path not in ("", "/", "/openai/v1", "/openai/v1/"):
            raise ValueError("expected the resource root (or legacy /openai/v1/ base), without an operation or deployment path")
        return urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))

    @classmethod
    def get_configuration_errors(cls) -> list[str]:
        """Report local configuration errors; never check credentials or deployments online."""
        errors = []
        if not cls._PROVIDER_ENABLED:
            errors.append(f"the provider is off ([provider] enabled = false in {cls._MODELS_FILE})")
        elif not cls._IS_ENABLED:
            errors.append(f"enabled = false in {cls._MODELS_FILE}")
        for key in cls._get_required_connection_keys():
            env_var, value = cls._get_connection_setting(key)
            if not value.strip():
                errors.append(f"{env_var or key}: required value is missing or blank")
        endpoint_var, endpoint = cls._get_connection_setting("endpoint")
        if endpoint.strip() or cls._API_KIND == "openai":
            try:
                if cls._API_KIND == "openai":
                    cls._openai_endpoint()
                else:
                    cls._normalize_endpoint(endpoint)
            except ValueError as exc:
                errors.append(f"{endpoint_var or 'endpoint'}: {exc}")
        try:
            cls.get_api_mode()
        except ValueError as exc:
            errors.append(str(exc))
        return errors

    @classmethod
    def is_configured(cls) -> bool:
        return not cls.get_configuration_errors()

    @classmethod
    def get_api_mode(cls) -> str:
        """Select an enabled API, honoring an explicit override before default priority."""
        supported = {
            "responses": cls.is_response_supported(),
            "completions": cls.is_completion_supported(),
            "chat": cls.is_chat_supported(),
        }
        result = cls._API_MODE
        if result is None:
            if supported["responses"]:
                result = "responses"
            elif supported["completions"]:
                result = "completions"
            elif supported["chat"]:
                result = "chat"
            else:
                raise ValueError(f"{cls.__name__}: no supported API")
        elif result not in supported or not supported[result]:
            raise ValueError(f"{cls.__name__}: unsupported API mode {result!r}")
        return result

    def _chat_tool_definitions(self) -> list[dict[str, Any]]:
        """the offered tools as the chat API takes them"""
        result: list[dict[str, Any]] = []
        for tool in self._offered_tools:
            result.append({"type": "function", "function": {"name": tool["name"], "description": tool["description"],
                                                             "parameters": tool["parameters"]}})
        return result

    def _responses_tool_definitions(self) -> list[dict[str, Any]]:
        """the offered tools as the Responses API takes them"""
        result: list[dict[str, Any]] = []
        for tool in self._offered_tools:
            result.append({"type": "function", "name": tool["name"], "description": tool["description"],
                           "parameters": tool["parameters"]})
        return result

    def _collect_chat_tool_calls(self, tool_calls: Any) -> None:
        """the tool calls of a chat API answer (message.tool_calls) into _last_tool_calls"""
        for tool_call in tool_calls or []:
            function = tool_call.get("function") or {}
            self._last_tool_calls.append({"id": tool_call.get("id", ""), "name": function.get("name", ""),
                                          "arguments": function.get("arguments") or "{}"})

    def _collect_response_tool_calls(self, output: Any) -> None:
        """the function_call items of a Responses API answer into _last_tool_calls"""
        for item in output or []:
            if item.get("type") == "function_call":
                self._last_tool_calls.append({"id": item.get("call_id", ""), "name": item.get("name", ""),
                                              "arguments": item.get("arguments") or "{}"})

    # --- Azure-specific getters (override base stubs) ---

    def get_azure_endpoint(self) -> str:
        """Return the normalized resource root; get_azure_url() includes the API route."""
        return self._AZURE_ENDPOINT

    def get_azure_key(self) -> str:
        return self._AZURE_KEY

    def get_azure_api_version(self) -> str:
        return self._AZURE_API_VERSION

    def get_azure_url(self) -> str:
        """Return the request URL for the selected API, using the client's base URL."""
        route = {
            "responses": "/responses",
            "completions": "/completions",
            "chat": "/chat/completions",
        }[self.get_api_mode()]

        client = self._azureopenaiclient
        base_url = client.base_url
        if (
            not self.__class__._USE_OPENAI_V1_CLIENT
            and route != "/responses"
            and "/deployments" not in base_url.path
        ):
            route = f"/deployments/{self.get_model_deployment_name()}{route}"

        # Match the SDK's relative-path append without discarding the base path.
        url = base_url.copy_with(
            raw_path=base_url.raw_path + httpx.URL(route).raw_path.lstrip(b"/")
        )
        query = cast(Mapping[str, str], client.default_query)
        return str(url.copy_merge_params(query))

    def get_azureclient(self):
        return self._azureopenaiclient

    def get_model_deployment_name(self) -> str:
        return self._AZURE_DEPLOYMENT

    def get_model_name(self) -> str:
        return self._MODEL_NAME

    @classmethod
    def get_api_model_id(cls) -> str:
        """ the model key (the model the deployment runs), else the deployment """
        result: str = (cls._get_connection_setting("model")[1] or cls._get_connection_setting("deployment")[1]).strip()
        return result

    def get_model_registry_name(self) -> str:
        return self._REGISTRY_NAME

    # --- Azure-specific API parameters ---

    def get_frequency_penalty(self) -> float:
        return self._frequency_penalty

    def set_frequency_penalty(self, value: float) -> bool:
        if not (-2.0 <= value <= 2.0):
            rm.warning(logger, "AZ-023", f"Invalid frequency_penalty {value}: {self._frequency_penalty} kept",
                       "Use a value from -2.0 to 2.0 (/parameters set frequency_penalty=...)", screen=False)
            return False
        self._frequency_penalty = value
        return True

    def get_presence_penalty(self) -> float:
        return self._presence_penalty

    def set_presence_penalty(self, value: float) -> bool:
        if not (-2.0 <= value <= 2.0):
            rm.warning(logger, "AZ-024", f"Invalid presence_penalty {value}: {self._presence_penalty} kept",
                       "Use a value from -2.0 to 2.0 (/parameters set presence_penalty=...)", screen=False)
            return False
        self._presence_penalty = value
        return True

    # --- Parameter list (extends base) ---

    def get_parameter_list(self) -> list[dict]:
        params = super().get_parameter_list()
        params.extend([
            {"name": "frequency_penalty", "type": "float", "value": self._frequency_penalty},
            {"name": "presence_penalty",  "type": "float", "value": self._presence_penalty},
        ])
        return params

    def get_default_parameter_list(self) -> list[dict]:
        params = super().get_default_parameter_list()
        params.extend([
            {"name": "frequency_penalty", "type": "float", "value": const.OAI_FREQUENCY_PENALTY_DEFAULT},
            {"name": "presence_penalty",  "type": "float", "value": const.OAI_PRESENCE_PENALTY_DEFAULT},
        ])
        return params

    def _apply_parameter(self, parameter_name: str, parameter_type: str, parameter_value) -> bool:
        if parameter_name == "frequency_penalty":
            return self.set_frequency_penalty(float(parameter_value))
        elif parameter_name == "presence_penalty":
            return self.set_presence_penalty(float(parameter_value))
        else:
            return super()._apply_parameter(parameter_name, parameter_type, parameter_value)

    # --- The main API call method (moved verbatim from AIModel.py) ---

    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True, output_format: dict | None = None) -> str:  # pyright: ignore[reportGeneralTypeIssues]  # function too large for pyright's complexity budget
        """this function take a conversation in input and pass to openai
            it returns a string with the answer. The answer is NOT added to the conversation history
            The conversation should be obtained from the get_memory_messages_for_ai() function
            of the current conversation object (AIConversation).
            But in reality ANY conversation with the same format should work.
            Returns the answer as a string.
            Returns NOANSWER_STRING if no answer has been received.
            print_output controls answer display only in non-streaming mode.
            Streaming always displays text as it arrives. Logging and diagnostics are unaffected.
        """
        import time
        import logging

        def log_request_failure(error: Exception, started: float) -> None:
            if logger.isEnabledFor(logging.DEBUG):
                causes = []
                cause = error
                seen = set()
                while cause is not None and id(cause) not in seen:
                    seen.add(id(cause))
                    # Exception messages can contain URLs, credentials, or request bodies.
                    causes.append(type(cause).__name__)
                    cause = cause.__cause__ or cause.__context__
                logger.debug(
                    "AI request failure elapsed_s=%.3f exception_chain=%s status_code=%s request_id=%s",
                    time.monotonic() - started, " -> ".join(causes),
                    getattr(error, "status_code", None), getattr(error, "request_id", None),
                )

        self._reset_last_call_state()
        logger.debug("Question asked requested...passing to GPT")
        OAI_FREQUENCY_PENALTY: float = self.get_frequency_penalty()
        OAI_PRESENCE_PENALTY: float  = self.get_presence_penalty()

        max_retries, g_delay, backoff_factor = self._retry_settings(self._properties)

        current_retry: int       = 0
        last_retry: int          = 0
        got_answer: bool         = False
        request_finished: bool   = False

        l_user_defined_response_token = self.get_user_defined_response_tokens()
        answer: str              = const.NO_ANSWER_STRING
        response                = None

        # Use the selected API consistently for request construction and decoding.
        api_mode = self.get_api_mode()
        use_chat_api: bool       = api_mode == "chat"
        use_completion_api: bool = api_mode == "completions"
        use_response_api: bool   = api_mode == "responses"
        finish_reason: str | None = None
        finish_description: str | None = None


        while current_retry < max_retries:

            attempt_started = time.monotonic()
            try:
                current_retry += 1
                current_deploy: str = self.get_model_deployment_name()
                logger.debug("Before chatcompletion.create...")
                answer: str = ""

                the_oai_client = self._azureopenaiclient
                OAI_STREAMING_MODE: bool = oai_streaming_mode
                logger.debug(
                    "AI request start model=%s api=%s attempt=%s stream=%s messages=%s "
                    "max_output_tokens=%s timeout=%s sdk_max_retries=%s",
                    current_deploy, api_mode, current_retry, OAI_STREAMING_MODE,
                    len(l_chat_memory), l_user_defined_response_token,
                    getattr(the_oai_client, "timeout", None),
                    getattr(the_oai_client, "max_retries", None),
                )

                if l_chat_memory and len(l_chat_memory) > 0:
                    l_chat_memory[0]["role"] = self.get_system_role()
                    logger.debug("System role set to: %s", l_chat_memory[0]["role"])
                    logger.debug("New Memory: %s", json.dumps(l_chat_memory))
                else:
                    self._last_error_message = "the chat memory is empty"
                    rm.error(logger, "AZ-001", f"Nothing to send to {self._model_label()}: the chat memory is empty",
                             "This should not happen: report it with the log file")
                    answer = const.NO_ANSWER_STRING
                    request_finished = True
                    break

                json_response = None

                #setting parameter - some at openai libraries decide to change parameter names...
                max_token_name: str = self.__class__.get_maxtokens_parameter_name()

                new_temp: float  = self.get_temperature()
                new_top_p: float = self.get_top_p()
                new_stop: "str | None"    = self.get_stop()

                REASONING_EFFORT: str = self.get_reasoning_effort()
                is_reasoning: bool = self.is_reasoning_supported()
                has_reasoning_summary: bool = self.has_reasoning_summary()
                self._last_reasoning_summary = None

                is_top_p_supported: bool = self.is_top_p_supported()
                is_stop_supported: bool  = self.is_stop_supported()

                msg_name: str = ""
                msg_content: str = ""

                if use_chat_api:
                    logger.debug("Using chat API...")
                    msg_name    = const.MSG_NAMES_CHAT
                    msg_content = self.strip_unsupported_blocks_for_chat(l_chat_memory)

                    params = {
                        "model":              current_deploy,
                        msg_name:             msg_content,
                        "frequency_penalty":  OAI_FREQUENCY_PENALTY,
                        "presence_penalty":   OAI_PRESENCE_PENALTY,
                        "stream":             OAI_STREAMING_MODE
                    }

                    if self.is_temperature_supported() and new_temp is not None:
                        params["temperature"] = new_temp

                    if max_token_name:
                        params[max_token_name] = l_user_defined_response_token

                    if is_top_p_supported:
                        params["top_p"] = new_top_p

                    # "None" is the application's persisted no-stop sentinel.
                    if is_stop_supported and new_stop and new_stop != "None":
                        params["stop"] = new_stop

                    if is_reasoning:
                        params["reasoning_effort"] = REASONING_EFFORT
                    if output_format is not None:
                        # COMPLETELY UNTESTED against live Azure/OpenAI providers.
                        params["response_format"] = output_format
                    if self._offered_tools:
                        params["tools"] = self._chat_tool_definitions()
                    if OAI_STREAMING_MODE and self._streams_usage():
                        params["stream_options"] = {"include_usage": True}   # the usage in the last chunk
                    logger.debug("Using chat completions...")
                    self._add_api_params(params)
                    response = the_oai_client.chat.completions.create(**params)
                elif use_completion_api:
                    logger.debug("Using completion API...")
                    msg_name    = const.MSG_NAMES_COMPLETION
                    msg_content = self.messages_to_prompt(l_chat_memory)

                    params = {
                        "model":              current_deploy,
                        msg_name:             msg_content,
                        "stream":             OAI_STREAMING_MODE
                    }
                    params[max_token_name] = l_user_defined_response_token

                    if self.is_temperature_supported() and new_temp is not None:
                        params["temperature"] = new_temp

                    if is_top_p_supported and new_top_p is not None:
                        params["top_p"] = new_top_p

                    if is_stop_supported and new_stop is not None:
                        params["stop"] = new_stop

                    if output_format is not None:
                        fallback_messages = self._messages_with_structured_output_instruction(l_chat_memory, output_format)
                        answer = self.get_answer_from_messages(fallback_messages, oai_streaming_mode, print_output)
                        request_finished = True
                        break

                    logger.debug("Using completions...")
                    self._add_api_params(params)
                    response = the_oai_client.completions.create(**params)

                elif use_response_api:
                    logger.debug("Using response API...")
                    msg_name    = const.MSG_NAMES_RESPONSE
                    msg_content = self.messages_to_responses_input(l_chat_memory)

                    params = {
                        "model":              current_deploy,
                        msg_name:             msg_content,
                        "stream":             OAI_STREAMING_MODE
                    }
                    if is_reasoning and REASONING_EFFORT:
                        params["reasoning"] = {
                            "effort": REASONING_EFFORT,
                            "summary": "auto",
                        }

                    if self.is_temperature_supported() and new_temp is not None:
                        params["temperature"] = new_temp

                    if is_top_p_supported and new_top_p is not None:
                        params["top_p"] = new_top_p

                    if self.get_user_defined_response_tokens() > 0:
                        params["max_output_tokens"] = self.get_user_defined_response_tokens()

                    if self.is_tool_use_supported():
                        tool_use_parm: list[dict[str, Any]] = list(self.get_tools() or []) + self._responses_tool_definitions()
                        if tool_use_parm:
                            logger.debug("Adding tool use instruction: %s", tool_use_parm)
                            params["tools"] = tool_use_parm

                    if output_format is not None:
                        # COMPLETELY UNTESTED against live Azure/OpenAI providers.
                        params["text"] = {"format": self.output_format_to_responses_format(output_format)}

                    logger.debug("Using responses...")
                    self._add_api_params(params)
                    response = the_oai_client.responses.create(**params)
                    logger.debug("AFTER Using responses...")
                else:
                    raise ValueError("No supported API (chat, completion, response) for the model " + self.__class__.__name__)

                logger.debug(
                    "AI request opened elapsed_s=%.3f request_id=%s",
                    time.monotonic() - attempt_started, getattr(response, "_request_id", None),
                )
                if OAI_STREAMING_MODE:

                    logger.debug("STREAMING MODE...")
                    stream_usage: "dict[str, Any] | None" = None    # the usage at the end of the stream, when sent

                    printColorSameLine(f"{self.__class__.__name__}:", "cyan")
                    if use_chat_api:
                        stream_printer = ThinkStreamPrinter()
                        streamed_calls: dict[int, dict[str, str]] = {}
                        for chunk in response:
                            if chunk is not None and getattr(chunk, "usage", None) is not None:
                                stream_usage = json.loads(chunk.model_dump_json())
                            if chunk is not None and chunk.choices is not None and len(chunk.choices) > 0:
                                the_delta: str = chunk.choices[0].delta.content
                                if the_delta is not None:
                                    stream_printer.write(the_delta)
                                    answer = answer + the_delta
                                for call_delta in getattr(chunk.choices[0].delta, "tool_calls", None) or []:
                                    call = streamed_calls.setdefault(call_delta.index, {"id": "", "name": "", "arguments": ""})
                                    call["id"] = call_delta.id or call["id"]
                                    if call_delta.function is not None:
                                        call["name"] += call_delta.function.name or ""
                                        call["arguments"] += call_delta.function.arguments or ""
                        stream_printer.flush()
                        for index in sorted(streamed_calls):
                            self._last_tool_calls.append(streamed_calls[index])
                        # Post-process: extract inline <think> reasoning from streamed answer
                        if has_reasoning_summary:
                            answer, think_content = oad.strip_inline_thinking(answer, orphan_close_tag=True)
                            if think_content:
                                self._last_reasoning_summary = think_content
                    elif use_completion_api:
                        for chunk in response:
                            if chunk is not None and chunk.choices is not None and len(chunk.choices) > 0:
                                the_delta: str = chunk.choices[0].text
                                if the_delta is not None:
                                    printAnswerChunk(the_delta)
                                    answer = answer + the_delta
                    elif use_response_api:
                        stream_status = None
                        event_count = 0
                        first_event_elapsed = None
                        first_text_elapsed = None
                        last_event_at = None
                        response_id = None
                        try:
                            for event in response:
                                last_event_at = time.monotonic()
                                event_count += 1
                                if first_event_elapsed is None:
                                    first_event_elapsed = last_event_at - attempt_started
                                event_response = getattr(event, "response", None)
                                if event_response is not None:
                                    response_id = getattr(event_response, "id", response_id)
                                logger.debug("%s", repr(event))
                                event_type = getattr(event, "type", None)
                                if event_type == "response.output_text.delta":
                                    the_delta = event.delta or ""
                                    if the_delta:
                                        if first_text_elapsed is None:
                                            first_text_elapsed = last_event_at - attempt_started
                                        printAnswerChunk(the_delta)
                                        answer += the_delta
                                elif event_type == "response.output_item.done" and getattr(event.item, "type", None) == "function_call":
                                    self._last_tool_calls.append({"id": event.item.call_id, "name": event.item.name,
                                                                  "arguments": event.item.arguments or "{}"})
                                elif event_type == "response.completed":
                                    stream_status = "completed"
                                    if getattr(event_response, "usage", None) is not None:
                                        stream_usage = json.loads(event_response.model_dump_json())
                                elif event_type in ("response.failed", "response.incomplete"):
                                    stream_status = event_type.removeprefix("response.")
                                    break
                        except openai.APIError as e:
                            log_request_failure(e, attempt_started)
                            stream_status = "interrupted"
                            self._last_error_message = f"Responses stream interrupted: {e}"

                        logger.debug(
                            "AI stream end status=%s response_id=%s events=%s elapsed_s=%.3f "
                            "first_event_s=%s first_text_s=%s idle_since_last_event_s=%s output_chars=%s",
                            stream_status, response_id, event_count,
                            time.monotonic() - attempt_started, first_event_elapsed, first_text_elapsed,
                            time.monotonic() - last_event_at if last_event_at is not None else None,
                            len(answer),
                        )
                        if stream_status != "completed":
                            if stream_status != "interrupted":
                                self._last_error_message = (
                                    f"Responses stream {stream_status}."
                                    if stream_status else
                                    "Responses stream ended without a completion event."
                                )
                            print("")
                            rm.error(logger, "AZ-002", f"The answer of {self._model_label()} stopped before the end: "
                                     f"{self._last_error_message}", "Send the request again with /submit")
                            # Partial text may already be displayed. Do not replay the request
                            # or expose that text as a successfully completed answer.
                            answer = const.NO_ANSWER_STRING
                            request_finished = True
                            break

                    print("")

                    if stream_usage is not None:
                        # the usage the server sent at the end of the stream
                        self._last_call_prompt_tokens    = oad.get_prompt_tokens(stream_usage)
                        self._last_call_response_tokens  = oad.get_completion_tokens(stream_usage)
                        self._last_call_reasoning_tokens = oad.get_reasoning_tokens(stream_usage)
                        self._last_call_cached_tokens    = oad.get_cached_tokens(stream_usage)
                        self._last_call_total_tokens     = oad.get_total_tokens(stream_usage)
                    else:
                        # no usage in the stream (an OpenAI-compatible server, the completions API): estimated
                        self._last_call_prompt_tokens    = self.get_token_count(conversation_text_only(l_chat_memory))
                        self._last_call_response_tokens  = self.get_token_count(answer)
                        self._last_call_reasoning_tokens = 0
                        self._last_call_total_tokens     = self._last_call_prompt_tokens + self._last_call_response_tokens

                else:
                    logger.debug("NOT streaming mode...")
                    json_response = json.loads(response.model_dump_json(indent=2))

                    logger.debug("JSON: %s", json_response)
                    logger.debug("After openai call...")
                    if use_chat_api:
                        answer = oad.get_answer(json_response, orphan_close_tag=has_reasoning_summary)
                        try:
                            self._collect_chat_tool_calls(json_response["choices"][0].get("message", {}).get("tool_calls"))
                        except (KeyError, IndexError, TypeError):
                            logger.debug("No message in chat response.")
                        try:
                            finish_reason = json_response["choices"][0].get("finish_reason")
                        except Exception:
                            logger.debug("No finish_reason in chat response.")
                            finish_reason = None
                            finish_description = ""

                    elif use_completion_api:
                        answer = oad.get_answer_from_completion(json_response)
                        try:
                            finish_reason = json_response["choices"][0].get("finish_reason")
                        except Exception:
                            logger.debug("No finish_reason in completion response.")
                            finish_reason = None
                            finish_description = ""

                    elif use_response_api:
                        if oad.is_response_incomplete(json_response):
                            logger.debug("Response is incomplete.")
                            finish_reason = oad.get_status(json_response)
                            finish_description = oad.describe_incompleteness(json_response)
                            answer = const.NO_ANSWER_STRING
                        else:
                            logger.debug("Response is complete.")
                            answer = oad.get_answer_from_response(json_response)
                            self._collect_response_tool_calls(json_response.get("output"))
                            finish_reason = oad.get_status(json_response)

                    normal_completion: bool = (finish_reason is None)
                    normal_completion = normal_completion or (finish_reason or "").lower() in ("stop", "completed", "tool_calls")
                    normal_completion = normal_completion and oad.is_response_complete(json_response)

                    # <<< INSERT: check finish_reason (non-streaming) >>>
                    if finish_reason:
                        logger.debug("finish_reason: %s", finish_reason)
                        fr: str = str(finish_reason).lower()
                        if fr == "length":
                            finish_description = "The model's output was cut off because it reached the maximum token limit."
                        elif fr in ("stop", "completed"):
                            # normal completion (chat/completion use "stop", response API uses "completed")
                            finish_description = "The model completed successfully."
                        elif fr in ("function_call", "tool_call"):
                            # extract function call payload if present and handle it
                            finish_description = json_response["choices"][0].get("message", {}).get("function_call") or json_response["choices"][0].get("function_call")
                            logger.debug("Model requested function call: %s", finish_description)
                            # TODO: surface func to caller for execution
                        elif "filter" in fr or fr in ("content_filter", "filtered", "blocked"):
                            finish_description = oad.get_content_filter_results(json_response) or "no category given"
                            # mark as filtered in logs / return a safe message

                        if not normal_completion:
                            self._last_error_message = f"{finish_reason}: {finish_description}"
                            if "filter" in fr or fr in ("content_filter", "filtered", "blocked"):
                                rm.error(logger, "AZ-005", f"The answer was blocked by the Azure content filter: "
                                         f"{finish_description}", "Rephrase the request, then send it again")
                            elif answer == const.NO_ANSWER_STRING:
                                rm.error(logger, "AZ-003", f"No answer from {self._model_label()}: it stopped before "
                                         f"the end ({finish_reason}: {finish_description})",
                                         "Raise /responsetokens or lower /reasoningeffort, then /submit")
                            else:
                                rm.warning(logger, "AZ-004", f"The answer of {self._model_label()} is incomplete "
                                           f"({finish_reason}: {finish_description})",
                                           "Raise /responsetokens or lower /reasoningeffort, then /submit")

                    else:
                        # finish_reason is None: may be streaming or not provided
                        logger.debug("No finish_reason provided (None).")

                    #add the reasoning summary if present so the caller can log it calling get_last_reasoning_summary()
                    if has_reasoning_summary and use_response_api:
                        self._last_reasoning_summary = oad.get_reasoning_summary(json_response)
                    elif has_reasoning_summary and use_chat_api:
                        self._last_reasoning_summary = oad.get_reasoning_summary(json_response, orphan_close_tag=True)
                    else:
                        self._last_reasoning_summary = None

                    self._last_call_prompt_tokens    = oad.get_prompt_tokens(json_response)
                    self._last_call_response_tokens  = oad.get_completion_tokens(json_response)
                    self._last_call_reasoning_tokens = oad.get_reasoning_tokens(json_response)
                    self._last_call_cached_tokens    = oad.get_cached_tokens(json_response)
                    self._last_call_total_tokens     = oad.get_total_tokens(json_response)

                    if print_output and not (self._last_tool_calls and answer in (None, "", const.NO_ANSWER_STRING)):
                        if self._last_reasoning_summary and len(self._last_reasoning_summary.strip()) > 0:
                            printColor(f"Reasoning: {self._last_reasoning_summary.strip()}", "gray")
                        printColorSameLine(f"{self.__class__.__name__}:", "cyan")
                        printColor(answer, "green")

                logger.debug("BOT: %s", answer)

                self._add_call_to_totals()

                if answer and answer != const.NO_ANSWER_STRING:
                    self._last_error_message = ""
                got_answer = True
                break

            except openai.APITimeoutError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione

                if current_retry < max_retries:
                    self._report_retry("Timeout", current_retry, max_retries, g_delay, eccezione)
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "AZ-006", f"No answer from {self._model_label()}: the request timed out "
                             f"(attempts: {current_retry}) ({eccezione})",
                             "Retry later with /submit, or choose another model with /model")

                continue

            except openai.APIConnectionError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry

                if response is not None:
                    logger.debug("Response: %s", response)

                underlying = e.__cause__ or e.__context__ or e
                logger.debug("APIConnectionError %r, underlying %s: %r", e, type(underlying).__name__, underlying)

                eccezione: str = str(e)
                self._last_error_message = eccezione
                if current_retry < max_retries:
                    self._report_retry("Connection error", current_retry, max_retries, g_delay,
                                       f"{eccezione} ({type(underlying).__name__})")
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                elif isinstance(underlying, httpx.RemoteProtocolError):
                    # the server was reached and the request sent: it (or something on the way) closed the connection
                    if oai_streaming_mode:
                        closed_action = "Send it again with /submit; if it happens again, check the network / VPN"
                    else:
                        closed_action = ("Turn streaming on (/streaming on): without it the connection stays silent "
                                         "until the whole answer is ready and may be closed on the way; then /submit")
                    rm.error(logger, "AZ-025", f"The server of {self._model_label()} closed the connection without "
                             f"answering; the model may have worked on the request and the tokens may be billed "
                             f"({eccezione} {type(underlying).__name__})", closed_action)
                else:
                    rm.error(logger, "AZ-007", f"Cannot reach the Azure endpoint of {self._model_label()} "
                             f"({eccezione} {type(underlying).__name__})",
                             "Check the network / VPN and the endpoint variable of this model (/show env), then /submit")
                continue

            except openai.BadRequestError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry
                current_retry  = max_retries + 1

                if response is not None:
                    logger.debug("Response: %s", response)

                # Parse content filter details if available
                filter_msg = oad.parse_content_filter_exception(e)
                self._last_error_message = filter_msg
                if filter_msg.startswith("Azure Content Filter"):
                    rm.error(logger, "AZ-008", f"The request was blocked by the Azure content filter: {filter_msg}",
                             "Rephrase the request (or the system prompt), then send it again")
                else:
                    rm.error(logger, "AZ-009", f"{self._model_label()} refused the request: {filter_msg}",
                             "Check the model parameters (/show parameters) and the attachments, then /submit; "
                             "if it repeats, choose another model with /model")

                continue

            except openai.AuthenticationError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry
                current_retry  = max_retries + 1

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione
                rm.error(logger, "AZ-010", f"The API key of {self._model_label()} was refused ({eccezione})",
                         "Check the key variable of this model (/show env), then /submit")
                continue

            except openai.PermissionDeniedError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry
                current_retry = max_retries + 1

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione
                rm.error(logger, "AZ-011", f"Access to {self._model_label()} was denied ({eccezione})",
                         "Check that the key may use this deployment (Azure portal), or choose another model with /model")
                continue

            except openai.RateLimitError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione
            
              # Try to extract wait time from HTTP response headers first
                retry_after_from_header: int = 0
                if e.response is not None:
                    headers = e.response.headers
                    retry_after_header = headers.get("retry-after")
                    remaining_requests = headers.get("x-ratelimit-remaining-requests")
                    remaining_tokens = headers.get("x-ratelimit-remaining-tokens")
                    reset_requests = headers.get("x-ratelimit-reset-requests")
                    reset_tokens = headers.get("x-ratelimit-reset-tokens")
                    logger.debug("Rate limit headers - retry-after: %s, remaining-requests: %s, remaining-tokens: %s, "
                                 "reset-requests: %s, reset-tokens: %s", retry_after_header, remaining_requests,
                                 remaining_tokens, reset_requests, reset_tokens)
                    if retry_after_header:
                        try:
                            retry_after_from_header = int(float(retry_after_header)) + 1
                        except (ValueError, TypeError):
                            retry_after_from_header = 0
                    elif reset_tokens:
                        # TPM limit hit: parse x-ratelimit-reset-tokens (e.g. "42s", "1m12s")
                        retry_after_from_header = AIModelAzure._parse_reset_duration(reset_tokens) + 1
                        logger.debug("TPM limit: token bucket resets in %ss (from x-ratelimit-reset-tokens: %s)",
                                     retry_after_from_header, reset_tokens)

                if "maximum context length" in eccezione:
                    logger.debug("The conversation is too long for the model")
                elif retry_after_from_header > 0:
                    g_delay = retry_after_from_header
                    logger.debug("Using retry-after header: waiting %s seconds", g_delay)
                elif "Please retry after" in eccezione:
                    match = re.search(r'Please retry after\s+(\d+(?:\.\d+)?)\s*(?:second|sec)', eccezione, re.IGNORECASE)
                    if match:
                        g_delay = int(float(match.group(1))) + 1
                    else:
                        logger.debug("Could not parse retry delay from: %s", eccezione)
                        g_delay *= backoff_factor
                elif "no_kv_space" in eccezione:
                    logger.debug("The server has no KV cache space left")
                else:
                    g_delay *= backoff_factor

                if current_retry < max_retries:
                    self._report_retry("Rate limit", current_retry, max_retries, g_delay, eccezione)
                    sleep_with_counter_interrupt_with_space(g_delay)
                    printColor("Retrying...", "blue")
                elif "maximum context length" in eccezione:
                    rm.error(logger, "AZ-012", f"The conversation is too long for {self._model_label()} ({eccezione})",
                             "Lower /maxmessages or start a /newtopic, then /submit")
                elif "no_kv_space" in eccezione:
                    rm.error(logger, "AZ-013", f"The Azure server has no memory (KV cache) left for "
                             f"{self._model_label()} ({eccezione})", "Lower /responsetokens and /submit, or retry later")
                else:
                    rm.error(logger, "AZ-014", f"Rate limit of {self._model_label()} reached (attempts: {current_retry}) "
                             f"({eccezione})", "Wait a minute and /submit, or choose another model with /model")

                continue

            except openai.ConflictError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry

                eccezione: str = str(e)
                if response is not None:
                    logger.debug("Response: %s", response)

                self._last_error_message = eccezione

                g_delay *= backoff_factor

                if current_retry < max_retries:
                    self._report_retry("Conflict error", current_retry, max_retries, g_delay, eccezione)
                    sleep_with_counter_interrupt_with_space(g_delay)
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "AZ-015", f"No answer from {self._model_label()}: conflict error "
                             f"(attempts: {current_retry}) ({eccezione})", "Retry later with /submit")

                continue

            except openai.InternalServerError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione

                server_error_delay: int = 5  # fixed short delay — exponential backoff is pointless for server-side errors
                if current_retry < max_retries:
                    self._report_retry("Server error", current_retry, max_retries, server_error_delay, eccezione)
                    sleep_with_counter_interrupt_with_space(server_error_delay)
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "AZ-016", f"The Azure server failed (attempts: {current_retry}) for "
                             f"{self._model_label()} ({eccezione})",
                             "Retry later with /submit, or choose another model with /model")

                continue

            except openai.APIStatusError as e:
                log_request_failure(e, attempt_started)
                last_retry    = current_retry
                current_retry = max_retries + 1

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione
                rm.error(logger, "AZ-017", f"Azure returned an error for {self._model_label()} ({eccezione})",
                         "Retry with /submit; if it repeats, check the model variables (/show env) or choose "
                         "another model with /model")
                continue

            except openai.APIResponseValidationError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry
                current_retry = max_retries + 1

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione
                rm.error(logger, "AZ-018", f"Unexpected answer format from Azure for {self._model_label()} "
                         f"({eccezione})", "Retry with /submit; if it repeats, report it with the log file", exc=e)
                continue

            except openai.APIError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry
                current_retry = max_retries + 1

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione
                rm.error(logger, "AZ-019", f"Azure API error for {self._model_label()} ({eccezione})",
                         "Retry with /submit; if it repeats, choose another model with /model", exc=e)
                continue

            except openai.OpenAIError as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry
                current_retry = max_retries + 1

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione
                rm.error(logger, "AZ-020", f"OpenAI library error for {self._model_label()} ({eccezione})",
                         "Retry with /submit; if it repeats, report it with the log file", exc=e)
                continue

            except Exception as e:
                log_request_failure(e, attempt_started)
                last_retry     = current_retry
                current_retry = max_retries + 1

                if response is not None:
                    logger.debug("Response: %s", response)

                eccezione: str = str(e)
                self._last_error_message = eccezione
                rm.error(logger, "AZ-021", f"Unexpected error calling {self._model_label()}: "
                         f"{type(e).__name__}: {eccezione}",
                         "Retry with /submit; if it repeats, report it with the log file", exc=e)
                continue
            finally:
                logger.debug("AI request attempt end attempt=%s elapsed_s=%.3f",
                             last_retry or current_retry, time.monotonic() - attempt_started)

        if not got_answer and not request_finished:
            # every failed attempt has been reported; no attempt at all only with MAX_CHAT_RETRY < 1
            if last_retry == 0:
                self._last_error_message = f"MAX_CHAT_RETRY is {max_retries}"
                rm.error(logger, "AZ-022", f"No request sent to {self._model_label()}: MAX_CHAT_RETRY is {max_retries}",
                         "Set MAX_CHAT_RETRY to 1 or more in the [Global] section of the properties file")
            answer = const.NO_ANSWER_STRING

        return answer
    ### end of get_answer_from_messages()


    def _get_structured_answer_from_messages(
        self,
        l_chat_memory: list[dict[str, str]],
        output_format: dict,
        oai_streaming_mode: bool = False,
        print_output: bool = True,
        fallback_to_prompt: bool = True,
    ) -> str:
        # COMPLETELY UNTESTED against live Azure/OpenAI providers.
        return self.get_answer_from_messages(
            l_chat_memory,
            oai_streaming_mode=oai_streaming_mode,
            print_output=print_output,
            output_format=output_format,
        )

    @staticmethod
    def _parse_reset_duration(reset_value: str) -> int:
        """Parse x-ratelimit-reset-tokens/requests values like '42s', '1m12s', '2m' into seconds."""
        if not reset_value:
            return 0
        total_seconds = 0
        match_m = re.search(r'(\d+)m', reset_value)
        match_s = re.search(r'(\d+(?:\.\d+)?)s', reset_value)
        if match_m:
            total_seconds += int(match_m.group(1)) * 60
        if match_s:
            total_seconds += int(float(match_s.group(1)))
        return total_seconds
