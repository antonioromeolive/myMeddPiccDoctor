# ------------------------------------------------------------------------------
# File:          ai_access.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
ai_access.py - how the programs ask the AI: the model named in config.properties (romlib.aimodel), one question, one
answer. The tokens and the cost of every call of the run are in session_tokens() and session_cost().
"""
from decimal import Decimal

import rom_const as rc
from romlib import aimodel
from romlib.aiconversation import AIConversation
from romlib.console.rom_printing_utils import printColor

MAIN: str   = "AI_MAIN"       # the assessment (config.properties: AI_MAIN_PROVIDER, AI_MAIN_MODEL, AI_MAIN_REASONING)
METRIC: str = "AI_METRIC"     # the Yes/No questions of manual_metrics (AI_METRIC_PROVIDER...)
METRIC_RESPONSE_TOKENS: int = 8000    # the reasoning tokens are part of them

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
    try:
        result = aimodel.AIModelFactory.create(name, provider)
    except Exception as e:
        raise AIConfigurationError(f"The model {provider}/{name} of [{section}] {use}_MODEL cannot be used: {e} -> check "
                                   f"its name, that it has 'enabled = true' in {provider}.models.ini (models folder of the "
                                   "home) and that its variables have a value") from e
    if result.is_reasoning_supported():
        used = result.set_reasoning_effort(reasoning)
        if used != reasoning:
            printColor(f"⚠ {provider}/{name}: reasoning effort '{reasoning}' not available, '{used}' is used", "yellow")
    elif reasoning != aimodel.NONE_REASONING_EFFORT:
        printColor(f"⚠ {provider}/{name} has no reasoning: {use}_REASONING = {reasoning} is not used", "yellow")
    given = result.set_user_defined_response_tokens(response_tokens)
    if given != response_tokens:
        printColor(f"⚠ {provider}/{name}: answers of at most {given} tokens instead of {response_tokens}", "yellow")
    return result


def ask(model, conversation: AIConversation, output_format: "dict | None" = None) -> str:
    """ the answer of the model to the conversation, "" when there is none (why: model.get_last_error_message()).
    output_format: a json_schema the answer must follow """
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
