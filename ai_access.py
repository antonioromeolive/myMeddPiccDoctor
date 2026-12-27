# ------------------------------------------------------------------------------
# File:          ai_access.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.1.20
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
ai_access.py - how the programs ask the AI: the model named in config.properties (romlib.aimodel), one question, one
answer. The tokens and the cost of every call of the run are in session_tokens() and session_cost().
Also what the window and --list-models show: the models that can be used (usable_models()), a provider with its models
file (read_provider()), the test of a model (test_model()).
"""
import time
from dataclasses import dataclass
from decimal import Decimal

import rom_const as rc
from romlib import aimodel
from romlib.aiconversation import AIConversation
from romlib.console.rom_printing_utils import printColor

MAIN: str   = "AI_MAIN"       # the assessment (config.properties: AI_MAIN_PROVIDER, AI_MAIN_MODEL, AI_MAIN_REASONING)
METRIC: str = "AI_METRIC"     # the Yes/No questions of manual_metrics (AI_METRIC_PROVIDER...)
METRIC_RESPONSE_TOKENS: int = 8000    # the reasoning tokens are part of them
ANSWER_TOKENS: int = 6000             # an assessment as it usually is (about 4000), with some room

_metric_models: dict = {}     # section of config.properties -> its metric model


class AIAnswerError(Exception):
    """ the AI gave no answer: nothing to save, nothing to use """


class AIConfigurationError(Exception):
    """ the model of config.properties cannot be used """


def create_model(section: str, use: str, response_tokens: int):
    """ the model of a section of config.properties (use = MAIN or METRIC), with its reasoning effort """
    old_keys = rc.old_ai_keys(section)
    if old_keys:
        raise AIConfigurationError(f"[{section}] still has {', '.join(old_keys)}: replace with {use}_PROVIDER, {use}_MODEL "
                                   f"and {use}_REASONING (see config.properties.template)")
    provider, name, reasoning = rc.ai_settings(section, use)
    if reasoning not in aimodel.REASONING_EFFORT_ORDER:
        raise AIConfigurationError(f"{use}_REASONING of [{section}]: '{reasoning}' is not a reasoning effort -> use one of "
                                   f"{', '.join(aimodel.REASONING_EFFORT_ORDER)}")
    try:
        result = aimodel.AIModelFactory.create(name, provider)
    except Exception as e:
        raise AIConfigurationError(f"The model {provider}/{name} of [{section}] {use}_MODEL cannot be used: {e} -> check "
                                   f"its name, that it has 'enabled = true' in {provider}.models.ini (models folder of the "
                                   "home) and that its variables have a value. --list-models lists the models that can be "
                                   "used") from e
    if result.is_reasoning_supported():
        used = result.set_reasoning_effort(reasoning)
        if used != reasoning:
            printColor(f"⚠ {provider}/{name}: reasoning effort '{reasoning}' not available, '{used}' is used", "yellow")
    elif reasoning != aimodel.NONE_REASONING_EFFORT:
        printColor(f"⚠ {provider}/{name} has no reasoning: {use}_REASONING = {reasoning} is not used", "yellow")
    # more than the model can give would set its default, much lower for an Ollama model
    given = result.set_user_defined_response_tokens(min(response_tokens, result.get_max_response_tokens()))
    if given != response_tokens:
        printColor(f"⚠ {provider}/{name}: answers of at most {given} tokens instead of {response_tokens}", "yellow")
    return result


def ask(model, conversation: AIConversation, output_format: "dict | None" = None) -> str:
    """ the answer of the model to the conversation, "" when there is none (why: model.get_last_error_message()).
    output_format: a json_schema the answer must follow """
    context: int = model.get_max_total_tokens()
    needed: int = conversation.get_total_tokens() + min(ANSWER_TOKENS, model.get_user_defined_response_tokens())
    if needed > context:        # Ollama answers all the same, without the start of the question: never in silence
        printColor(f"⚠ {model.get_provider()}/{model.get_model_name()}: about {needed} tokens for the question and its "
                   f"answer, more than its context ({context}): the answer may ignore a part of the data", "yellow")
    messages = model.get_messages_for_ai(conversation)
    if output_format is None:
        answer = model.get_answer_from_messages(messages, print_output=False)
    else:
        answer = model.get_structured_answer_from_messages(messages, output_format, print_output=False)
    result: str = "" if answer is None or answer == aimodel.NO_ANSWER_STRING else answer
    return result


def ask_metric(section: str, system_prompt: str, text: str) -> str:
    """ the answer of the metric model to a system prompt and a text; AIAnswerError without one, so that an error is
    never saved nor used as if it were an answer """
    if section not in _metric_models:
        _metric_models[section] = create_model(section, METRIC, METRIC_RESPONSE_TOKENS)
    model = _metric_models[section]
    conversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, text)
    result: str = ask(model, conversation)
    if not result.strip():
        raise AIAnswerError(f"No answer from the metric model {model.get_model_name()}: {model.get_last_error_message()}")
    return result


# --- the models that can be used (the window, --list-models) -----------------------------------------------------------

def usable_models(ask_again: bool = False) -> dict[str, dict[str, list[str]]]:
    """ provider -> model -> the reasoning efforts it accepts ([] = no reasoning), only what can be used now: provider
    and model on, their variables set, an Ollama model installed. The server of an Ollama provider that is on is asked:
    it may take seconds. ask_again: also when it was asked before """
    factory = aimodel.AIModelFactory
    result: dict[str, dict[str, list[str]]] = {}
    for provider in aimodel.file_providers():
        models: dict[str, list[str]] = {}
        if factory.is_provider_enabled(provider):
            if ask_again:
                factory.check_provider_again(provider)
            for name in sorted(factory.configured_model_list(provider), key=factory.model_sort_key):
                try:
                    model = factory.create(name, provider)
                    models[name] = model.get_reasoning_efforts() if model.is_reasoning_supported() else []
                except Exception as e:      # whatever the SDK of the provider raises: the other models are listed
                    printColor(f"⚠ {provider}/{name} cannot be used: {e}", "yellow")
        if models:
            result[provider] = models
    return result


def registered_name(provider: str, name: str) -> str:
    """ the name usable_models() gives to a model written in the settings (Ollama: qwen3.5 -> qwen3.5:4b) """
    result: str = aimodel.AIModelFactory.resolve_model_name(name, provider).lower()
    return result


def first_choice(provider: str, names: list[str]) -> str:
    """ the model proposed when the provider is chosen: the first one; of an Ollama server the first that is not a cloud
    model, billed and run on ollama.com """
    result: str = names[0]
    if aimodel.AIModelFactory.is_ollama_provider(provider):
        for name in reversed(names):
            if not aimodel.AIModelOllama.is_cloud_name(name):
                result = name
    return result


def print_models() -> None:
    """ what --list-models prints """
    models = usable_models()
    print("The models that can be used now (--main-provider / --main-model, --metric-provider / --metric-model):")
    for provider, names in models.items():
        print(f"\n{provider}")
        for name, efforts in names.items():
            print(f"  {name:<40} reasoning: {' '.join(efforts) if efforts else '-'}")
    others: list[str] = []
    for provider in aimodel.file_providers():
        if provider not in models:
            state = "no usable model" if aimodel.AIModelFactory.is_provider_enabled(provider) else "off"
            others.append(f"{provider} ({state})")
    if others:
        print(f"\nOther providers: {', '.join(others)}. Turn them and their models on in the window (Providers and "
              "models…) or in the models folder of the home.")


@dataclass(frozen=True)
class ListedModel:
    """ a model of a provider, for the window """
    name: str
    is_on: bool
    in_file: bool       # False: found on the Ollama server, without a section in the models file
    state: str


@dataclass(frozen=True)
class ProviderState:
    """ a provider as its models file says now """
    is_on: bool
    defaults: list[tuple[str, str]]     # the keys of [defaults] as written ($NAME, never its value)
    models: list[ListedModel]


def read_provider(provider: str) -> ProviderState:
    """ a provider and its models. The server of an Ollama provider that is on is asked: it may take seconds """
    factory = aimodel.AIModelFactory
    is_on: bool = factory.is_provider_enabled(provider)
    usable: list[str] = factory.configured_model_list(provider) if is_on else []
    in_file: list[str] = aimodel.model_sections(provider)
    models: list[ListedModel] = []
    for name in sorted(set(in_file) | set(usable), key=factory.model_sort_key):
        model_class = factory._registry.get(provider, {}).get(name)     # as myLocalChat does: no function tells it
        model_on: bool = model_class is not None and model_class._IS_ENABLED
        if model_class is None:
            state = "error in its section: see the log"
        elif not model_on:
            state = "off"
        elif not is_on:
            state = "the provider is off"
        elif name not in in_file:
            state = "can be used (found on the server)"
        elif name in usable:
            state = "can be used"
        elif factory.is_ollama_provider(provider):
            state = "not found on the server"
        else:
            state = "its variables have no value"
        models.append(ListedModel(name, model_on, name in in_file, state))
    result = ProviderState(is_on, aimodel.defaults_of(provider), models)
    return result


def test_model(provider: str, name: str) -> str:
    """ one short request to the model: what happened. AIConfigurationError when it cannot be used, AIAnswerError
    without an answer """
    try:
        model = aimodel.AIModelFactory.create(name, provider)
    except Exception as e:
        raise AIConfigurationError(f"{provider}/{name} cannot be used: {e}") from e
    conversation = AIConversation("Answer with one word.")
    conversation.add_message(rc.ROLE_USER, "Reply with the word OK.")
    started: float = time.monotonic()
    answer: str = ask(model, conversation).strip()
    seconds: float = time.monotonic() - started
    if not answer:
        raise AIAnswerError(f"{provider}/{name} gave no answer in {seconds:.1f} s: {model.get_last_error_message()}")
    result: str = f"{provider}/{name} answered in {seconds:.1f} s: {answer[:80]}"
    return result


# --- what the run used ------------------------------------------------------------------------------------------------

def session_tokens() -> int:
    """ the tokens of every call of this run (prompt, answer, reasoning) """
    usage = aimodel.AIModel.session_usage()
    result: int = usage["prompt"] + usage["response"] + usage["reasoning"]
    return result


def session_cost() -> Decimal:
    """ the cost in USD of every call of this run, at the prices of the models files """
    result: Decimal = aimodel.AIModel.session_usage()["cost"]
    return result


if __name__ == "__main__":
    print("ai_access.py - not an executable module.")
