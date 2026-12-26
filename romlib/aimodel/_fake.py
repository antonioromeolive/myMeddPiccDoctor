# ------------------------------------------------------------------------------
# File:          _fake.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

import json
import logging
import random
import time
from decimal import Decimal
import httpx
import openai
from ..console.rom_printing_utils import (printAnswerChunk, printColor, printColorSameLine,
                                          sleep_with_counter_interrupt_with_space)
from ..console import rom_messages as rm
from ._model import AIModel, conversation_text_only
from . import _const as const
from . import _settings

logger = logging.getLogger(__name__)

#the action of every error of fakenotworking: its errors are simulated on purpose
SIMULATED: str = "Nothing to fix: fakenotworking simulates this error (choose a real model with /model)"

# The openai exceptions need the HTTP request (and the status errors the response) that caused them
_FAKE_REQUEST = httpx.Request("POST", "https://fake.invalid/v1/chat/completions")


def _fake_response(status_code: int) -> httpx.Response:
    return httpx.Response(status_code, request=_FAKE_REQUEST)


class AIModelFake(AIModel):

    _PRICE_X_1000_PROMPT_TOKENS: Decimal      = Decimal('0.0050')
    _PRICE_X_1000_COMPLETION_TOKENS: Decimal  = Decimal('0.0150')
    _PRICE_X_1000_REASONING_TOKENS: Decimal   = Decimal('0.0')

    _IS_VISION_SUPPORTED: bool     = True
    _IS_AUDIO_SUPPORTED: bool      = False
    _IS_FILE_SUPPORTED: bool       = False
    _IS_REASONING_SUPPORTED: bool  = False
    _HAS_REASONING_SUMMARY: bool   = False

    _MAX_TOTAL_TOKENS: int        = 128000
    _DEFAULT_RESPONSE_TOKENS: int = 4096
    _MAX_RESPONSE_TOKENS: int     = 16384
    _SHORT_CONTEXT_LIMIT_TOKENS: int = 200   #deliberately tiny so the short context warning can be tested without spending money
    _LONG_CONTEXT_PRICE_X_1000_PROMPT_TOKENS: Decimal = Decimal('0.0100')

    # Canned answers of increasing size, returned one after the other and then from the start again.
    # Sizes are measured with const.AIC_MODEL_NAME_FOR_TOKEN_COUNT and are 10, 26, 50, 99 and 201 tokens,
    # so the memory of a conversation can be grown by a known amount at every request.
    _FAKE_ANSWERS: list[str] = [
        "Fake answer 1: about 10 tokens.",

        "Fake answer 2: a longer reply, roughly 25 tokens, useful to grow the conversation "
        "memory one step at a time.",

        "Fake answer 3: a medium reply of about 50 tokens. It repeats a little filler text so that "
        "the memory of the conversation grows at a predictable pace, which makes it easy to watch the "
        "token counters move between one request and the next.",

        "Fake answer 4: a long reply of about 100 tokens. It exists to push the conversation memory "
        "over the short context limit of the fake model without having to type long questions by hand. "
        "The wording carries no meaning at all: what matters here is only its length, so that the memory "
        "counters, the truncation of the oldest messages and the short context warning can all be "
        "exercised in one single test run, again and again, with a stable and perfectly repeatable "
        "size, every time.",

        "Fake answer 5: a very long reply of about 200 tokens. It is deliberately verbose so that a "
        "single exchange is enough to fill a large part of the conversation memory. Use it to check "
        "how the application behaves when one message alone is bigger than a comfortable share of the "
        "context window: the biggest prompt counter, the cost estimation, the memory truncation and "
        "the short context warning should all react to it. None of these words mean anything at all, "
        "they are only there to take up some space in the token count, and they are repeated in the "
        "very same order every time this answer comes up again in the rotation, so that two runs of "
        "the same test will produce exactly the same numbers. When this answer is the last one of the "
        "cycle, the next request starts again from the first and shortest answer, and the memory of "
        "the conversation shrinks back to a small size until the rotation brings the longer answers "
        "in once more, over and over, for as long as the test keeps running.",
    ]

    @classmethod
    def is_local(cls) -> bool:
        """ nothing is sent """
        result: bool = True
        return result

    def __init__(self) -> None:
        super().__init__()
        self._PROVIDER: str             = "fake"
        self._MODEL_NAME: str           = "fake"
        self._MODEL_FRIENDLY_NAME: str  = "FakeAI"
        self._REGISTRY_NAME: str        = "fake"
        self._USERDEFINED_RESPONSE_TOKENS: int = 0
        self._PROMPT_COST: Decimal      = Decimal('0.0')
        self._RESPONSE_COST: Decimal    = Decimal('0.0')
        self._REASONING_COST: Decimal   = Decimal('0.0')
        self._fake_answer_index: int    = 0

    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True) -> str:
        """FakeAI returns a canned response without calling any API. The answers of _FAKE_ANSWERS
        are returned in rotation, so that every request grows the conversation memory by a
        different, known number of tokens."""
        self._reset_last_call_state()
        answer = self._FAKE_ANSWERS[self._fake_answer_index % len(self._FAKE_ANSWERS)]
        self._fake_answer_index += 1
        # token counts estimated with tiktoken, as a real model would report them (the per-call summary, /stats)
        self._last_call_prompt_tokens   = self.get_token_count(conversation_text_only(l_chat_memory))
        self._last_call_response_tokens = self.get_token_count(answer)
        self._last_call_total_tokens    = self._last_call_prompt_tokens + self._last_call_response_tokens
        self._add_call_to_totals()
        if print_output:
            printColorSameLine("FakeAI:", "cyan")
            printColor(answer, "green")
        return answer

    @classmethod
    def get_required_variables(cls) -> list[str]:
        return [
            "FAKEAI_DEP",
            "FAKEAI_EP",
            "FAKEAI_KEY",
            "FAKEAI_MODEL",
            "FAKEAI_VER"
        ]

    @classmethod
    def is_configured(cls) -> bool:
        return True


