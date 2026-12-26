# ------------------------------------------------------------------------------
# File:          rom_exceptions.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.61
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
rom_exceptions.py
This module defines custom exception classes for handling errors related to chat history files,
conversation file operations, and AI model/provider configuration in a chat application.
Classes:
    CreateConversationFileException:
        Raised when an error occurs while creating a conversation file.
    ReadConversationFileException:
        Raised when an error occurs while reading a conversation file.
    ModelNotSupported:
        Raised when attempting to instantiate an unsupported or non-existent AI model.
    ProviderNotSupported:
        Raised when attempting to instantiate an unsupported or non-existent AI provider.
    ModelNotConfigured:
        Raised when attempting to instantiate a supported but not configured AI model.
Note:
    This module is not intended to be executed directly.
"""
__all__ = [
    "CreateConversationFileException",
    "ReadConversationFileException",
    "ModelNotSupported",
    "ProviderNotSupported",
    "ModelNotConfigured",
]

class CreateConversationFileException(Exception):
    """Exception raised for errors in the chat history file."""

    def __init__(self, filepath, message="Error creating conversation file"):
        self.filepath = filepath
        self.message = message
        super().__init__(self.message)

class ReadConversationFileException(Exception):
    """Exception raised for errors in the chat history file."""

    def __init__(self, filepath, message="Error reading conversation file"):
        self.filepath = filepath
        self.message = message
        super().__init__(self.message)
class ModelNotSupported(Exception):
    """Exception raised for trying to instantiate an unsupported/non existing AI Model."""

    def __init__(self, model:str, message="Unsupported Model Exception"):
        self.model = model
        self.message = message
        super().__init__(self.message)

class ProviderNotSupported(Exception):
    """Exception raised for trying to instantiate an unsupported/non existing AI Provider."""

    def __init__(self, provider:str, message="Unsupported Model Exception"):
        self.provider = provider
        self.message = message
        super().__init__(self.message)

class ModelNotConfigured(Exception):
    """Exception raised for trying to instantiate supported but not configured AI Model."""

    def __init__(self, model:str, provider:str,  message="Unconfigured Model Exception"):
        self.model = model
        self.provider:str = provider
        self.message = message
        super().__init__(self.message)


if __name__ == '__main__':
    print("rom_exceptions.py - not an executable module.")