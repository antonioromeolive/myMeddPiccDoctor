# ------------------------------------------------------------------------------
# File:          _openai_decoder.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.91
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
OpenAI Answers Decoder
Enhanced decoder for OpenAI API responses with comprehensive error handling
and support for all response types: Chat Completions, Completions, and Response API.

This module provides easy-to-use functions to extract:
1. Status (did the response complete correctly?)
2. Status description (why it did not complete?)
3. Text produced
4. Reasoning summary (if present)
5. Token counts (prompt/answer/reasoning)
"""

from typing import Any, Optional
import logging
import re
from . import _const as const

logger = logging.getLogger(__name__)


def _strip_inline_thinking(text: str, orphan_close_tag: bool = False):
    """
    Strip inline chain-of-thought blocks from text.
    Handles two formats used by DeepSeek on Azure:
      Case 1 — full pair:    <think>...</think>  or  <thinking>...</thinking>
      Case 2 — orphaned closing tag only (Azure strips the opening tag):
               <any text></think>
    Case 2 only when orphan_close_tag is True: in any other answer a literal </think>
    would drop all the text before it.

    Returns:
        (clean_text, think_content_or_None)
    If no thinking tags are found, returns (original_text, None) unchanged.
    """
    if not text:
        return text, None

    # Case 1: full <think>...</think> pair
    pattern_full = re.compile(r'<think(?:ing)?>(.*?)</think(?:ing)?>', re.DOTALL)
    match = pattern_full.search(text)
    if match:
        think_content = match.group(1).strip()
        clean_text = pattern_full.sub('', text).strip()
        return clean_text, think_content

    if not orphan_close_tag:
        return text, None

    # Case 2: orphaned closing tag only (opening tag absent)
    pattern_close = re.compile(r'^(.*?)</think(?:ing)?>(.*)', re.DOTALL)
    match = pattern_close.search(text)
    if match:
        think_content = match.group(1).strip()
        clean_text = match.group(2).strip()
        return clean_text, think_content

    return text, None


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _safe_get(obj: Any, *keys, default=None) -> Any:
    """
    Safely navigate nested dict/object attributes.
    Supports dict keys, object attributes, and list/tuple indexing.

    Args:
        obj: The object to navigate
        *keys: Variable number of keys/attributes/indices to traverse
        default: Default value if any key is missing

    Returns:
        The value at the nested location, or default if not found
    """
    current = obj
    for key in keys:
        if current is None:
            return default

        # Handle dict access
        if isinstance(current, dict):
            current = current.get(key, default)
            if current is default:
                return default
        # Handle list/tuple access with integer index
        elif isinstance(current, (list, tuple)) and isinstance(key, int):
            try:
                if key < 0 or key >= len(current):
                    return default
                current = current[key]
            except (IndexError, TypeError):
                return default
        # Handle object attributes (only for string keys)
        elif isinstance(key, str):
            current = getattr(current, key, default)
            if current is default:
                return default
        else:
            # Invalid combination (e.g., integer key on non-list object)
            return default

    return current


def parse_content_filter_exception(exception) -> str:
    """
    Parse an openai.BadRequestError (or similar) that was triggered by
    Azure's content management policy and return a human-readable summary.

    Handles the 'content_filters' list found in the error body, which
    contains per-filter results including category verdicts and jailbreak
    detection.

    Args:
        exception: An openai exception object (has .body dict) or a dict
                   representing the error body.

    Returns:
        A human-readable string describing what was filtered and why.
        Falls back to str(exception) if parsing fails.
    """
    try:
        # Get the error body - either from exception.body or treat as dict
        if hasattr(exception, 'body') and isinstance(exception.body, dict):
            error_body = exception.body
        elif isinstance(exception, dict):
            error_body = exception
        else:
            return str(exception)

        logger.debug("Content filter exception body: %s", error_body)

        error = error_body.get('error', error_body)
        code = error.get('code') or error_body.get('code') or 'unknown'
        message_full = error.get('message') or error_body.get('message') or ''

        # Extract innererror (Azure often puts the real reason here)
        inner_error = error.get('innererror') or error.get('inner_error') or {}
        if not isinstance(inner_error, dict):
            inner_error = {}
        inner_code = inner_error.get('code', '')

        # Search for content_filters in error, error_body, and innererror levels
        content_filters = (error.get('content_filters')
                           or error.get('content_filter_results')
                           or error_body.get('content_filters')
                           or error_body.get('content_filter_results')
                           or inner_error.get('content_filters')
                           or inner_error.get('content_filter_results')
                           or inner_error.get('content_filter_result'))
        if not content_filters:
            # No content_filters in the body -> this is a generic BadRequest
            # (malformed request, missing parameter, etc.), not a content-policy block.
            reason = inner_code or code
            fallback = message_full if message_full else str(exception)
            return f"Bad request error ({reason}): {fallback}"

        # Truncate only when content_filters are present (those messages are very long)
        message_short = message_full[:120] + "..." if len(message_full) > 120 else message_full

        # Azure's usual 400 body: innererror.content_filter_result holds the categories themselves
        if isinstance(content_filters, dict) and 'content_filter_results' not in content_filters:
            content_filters = {'source_type': error.get('param') or 'prompt', 'blocked': True,
                               'content_filter_results': content_filters}

        if not isinstance(content_filters, list):
            content_filters = [content_filters]

        parts = []
        for cf in content_filters:
            source = cf.get('source_type', 'unknown')
            blocked = cf.get('blocked', False)

            # Parse category results
            results = cf.get('content_filter_results', {})
            triggered = []
            for category, details in results.items():
                if isinstance(details, dict):
                    filtered = details.get('filtered', False)
                    detected = details.get('detected', False)
                    severity = details.get('severity', '')
                    if filtered or detected:
                        label = category
                        if severity and severity != 'safe':
                            label += f" (severity: {severity})"
                        if detected and not filtered:
                            label += " (detected)"
                        triggered.append(label)

            # Parse offset info
            offsets = cf.get('content_filter_offsets', {})
            offset_info = ""
            if offsets:
                start = offsets.get('start_offset', '?')
                end = offsets.get('end_offset', '?')
                offset_info = f" [prompt chars {start}-{end}]"

            status = "BLOCKED" if blocked else "flagged"
            if triggered:
                parts.append(
                    f"  {source} {status}: {', '.join(triggered)}{offset_info}"
                )
            elif blocked:
                parts.append(f"  {source} {status}{offset_info}")

        header = f"Azure Content Filter ({code})"
        if parts:
            return header + "\n" + "\n".join(parts)
        else:
            return f"{header}: {message_short}"

    except Exception:
        return str(exception)


def get_content_filter_results(data: Any) -> Optional[str]:
    """
    Extract content filter trigger reason from the response, if present.

    Returns:
        String in format "category:reason" (e.g., "hate:high_severity"),
        or None if no filter was triggered
    """
    result: Optional[str] = None

    if data is not None:
        api_type = _get_api_type(data)

        # Get content_filter_results based on API type
        content_filter = None

        if api_type in ['chat_completion', 'completion']:
            content_filter = _safe_get(data, 'choices', 0, 'content_filter_results')
        elif api_type == 'response_api':
            content_filter = _safe_get(data, 'content_filter_results')

        if content_filter and isinstance(content_filter, dict):
            # Find which category was filtered
            triggered_filters = []
            for category, details in content_filter.items():
                if isinstance(details, dict):
                    filtered = details.get('filtered', False)
                    if filtered:
                        severity = details.get('severity', 'unknown')
                        triggered_filters.append(f"{category}:{severity}")

            if triggered_filters:
                result = ", ".join(triggered_filters)
        else:
            result = None

    return result


def _get_api_type(data: Any) -> str:
    """
    Detect which API format the response is from.

    Returns:
        'chat_completion', 'completion', 'response_api', or 'unknown'
    """
    if data is None:
        return 'unknown'

    obj_type = _safe_get(data, 'object')

    if obj_type == 'chat.completion':
        return 'chat_completion'
    elif obj_type == 'text_completion':
        return 'completion'
    elif obj_type == 'response':
        return 'response_api'

    # Fallback detection based on structure
    if _safe_get(data, 'output') is not None:
        return 'response_api'
    elif _safe_get(data, 'choices', 0, 'message') is not None:
        return 'chat_completion'
    elif _safe_get(data, 'choices', 0, 'text') is not None:
        return 'completion'

    return 'unknown'


# ============================================================================
# 1. STATUS FUNCTIONS
# ============================================================================

def get_status(data: Any) -> str:
    """
    Get the completion status of any OpenAI API response.

    Returns:
        'completed', 'incomplete', 'failed', or 'unknown'
    """
    if data is None:
        return 'unknown'

    api_type = _get_api_type(data)

    # Response API has explicit status field
    if api_type == 'response_api':
        status = _safe_get(data, 'status')
        if status == 'incomplete':
            return 'incomplete'
        elif status == 'completed':
            return 'completed'
        elif status == 'failed':
            return 'failed'
        return status or 'unknown'

    # Chat Completions and Completions use finish_reason
    finish_reason = _safe_get(data, 'choices', 0, 'finish_reason')

    if finish_reason == 'stop':
        return 'completed'
    elif finish_reason == 'length':
        return 'incomplete'
    elif finish_reason == 'content_filter':
        return 'incomplete'
    elif finish_reason in ['error', None]:
        # Check if there's an error field
        if _safe_get(data, 'error') is not None:
            return 'failed'
        # If no finish_reason but has choices, might be streaming or in-progress
        if _safe_get(data, 'choices') is not None:
            return 'unknown'
        return 'unknown'

    # Other finish reasons (tool_calls, function_call, etc.) are considered completed
    return 'completed'


def is_complete(data: Any) -> bool:
    """
    Check if the response completed successfully.

    Returns:
        True if status is 'completed', False otherwise
    """
    return get_status(data) == 'completed'


def is_incomplete(data: Any) -> bool:
    """
    Check if the response is incomplete.

    Returns:
        True if status is 'incomplete', False otherwise
    """
    return get_status(data) == 'incomplete'


# ============================================================================
# 2. STATUS DESCRIPTION FUNCTIONS
# ============================================================================

def get_status_description(data: Any) -> Optional[str]:
    """
    Get a human-readable description of why the response did not complete.
    Returns None if the response completed successfully.

    Returns:
        Description string or None if completed
    """
    if data is None:
        return "Response data is None"

    status = get_status(data)

    if status == 'completed':
        return None

    api_type = _get_api_type(data)

    # Response API - check incomplete_details
    if api_type == 'response_api':
        incomplete_details = _safe_get(data, 'incomplete_details') or {}
        reason = _safe_get(incomplete_details, 'reason')

        reason_map = {
            'max_output_tokens': (
                "Response is incomplete: reached the max_output_tokens limit "
                "(all available output tokens were consumed)."
            ),
            'content_filter': (
                "Response is incomplete: blocked or truncated by content filters."
            ),
            'error': (
                "Response is incomplete due to an internal error during generation."
            ),
            'aborted': (
                "Response is incomplete: generation was aborted before finishing."
            ),
        }

        if reason:
            return reason_map.get(reason, f"Response is incomplete: reason='{reason}'.")

        # Check error field
        error = _safe_get(data, 'error')
        if error:
            error_msg = _safe_get(error, 'message', default=str(error))
            return f"Response failed: {error_msg}"

        return "Response is incomplete, but no reason was provided."

    # Chat Completions and Completions - check finish_reason
    finish_reason = _safe_get(data, 'choices', 0, 'finish_reason')

    finish_reason_map = {
        'length': "Response is incomplete: reached maximum token limit (max_tokens).",
        'content_filter': "Response is incomplete: blocked or truncated by content filters.",
    }

    if finish_reason in finish_reason_map:
        return finish_reason_map[finish_reason]

    # Check for error in response
    error = _safe_get(data, 'error')
    if error:
        error_msg = _safe_get(error, 'message', default=str(error))
        return f"Response failed: {error_msg}"

    # Check content filter results (Azure specific)
    content_filter = _safe_get(data, 'choices', 0, 'content_filter_results')
    if content_filter:
        filtered_categories = []
        for category, details in content_filter.items() if isinstance(content_filter, dict) else []:
            if isinstance(details, dict) and details.get('filtered', False):
                filtered_categories.append(category)

        if filtered_categories:
            return f"Response filtered by content policy: {', '.join(filtered_categories)}"

    if status == 'failed':
        return "Response failed for an unknown reason."
    elif status == 'incomplete':
        return f"Response is incomplete: finish_reason='{finish_reason}'."

    return f"Response status is '{status}'."


# ============================================================================
# 3. TEXT EXTRACTION FUNCTIONS
# ============================================================================

def get_text(data: Any, orphan_close_tag: bool = False) -> Optional[str]:
    """
    Extract the generated text from any OpenAI API response.
    Handles all response types: chat completion, completion, and response API.
    A refusal of the model is its text. orphan_close_tag: see _strip_inline_thinking().

    Returns:
        The generated text, or None if not found
    """
    if data is None:
        return None

    api_type = _get_api_type(data)

    # Response API format
    if api_type == 'response_api':
        output = _safe_get(data, 'output')
        if not output or not isinstance(output, list):
            return None

        # Preserve every message in output order, with a blank line between messages.
        message_texts = []
        for item in output:
            if _safe_get(item, 'type') == 'message':
                content = _safe_get(item, 'content')
                if content and isinstance(content, list):
                    # Extract text from content array
                    text_parts = []
                    for content_item in content:
                        content_type = _safe_get(content_item, 'type')
                        if content_type == 'output_text':
                            text = _safe_get(content_item, 'text')
                            if text:
                                text_parts.append(text)
                        elif content_type == 'refusal':
                            text = _safe_get(content_item, 'refusal')
                            if text:
                                text_parts.append(text)

                    if text_parts:
                        message_texts.append(''.join(text_parts))

        return '\n\n'.join(message_texts) if message_texts else None

    # Chat Completions format
    if api_type == 'chat_completion':
        choices = _safe_get(data, 'choices')
        if not choices or not isinstance(choices, list) or len(choices) == 0:
            return None

        message = _safe_get(choices[0], 'message')
        if not message:
            return None

        content = _safe_get(message, 'content')
        clean_text: Optional[str] = None

        # Content can be string or list
        if isinstance(content, str):
            clean_text, _ = _strip_inline_thinking(content, orphan_close_tag)
        elif isinstance(content, list):
            # Multi-part content (e.g., vision responses, DeepSeek list format)
            text_parts = []
            for item in content:
                if isinstance(item, dict):
                    item_type = item.get('type')
                    if item_type == 'text':
                        text = item.get('text')
                        if text:
                            text_parts.append(text)

            if text_parts:
                joined = ''.join(text_parts)
                clean_text, _ = _strip_inline_thinking(joined, orphan_close_tag)

        # A refusal comes with no content
        if not clean_text:
            refusal = _safe_get(message, 'refusal')
            if isinstance(refusal, str) and refusal.strip():
                return refusal

        return clean_text

    # Completions format (legacy)
    if api_type == 'completion':
        choices = _safe_get(data, 'choices')
        if not choices or not isinstance(choices, list) or len(choices) == 0:
            return None

        return _safe_get(choices[0], 'text')

    return None


# ============================================================================
# 4. REASONING SUMMARY FUNCTIONS
# ============================================================================

def get_reasoning_summary(data: Any, orphan_close_tag: bool = False) -> Optional[str]:
    """
    Extract reasoning summary from response (for reasoning models like o1, o4).
    orphan_close_tag: see _strip_inline_thinking().

    Returns:
        Reasoning summary text, or None if not present
    """
    if data is None:
        return None

    api_type = _get_api_type(data)

    # Response API format - reasoning is in output array
    if api_type == 'response_api':
        output = _safe_get(data, 'output')
        if not output or not isinstance(output, list):
            return None

        reasoning_summaries = []

        for item in output:
            # Handle both dict and object formats
            if isinstance(item, dict):
                item_type = item.get('type')
                if item_type == 'reasoning':
                    summary = item.get('summary', [])
                    if isinstance(summary, list):
                        for part in summary:
                            if isinstance(part, dict):
                                text = part.get('text')
                                if text:
                                    reasoning_summaries.append(text)
            else:
                # SDK object format
                item_type = getattr(item, 'type', None)
                if item_type == 'reasoning':
                    summary = getattr(item, 'summary', [])
                    if isinstance(summary, list):
                        for part in summary:
                            text = getattr(part, 'text', None)
                            if text:
                                reasoning_summaries.append(text)

        if reasoning_summaries:
            return '\n\n'.join(reasoning_summaries)

        return None

    # Chat Completions format — check reasoning_content field first, then inline <think> tags
    if api_type == 'chat_completion':
        choices = _safe_get(data, 'choices')
        if not choices or not isinstance(choices, list) or len(choices) == 0:
            return None

        message = _safe_get(choices[0], 'message')
        if not message:
            return None

        # Some DeepSeek deployments return reasoning in a separate field
        reasoning_content = _safe_get(message, 'reasoning_content')
        if reasoning_content and isinstance(reasoning_content, str) and reasoning_content.strip():
            return reasoning_content.strip()

        # Fall back to extracting inline <think>...</think> tags from content
        content = _safe_get(message, 'content')
        if isinstance(content, str):
            _, think_content = _strip_inline_thinking(content, orphan_close_tag)
            return think_content
        elif isinstance(content, list):
            text_parts = []
            for item in content:
                if isinstance(item, dict) and item.get('type') == 'text':
                    text = item.get('text')
                    if text:
                        text_parts.append(text)
            if text_parts:
                _, think_content = _strip_inline_thinking(''.join(text_parts), orphan_close_tag)
                return think_content

    return None


# ============================================================================
# 5. TOKEN COUNT FUNCTIONS
# ============================================================================

def get_prompt_tokens(data: Any) -> int:
    """
    Get the number of prompt/input tokens used.
    Supports all API formats.

    Returns:
        Number of prompt tokens, or 0 if not found
    """
    if data is None:
        return 0

    usage = _safe_get(data, 'usage')
    if not usage:
        return 0

    # Try standard Chat Completions format
    prompt_tokens = _safe_get(usage, 'prompt_tokens')
    if prompt_tokens is not None:
        return int(prompt_tokens)

    # Try Response API format
    input_tokens = _safe_get(usage, 'input_tokens')
    if input_tokens is not None:
        return int(input_tokens)

    return 0


def get_completion_tokens(data: Any) -> int:
    """
    Get the number of completion/output tokens used (excluding reasoning tokens).
    Supports all API formats.

    Returns:
        Number of completion tokens, or 0 if not found
    """
    if data is None:
        return 0

    usage = _safe_get(data, 'usage')
    if not usage:
        return 0

    # Try standard Chat Completions format
    completion_tokens = _safe_get(usage, 'completion_tokens')
    if completion_tokens is not None:
        # Check if this includes reasoning tokens (need to subtract them)
        reasoning = get_reasoning_tokens(data)
        return int(completion_tokens) - reasoning

    # Try Response API format
    output_tokens = _safe_get(usage, 'output_tokens')
    if output_tokens is not None:
        # Check if this includes reasoning tokens (need to subtract them)
        reasoning = get_reasoning_tokens(data)
        return int(output_tokens) - reasoning

    return 0


def get_reasoning_tokens(data: Any) -> int:
    """
    Get the number of reasoning tokens used (for reasoning models).
    Supports all API formats.

    Returns:
        Number of reasoning tokens, or 0 if not present
    """
    if data is None:
        return 0

    usage = _safe_get(data, 'usage')
    if not usage:
        return 0

    # Check completion_tokens_details (OpenAI format)
    details = _safe_get(usage, 'completion_tokens_details')
    if details:
        reasoning_tokens = _safe_get(details, 'reasoning_tokens')
        if reasoning_tokens is not None:
            return int(reasoning_tokens)

    # Check output_tokens_details (Response API format)
    details = _safe_get(usage, 'output_tokens_details')
    if details:
        reasoning_tokens = _safe_get(details, 'reasoning_tokens')
        if reasoning_tokens is not None:
            return int(reasoning_tokens)

    return 0


def get_cached_tokens(data: Any) -> int:
    """
    Get the number of prompt tokens read from the provider's cache (part of the prompt tokens, at a lower price):
    usage.prompt_tokens_details.cached_tokens (Chat Completions) or usage.input_tokens_details.cached_tokens
    (Response API). 0 when the response does not tell.
    """
    result: int = 0
    usage = _safe_get(data, 'usage') if data is not None else None
    if usage:
        details = _safe_get(usage, 'prompt_tokens_details') or _safe_get(usage, 'input_tokens_details')
        cached = _safe_get(details, 'cached_tokens') if details else None
        if cached is not None:
            result = int(cached)
    return result


def get_total_tokens(data: Any) -> int:
    """
    Get the total number of tokens used (prompt + completion + reasoning).
    Supports all API formats.

    Returns:
        Total token count, or 0 if not found
    """
    if data is None:
        return 0

    usage = _safe_get(data, 'usage')
    if not usage:
        return 0

    # Try direct total_tokens field
    total_tokens = _safe_get(usage, 'total_tokens')
    if total_tokens is not None:
        return int(total_tokens)

    # Calculate from components (Response API format)
    input_tokens = _safe_get(usage, 'input_tokens') or 0
    output_tokens = _safe_get(usage, 'output_tokens') or 0

    if input_tokens or output_tokens:
        return int(input_tokens) + int(output_tokens)

    # Calculate from Chat Completions components
    prompt_tokens = get_prompt_tokens(data)
    completion_tokens = get_completion_tokens(data)
    reasoning_tokens = get_reasoning_tokens(data)

    return prompt_tokens + completion_tokens + reasoning_tokens


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================


def strip_inline_thinking(text: str, orphan_close_tag: bool = False):
    """
    Public wrapper for _strip_inline_thinking().
    Returns (clean_text, think_content_or_None).
    """
    return _strip_inline_thinking(text, orphan_close_tag)


# ============================================================================
# BACKWARD COMPATIBILITY (with original decoder)
# ============================================================================

def get_content(data: Any) -> Optional[str]:
    """Backward compatible alias for get_text()."""
    return get_text(data)


def get_answer(data: Any, orphan_close_tag: bool = False) -> Optional[str]:
    """Backward compatible alias for get_text()."""
    return get_text(data, orphan_close_tag)


def get_answer_from_completion(data: Any) -> str:
    """Backward compatible function for legacy completion API."""
    text = get_text(data)
    return text if text is not None else ""


def get_answer_from_response(data: Any) -> str:
    """Backward compatible function for response API."""
    text = get_text(data)
    return text if text is not None else const.NO_ANSWER_STRING


def is_response_complete(response: Any) -> bool:
    """Backward compatible function."""
    return is_complete(response)


def is_response_incomplete(response: Any) -> bool:
    """Backward compatible function."""
    return is_incomplete(response)


def describe_incompleteness(response: Any) -> Optional[str]:
    """Backward compatible function."""
    return get_status_description(response)


# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("OpenAI Answers Decoder - Enhanced Response Parser")
    print("\nThis module provides functions to extract information from:")
    print("  - Chat Completions API responses")
    print("  - Completions API responses (legacy)")
    print("  - Response API responses")
    print("\nKey functions:")
    print("  - get_status(data) -> str")
    print("  - get_status_description(data) -> str | None")
    print("  - get_text(data) -> str | None")
    print("  - get_reasoning_summary(data) -> str | None")
    print("  - get_prompt_tokens(data) -> int")
    print("  - get_completion_tokens(data) -> int")
    print("  - get_reasoning_tokens(data) -> int")
    print("  - get_total_tokens(data) -> int")
