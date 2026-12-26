# ------------------------------------------------------------------------------
# File:          __init__.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""romlib.aiconversation: a conversation with an AI model. Its messages (text, images, files, reasoning, tool calls and
results), the full history and the memory sent to the model (sticky messages, /NEWTOPIC, tool call chains), token
counting, the JSONL conversation file and the SQLite DBs of conversations and prompts.

Standard library only. tiktoken is optional: without it (or with configure(token_counter=...)) tokens are counted
another way (count_tokens()). Nothing is printed by the package but print(): its messages are logged and given to the
reporter of the program (configure(reporter=...)).

VERSIONED PACKAGE: the names of __all__ are its interface (API.txt, checked by test/test_romlib_api.py). Import them
from here only (from romlib.aiconversation import AIConversation), never from a _module. The values of the vocabulary
(roles, content types) and the file / DB formats are part of the interface.
"""
from ._types import (AIC_ALLOWED_TYPES_BY_ROLE, AIC_COMMAND_NEWTOPIC, AIC_DEFAULT_MEMORY_SIZE, AIC_DEFAULT_SYSTEM_PROMPT,
                     AIC_MODEL_NAME_FOR_TOKEN_COUNT, AIC_PLACEHOLDER_BY_TYPE, AIC_PLACEHOLDER_GENERIC, AIC_TYPE_AGENT,
                     AIC_TYPE_FILE, AIC_TYPE_IMAGE_URL, AIC_TYPE_INTERNAL, AIC_TYPE_NEWTOPIC, AIC_TYPE_REASONING,
                     AIC_TYPE_TEXT, AIC_TYPE_TOOL_CALL, AIC_TYPE_TOOL_RESULT, AIC_TYPE_UNKNOWN, AIC_TYPE_WARNING,
                     ROLE_ASSISTANT, ROLE_DEVELOPER, ROLE_FUNCTION, ROLE_INTERNAL, ROLE_SYSTEM, ROLE_TOOL, ROLE_UNKNOWN,
                     ROLE_USER)
from ._attachments import DEFAULT_FILE_RULE, DEFAULT_IMAGE_RULE, check_attachment_rule
from ._conversation import AIConversation, AIMessage, AIMessageContent, set_save_listener
from ._conversation_db import CONVERSATIONS_DB_DEFAULT_FILENAME, AIConversationDB
from ._hooks import configure, count_tokens
from ._prompt_db import PROMPTS_DB_DEFAULT_FILENAME, AIPromptDB
from ._sqlite import DatabaseInUseError

__version__ = "1.4.1"

__all__ = [
    "AIConversation", "AIMessage", "AIMessageContent", "set_save_listener", "configure", "count_tokens",
    "AIConversationDB", "AIPromptDB", "CONVERSATIONS_DB_DEFAULT_FILENAME", "PROMPTS_DB_DEFAULT_FILENAME",
    "DatabaseInUseError", "check_attachment_rule", "DEFAULT_IMAGE_RULE", "DEFAULT_FILE_RULE",
    "ROLE_USER", "ROLE_SYSTEM", "ROLE_ASSISTANT", "ROLE_UNKNOWN", "ROLE_DEVELOPER", "ROLE_INTERNAL", "ROLE_FUNCTION",
    "ROLE_TOOL",
    "AIC_TYPE_TEXT", "AIC_TYPE_IMAGE_URL", "AIC_TYPE_FILE", "AIC_TYPE_UNKNOWN", "AIC_TYPE_INTERNAL", "AIC_TYPE_REASONING",
    "AIC_TYPE_WARNING", "AIC_TYPE_NEWTOPIC", "AIC_TYPE_AGENT", "AIC_TYPE_TOOL_CALL", "AIC_TYPE_TOOL_RESULT",
    "AIC_ALLOWED_TYPES_BY_ROLE", "AIC_PLACEHOLDER_GENERIC", "AIC_PLACEHOLDER_BY_TYPE", "AIC_COMMAND_NEWTOPIC",
    "AIC_DEFAULT_SYSTEM_PROMPT", "AIC_DEFAULT_MEMORY_SIZE", "AIC_MODEL_NAME_FOR_TOKEN_COUNT",
]
