# ------------------------------------------------------------------------------
# File:          env_refs.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.59
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""A setting written as $NAME is the environment variable NAME: no secret value in a settings file.

    $NAME   the value of the environment variable NAME (None when it is not set)
    $$...   a literal text starting with $ (one $ removed)
    other   itself

A name containing one of SECRET_NAME_PARTS (key, token, secret, password) holds a secret: its value must be $NAME.
"""
import os

SECRET_NAME_PARTS: tuple[str, ...] = ("key", "token", "secret", "password")


def resolve(written: str) -> "tuple[str | None, str | None]":
    """ (env var, value) of a written value: $NAME = the env var NAME (value None when it is not set),
    $$... = a literal $..., anything else = itself (env var None) """
    if written.startswith("$$"):
        result: "tuple[str | None, str | None]" = (None, written[1:])
    elif written.startswith("$"):
        result = (written[1:], os.getenv(written[1:]))
    else:
        result = (None, written)
    return result


def is_secret_name(name: str) -> bool:
    """ the name holds a secret (key, token, secret, password): its value must be $NAME """
    result: bool = any(part in name.lower() for part in SECRET_NAME_PARTS)
    return result