class AIModelFakeStreaming(AIModelFake):
    """A fake model streaming one fixed answer in STREAM_CHUNKS chunks, STREAM_DELAY seconds apart, through
    printAnswerChunk() as the real providers do: to test Stop, the answer listener and the stopped answer without
    calling any API. Not streamed: the whole answer at once, like fake. Use with /provider fake and /model fakestreaming."""

    STREAM_CHUNKS: int  = 20
    STREAM_DELAY: float = 0.05
    STREAMED_ANSWER: str = "".join(f"Streamed fake answer, chunk {n:02d} of 20. " for n in range(1, 21)).strip()

    def __init__(self) -> None:
        super().__init__()
        self._MODEL_NAME: str          = "fakestreaming"
        self._MODEL_FRIENDLY_NAME: str = "FakeStreamingAI"
        self._REGISTRY_NAME: str       = "fakestreaming"

    @classmethod
    def chunks(cls) -> list[str]:
        """ the answer in its chunks, as streamed """
        words = cls.STREAMED_ANSWER.split(" ")
        size = -(-len(words) // cls.STREAM_CHUNKS)
        return [" ".join(words[i:i + size]) + (" " if i + size < len(words) else "") for i in range(0, len(words), size)]

    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True) -> str:
        self._reset_last_call_state()
        answer = self.STREAMED_ANSWER
        self._last_call_prompt_tokens   = self.get_token_count(conversation_text_only(l_chat_memory))
        self._last_call_response_tokens = self.get_token_count(answer)
        self._last_call_total_tokens    = self._last_call_prompt_tokens + self._last_call_response_tokens
        self._add_call_to_totals()
        if not oai_streaming_mode:
            if print_output:
                printColorSameLine("FakeStreamingAI:", "cyan")
                printColor(answer, "green")
            return answer
        if print_output:
            printColorSameLine("FakeStreamingAI:", "cyan")
        for chunk in self.chunks():
            time.sleep(self.STREAM_DELAY)
            printAnswerChunk(chunk)
        print("")
        return answer


