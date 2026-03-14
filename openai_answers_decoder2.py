# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
"""
OpenAI Answers Decoder v2
Enhanced decoder for OpenAI API responses with comprehensive error handling
and support for all response types: Chat Completions, Completions, and Response API.

This module provides easy-to-use functions to extract:
1. Text produced
2. Reasoning summary (if present)
3. Token counts (prompt/answer/reasoning)
"""

from typing import Any, Optional
import rom_const as rc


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


def _is_dict_format(data: Any) -> bool:
    """Check if data is in dict format (vs SDK object)."""
    return isinstance(data, dict)

def get_content_filter_results(data: Any) -> Optional[str]:
    """
    Extract content filter trigger reason from the response, if present.

    Returns:
        String in format "category:reason" (e.g., "hate:high_severity"),
        or None if no filter was triggered
    """
    result:str = None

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
# TEXT EXTRACTION FUNCTIONS
# ============================================================================

def get_text(data: Any) -> Optional[str]:
    """
    Extract the generated text from any OpenAI API response.
    Handles all response types: chat completion, completion, and response API.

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

        # Find message items in output
        for item in output:
            if _safe_get(item, 'type') == 'message':
                content = _safe_get(item, 'content')
                if content and isinstance(content, list):
                    # Extract text from content array
                    text_parts = []
                    for content_item in content:
                        if _safe_get(content_item, 'type') == 'output_text':
                            text = _safe_get(content_item, 'text')
                            if text:
                                text_parts.append(text)

                    if text_parts:
                        return ''.join(text_parts)

        return None

    # Chat Completions format
    if api_type == 'chat_completion':
        choices = _safe_get(data, 'choices')
        if not choices or not isinstance(choices, list) or len(choices) == 0:
            return None

        message = _safe_get(choices[0], 'message')
        if not message:
            return None

        content = _safe_get(message, 'content')

        # Content can be string or list
        if isinstance(content, str):
            return content
        elif isinstance(content, list):
            # Multi-part content (e.g., vision responses)
            text_parts = []
            for item in content:
                if isinstance(item, dict):
                    item_type = item.get('type')
                    if item_type == 'text':
                        text = item.get('text')
                        if text:
                            text_parts.append(text)

            if text_parts:
                return ''.join(text_parts)

        return content

    # Completions format (legacy)
    if api_type == 'completion':
        choices = _safe_get(data, 'choices')
        if not choices or not isinstance(choices, list) or len(choices) == 0:
            return None

        return _safe_get(choices[0], 'text')

    return None


# ============================================================================
# REASONING SUMMARY FUNCTIONS
# ============================================================================

def get_reasoning_summary(data: Any) -> Optional[str]:
    """
    Extract reasoning summary from response (for reasoning models like o1, o4).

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

    # Chat Completions format - no standard reasoning summary field
    # (reasoning tokens are tracked in usage, but summary not exposed)
    return None


# ============================================================================
# TOKEN COUNT FUNCTIONS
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
    input_tokens = _safe_get(usage, 'input_tokens', default=0)
    output_tokens = _safe_get(usage, 'output_tokens', default=0)

    if input_tokens or output_tokens:
        return int(input_tokens) + int(output_tokens)

    # Calculate from Chat Completions components
    prompt_tokens = get_prompt_tokens(data)
    completion_tokens = get_completion_tokens(data)
    reasoning_tokens = get_reasoning_tokens(data)

    return prompt_tokens + completion_tokens + reasoning_tokens


# ============================================================================
# BACKWARD COMPATIBILITY (with original decoder)
# ============================================================================

def get_content(data: Any) -> Optional[str]:
    """Backward compatible alias for get_text()."""
    return get_text(data)


def get_answer(data: Any) -> Optional[str]:
    """Backward compatible alias for get_text()."""
    return get_text(data)


def get_answer_from_completion(data: Any) -> str:
    """Backward compatible function for legacy completion API."""
    text = get_text(data)
    return text if text is not None else ""


