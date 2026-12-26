# ------------------------------------------------------------------------------
# File:          _claude.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.92
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
Intermediate base class for all Anthropic Claude models.
Handles: Anthropic client creation, message format conversion (OpenAI->Anthropic),
streaming and non-streaming calls, token tracking, and retry logic.

The models are defined in claude.models.ini (native Anthropic API) and claude-azure.models.ini (Azure AI Foundry,
endpoint set), _ini.py, whose classes set:
    _ANTHROPIC_MODEL_ID   - e.g. "claude-sonnet-4-5-20250929"
    _FRIENDLY_NAME        - e.g. "Claude Sonnet 4.5"
    _CONNECTION           - api_key, endpoint (AIModel._get_connection_setting())
    _PROVIDER_NAME        - "claude" (default) or "claude-azure": the provider of the file
Plus pricing/capability class vars inherited from AIModel.
"""
import json
import re
import logging
from typing import Any
from decimal import Decimal
import anthropic

from ..console.rom_printing_utils import (printColor, printColorSameLine, printAnswerChunk,
                                          sleep_with_counter_interrupt_with_space)
from ..console import rom_messages as rm
from ._model import AIModel
from . import _const as const

logger = logging.getLogger(__name__)

SAMPLING_PARAMETERS: tuple[str, ...] = ("temperature", "top_p")   # of AIModel: never sent to Claude, nor shown


def _without_sampling(params: list[dict]) -> list[dict]:
    """ the parameters of the list a Claude request can send """
    result: list[dict] = []
    for param in params:
        if param["name"] not in SAMPLING_PARAMETERS:
            result.append(param)
    return result


def _asks_for_tools(content: list) -> bool:
    """ the content of an assistant turn holds a tool call: a block of the API, or one made from the calls of a chat """
    result: bool = False
    for block in content:
        block_type = block.get("type") if isinstance(block, dict) else getattr(block, "type", "")
        if block_type == "tool_use":
            result = True
    return result


def _x_api_key_auth(api_key: "str | None"):
    """ the auth function of the HTTP client for a custom endpoint (Azure AI Foundry): the SDK sends the key as
        Authorization: Bearer, Foundry reads it in X-Api-Key (where the SDK's own AnthropicFoundry client sends it) """
    def send_x_api_key(request):
        if request.headers.get("Authorization") == f"Bearer {api_key}":
            del request.headers["Authorization"]
            request.headers["X-Api-Key"] = api_key
        return request
    return send_x_api_key


class AIModelClaude(AIModel):
    """
    Intermediate base class for all Anthropic Claude models.
    Mirrors AIModelAzure but for Anthropic's Messages API.
    """

    _ANTHROPIC_MODEL_ID: str = ""
    _FRIENDLY_NAME: str = ""
    _PROVIDER_NAME: str = const.CLAUDE_MODEL_PROVIDER     # the provider of the INI file, not guessed from the endpoint

    # --- Claude pricing (per 1K tokens) ---
    _PRICE_X_1000_PROMPT_TOKENS: Decimal = Decimal('0.0')
    _PRICE_X_1000_COMPLETION_TOKENS: Decimal = Decimal('0.0')
    _PRICE_X_1000_REASONING_TOKENS: Decimal = Decimal('0.0')

    # --- Default capabilities ---
    _IS_VISION_SUPPORTED: bool = True
    _IS_AUDIO_SUPPORTED: bool = False
    _IS_REASONING_SUPPORTED: bool = False
    _HAS_REASONING_SUMMARY: bool = False
    _IS_CHAT_SUPPORTED: bool = True
    _IS_COMPLETION_SUPPORTED: bool = False
    _IS_RESPONSE_SUPPORTED: bool = False
    _IS_TOP_P_SUPPORTED: bool = True
    _IS_STOP_SUPPORTED: bool = True

    # --- Default token limits ---
    _MAX_TOTAL_TOKENS: int = 200000
    _DEFAULT_RESPONSE_TOKENS: int = 8192
    _MAX_RESPONSE_TOKENS: int = 8192

    # the turn that asked for tools, sent back as it is in the next round: {"ids", "content"} (None = none)
    _tool_turn: "dict | None" = None

    # thinking key of the models files: adaptive (Opus 4.7 and later, the 5 family: a budget is refused) | budget (older)
    _THINKING_TYPE: str = "adaptive"

    def __init__(self) -> None:
        if not self.__class__.is_configured():
            raise ValueError(
                "Model is not configured properly. Check environment variables. "
                + self.__class__.get_required_variables_as_string()
            )

        super().__init__()

        # --- API key, and the base URL of Azure AI Foundry (no endpoint = native Anthropic API) ---
        self._ANTHROPIC_API_KEY: str | None = self.__class__._get_connection_setting("api_key")[1]
        self._ANTHROPIC_BASE_URL: str | None = self.__class__._get_connection_setting("endpoint")[1] or None

        # --- Model identity ---
        self._MODEL_NAME: str = self.__class__._ANTHROPIC_MODEL_ID
        self._MODEL_FRIENDLY_NAME: str = self.__class__._FRIENDLY_NAME
        self._REGISTRY_NAME: str = self._MODEL_NAME
        self._PROVIDER: str = self.__class__._PROVIDER_NAME

        # --- Response tokens ---
        self._USERDEFINED_RESPONSE_TOKENS: int = self.__class__._DEFAULT_RESPONSE_TOKENS
        self._PROMPT_COST: Decimal = Decimal('0.0')
        self._RESPONSE_COST: Decimal = Decimal('0.0')
        self._REASONING_COST: Decimal = Decimal('0.0')

        # --- Create Anthropic client ---
        client_kwargs: dict[str, Any] = {
            "api_key": self._ANTHROPIC_API_KEY,
        }
        if self._ANTHROPIC_BASE_URL:
            client_kwargs["base_url"] = self._ANTHROPIC_BASE_URL
            client_kwargs["http_client"] = anthropic.DefaultHttpxClient(auth=_x_api_key_auth(self._ANTHROPIC_API_KEY))
        if const.CLAUDE_DEFAULT_API_TIMEOUT_SECS:
            client_kwargs["timeout"] = const.CLAUDE_DEFAULT_API_TIMEOUT_SECS

        self._anthropic_client = anthropic.Anthropic(**client_kwargs)

        logger.info(
            "Initialized Claude model: %s (base_url=%s)",
            self._MODEL_NAME,
            'Azure' if self._ANTHROPIC_BASE_URL else 'native'
        )

    # --- Configuration ---

    @classmethod
    def get_required_variables(cls) -> list[str]:
        result = [env_var for key in ("api_key", "endpoint") if (env_var := cls._get_connection_setting(key)[0])]
        return result

    @classmethod
    def get_api_model_id(cls) -> str:
        result: str = cls._ANTHROPIC_MODEL_ID
        return result

    @classmethod
    def is_configured(cls) -> bool:
        # endpoint: only for Azure AI Foundry; when written it must have a value
        result = cls.is_enabled() and bool(cls._get_connection_setting("api_key")[1]) and \
                 ("endpoint" not in (cls._CONNECTION or {}) or bool(cls._get_connection_setting("endpoint")[1]))
        return result

    # --- Parameter list: without the sampling parameters (API version 2026-10-21 refuses them on every model) ---

    def get_parameter_list(self) -> list[dict]:
        result: list[dict] = _without_sampling(super().get_parameter_list())
        return result

    def get_default_parameter_list(self) -> list[dict]:
        result: list[dict] = _without_sampling(super().get_default_parameter_list())
        return result

    def _apply_parameter(self, parameter_name: str, parameter_type: str, parameter_value) -> bool:
        result: bool = False
        if parameter_name not in SAMPLING_PARAMETERS:
            result = super()._apply_parameter(parameter_name, parameter_type, parameter_value)
        return result

    # --- Message format conversion ---

    def _convert_content_to_anthropic(self, content) -> list:
        """Convert an OpenAI-format content value to a list of Anthropic content blocks.

        OpenAI text:      str  →  [{"type": "text", "text": ...}]
        OpenAI image_url (base64)  →  [{"type": "image", "source": {"type": "base64", ...}}]
        OpenAI image_url (http)    →  [{"type": "image", "source": {"type": "url", ...}}]
        OpenAI file_url  (base64)  →  [{"type": "document", "source": {"type": "base64", ...}}]
        OpenAI file_url  (http)    →  [{"type": "document", "source": {"type": "url", ...}}]
        """
        if isinstance(content, str):
            return [{"type": "text", "text": content}]

        anthropic_blocks = []
        for block in content:
            block_type = block.get("type", "")
            if block_type == "text" and block.get("text", ""):
                # an empty text block is refused by the API: an image or a file sent without text has one
                anthropic_blocks.append({"type": "text", "text": block.get("text", "")})
            elif block_type == "image_url":
                url = block.get("image_url", {}).get("url", "")
                if url.startswith("data:"):
                    parts = url.split(";base64,", 1)
                    media_type = parts[0].replace("data:", "") if len(parts) == 2 else "image/jpeg"
                    data = parts[1] if len(parts) == 2 else ""
                    anthropic_blocks.append({
                        "type": "image",
                        "source": {"type": "base64", "media_type": media_type, "data": data}
                    })
                else:
                    anthropic_blocks.append({
                        "type": "image",
                        "source": {"type": "url", "url": url}
                    })
            elif block_type in (const.AIC_TYPE_FILE, "file_url"):
                url = block.get("file_url", {}).get("url", "")
                if url.startswith("data:"):
                    parts = url.split(";base64,", 1)
                    media_type = parts[0].replace("data:", "") if len(parts) == 2 else "application/octet-stream"
                    data = parts[1] if len(parts) == 2 else ""
                    document = {
                        "type": "document",
                        "source": {"type": "base64", "media_type": media_type, "data": data}
                    }
                else:
                    document = {
                        "type": "document",
                        "source": {"type": "url", "url": url}
                    }
                file_name = block.get("file_url", {}).get("filename")
                if file_name:
                    document["title"] = file_name
                anthropic_blocks.append(document)
        return anthropic_blocks

    def set_offered_tools(self, tools: "list[dict[str, Any]] | None") -> None:
        """Without tools the turn kept for the tool loop is forgotten"""
        super().set_offered_tools(tools)
        if not self._offered_tools:
            self._tool_turn = None

    def _tool_definitions(self) -> list[dict[str, Any]]:
        """the offered tools as the Messages API takes them"""
        result: list[dict[str, Any]] = []
        for tool in self._offered_tools:
            result.append({"name": tool["name"], "description": tool["description"], "input_schema": tool["parameters"]})
        return result

    def _tool_use_content(self, tool_calls: list[dict]) -> list:
        """the assistant content of tool calls: the turn that asked them as the API returned it (its thinking blocks
        with their signature must come back unchanged), else tool_use blocks made from the calls"""
        ids = [call["id"] for call in tool_calls]
        if self._tool_turn is not None and self._tool_turn["ids"] == ids:
            result: list = list(self._tool_turn["content"])
        else:
            result = []
            for call in tool_calls:
                result.append({"type": "tool_use", "id": call["id"], "name": call["function"]["name"],
                               "input": json.loads(call["function"]["arguments"] or "{}")})
        return result

    def _collect_tool_calls(self, message: Any) -> None:
        """the tool_use blocks of an answer into _last_tool_calls; the turn is kept to be sent back as it is"""
        for block in message.content:
            if block.type == "tool_use":
                self._last_tool_calls.append({"id": block.id, "name": block.name, "arguments": json.dumps(block.input)})
        if self._last_tool_calls:
            self._tool_turn = {"ids": [call["id"] for call in self._last_tool_calls], "content": list(message.content)}

    def _convert_messages_to_anthropic(self, l_chat_memory: list[dict]) -> tuple:
        """
        Convert OpenAI-format messages to Anthropic format.
        Returns (system_prompt, messages_list).

        Anthropic differences:
        - system message is a separate parameter, not in messages list
        - messages must alternate user/assistant
        - first message must be user role
        - image/file content blocks use Anthropic schema (not OpenAI image_url/file_url)
        """
        system_prompt = ""
        messages = []

        for msg in l_chat_memory:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            # Extract system/developer as system prompt
            if role in ("system", "developer"):
                if not isinstance(content, str):
                    #memory content is a list of blocks: keep their text, it is the whole system prompt
                    content = "\n".join(block.get("text", "") for block in content if block.get("type") == "text")
                system_prompt = content
                continue

            # Skip internal messages
            if role == "internal":
                continue

            if msg.get("tool_calls"):
                anthropic_role = "assistant"
                anthropic_content = self._tool_use_content(msg["tool_calls"])
            elif role == const.ROLE_TOOL:
                #the results of one turn end up in one user message: consecutive same-role messages are merged below
                anthropic_role = "user"
                anthropic_content = [{"type": "tool_result", "tool_use_id": msg.get("tool_call_id", ""),
                                      "content": content if isinstance(content, str) else str(content)}]
            else:
                # Map to Anthropic roles
                anthropic_role = "assistant" if role == "assistant" else "user"
                anthropic_content = self._convert_content_to_anthropic(content)

            # Ensure alternating roles: merge consecutive same-role messages
            if messages and messages[-1]["role"] == anthropic_role:
                prev = messages[-1]["content"]
                if isinstance(prev, str):
                    prev = [{"type": "text", "text": prev}]
                messages[-1]["content"] = prev + anthropic_content
            else:
                messages.append({"role": anthropic_role, "content": anthropic_content})

        # Anthropic requires first message to be user role
        if messages and messages[0]["role"] != "user":
            messages.insert(0, {"role": "user", "content": [{"type": "text", "text": "Hello."}]})

        # A request ending with an answer (/submit after an answer) is a prefill, refused from Opus 4.6 on: the answers at
        # the end are not sent, the model answers the question again. A turn asking for tools still waits for its results
        while messages and messages[-1]["role"] == "assistant" and not _asks_for_tools(messages[-1]["content"]):
            messages.pop()

        # Ensure at least one message
        if not messages:
            messages = [{"role": "user", "content": [{"type": "text", "text": "Hello."}]}]

        return system_prompt, messages

    def _thinking_params(self, max_tokens: int) -> dict:
        """ the keys of the request that ask for thinking. adaptive: the model decides how much, /reasoningeffort is the
            effort; the text comes back only when asked (display). budget: half of the response tokens, 1024 at least and
            below max_tokens, else no thinking """
        result: dict = {}
        if self.is_reasoning_supported():
            if self.__class__._THINKING_TYPE == "adaptive":
                result["thinking"] = {"type": "adaptive"}
                if self.has_reasoning_summary():
                    result["thinking"]["display"] = "summarized"
                result["output_config"] = {"effort": self.get_reasoning_effort()}
            else:
                thinking_budget = max(1024, max_tokens // 2)
                if thinking_budget < max_tokens:
                    result["thinking"] = {"type": "enabled", "budget_tokens": thinking_budget}
                else:
                    rm.warning(logger, "CL-002", f"Extended thinking skipped for {self._model_label()}: "
                               f"{max_tokens} response tokens leave no room for a thinking budget "
                               "(more than 1024 needed)", "Raise /responsetokens above 1024 to get the reasoning")
        return result

    # --- The main API call method ---

    def get_answer_from_messages(
        self,
        l_chat_memory: list[dict[str, str]],
        oai_streaming_mode: bool = False,
        print_output: bool = True,
        output_format: dict | None = None
    ) -> str:
        """
        Send conversation to Claude via the Anthropic Messages API.
        Returns the answer string. Returns AITALKER_NOANSWER_STRING on failure.
        print_output controls answer display only in non-streaming mode.
        Streaming always displays text as it arrives. Logging and diagnostics are unaffected.
        """
        self._reset_last_call_state()
        logger.debug("Querying Claude model...")

        max_retries, g_delay, backoff_factor = self._retry_settings(self._properties)
        current_retry: int = 0

        answer: str = const.NO_ANSWER_STRING

        system_prompt, messages = self._convert_messages_to_anthropic(l_chat_memory)

        while current_retry < max_retries:
            try:
                current_retry += 1

                params = {
                    "model": self._MODEL_NAME,
                    "max_tokens": self.get_user_defined_response_tokens(),
                    "messages": messages,
                }

                if system_prompt:
                    params["system"] = system_prompt

                # Stop sequences
                if self.is_stop_supported():
                    stop = self.get_stop()
                    if stop and stop != "None":
                        params["stop_sequences"] = [stop] if isinstance(stop, str) else stop

                params.update(self._thinking_params(params["max_tokens"]))

                params["stream"] = oai_streaming_mode

                if self._offered_tools:
                    params["tools"] = self._tool_definitions()

                if output_format is not None:
                    # COMPLETELY UNTESTED against live Claude providers.
                    params.setdefault("output_config", {})["format"] = self.output_format_to_claude_format(output_format)

                self._add_api_params(params)

                logger.debug(
                    "Claude params: model=%s, max_tokens=%s, stream=%s",
                    params['model'], params['max_tokens'], oai_streaming_mode
                )

                if oai_streaming_mode:
                    answer = self._handle_streaming(params, print_output)
                else:
                    answer = self._handle_non_streaming(params, print_output)

                # Update cumulative counters
                self._add_call_to_totals()

                if answer and answer != const.NO_ANSWER_STRING:
                    self._last_error_message = ""
                break

            # --- Transient errors: retry with backoff ---

            except anthropic.APITimeoutError as e:
                self._last_error_message = str(e)
                if current_retry < max_retries:
                    self._report_retry("Timeout", current_retry, max_retries, g_delay, str(e))
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "CL-003", f"No answer from {self._model_label()}: the request timed out "
                             f"(attempts: {current_retry}) ({e})", "Retry later with /submit, or choose another model with /model")
                continue

            except anthropic.APIConnectionError as e:
                self._last_error_message = str(e)
                if current_retry < max_retries:
                    self._report_retry("Connection error", current_retry, max_retries, g_delay, str(e))
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "CL-004", f"Cannot reach the API of {self._model_label()} ({e})",
                             "Check the network / VPN and the endpoint variable of this model (/show env), then /submit")
                continue

            except anthropic.RateLimitError as e:
                self._last_error_message = str(e)
                eccezione = str(e)
                if "Please retry after" in eccezione:
                    match = re.search(r'retry after\s+(\d+(?:\.\d+)?)\s*(?:second|sec)', eccezione, re.IGNORECASE)
                    if match:
                        g_delay = int(float(match.group(1))) + 1
                    else:
                        g_delay *= backoff_factor
                else:
                    g_delay *= backoff_factor
                if current_retry < max_retries:
                    self._report_retry("Rate limit", current_retry, max_retries, g_delay, eccezione)
                    sleep_with_counter_interrupt_with_space(g_delay)
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "CL-005", f"Rate limit of {self._model_label()} reached (attempts: {current_retry}) "
                             f"({eccezione})", "Wait a minute and /submit, or choose another model with /model")
                continue

            except anthropic.InternalServerError as e:
                self._last_error_message = str(e)
                server_error_delay: int = 5  # fixed short delay — exponential backoff is pointless for server-side errors
                if current_retry < max_retries:
                    self._report_retry("Server error", current_retry, max_retries, server_error_delay, str(e))
                    sleep_with_counter_interrupt_with_space(server_error_delay)
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "CL-006", f"The server failed (attempts: {current_retry}) for {self._model_label()} ({e})",
                             "Retry later with /submit, or choose another model with /model")
                continue

            # --- Non-retryable errors: bail immediately ---

            except anthropic.BadRequestError as e:
                self._last_error_message = f"BadRequestError: {e}"
                rm.error(logger, "CL-007", f"{self._model_label()} refused the request ({e})",
                         "Check the model parameters (/show parameters) and the attachments, then /submit; "
                         "if it repeats, choose another model with /model")
                current_retry = max_retries + 1
                continue

            except anthropic.AuthenticationError as e:
                self._last_error_message = f"AuthenticationError: {e}"
                rm.error(logger, "CL-008", f"The API key of {self._model_label()} was refused ({e})",
                         "Check the key variable of this model (/show env), then /submit")
                current_retry = max_retries + 1
                continue

            except anthropic.PermissionDeniedError as e:
                self._last_error_message = f"PermissionDeniedError: {e}"
                rm.error(logger, "CL-009", f"Access to {self._model_label()} was denied ({e})",
                         "Check that the key may use this model, or choose another model with /model")
                current_retry = max_retries + 1
                continue

            except Exception as e:
                self._last_error_message = f"Unexpected error: {e}"
                rm.error(logger, "CL-010", f"Unexpected error calling {self._model_label()}: {type(e).__name__}: {e}",
                         "Retry with /submit; if it repeats, report it with the log file", exc=e)
                current_retry = max_retries + 1
                continue

        return answer

    def _get_structured_answer_from_messages(
        self,
        l_chat_memory: list[dict[str, str]],
        output_format: dict,
        oai_streaming_mode: bool = False,
        print_output: bool = True,
        fallback_to_prompt: bool = True,
    ) -> str:
        # COMPLETELY UNTESTED against live Claude providers.
        return self.get_answer_from_messages(
            l_chat_memory,
            oai_streaming_mode=oai_streaming_mode,
            print_output=print_output,
            output_format=output_format,
        )

    def _handle_non_streaming(self, params: dict, print_output: bool = True) -> str:
        """Handle a non-streaming Claude API call."""
        params.pop("stream", None)
        response = self._anthropic_client.messages.create(**params)

        answer_parts = []

        # Extract text
        for block in response.content:
            if block.type == "text":
                answer_parts.append(block.text)

        answer = "".join(answer_parts)
        if not answer or answer == "":
            answer = const.NO_ANSWER_STRING
        self._collect_tool_calls(response)

        self._collect_reasoning(response)
        self._set_usage(response.usage)
        self._report_stop_reason(response)

        # a request for tools is no answer to show
        if print_output and not (self._last_tool_calls and answer == const.NO_ANSWER_STRING):
            if self._last_reasoning_summary and len(self._last_reasoning_summary.strip()) > 0:
                printColor(f"Reasoning: {self._last_reasoning_summary.strip()}", "gray")
            printColorSameLine(f"{self.__class__.__name__}:", "cyan")
            printColor(answer, "green")

        return answer

    def _handle_streaming(self, params: dict, print_output: bool = True) -> str:
        """Handle a streaming Claude API call."""
        params.pop("stream", None)
        collected_chunks = []

        printColorSameLine(f"{self.__class__.__name__}:", "cyan")

        with self._anthropic_client.messages.stream(**params) as stream:
            for text in stream.text_stream:
                printAnswerChunk(text)
                collected_chunks.append(text)
            final_message = stream.get_final_message()    # the whole message: its tool calls and its usage
            if self._offered_tools:
                self._collect_tool_calls(final_message)

        print("")  # Newline after streaming ends

        answer = "".join(collected_chunks)
        self._collect_reasoning(final_message)
        self._set_usage(final_message.usage)
        self._report_stop_reason(final_message)

        return answer if answer else const.NO_ANSWER_STRING

    def _collect_reasoning(self, message: Any) -> None:
        """ the text of the thinking blocks of an answer, when the model returns one """
        reasoning_text: str = ""
        for block in message.content:
            if block.type == "thinking":
                reasoning_text += block.thinking
        if reasoning_text and self.has_reasoning_summary():
            self._last_reasoning_summary = reasoning_text

    def _report_stop_reason(self, message: Any) -> None:
        """ an answer cut off, or declined by the safety classifiers of the model (HTTP 200: nothing else says it) """
        stop_reason = message.stop_reason
        if stop_reason and stop_reason != "end_turn":
            logger.debug("Stop reason: %s", stop_reason)
        if stop_reason == "max_tokens":
            rm.warning(logger, "CL-011", f"The answer of {self._model_label()} was cut off: max response tokens "
                       "reached", "Raise /responsetokens, then /submit")
        elif stop_reason == "refusal":
            details = getattr(message, "stop_details", None)
            category = getattr(details, "category", None)
            text: str = f"{self._model_label()} declined to answer" + (f" ({category})" if category else "")
            self._last_error_message = text
            rm.error(logger, "CL-012", text, "Rephrase the request, or choose another /model")

    def _set_usage(self, usage: Any) -> None:
        """ the tokens of the call from the usage Anthropic reports: the prompt is input_tokens (only the part not
            read from the cache) + cache_read_input_tokens + cache_creation_input_tokens, the cached tokens are those
            read; output_tokens hold the thinking (output_tokens_details.thinking_tokens): reasoning apart from the
            answer, as for the other providers """
        cache_read: int = getattr(usage, "cache_read_input_tokens", None) or 0
        cache_creation: int = getattr(usage, "cache_creation_input_tokens", None) or 0
        output: int = getattr(usage, "output_tokens", None) or 0
        details = getattr(usage, "output_tokens_details", None)
        thinking: int = (getattr(details, "thinking_tokens", None) or 0) if details is not None else 0
        self._last_call_prompt_tokens    = (getattr(usage, "input_tokens", None) or 0) + cache_read + cache_creation
        self._last_call_cached_tokens    = cache_read
        self._last_call_reasoning_tokens = thinking
        self._last_call_response_tokens  = output - thinking
        self._last_call_total_tokens     = self._last_call_prompt_tokens + output


# Example usage:
if __name__ == '__main__':
    print("AIModelClaude.py - intermediate base class for all Anthropic Claude models.")
    print(f"Required variables: {AIModelClaude.get_required_variables()}")
    print(f"Is configured: {AIModelClaude.is_configured()}")
