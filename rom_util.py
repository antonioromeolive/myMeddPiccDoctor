# ------------------------------------------------------------------------------
# File:          rom_util.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
import json
import sys
import tiktoken

if sys.platform == "win32":
    import keyboard

from rom_printing_utils import debugLog


def waitForSpaceBar()->None:
    """Wait for spacebar press. Only works on Windows; no-op on other platforms."""
    if sys.platform != "win32":
        return
    try:
        keyboard.wait('space')
    except KeyboardInterrupt:
        print("\nExiting program.")
        exit(0)


def num_tokens_from_string(the_string: str, model_name: str) -> int:
    """return num of tokens from a string... model name sample: gpt-4"""
    # normalize model name
    l_model_name = "gpt-4" if not model_name or model_name == "" or model_name == "gpt-o" else model_name

    # try to get tokenizer for the model, fallback to cl100k_base
    try:
        encoding = tiktoken.encoding_for_model(l_model_name)
    except Exception:
        try:
            # cl100k_base is the tokenizer used by recent OpenAI models (GPT-4o, gpt-4, gpt-3.5-turbo, etc.)
            encoding = tiktoken.get_encoding("cl100k_base")
        except Exception:
            # ultimate fallback: basic UTF-8-like byte length (best-effort)
            class _FakeEnc:
                def encode(self, s): return s.encode("utf-8")
            encoding = _FakeEnc()

    l_the_string = " " if the_string is None or the_string == "" else the_string
    num_tokens: int = len(encoding.encode(l_the_string))
    return num_tokens


def loadHistoryFile(filename:str) -> list[dict[str, str]]:
    """
    #loadHistoryFile function loads a file in memory and returns a list of dictionaries
    #it loads an history file in memory written by saveHistoryFile i.e. with a well-known format
    #each dictionary contains an author and a text
    #the list is the conversation
    """

    debugLog("reading " + filename, "red", "loadHistoryFile()")

    conversation:list[dict[str, str]] = []
    i:int = 0
    with open(filename, 'r', encoding='utf-8') as f:
        for line in f:
            i+=1
            #debugLog(f"reading line {i}.", "red","loadHistoryFile()")
            item = json.loads(line.strip())
            conversation.append(item)
            # Now 'item' is the dictionary, you can process it here
        debugLog(f"read {i} lines from...:" + filename, "red", "loadHistoryFile()")
    return conversation


def load_conversation(file_path:str)->list[dict[str, str]]:
    """ DEPRECATED - THIS SHOULD BE SAFE TO DELETE ALREADY.
    Use: loadHistoryFile() instead
    Load a conversation from file_path and return it as a list of dictionaries.
    Each dictionary represents a 'GPT message' and has two keys: "role" and "content".
    """
    return loadHistoryFile(file_path)