class AIModelFakeSmall(AIModelFake):
    """A fake model with a very small context: a few answers of fake (10, 26, 50, 99, 201 tokens) do not fit it, to test
    what a model switch does to the memory without calling any API. Use with /provider fake and /model fake_small."""

    _MAX_TOTAL_TOKENS: int        = 300
    _DEFAULT_RESPONSE_TOKENS: int = 100
    _MAX_RESPONSE_TOKENS: int     = 100

    def __init__(self) -> None:
        super().__init__()
        self._MODEL_NAME: str          = "fake_small"
        self._MODEL_FRIENDLY_NAME: str = "FakeSmallAI"
        self._REGISTRY_NAME: str       = "fake_small"


def _last_question(l_chat_memory: list[dict]) -> str:
    """ the text of the last user message of the memory sent ("" = none) """
    result = ""
    for message in l_chat_memory:
        if message.get("role") == const.ROLE_USER:
            content = message.get("content", "")
            if isinstance(content, str):
                result = content
            else:
                result = " ".join(part.get("text", "") for part in content if isinstance(part, dict))
    return result


class AIModelFakeReasoning(AIModelFake):
    """A fake reasoning model: the answers of fake, each with a reasoning text naming the reasoning effort, recorded
    as a reasoning message as for a real reasoning model. Use with /provider fake and /model fakereasoning."""

    _IS_REASONING_SUPPORTED: bool  = True
    _HAS_REASONING_SUMMARY: bool   = True
    _PRICE_X_1000_REASONING_TOKENS: Decimal = Decimal('0.0150')

    def __init__(self) -> None:
        super().__init__()
        self._MODEL_NAME: str          = "fakereasoning"
        self._MODEL_FRIENDLY_NAME: str = "FakeReasoningAI"
        self._REGISTRY_NAME: str       = "fakereasoning"

    def _count_call(self, l_chat_memory: list[dict], answer: str, reasoning: str) -> None:
        """ the tokens of this call, estimated with tiktoken as a real model would report them """
        self._last_call_prompt_tokens    = self.get_token_count(conversation_text_only(l_chat_memory))
        self._last_call_response_tokens  = self.get_token_count(answer)
        self._last_call_reasoning_tokens = self.get_token_count(reasoning)
        self._last_call_total_tokens     = (self._last_call_prompt_tokens + self._last_call_response_tokens
                                            + self._last_call_reasoning_tokens)
        self._add_call_to_totals()

    def _print(self, reasoning: str, answer: str) -> None:
        printColor(f"Reasoning: {reasoning}", "gray")
        printColorSameLine(f"{self._MODEL_FRIENDLY_NAME}:", "cyan")
        printColor(answer, "green")

    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True) -> str:
        self._reset_last_call_state()
        answer = self._FAKE_ANSWERS[self._fake_answer_index % len(self._FAKE_ANSWERS)]
        self._fake_answer_index += 1
        words = len(_last_question(l_chat_memory).split())
        reasoning = (f"Fake reasoning at {self.get_reasoning_effort()} effort: the question has {words} words; "
                     f"the answer is canned answer {(self._fake_answer_index - 1) % len(self._FAKE_ANSWERS) + 1}.")
        self._last_reasoning_summary = reasoning
        self._count_call(l_chat_memory, answer, reasoning)
        if print_output:
            self._print(reasoning, answer)
        return answer


