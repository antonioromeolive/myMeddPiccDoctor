# ------------------------------------------------------------------------------
# File:          _attachments.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.68
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""The tokens of an attachment, estimated before it is sent, by the rule of the model (AIConversation
set_attachment_rules()). The provider's own count arrives with the usage of the answer.

Image rules (the cost depends on the pixels, read from the image: PNG, JPEG, GIF, WebP):
    openai-patches [factor] [short]  32 px patches, the image fit in 2048 px and 2,500 patches (and its shortest side
                                     in short px when given: gpt-5-nano 768), x factor (1.2)
    openai-tiles [base] [tile]       512 px tiles after fitting 2048 px and a 768 px shortest side: base + tile x tiles
                                     (85, 170)
    claude [cap]                     ceil(w/28) x ceil(h/28), the image shrunk to at most cap tokens and 1568 px (1568)
    classes [small] [medium] [large] by size: up to 0.5 megapixels, up to 2, more (300, 1100, 1600): models whose vision
                                     encoder has no published rule (Ollama)
    fixed N                          N per image
    none                             0
File rules:
    pages [per_page]                 a PDF: its pages x per_page (3000: the text and the image of each page); a text
                                     file: its text; another file, or a PDF whose pages cannot be counted: by size
    none                             0 (files are not sent to the model)
