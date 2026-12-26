# ------------------------------------------------------------------------------
# File:          _ollama_generic.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.91
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
Backward-compatibility redirect.
All Ollama logic now lives in AIModelOllama.py.
The models with a configuration of their own are in ollama.models.ini (AIModelIni.py).
"""
from typing import Any
from ._ollama import AIModelOllama as AIModelOllamaGeneric


class OllamaModelClassFactory:
    """Factory for creating dynamic Ollama model classes at runtime."""

    @staticmethod
    def create_model_class(model_name: str, class_name: "str | None" = None, capabilities: "dict | None" = None) -> type:
        """
        Create a dynamic model class for a specific Ollama model.

        Args:
            model_name: The Ollama model name (e.g. "gemma2")
            class_name: Optional custom class name
            capabilities: Optional dict of discovered capabilities, e.g.:
                {
                    "is_vision_supported": True,
                    "is_reasoning_supported": False,
                    "max_total_tokens": 131072,
                    "is_completion_supported": False,
                }

        Returns:
            New class that extends AIModelOllamaGeneric (AIModelOllama)
        """
        if not class_name:
            safe_name = "".join(c.title() if c.isalnum() else "" for c in model_name)
            class_name = f"AIModelOllama{safe_name}"

        # Build class attributes dict — full name (with tag) for API calls
        short_name = model_name.split(":")[0]
        attrs: dict[str, Any] = {
            "_OLLAMA_MODEL_NAME": model_name,
            "_FRIENDLY_NAME": f"Ollama {short_name}",
            "_IS_DYNAMIC": True,
        }

        if capabilities:
            if "is_vision_supported" in capabilities:
                attrs["_IS_VISION_SUPPORTED"] = bool(capabilities["is_vision_supported"])
            if "is_reasoning_supported" in capabilities:
                attrs["_IS_REASONING_SUPPORTED"] = bool(capabilities["is_reasoning_supported"])
                if bool(capabilities["is_reasoning_supported"]):
                    attrs["_HAS_REASONING_SUMMARY"] = True
            if "is_completion_supported" in capabilities:
                attrs["_IS_COMPLETION_SUPPORTED"] = bool(capabilities["is_completion_supported"])
            if "max_total_tokens" in capabilities:
                attrs["_MAX_TOTAL_TOKENS"] = int(capabilities["max_total_tokens"])
                # Scale response tokens to context size: the response may use all of it (thinking models need many)
                ctx = int(capabilities["max_total_tokens"])
                attrs["_DEFAULT_RESPONSE_TOKENS"] = min(4096, ctx // 4)
                attrs["_MAX_RESPONSE_TOKENS"] = ctx

        DynamicOllamaModel = type(class_name, (AIModelOllamaGeneric,), attrs)
        DynamicOllamaModel.__module__ = __name__

        return DynamicOllamaModel