class AIModelFakeTools(AIModelFakeReasoning):
    """A fake model using tools: at every request it reasons, runs two tools in one round (word_count and char_count,
    on the last question, computed here) and answers with their results. The calls and results are recorded as one tool
    call chain (AIModel.get_last_tool_messages()), as for a real model using tools: to test how they are stored, sent
    (as text stand-ins), shown and deleted, without any API. Use with /provider fake and /model faketools."""

    _IS_TOOL_USE_SUPPORTED: bool = True

    def __init__(self) -> None:
        super().__init__()
        self._MODEL_NAME: str          = "faketools"
        self._MODEL_FRIENDLY_NAME: str = "FakeToolsAI"
        self._REGISTRY_NAME: str       = "faketools"
        self._fake_call_index: int     = 0

    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True) -> str:
        self._reset_last_call_state()
        question = _last_question(l_chat_memory)
        arguments = json.dumps({"text": question})
        results = {"word_count": str(len(question.split())), "char_count": str(len(question))}
        calls = []
        for tool_name in results:
            self._fake_call_index += 1
            calls.append((f"fake_call_{self._fake_call_index}", tool_name))
        # one round: the two calls, then their results
        for call_id, tool_name in calls:
            self._last_tool_messages.append({"role": const.ROLE_ASSISTANT, "type": const.AIC_TYPE_TOOL_CALL, "text": arguments,
                                             "tool_call_id": call_id, "tool_name": tool_name})
        for call_id, tool_name in calls:
            self._last_tool_messages.append({"role": const.ROLE_TOOL, "type": const.AIC_TYPE_TOOL_RESULT, "text": results[tool_name],
                                             "tool_call_id": call_id, "tool_name": tool_name})
        reasoning = (f"Fake reasoning at {self.get_reasoning_effort()} effort: I count the words and the characters "
                     "of the question with the tools word_count and char_count.")
        answer = (f"Fake tools answer: the question has {results['word_count']} words and {results['char_count']} "
                  "characters (tools word_count and char_count).")
        self._last_reasoning_summary = reasoning
        self._count_call(l_chat_memory, answer, reasoning)
        if print_output:
            for call_id, tool_name in calls:
                printColor(f"Tool call {tool_name} ({call_id}) -> {results[tool_name]}", "gray")
            self._print(reasoning, answer)
        return answer


class AIModelFakeMcp(AIModelFakeReasoning):
    """A fake model using the tools of the chat (/tools) through the real loop of AITalker, as a real model would:
    with tools offered and no tool result after the question, it asks to run the first tool offered (its text
    arguments = the question); after the result it answers with it. To test /tools, the MCP servers and the loop
    without any API (with the local server: its the_answer_* tools). Use with /provider fake and /model fakemcp."""

    _IS_TOOL_USE_SUPPORTED: bool = True

    def __init__(self) -> None:
        super().__init__()
        self._MODEL_NAME: str          = "fakemcp"
        self._MODEL_FRIENDLY_NAME: str = "FakeMcpAI"
        self._REGISTRY_NAME: str       = "fakemcp"
        self._fake_call_index: int     = 0

    @staticmethod
    def _arguments(tool: dict, question: str) -> dict:
        """ a value for each required argument: the question for a text, 1 for a number, true for a flag """
        values: dict = {"string": question, "integer": 1, "number": 1, "boolean": True}
        parameters: dict = tool.get("parameters") or {}
        result: dict = {}
        for name in parameters.get("required", []):
            kind = parameters.get("properties", {}).get(name, {}).get("type", "string")
            result[name] = values.get(kind, question)
        return result

    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True) -> str:
        self._reset_last_call_state()
        question = _last_question(l_chat_memory)
        last = l_chat_memory[-1] if l_chat_memory else {}
        answer: str = ""
        if not self._offered_tools:
            answer = "Fake MCP answer: no tool offered (choose the tools of the chat with /tools)."
        elif last.get("role") == const.ROLE_TOOL:
            results: list[str] = []
            for message in l_chat_memory:
                if message.get("role") == const.ROLE_TOOL:
                    results.append(str(message.get("content", "")))
            answer = f"Fake MCP answer: the tool returned: {results[-1]}"
        else:
            tool = self._offered_tools[0]
            self._fake_call_index += 1
            self._last_tool_calls = [{"id": f"fake_mcp_{self._fake_call_index}", "name": tool["name"],
                                      "arguments": json.dumps(self._arguments(tool, question))}]
        reasoning = (f"Fake reasoning at {self.get_reasoning_effort()} effort: "
                     + (f"I ask the tool {self._last_tool_calls[0]['name']}." if self._last_tool_calls else "I answer."))
        self._last_reasoning_summary = reasoning
        self._count_call(l_chat_memory, answer, reasoning)
        if print_output and answer:
            self._print(reasoning, answer)
        return answer