def get_answer_from_response(data: Any) -> str:
    """Backward compatible function for response API."""
    text = get_text(data)
    return text if text is not None else rc.AITALKER_NOANSWER_STRING


def get_role(data: Any) -> Optional[str]:
    """Get the role from the response message."""
    if data is None:
        return None
    api_type = _get_api_type(data)
    if api_type == 'chat_completion':
        return _safe_get(data, 'choices', 0, 'message', 'role')
    elif api_type == 'response_api':
        output = _safe_get(data, 'output')
        if output and isinstance(output, list):
            for item in output:
                if _safe_get(item, 'type') == 'message':
                    return _safe_get(item, 'role')
    return None


def get_model(data: Any) -> Optional[str]:
    """Get the model name from the response."""
    return _safe_get(data, 'model')


def get_reasoning_content(data: Any) -> Optional[Any]:
    """Get the reasoning content object from the response."""
    if data is None:
        return None
    api_type = _get_api_type(data)
    if api_type == 'response_api':
        output = _safe_get(data, 'output')
        if output and isinstance(output, list):
            for item in output:
                if _safe_get(item, 'type') == 'reasoning':
                    return item
    return None


def get_reasoning_content_text(data: Any) -> Optional[str]:
    """Get the reasoning content as text."""
    return get_reasoning_summary(data)


def get_output_tokens(data: Any) -> int:
    """Get output tokens (alias for completion tokens)."""
    if data is None:
        return 0
    usage = _safe_get(data, 'usage')
    if not usage:
        return 0
    output_tokens = _safe_get(usage, 'output_tokens')
    if output_tokens is not None:
        return int(output_tokens)
    completion_tokens = _safe_get(usage, 'completion_tokens')
    if completion_tokens is not None:
        return int(completion_tokens)
    return 0


def get_input_tokens(data: Any) -> int:
    """Get input tokens (alias for prompt tokens)."""
    if data is None:
        return 0
    usage = _safe_get(data, 'usage')
    if not usage:
        return 0
    input_tokens = _safe_get(usage, 'input_tokens')
    if input_tokens is not None:
        return int(input_tokens)
    prompt_tokens = _safe_get(usage, 'prompt_tokens')
    if prompt_tokens is not None:
        return int(prompt_tokens)
    return 0


def get_incomplete_details(data: Any) -> Optional[Any]:
    """Get the incomplete_details object from the response."""
    return _safe_get(data, 'incomplete_details')


def get_incomplete_details_reason(data: Any) -> Optional[str]:
    """Get the reason from incomplete_details."""
    details = get_incomplete_details(data)
    if details is None:
        return None
    return _safe_get(details, 'reason')


def has_tool_calls(data: Any) -> bool:
    """Check if the response contains tool calls."""
    if data is None:
        return False
    api_type = _get_api_type(data)
    if api_type == 'chat_completion':
        tool_calls = _safe_get(data, 'choices', 0, 'message', 'tool_calls')
        return tool_calls is not None and len(tool_calls) > 0
    elif api_type == 'response_api':
        output = _safe_get(data, 'output')
        if output and isinstance(output, list):
            for item in output:
                if _safe_get(item, 'type') in ('function_call', 'tool_call'):
                    return True
    return False


# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("OpenAI Answers Decoder v2 - Enhanced Response Parser")
    print("\nThis module provides functions to extract information from:")
    print("  - Chat Completions API responses")
    print("  - Completions API responses (legacy)")
    print("  - Response API responses")
    print("\nKey functions:")
    print("  - get_text(data) -> str | None")
    print("  - get_reasoning_summary(data) -> str | None")
    print("  - get_prompt_tokens(data) -> int")
    print("  - get_completion_tokens(data) -> int")
    print("  - get_reasoning_tokens(data) -> int")
    print("  - get_total_tokens(data) -> int")