An image or a file given by a web address is estimated as a medium one (its content is not read).
"""
import base64
import binascii
import math
import re
import struct

from ._hooks import count_tokens

IMAGE_RULES: dict[str, tuple[float, ...]] = {"openai-patches": (1.2, 0), "openai-tiles": (85, 170), "claude": (1568,),
                                             "classes": (300, 1100, 1600), "fixed": (1000,), "none": ()}
FILE_RULES: dict[str, tuple[float, ...]] = {"pages": (3000,), "none": ()}
DEFAULT_IMAGE_RULE: str = "openai-patches 1.2"
DEFAULT_FILE_RULE: str = "pages 3000"

_UNKNOWN_SIZE: tuple[int, int] = (1024, 1024)      #an image whose pixels are not known: a medium one
#a file not counted by its pages: up to 200 KB, up to 2 MB, more -> as many pages
_FILE_SIZE_PAGES: tuple[tuple[int, int], ...] = ((200_000, 2), (2_000_000, 10))
_LARGE_FILE_PAGES: int = 40
_UNKNOWN_FILE_PAGES: int = 10
_TEXT_TYPES: tuple[str, ...] = ("text/", "application/json", "application/xml", "application/x-yaml",
                                "application/javascript", "application/csv")
_PAGE = re.compile(rb"/Type\s*/Page(?![a-zA-Z])")
_PAGE_COUNT = re.compile(rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)|/Count\s+(\d+)[^>]*?/Type\s*/Pages\b", re.S)


def parse_rule(text: str, rules: "dict[str, tuple[float, ...]]") -> "tuple[str, tuple[float, ...]]":
    """ (name, numbers) of a written rule, the numbers not written taken from the rule's defaults; ValueError for an
        unknown rule, a number that is not one or that is negative, too many numbers """
    words: list[str] = text.split()
    if not words or words[0] not in rules:
        raise ValueError(f"unknown rule {text.strip()!r}: one of {', '.join(rules)}")
    defaults: tuple[float, ...] = rules[words[0]]
    if len(words) - 1 > len(defaults):
        raise ValueError(f"{words[0]} takes {len(defaults)} number(s)")
    numbers: list[float] = list(defaults)
    for index, word in enumerate(words[1:]):
        value = float(word)
        if value < 0 or math.isnan(value) or math.isinf(value):
            raise ValueError(f"{word} is not a number >= 0")
        numbers[index] = value
    result = (words[0], tuple(numbers))
    return result


def check_attachment_rule(text: str, kind: str) -> str:
    """ the rule as written, its spaces normalised, when it is one of its kind ("image" | "file"); ValueError otherwise """
    parse_rule(text, IMAGE_RULES if kind == "image" else FILE_RULES)
    result: str = " ".join(text.split())
    return result


def _data_of(url: "str | None") -> "tuple[str, bytes] | None":
    """ (mime type, bytes) of a data url; None for anything else (a web address) or a damaged one """
    result: "tuple[str, bytes] | None" = None
    if url and url.startswith("data:") and ";base64," in url:
        header, _comma, payload = url.partition(",")
        try:
            result = (header[5:].split(";")[0].lower(), base64.b64decode(payload))
        except (binascii.Error, ValueError):
            result = None
    return result


def _jpeg_size(data: bytes) -> "tuple[int, int] | None":
    """ the size in the frame header (SOF) of a JPEG """
    result: "tuple[int, int] | None" = None
    position: int = 2
    while result is None and position + 9 < len(data):
        if data[position] != 0xFF:
            position = len(data)                    #not a marker: give up
        else:
            marker: int = data[position + 1]
            length: int = struct.unpack(">H", data[position + 2:position + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                height, width = struct.unpack(">HH", data[position + 5:position + 9])
                result = (width, height)
            position += 2 + length
    return result


def image_size(data: bytes) -> "tuple[int, int] | None":
    """ (width, height) of a PNG, JPEG, GIF or WebP image, read from its header; None for another format """
    result: "tuple[int, int] | None" = None
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        result = struct.unpack(">II", data[16:24])
    elif data[:2] == b"\xff\xd8":
        result = _jpeg_size(data)
    elif data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        result = struct.unpack("<HH", data[6:10])
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk: bytes = data[12:16]
        if chunk == b"VP8X":
            result = (1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little"))
        elif chunk == b"VP8 ":
            result = (struct.unpack("<H", data[26:28])[0] & 0x3FFF, struct.unpack("<H", data[28:30])[0] & 0x3FFF)
        elif chunk == b"VP8L":
            bits: int = int.from_bytes(data[21:25], "little")
            result = ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    if result is not None and (result[0] <= 0 or result[1] <= 0):
        result = None
    return result


def _fit(width: int, height: int, longest: int) -> "tuple[int, int]":
    """ the size shrunk (never enlarged) so that neither side exceeds longest """
    scale: float = min(1.0, longest / max(width, height))
    result = (max(1, int(width * scale)), max(1, int(height * scale)))
    return result


def _openai_patches(width: int, height: int, factor: float, shortest: float) -> int:
    width, height = _fit(width, height, 2048)
    if shortest > 0 and min(width, height) > shortest:
        scale: float = shortest / min(width, height)
        width, height = max(1, int(width * scale)), max(1, int(height * scale))
    patches: int = math.ceil(width / 32) * math.ceil(height / 32)
    if patches > 2500:
        shrink: float = math.sqrt(32 * 32 * 2500 / (width * height))
        width, height = max(1, int(width * shrink)), max(1, int(height * shrink))
        patches = min(2500, math.ceil(width / 32) * math.ceil(height / 32))
    result: int = math.ceil(patches * factor)
    return result


def _openai_tiles(width: int, height: int, base: float, tile: float) -> int:
    width, height = _fit(width, height, 2048)
    if min(width, height) > 768:
        scale: float = 768 / min(width, height)
        width, height = int(width * scale), int(height * scale)
    tiles: int = math.ceil(width / 512) * math.ceil(height / 512)
    result: int = math.ceil(base + tile * tiles)
    return result


def _claude(width: int, height: int, cap: float) -> int:
    width, height = _fit(width, height, 1568)
    tokens: int = math.ceil(width / 28) * math.ceil(height / 28)
    if tokens > cap:
        shrink: float = math.sqrt(cap / tokens)
        width, height = max(1, int(width * shrink)), max(1, int(height * shrink))
        tokens = math.ceil(width / 28) * math.ceil(height / 28)
    result: int = min(tokens, math.ceil(cap))
    return result


def image_tokens(url: "str | None", rule: str = DEFAULT_IMAGE_RULE) -> int:
    """ the estimated tokens of an image (a data url; a web address is a medium image) by the rule """
    name, numbers = parse_rule(rule, IMAGE_RULES)
    data = _data_of(url)
    size: "tuple[int, int] | None" = image_size(data[1]) if data is not None else None
    width, height = size if size is not None else _UNKNOWN_SIZE
    if name == "openai-patches":
        result: int = _openai_patches(width, height, numbers[0], numbers[1])
    elif name == "openai-tiles":
        result = _openai_tiles(width, height, numbers[0], numbers[1])
    elif name == "claude":
        result = _claude(width, height, numbers[0])
    elif name == "classes":
        megapixels: float = width * height / 1_000_000
        result = int(numbers[0] if megapixels <= 0.5 else numbers[1] if megapixels <= 2 else numbers[2])
    elif name == "fixed":
        result = int(numbers[0])
    else:
        result = 0
    return result


def _pdf_pages(data: bytes) -> int:
    """ the pages of a PDF: its page objects, else the count of its page tree (0 when neither can be read: a PDF
        packing them in compressed object streams) """
    result: int = len(_PAGE.findall(data))
    if result == 0:
        counts = [int(first or second) for first, second in _PAGE_COUNT.findall(data)]
        result = max(counts) if counts else 0
    return result


def _pages_by_size(size: int) -> int:
    result: int = _LARGE_FILE_PAGES
    for limit, pages in reversed(_FILE_SIZE_PAGES):
        if size <= limit:
            result = pages
    return result


def file_tokens(url: "str | None", rule: str = DEFAULT_FILE_RULE) -> int:
    """ the estimated tokens of a file (a data url; a web address is a medium file) by the rule """
    name, numbers = parse_rule(rule, FILE_RULES)
    result: int = 0
    if name == "pages":
        data = _data_of(url)
        if data is None:
            result = int(_UNKNOWN_FILE_PAGES * numbers[0])
        elif data[0].startswith(_TEXT_TYPES):
            result = count_tokens(data[1].decode("utf-8", errors="replace"))
        else:
            pages: int = _pdf_pages(data[1]) if data[0] == "application/pdf" else 0
            result = int((pages or _pages_by_size(len(data[1]))) * numbers[0])
    return result
