# ------------------------------------------------------------------------------
# File:          _ollama_configs.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.91
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
Ollama model configurations (token limits, capabilities) and helpers to look them up. Used by AIModelOllama.
"""
from typing import Dict

# ============================================================================
# OLLAMA MODEL CONFIGURATIONS
# ============================================================================

# Default model configurations for common Ollama models
# These provide optimized settings for specific model families
OLLAMA_MODEL_CONFIGS = {
    "phi4": {
        "max_total_tokens": 16000,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": True,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "phi3": {
        "max_total_tokens": 4096,
        "max_response_tokens": 2048,
        "default_response_tokens": 1024,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "llama3.3": {
        "max_total_tokens": 131072,
        "max_response_tokens": 8192,
        "default_response_tokens": 4096,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 0.9,
    },
    "llama3.2": {
        "max_total_tokens": 131072,
        "max_response_tokens": 8192,
        "default_response_tokens": 4096,
        "supports_vision": True,  # Vision variants available
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 0.9,
    },
    "llama3.1": {
        "max_total_tokens": 131072,
        "max_response_tokens": 8192,
        "default_response_tokens": 4096,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 0.9,
    },
    "qwen2.5": {
        "max_total_tokens": 32768,
        "max_response_tokens": 8192,
        "default_response_tokens": 4096,
        "supports_vision": True,  # Some variants support vision
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 0.8,
    },
    "qwen2": {
        "max_total_tokens": 32768,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": True,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 0.8,
    },
    "codellama": {
        "max_total_tokens": 16384,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.2,  # Lower temperature for code generation
        "top_p_default": 0.95,
    },
    "codeqwen": {
        "max_total_tokens": 65536,
        "max_response_tokens": 8192,
        "default_response_tokens": 4096,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.2,
        "top_p_default": 0.95,
    },
    "mistral": {
        "max_total_tokens": 32768,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "mixtral": {
        "max_total_tokens": 32768,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "gemma2": {
        "max_total_tokens": 8192,
        "max_response_tokens": 2048,
        "default_response_tokens": 1024,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "gemma": {
        "max_total_tokens": 8192,
        "max_response_tokens": 2048,
        "default_response_tokens": 1024,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "deepseek": {
        "max_total_tokens": 32768,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": True,
        "temperature_default": 0.7,
        "top_p_default": 0.95,
    },
    "yi": {
        "max_total_tokens": 32768,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 0.9,
    },
    "vicuna": {
        "max_total_tokens": 16384,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "orca": {
        "max_total_tokens": 16384,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "neural": {  # neural-chat models
        "max_total_tokens": 16384,
        "max_response_tokens": 4096,
        "default_response_tokens": 2048,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "openchat": {
        "max_total_tokens": 8192,
        "max_response_tokens": 2048,
        "default_response_tokens": 1024,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    "starling": {
        "max_total_tokens": 8192,
        "max_response_tokens": 2048,
        "default_response_tokens": 1024,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    },
    # Default fallback configuration
    "default": {
        "max_total_tokens": 8192,
        "max_response_tokens": 2048,
        "default_response_tokens": 1024,
        "supports_vision": False,
        "supports_reasoning": False,
        "temperature_default": 0.7,
        "top_p_default": 1.0,
    }
}


# ============================================================================
# OLLAMA UTILITY FUNCTIONS
# ============================================================================

def extract_base_model_name(full_model_name: str) -> str:
    """
    Extract base model name from full model name.
    
    Examples:
        llama3.2:3b -> llama3.2
        phi4:latest -> phi4
        mistral-7b-instruct -> mistral
        qwen2.5-coder:7b -> qwen2.5
        
    Args:
        full_model_name: Full model name with possible tags and variants
        
    Returns:
        Base model name
    """
    if not full_model_name:
        return "default"
    
    # Remove tag (everything after :)
    base_name = full_model_name.split(':')[0]
    
    # Check for exact matches first
    for known_model in OLLAMA_MODEL_CONFIGS.keys():
        if known_model == "default":
            continue
        if base_name.lower().startswith(known_model.lower()):
            return known_model
    
    # Clean the name by removing common suffixes
    cleaned = base_name.lower()
    
    # Remove common size indicators like -7b, -13b, -70b
    size_patterns = ['-70b', '-34b', '-13b', '-7b', '-8b', '-4b', '-3b', '-1b']
    for pattern in size_patterns:
        if cleaned.endswith(pattern):
            cleaned = cleaned[:-len(pattern)]
            break
    
    # Remove other common suffixes
    suffix_patterns = ['-instruct', '-chat', '-coder', '-coding', '-code', '-it']
    for pattern in suffix_patterns:
        if cleaned.endswith(pattern):
            cleaned = cleaned[:-len(pattern)]
            break
    
    # Check again with cleaned name
    for known_model in OLLAMA_MODEL_CONFIGS.keys():
        if known_model == "default":
            continue
        if cleaned == known_model.lower():
            return known_model
    
    # Try partial matches for versioned models
    for known_model in OLLAMA_MODEL_CONFIGS.keys():
        if known_model == "default":
            continue
        if cleaned.startswith(known_model.lower()):
            return known_model
    
    return "default"


def get_ollama_config(model_name: str) -> Dict:
    """
    Get configuration for a specific Ollama model.
    
    Args:
        model_name: Name of the model (e.g., "phi4", "llama3.2")
        
    Returns:
        Configuration dictionary for the model
    """
    # Extract base model name (remove version suffixes and tags)
    base_name = extract_base_model_name(model_name)
    
    # Return specific config or default
    return OLLAMA_MODEL_CONFIGS.get(base_name, OLLAMA_MODEL_CONFIGS["default"])