class AIModelFakeUnconfigured(AIModel):

    _IS_VISION_SUPPORTED: bool     = True
    _IS_AUDIO_SUPPORTED: bool      = False
    _IS_FILE_SUPPORTED: bool       = False
    _IS_REASONING_SUPPORTED: bool  = False
    _HAS_REASONING_SUMMARY: bool   = False

    _MAX_TOTAL_TOKENS: int        = 128000
    _DEFAULT_RESPONSE_TOKENS: int = 4096
    _MAX_RESPONSE_TOKENS: int     = 16384

    def __init__(self) -> None:
        super().__init__()
        self._PROVIDER: str             = "fake-unconfigured"
        self._MODEL_NAME: str           = "fakeunconfigured"
        self._MODEL_FRIENDLY_NAME: str  = "FakeAI Unconfigured"
        self._REGISTRY_NAME: str        = "fakeunconfigured"
        self._USERDEFINED_RESPONSE_TOKENS: int = 0
        self._PROMPT_COST: Decimal      = Decimal('0.0')
        self._RESPONSE_COST: Decimal    = Decimal('0.0')
        self._REASONING_COST: Decimal   = Decimal('0.0')

    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True) -> str:
        return const.NO_ANSWER_STRING

    @classmethod
    def get_required_variables(cls) -> list[str]:
        return [
            "FAKEAI_DEP_DONOTCONFIG",
            "FAKEAI_EP_DONOTCONFIG",
            "FAKEAI_KEY_DONOTCONFIG",
            "FAKEAI_MODEL_DONOTCONFIG",
            "FAKEAI_VER_DONOTCONFIG"
        ]

    @classmethod
    def is_configured(cls) -> bool:
        return False


class AIModelFakeNotWorking(AIModel):
    """Fake model that raises a random OpenAI exception on every call.
    Use with /provider fake and /model fakenotworking to test upstream error handling."""

    _IS_VISION_SUPPORTED: bool     = False
    _IS_AUDIO_SUPPORTED: bool      = False
    _IS_FILE_SUPPORTED: bool       = False
    _IS_REASONING_SUPPORTED: bool  = False
    _HAS_REASONING_SUMMARY: bool   = False

    _MAX_TOTAL_TOKENS: int        = 128000
    _DEFAULT_RESPONSE_TOKENS: int = 4096
    _MAX_RESPONSE_TOKENS: int     = 16384

    # All exception types that upstream handlers should be able to cope with
    _EXCEPTION_POOL = [
        lambda: openai.APITimeoutError(request=_FAKE_REQUEST),
        lambda: openai.APIConnectionError(request=_FAKE_REQUEST),
        lambda: openai.RateLimitError(
            message="Rate limit exceeded. Please retry after 5 seconds.",
            response=_fake_response(429), body=None),
        lambda: openai.InternalServerError(
            message="Internal server error (fake)",
            response=_fake_response(500), body=None),
        lambda: openai.BadRequestError(
            message="Bad request (fake)",
            response=_fake_response(400), body=None),
        lambda: openai.AuthenticationError(
            message="Invalid API key (fake)",
            response=_fake_response(401), body=None),
        lambda: openai.PermissionDeniedError(
            message="Permission denied (fake)",
            response=_fake_response(403), body=None),
        lambda: ConnectionError("Simulated connection reset"),
        lambda: TimeoutError("Simulated timeout"),
        lambda: RuntimeError("Simulated generic runtime error"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._PROVIDER: str             = "fake"
        self._MODEL_NAME: str           = "fakenotworking"
        self._MODEL_FRIENDLY_NAME: str  = "FakeAI NotWorking"
        self._REGISTRY_NAME: str        = "fakenotworking"
        self._USERDEFINED_RESPONSE_TOKENS: int = 0
        self._PROMPT_COST: Decimal      = Decimal('0.0')
        self._RESPONSE_COST: Decimal    = Decimal('0.0')
        self._REASONING_COST: Decimal   = Decimal('0.0')

    def get_answer_from_messages(self, l_chat_memory: list[dict[str, str]], oai_streaming_mode: bool = False, print_output: bool = True) -> str:
        """Raises a random exception from the pool on every attempt, with retry loop
        matching Azure/Ollama/Claude pattern. Always exhausts retries and returns NOANSWER."""
        self._last_error_message = ""

        max_retries, g_delay, backoff_factor = self._retry_settings(_settings.properties())

        current_retry: int = 0

        while current_retry < max_retries:
            try:
                current_retry += 1
                exc_factory = random.choice(self._EXCEPTION_POOL)
                exc = exc_factory()
                printColor(f"FakeNotWorking: raising {type(exc).__name__}: {exc}", "gray")
                logger.debug("FakeNotWorking: raising %s: %s", type(exc).__name__, exc)
                raise exc

            # --- Transient errors: retry with backoff ---

            except openai.APITimeoutError as e:
                self._last_error_message = str(e)
                if current_retry < max_retries:
                    self._report_retry("Timeout", current_retry, max_retries, g_delay, str(e))
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "FK-001", f"No answer from {self._model_label()}: the request timed out "
                             f"(attempts: {current_retry}) ({e})", SIMULATED)
                continue

            except openai.APIConnectionError as e:
                self._last_error_message = str(e)
                if current_retry < max_retries:
                    self._report_retry("Connection error", current_retry, max_retries, g_delay, str(e))
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "FK-002", f"Cannot reach {self._model_label()} ({e})", SIMULATED)
                continue

            except openai.RateLimitError as e:
                self._last_error_message = str(e)
                if current_retry < max_retries:
                    self._report_retry("Rate limit", current_retry, max_retries, g_delay, str(e))
                    sleep_with_counter_interrupt_with_space(g_delay)
                    g_delay *= backoff_factor
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "FK-003", f"Rate limit of {self._model_label()} reached (attempts: {current_retry}) "
                             f"({e})", SIMULATED)
                continue

            except openai.InternalServerError as e:
                self._last_error_message = str(e)
                server_error_delay: int = 5
                if current_retry < max_retries:
                    self._report_retry("Server error", current_retry, max_retries, server_error_delay, str(e))
                    sleep_with_counter_interrupt_with_space(server_error_delay)
                    printColor("Retrying...", "blue")
                else:
                    rm.error(logger, "FK-004", f"The server failed (attempts: {current_retry}) for {self._model_label()} "
                             f"({e})", SIMULATED)
                continue

            # --- Non-retryable errors: break immediately ---

            except openai.BadRequestError as e:
                self._last_error_message = str(e)
                rm.error(logger, "FK-005", f"{self._model_label()} refused the request ({e})", SIMULATED)
                break

            except openai.AuthenticationError as e:
                self._last_error_message = str(e)
                rm.error(logger, "FK-006", f"The API key of {self._model_label()} was refused ({e})", SIMULATED)
                break

            except openai.PermissionDeniedError as e:
                self._last_error_message = str(e)
                rm.error(logger, "FK-007", f"Access to {self._model_label()} was denied ({e})", SIMULATED)
                break

            # --- Generic catch-all: break ---

            except Exception as e:
                self._last_error_message = str(e)
                rm.error(logger, "FK-008", f"Unexpected error calling {self._model_label()}: {type(e).__name__}: {e}",
                         SIMULATED, exc=e)
                break

        # every failed attempt has been reported; no attempt at all only with MAX_CHAT_RETRY < 1
        if current_retry == 0:
            self._last_error_message = f"MAX_CHAT_RETRY is {max_retries}"
            rm.error(logger, "FK-009", f"No request sent to {self._model_label()}: MAX_CHAT_RETRY is {max_retries}",
                     "Set MAX_CHAT_RETRY to 1 or more in the [Global] section of the properties file")
        return const.NO_ANSWER_STRING

    @classmethod
    def get_required_variables(cls) -> list[str]:
        return [
            "FAKEAI_DEP_NOTWORKING",
            "FAKEAI_EP_NOTWORKING",
            "FAKEAI_KEY_NOTWORKING",
            "FAKEAI_MODEL_NOTWORKING",
            "FAKEAI_VER_NOTWORKING"
        ]

    @classmethod
    def is_configured(cls) -> bool:
        return True


if __name__ == "__main__":
    print("This script is not intended to be executed directly.")
    model = AIModelFake()
    print(f"Model Name: {model.get_model_name()}")
    print(f"Is configured: {model.is_configured()}")
    print(f"Variables: {model.get_required_variables()}")
