# ------------------------------------------------------------------------------
# File:          _conversation.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.96
# Last modified: 2026-12-23
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

# Description: This module defines the AIConversation class, which represents a conversation between a user and an AI assistant.
# It uses the Azure OpenAI model to extract text from images and writes the extracted text to an output file.

import base64
import hashlib
import json
import mimetypes
import os
import time
from typing import Any
import logging
from . import _types as ct
from ._conversation_db import AIConversationDB
from ._prompt_db import AIPromptDB
from ._hooks import ERROR, INFO, PROGRESS, WARNING, count_tokens, notify, report
from ._attachments import (DEFAULT_FILE_RULE, DEFAULT_IMAGE_RULE, FILE_RULES, IMAGE_RULES, file_tokens, image_tokens,
                           parse_rule)

logger = logging.getLogger(__name__)

#the usage of the call that wrote an answer (AIMessage.set_usage()): the tokens the provider reported, and the
#estimate of its prompt made before the call (only for a request without attachments)
USAGE_KEYS: tuple[str, ...] = ("prompt", "cached", "response", "reasoning", "estimated_prompt")
#bounds of the correction of the estimates (AIConversation.get_token_ratio()): one odd response distorts nothing
TOKEN_RATIO_MIN: float = 0.5
TOKEN_RATIO_MAX: float = 3.0
#the smallest request the correction is learnt from: a provider adds a fixed overhead to every request (about 10
#tokens, and some per message), most of a short prompt; the estimate of a short memory is close enough as it is
TOKEN_RATIO_MIN_PROMPT: int = 1000

#the colours of print() (ANSI codes)
_COLOR_CODES: dict[str, str] = {"yellow": "33", "cyan": "36", "gray": "90", "orange": "38;5;208", "light_green": "92",
                                "light_yellow": "93", "light_cyan": "96", "light_white": "97"}


def _print_color(text: str, color: str) -> None:
    """ print a text in a colour of _COLOR_CODES """
    print(f"[{_COLOR_CODES[color]}m{text}[0m")

#called after every save_conversation(): (path, digest of the content written, None) or (path, None, the error), in the
#thread saving: the native GUI shows whether the chat is saved. None = nobody told
_save_listener = None


def set_save_listener(listener) -> None:
    """ listener(path:str, digest:str|None, error:BaseException|None) receives the result of every save; None removes it """
    global _save_listener
    _save_listener = listener


class AIMessageContent:
    """ This class represents the content of a message. It can be a text message or an image message.
    """
    def __init__(self, msg_type: str, msg_image_url: "str | None" = "", msg_text: str = "", msg_file_url: "str | None" = "", msg_file_name: "str | None" = None) -> None:
        self.__content:  list[dict[str, Any]] = []
        self.__type: str = msg_type
        self.__image_url: "str | None" = msg_image_url
        self.__file_url: "str | None" = msg_file_url
        self.__file_name: "str | None" = msg_file_name
        self.__text: str = msg_text
        self.set_content(msg_type, msg_image_url, msg_text, msg_file_url, msg_file_name)


    def to_dict(self)-> dict[str, Any]:
        my_dict_version: dict[str, Any] = {
            'type': self.__type,
            'image_url': self.__image_url,
            'file_url': self.__file_url,
            'file_name': self.__file_name,
            'text': self.__text
        }
        return my_dict_version

    @classmethod
    def from_dict(cls, d):
        return cls(d['type'], d.get('image_url', ''), d.get('text', ''), d.get('file_url', ''), d.get('file_name', None))
    
    def get_type(self) -> str:
        return self.__type
    
    def get_image_url(self) -> "str | None":
        return self.__image_url

    def get_file_url(self) -> "str | None":
        return self.__file_url

    def get_file_name(self) -> "str | None":
        return self.__file_name

    def get_text(self) -> str:
        return self.__text
    
    def get_content(self) -> list[dict[str, Any]]:
        return self.__content
    
    def set_content(self, msg_type: str, msg_image_url: "str | None" = "", msg_text: str = "", msg_file_url: "str | None" = "", msg_file_name: "str | None" = None) -> None:
        self.__type: str = msg_type
        self.__image_url: "str | None" = msg_image_url
        self.__file_url: "str | None" = msg_file_url
        self.__file_name: "str | None" = msg_file_name
        self.__text: str = msg_text

        if msg_type == ct.AIC_TYPE_IMAGE_URL:
            msg_image_url = msg_image_url or ""
            if msg_image_url.startswith("http"):
                self.__content = [
                    {
                        "type": ct.AIC_TYPE_IMAGE_URL,
                        "image_url": {
                            "url": msg_image_url
                        }
                    },
                    {
                        "type": ct.AIC_TYPE_TEXT,
                        "text": msg_text
                    }
                ]
            elif msg_image_url.startswith("data:"):
                #ANY data: url is already encoded content, not only data:image. A local file whose type
                #cannot be guessed as an image is stored as data:<other mime>, and set_text() / a reload
                #must not mistake it for a file path to re-read
                self.__content = [
                    {
                        "type": ct.AIC_TYPE_IMAGE_URL,
                        "image_url": {
                            "url": msg_image_url
                        }
                    },
                    {
                        "type": ct.AIC_TYPE_TEXT,
                        "text": msg_text
                    }
                ]
            else:
                try:
                    with open(msg_image_url, "rb") as image_file:
                        encoded_image: str = base64.b64encode(image_file.read()).decode("utf-8")
                    img_mime, _ = mimetypes.guess_type(msg_image_url)
                    if img_mime is None:
                        img_mime = "image/jpeg"
                    self.__image_url = f"data:{img_mime};base64,{encoded_image}"
                    self.__content = [
                        {
                            "type": ct.AIC_TYPE_IMAGE_URL,
                            "image_url": {
                                "url": f"data:{img_mime};base64,{encoded_image}"
                            }
                        },
                        {
                            "type": ct.AIC_TYPE_TEXT,
                            "text": msg_text
                        }
                    ]
                except OSError as e:
                    report(ERROR, logger, "CONV-001", f"Cannot read the image {msg_image_url}: it is not attached "
                           f"({type(e).__name__}: {e})", "Check that the file exists and can be read, then load it again")
                    self.__content = [
                        {
                            "type": ct.AIC_TYPE_IMAGE_URL,
                            "image_url": {
                                "url": f"Error opening image file: {msg_image_url}"
                            }
                        },
                        {
                            "type": ct.AIC_TYPE_TEXT,
                            "text": msg_text
                        }
                    ]

                
        elif msg_type == ct.AIC_TYPE_TEXT:
            self.__content = [
                {
                    "type": ct.AIC_TYPE_TEXT,
                    "text": msg_text
                }
            ]
        elif msg_type == ct.AIC_TYPE_FILE:
            msg_file_url = msg_file_url or ""
            if msg_file_url.startswith("http") or msg_file_url.startswith("data:"):
                self.__content = [
                    {
                        "type": ct.AIC_TYPE_FILE,
                        "file_url": {
                            "url": msg_file_url
                        }
                    },
                    {
                        "type": ct.AIC_TYPE_TEXT,
                        "text": msg_text
                    }
                ]
            else:
                try:
                    mime_type, _ = mimetypes.guess_type(msg_file_url)
                    if mime_type is None:
                        mime_type = "application/octet-stream"
                    with open(msg_file_url, "rb") as file_obj:
                        encoded_file: str = base64.b64encode(file_obj.read()).decode("utf-8")
                    data_url = f"data:{mime_type};base64,{encoded_file}"
                    self.__file_url = data_url
                    #the path is lost once encoded: this is the only place the original name is known
                    self.__file_name = msg_file_name or os.path.basename(msg_file_url)
                    self.__content = [
                        {
                            "type": ct.AIC_TYPE_FILE,
                            "file_url": {
                                "url": data_url
                            }
                        },
                        {
                            "type": ct.AIC_TYPE_TEXT,
                            "text": msg_text
                        }
                    ]
                except OSError as e:
                    report(ERROR, logger, "CONV-002", f"Cannot read the file {msg_file_url}: it is not attached "
                           f"({type(e).__name__}: {e})", "Check that the file exists and can be read, then load it again")
                    self.__content = [
                        {
                            "type": ct.AIC_TYPE_FILE,
                            "file_url": {
                                "url": f"Error opening file: {msg_file_url}"
                            }
                        },
                        {
                            "type": ct.AIC_TYPE_TEXT,
                            "text": msg_text
                        }
                    ]
            #the key is added only when a name is known, so a nameless block is exactly what it was before
            if self.__file_name:
                self.__content[0]["file_url"]["filename"] = self.__file_name
        elif msg_type == ct.AIC_TYPE_REASONING:
            #The SEMANTIC type stays "reasoning" - that is what memory filters on and what is saved.
            #The CONTENT BLOCK must be "text": reasoning is the one non-conversational type that can
            #legitimately reach a request (/sendreasoning on), and no endpoint accepts a block of
            #type "reasoning" - the chat API rejects it and messages_to_responses_input() drops it.
            self.__content = [
                {
                    "type": ct.AIC_TYPE_TEXT,
                    "text": msg_text
                }
            ]
        elif msg_type in [ct.AIC_TYPE_TOOL_CALL, ct.AIC_TYPE_TOOL_RESULT]:
            #a text block: the native tool payload is built by AIMessage.get_message_payload(), the text
            #stand-in for a model without tool messages by AIMessage.to_text_only_copy()
            self.__content = [
                {
                    "type": ct.AIC_TYPE_TEXT,
                    "text": msg_text
                }
            ]
        elif msg_type in [ct.AIC_TYPE_INTERNAL, ct.AIC_TYPE_WARNING, ct.AIC_TYPE_NEWTOPIC, ct.AIC_TYPE_AGENT]: #store a command, internal message, agent note... will be not sent to AI
            self.__content = [
                {
                    "type": msg_type,
                    "text": msg_text
                }
            ]
        else:
            raise ValueError("AIMessageContent.set_content - Invalid message type: " + msg_type)
        
        
    def to_string(self) -> str:
        result:str= ""
        if self.__type == ct.AIC_TYPE_IMAGE_URL:
            result = f"Image URL: {self.__image_url}\nText: {self.__text}"
        elif self.__type == ct.AIC_TYPE_FILE:
            result = f"File  URL: {self.__file_url}\nText: {self.__text}"
        elif self.__type == ct.AIC_TYPE_TEXT:
            result = f"Text: {self.__text}"
        elif self.__type in [ct.AIC_TYPE_INTERNAL, ct.AIC_TYPE_REASONING, ct.AIC_TYPE_WARNING, ct.AIC_TYPE_NEWTOPIC, ct.AIC_TYPE_AGENT,
                             ct.AIC_TYPE_TOOL_CALL, ct.AIC_TYPE_TOOL_RESULT]:
            result = f"Text: {self.__text}"
        return result


class AIMessage:
    def __init__(self, role: str, content_text:str, msg_type:str, content_image_url:"str | None" = None, sticky:bool = False, content_file_url:"str | None" = None, model:str = "", content_file_name:"str | None" = None,
                 tool_call_id:"str | None" = None, tool_name:"str | None" = None) -> None:
        """ This a message to or from AI assistant. It can be a text message or an image message.
        Args:   role: str - the role of the message. It can be "User" or "System" or "Assistant" - MUST NOT be None
                msg_type - the type of the message. It can be "text" or "image_url" - MUST NOT be None
                content_text: str - the text of the message - MUST NOT be None
                content_image_url: str - the url of the image to be sent. if not None the message contains a link to an image
                sticky: bool - if the message is sticky or not
                model: str - the name of the AI model this message was sent to / produced by (optional, defaults to "")
                content_file_name: str - original name of the attached file (optional, derived from a local path when not given)
                tool_call_id: str - the id the model gave a tool call: required for AIC_TYPE_TOOL_CALL and AIC_TYPE_TOOL_RESULT
                tool_name: str - the tool called: required for AIC_TYPE_TOOL_CALL, optional for AIC_TYPE_TOOL_RESULT
                NOTE: once built you can change the content_text, content_image_url and sticky flag using the appropriate methods below
                but it requires you to pass an AIMessageContent object to the set_content method.
                the get_message_payload() method can be used to build a conversation string to be passed to (Azure) OpenAI
        """
        self.__role: str = role
        self.__content: AIMessageContent
        self.__sticky: bool = sticky
        self.__model: str = model
        self.__estimated_tokens: int = 0
        self.__attachment_tokens: int = 0   #the estimate of its image or file (_attachments.py), by the rules below
        self.__image_rule: str = DEFAULT_IMAGE_RULE     #_set_attachment_rules(): those of the model of the chat
        self.__file_rule: str = DEFAULT_FILE_RULE
        self.__is_internal: bool = False
        self.__tool_call_id: "str | None" = tool_call_id
        self.__tool_name: "str | None" = tool_name
        self.__usage: "dict[str, int] | None" = None     #set_usage(): the tokens of the call that wrote it

        #The (role, type) contract lives in ct.AIC_ALLOWED_TYPES_BY_ROLE and is checked here and nowhere
        #else. Three separate failures, each with its own message:
        #  - unknown role: no row in the table (f-string, not concatenation, so a corrupt saved message
        #    carrying role=None is REPORTED rather than raising TypeError inside the error path);
        #  - unknown type: not a known content type at all;
        #  - illegal pair: a known role carrying a type its row forbids, e.g. an internal message with
        #    an image. Enforced on construction AND on load (from_dict comes through here), so a saved
        #    file holding an illegal pair is refused rather than trusted.
        #a None text becomes "": an image may legitimately have no caption, and the types that do require
        #text still refuse an empty one below
        if content_text is None:
            content_text = ""

        allowed_types = ct.AIC_ALLOWED_TYPES_BY_ROLE.get(role)
        if allowed_types is None:
            raise ValueError(f"AIMessage.__init__ - Invalid message role: {role!r}")

        if (msg_type not in [ct.AIC_TYPE_TEXT, ct.AIC_TYPE_IMAGE_URL, ct.AIC_TYPE_FILE, ct.AIC_TYPE_INTERNAL, ct.AIC_TYPE_REASONING, ct.AIC_TYPE_WARNING, ct.AIC_TYPE_NEWTOPIC, ct.AIC_TYPE_AGENT,
                             ct.AIC_TYPE_TOOL_CALL, ct.AIC_TYPE_TOOL_RESULT]):
            raise ValueError(f"AIMessage.__init__ - Invalid message type: {msg_type!r}")

        if (msg_type not in allowed_types):
            raise ValueError(f"AIMessage.__init__ - role {role!r} may not carry {msg_type!r} content; "
                             f"allowed for this role: {sorted(allowed_types)}")

        if (msg_type == ct.AIC_TYPE_IMAGE_URL):
            if content_image_url is None or content_image_url == "":
                raise ValueError("Missing Image URL for " + msg_type + " message")
            else:
                self.__content = AIMessageContent(ct.AIC_TYPE_IMAGE_URL, content_image_url, content_text)
        elif (msg_type in [ct.AIC_TYPE_INTERNAL, ct.AIC_TYPE_WARNING, ct.AIC_TYPE_NEWTOPIC]):
            if content_text is None or content_text == "":
                raise ValueError("Missing TEXT for " + msg_type + " message")
            self.__content = AIMessageContent(msg_type, None, content_text)
            self.__is_internal = True
        elif (msg_type == ct.AIC_TYPE_REASONING):
            if content_text is None or content_text == "":
                raise ValueError("Missing TEXT for " + msg_type + " message")
            self.__content = AIMessageContent(ct.AIC_TYPE_REASONING, None, content_text)
            self.__is_internal = True
        elif (msg_type == ct.AIC_TYPE_AGENT):
            if content_text is None or content_text == "":
                raise ValueError("Missing TEXT for " + msg_type + " message")
            self.__content = AIMessageContent(ct.AIC_TYPE_AGENT, None, content_text)
            self.__is_internal = True
        elif (msg_type == ct.AIC_TYPE_TEXT):
            if content_text is None or content_text == "":
                raise ValueError("AIMessage.__init__ - Missing TEXT for " + msg_type + " message")
            self.__content = AIMessageContent(ct.AIC_TYPE_TEXT, None, content_text)
        elif (msg_type == ct.AIC_TYPE_FILE):
            if content_file_url is None or content_file_url == "":
                raise ValueError("Missing File URL for " + msg_type + " message")
            self.__content = AIMessageContent(ct.AIC_TYPE_FILE, msg_file_url=content_file_url, msg_text=content_text, msg_file_name=content_file_name)
        elif (msg_type == ct.AIC_TYPE_TOOL_CALL):
            #the text is the arguments, and may be empty: a tool without parameters
            if not tool_call_id or not tool_name:
                raise ValueError("Missing tool_call_id or tool_name for " + msg_type + " message")
            self.__content = AIMessageContent(msg_type, None, content_text)
        elif (msg_type == ct.AIC_TYPE_TOOL_RESULT):
            #the text is what the tool returned, and may be empty
            if not tool_call_id:
                raise ValueError("Missing tool_call_id for " + msg_type + " message")
            self.__content = AIMessageContent(msg_type, None, content_text)
        else:
            raise ValueError("AIMessage.__init__ - Invalid message type: " + msg_type)

        self.__attachment_tokens = self.__estimate_attachment()
        self.__refresh_estimated_tokens()

    def __estimate_attachment(self) -> int:
        """ the estimated tokens of the image or the file of the message (0 for the other types), from the stored
            content (a data url: the same image whatever path it came from) and the rules of the message """
        if self.__content.get_type() == ct.AIC_TYPE_IMAGE_URL:
            result: int = image_tokens(self.__content.get_image_url(), self.__image_rule)
        elif self.__content.get_type() == ct.AIC_TYPE_FILE:
            result = file_tokens(self.__content.get_file_url(), self.__file_rule)
        else:
            result = 0
        return result

    def _set_attachment_rules(self, image_rule: str, file_rule: str) -> None:
        """ the rules the image or the file of the message is estimated with (AIConversation.set_attachment_rules()):
            the estimate is computed again """
        self.__image_rule = image_rule
        self.__file_rule = file_rule
        self.__attachment_tokens = self.__estimate_attachment()
        self.__refresh_estimated_tokens()

    def __refresh_estimated_tokens(self) -> None:
        """ Recompute the token estimate from the CURRENT content. Used at construction and by
            set_text(), so an edited message no longer keeps the token count of its old text.
            App generated messages (INTERNAL, WARNING, NEWTOPIC) are never sent to AI so they cost 0.
            The image or file cost is NOT recomputed here: it is derived from the stored content and the
            rules of the message (__estimate_attachment()), which a text edit does not change.
        """
        if self.__content.get_type() in [ct.AIC_TYPE_INTERNAL, ct.AIC_TYPE_WARNING, ct.AIC_TYPE_NEWTOPIC]:
            self.__estimated_tokens = 0 #not sent to AI so no token no cry
        else:
            self.__estimated_tokens = self.__attachment_tokens + self.num_tokens_from_string(self.__content.get_text())
        return

    def num_tokens_from_picture(self, encoded_image:str) -> int:
        """ the estimated tokens of an image (a data url; a web address is a medium image) by the image rule of the
            message: from its pixels, see _attachments.py """
        num_tokens: int = image_tokens(encoded_image, self.__image_rule)
        return num_tokens

    def num_tokens_from_string(self, the_string: str, model_name: str = ct.AIC_MODEL_NAME_FOR_TOKEN_COUNT) -> int:
        """the number of tokens of a string: the counter of the program (configure()), else tiktoken (the encoding of
        the model, o200k_base when tiktoken does not know it), else its UTF-8 length"""
        num_tokens: int = count_tokens(the_string, model_name)
        return num_tokens

    def get_estimated_tokens(self) -> int:
        return self.__estimated_tokens
    
    def to_dict(self) -> dict[str, Any]:
        my_dict_version: dict[str, Any] = {
            'role': self.__role,
            'msg_type': self.__content.get_type(),
            'content_text': self.__content.get_text(),
            'content_image_url': self.__content.get_image_url(),
            'content_file_url': self.__content.get_file_url(),
            'content_file_name': self.__content.get_file_name(),
            'sticky': self.__sticky,
            'model': self.__model
        }
        #the keys are written only for a tool message, so the lines of every other message are exactly what they were
        if self.is_tool_message():
            my_dict_version['tool_call_id'] = self.__tool_call_id
            my_dict_version['tool_name'] = self.__tool_name
        #only on an answer with its usage: the other lines stay as they were
        if self.__usage:
            my_dict_version['usage'] = dict(self.__usage)
        return my_dict_version
    
    def to_string(self) -> str:
        result:str= f"Role: {self.__role}\nContent: {self.__content.to_string()}\nSticky: {self.__sticky}"
        return result


    @classmethod
    def from_dict(cls, d):
        message = cls(
            role = d.get('role'),
            content_text = d.get('content_text', ""),
            msg_type = d.get('msg_type', ct.AIC_TYPE_TEXT),
            content_image_url = d.get('content_image_url', None),
            sticky = bool(d.get('sticky', False)),
            content_file_url = d.get('content_file_url', None),
            model = d.get('model', ''),
            content_file_name = d.get('content_file_name', None),
            tool_call_id = d.get('tool_call_id', None),
            tool_name = d.get('tool_name', None)
        )
        message.set_usage(d.get('usage'))
        return message

    def get_type(self) -> str:
        return self.__content.get_type()

    def get_tool_call_id(self) -> "str | None":
        return self.__tool_call_id

    def set_usage(self, usage: "dict[str, Any] | None") -> None:
        """ the usage of the call that wrote this answer: the tokens the provider reported (prompt, cached, response,
            reasoning) and estimated_prompt, the estimate of its prompt made before the call (only for a request
            without attachments). Other keys, and values that are not whole numbers >= 0, are dropped; None or an
            empty result = no usage """
        kept: dict[str, int] = {}
        if isinstance(usage, dict):
            for key, value in usage.items():
                if key in USAGE_KEYS and isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                    kept[key] = value
        self.__usage = kept or None

    def get_usage(self) -> "dict[str, int] | None":
        """ a copy of the usage of the call that wrote this answer (set_usage()); None without one """
        result: "dict[str, int] | None" = dict(self.__usage) if self.__usage else None
        return result

    def get_tool_name(self) -> "str | None":
        return self.__tool_name

    def is_tool_message(self) -> bool:
        """ a tool call or a tool result: a member of a tool call chain """
        result: bool = self.get_type() in [ct.AIC_TYPE_TOOL_CALL, ct.AIC_TYPE_TOOL_RESULT]
        return result

    def get_url(self) -> "str | None":
        return self.__content.get_image_url()

    def get_file_url(self) -> "str | None":
        return self.__content.get_file_url()

    def get_file_name(self) -> "str | None":
        return self.__content.get_file_name()
    
    def get_text(self) -> str:
        return self.__content.get_text()
    
    def set_text(self, text: str) -> None:
        """ Replace the text of the message and refresh its token estimate.
            NOTE: callers holding this message inside an AIConversation should call
            AIConversation.recalculate_tokens() afterwards so the conversation totals follow.
        """
        self.__content.set_content(self.__content.get_type(), self.__content.get_image_url(), text, self.__content.get_file_url(), self.__content.get_file_name())
        self.__refresh_estimated_tokens()

    def get_role(self) -> str:
        return self.__role

    def set_role(self, role: str) -> None:
        """ Change the role of the message, subject to the same (role, type) contract the constructor
            enforces: the new role must exist and must be allowed to carry this message's content type.
            Raises ValueError, leaving the message untouched, when the pair is not permitted.

            NOTE: callers holding this message inside an AIConversation should call
            AIConversation.recalculate_tokens() afterwards, as the user/assistant token split follows the role.
        """
        allowed_types = ct.AIC_ALLOWED_TYPES_BY_ROLE.get(role)
        if allowed_types is None:
            raise ValueError(f"AIMessage.set_role - Invalid message role: {role!r}")

        msg_type: str = self.__content.get_type()
        if msg_type not in allowed_types:
            raise ValueError(f"AIMessage.set_role - role {role!r} may not carry {msg_type!r} content; "
                             f"allowed for this role: {sorted(allowed_types)}")

        self.__role = role

    def get_model(self) -> str:
        return self.__model

    def set_sticky(self, sticky: bool) -> None:
        """ Sticky messages are not removed from the conversation memory when a new message is added. 
            They are kept in the conversation until the user decides to remove them. 
            However there is a flag in the removemessages method to remove sticky messages as well.
        """
        self.__sticky = sticky

    def is_sticky(self) -> bool:
        return self.__sticky

    def is_internal(self) -> bool:
        return self.__is_internal

    def set_content(self, content: AIMessageContent) -> None:
        self.__content: AIMessageContent = content

    def get_content(self) -> AIMessageContent:
        return self.__content

    def to_text_only_copy(self, placeholder: str = ct.AIC_PLACEHOLDER_GENERIC) -> "AIMessage":
        """ Return a NEW text-only message standing in for this one, with the attachment replaced by
            `placeholder`. Role, stickiness and model are preserved; the original is left untouched.

            The message itself is kept rather than dropped on purpose: an image or file message
            usually carries a caption, and the reply that follows refers to it. Removing the whole
            turn would orphan that reply and break user/assistant alternation.

            A tool message keeps all it says: "<placeholder> <tool name> (<call id>): <text>", so a model
            without tool messages still reads what was called and what it returned. A tool result
            becomes a user message: a text cannot have the tool role.
        """
        original_text: str = self.get_text().strip()
        new_role: str = self.__role
        if self.is_tool_message():
            tool_name: str = f" {self.__tool_name}" if self.__tool_name else ""
            new_text: str = f"{placeholder}{tool_name} ({self.__tool_call_id}): {original_text}"
            if self.__role == ct.ROLE_TOOL:
                new_role = ct.ROLE_USER
        else:
            new_text = f"{original_text}\n{placeholder}" if original_text else placeholder

        result: AIMessage = AIMessage(new_role, new_text, ct.AIC_TYPE_TEXT, None, self.__sticky, None, self.__model)
        return result

    def get_message_payload(self) -> dict:
        """ the message as the chat API takes it. A tool call is an assistant message with its tool_calls
            (AIConversation merges consecutive calls in one), a tool result a tool message with the id of its call """
        if self.get_type() == ct.AIC_TYPE_TOOL_CALL:
            payload = {
                "role": ct.ROLE_ASSISTANT,
                "content": None,
                "tool_calls": [{"id": self.__tool_call_id, "type": "function",
                                "function": {"name": self.__tool_name, "arguments": self.get_text() or "{}"}}]
            }
        elif self.get_type() == ct.AIC_TYPE_TOOL_RESULT:
            payload = {
                "role": ct.ROLE_TOOL,
                "tool_call_id": self.__tool_call_id,
                "content": self.get_text()
            }
        else:
            payload = {
                "role": self.get_role(),
                "content": self.get_content().get_content()
            }
        return payload


class AIConversation:
    def __init__(self, system_message:"str | None" = None,  max_memory:int = ct.AIC_DEFAULT_MEMORY_SIZE) -> None:
        """ This class represents a conversation between a user and an AI assistant.
            Careless of the length of the conversation only "max_memory" messages will be used from the get_memory_messages_for_ai() method.
            Extra messages will be ignored...
        """
        self.__messages: list[AIMessage]
        #how its images and files are estimated: the rules of the model of the chat (set_attachment_rules())
        self.__image_rule: str = DEFAULT_IMAGE_RULE
        self.__file_rule: str = DEFAULT_FILE_RULE
        #the attachments the model of the chat cannot read, marked by print() (set_unreadable_types())
        self.__unreadable_types: set[str] = set()

        self.__max_memory_messages: int     = max_memory #the maximum number of messages to be used in the conversation with AI (NOT including the system message)

        self.__system_message_tokens: int   = 0          #tokens used by the system message

        self.__user_tokens: int             = 0          #tokens used by the user messages (whole history)
        self.__assistant_tokens: int        = 0          #tokens used by the assistant messages (whole history)
        self.__total_tokens: int            = 0          #the total number of tokens in the conversation. calculated automatically at every insert/remove
        self.__biggest_user_msg_tokens: int         = 0          
        self.__biggest_assistant_msg_tokens: int    = 0          
        
        self.__memory_user_tokens: int      = 0          #the total number of tokens in the conversation memory (i.e. limited to the last __maxmero). calculated automatically at every insert/remove
        self.__memory_assistant_tokens: int = 0          #the total number of tokens in the conversation. calculated automatically at every insert/remove
        self.__memory_total_tokens: int     = 0          #the total number of tokens in the conversation. calculated automatically at every insert/remove

        the_system_msg:str = ""

        #enforce rules for messages in the conversation:
        #1 there can be only 1 system message at the beginning of the conversation
        if system_message is not None and len(system_message.strip()) > 0:
            the_system_msg = system_message.strip()
        else:
            the_system_msg = ct.AIC_DEFAULT_SYSTEM_PROMPT
            #create a standard system message
        
        self.__messages = [AIMessage(ct.ROLE_SYSTEM, the_system_msg, ct.AIC_TYPE_TEXT, None, True)]
        
        self.__total_tokens = self.__messages[0].get_estimated_tokens()
        self.__system_message_tokens  = self.__total_tokens
        self.__memory_total_tokens    = self.__total_tokens

        self.__max_memory_messages = max_memory
        return


     
    @classmethod
    def from_file(cls, filename, max_memory:int = ct.AIC_DEFAULT_MEMORY_SIZE):
        """ Build a conversation from a file previously written by save_conversation().

            The system prompt comes from the file. The MEMORY WINDOW does not: it is a generation
            setting, not part of the record of what was said, so the caller supplies it exactly as it
            supplies the model and the temperature. Pass the same max_memory you would pass to the
            constructor; the default matches the constructor's.
        """
        # Create an instance of AIConversation starting from a file
        conversation = cls(max_memory=max_memory)

        # Load the conversation from the file
        conversation.load_conversation(filename)

        return conversation

    def get_biggest_user_msg_tokens(self) -> int:
        return self.__biggest_user_msg_tokens
    
    def get_biggest_assistant_msg_tokens(self) -> int:
        return self.__biggest_assistant_msg_tokens

    def get_system_tokens(self) -> int:
        return self.__system_message_tokens

    def get_token_ratio(self, model: str) -> "float | None":
        """ the correction of the token estimates for a model: reported / estimated prompt tokens of the last answer of
            that model with both (set_usage(): a request without attachments) and an estimate of at least
            TOKEN_RATIO_MIN_PROMPT tokens, between TOKEN_RATIO_MIN and TOKEN_RATIO_MAX. None without such an answer:
            the estimates are used as they are """
        result: "float | None" = None
        index: int = len(self.__messages) - 1
        while result is None and index >= 0:
            message = self.__messages[index]
            usage = message.get_usage()
            if (message.get_model() == model and usage and usage.get("prompt")
                    and usage.get("estimated_prompt", 0) >= TOKEN_RATIO_MIN_PROMPT):
                result = min(TOKEN_RATIO_MAX, max(TOKEN_RATIO_MIN, usage["prompt"] / usage["estimated_prompt"]))
            index -= 1
        return result

    def get_memory_total_tokens(self) -> int:
        return self.__memory_total_tokens

    def get_total_tokens(self) -> int:
        return self.__total_tokens

    def get_memory_user_tokens(self) -> int:
        return self.__memory_user_tokens

    def get_user_tokens(self) -> int:
        return self.__user_tokens
    
    @staticmethod
    def _migrate_legacy_message(role:str, msg_type:str, text:str) -> "tuple[str, str, bool]":
        """ Bring a message saved by an older version up to the current (role, type) contract.

            Returns (role, msg_type, was_migrated). Applied by BOTH loaders (load_conversation and
            load_from_db) so a conversation behaves the same whichever store it came from, and applied
            BEFORE the AIMessage is constructed - an illegal pair would otherwise be refused, caught,
            and the message dropped.

            This matters more than it looks. Older builds validated the role and the type SEPARATELY,
            so every combination was accepted and could reach a saved file. Anything the current
            contract refuses has to be repaired here or it is silently lost on load.

            NAMED REWRITES, for the two pairings this application really produced:

              internal + reasoning              -> assistant + reasoning
                  Reasoning was filed under ROLE_INTERNAL. It is assistant output, and memory now
                  excludes it by TYPE rather than by role.

              internal + internal, text "/NEWTOPIC" -> internal + newtopic
                  The topic marker was an ordinary internal message recognised by its text. Without
                  this rewrite an old conversation loses every topic boundary and the model is fed
                  everything back to the first message.

            GENERAL REPAIR, for any other pair the contract refuses:

              a bookkeeping type on a non-internal role  -> move it to ROLE_INTERNAL
              reasoning on any role but assistant        -> move it to ROLE_ASSISTANT
              any other type on ROLE_INTERNAL            -> it is a recorded command: type INTERNAL
              anything else, where the role accepts text -> degrade the type to TEXT, keeping the
                  message text. An attachment the role may not carry is dropped, but the words
                  survive; losing a whole message (a system prompt, say) would be far worse.
        """
        #named rewrites first: they are more specific than the general repair below
        if role == ct.ROLE_INTERNAL and msg_type == ct.AIC_TYPE_REASONING:
            return ct.ROLE_ASSISTANT, msg_type, True

        #an agent note on a role that may not carry it (system, developer, internal) is kept as an internal
        #note: the general repair below could otherwise degrade it to TEXT and turn a record into dialogue
        if msg_type == ct.AIC_TYPE_AGENT and msg_type not in ct.AIC_ALLOWED_TYPES_BY_ROLE.get(role, set()):
            return ct.ROLE_INTERNAL, ct.AIC_TYPE_INTERNAL, True

        if role == ct.ROLE_INTERNAL and msg_type == ct.AIC_TYPE_INTERNAL and (text or "").strip().upper() == ct.AIC_COMMAND_NEWTOPIC:
            return role, ct.AIC_TYPE_NEWTOPIC, True

        allowed_types = ct.AIC_ALLOWED_TYPES_BY_ROLE.get(role)
        if allowed_types is None or msg_type in allowed_types:
            return role, msg_type, False        #unknown role, or already legal: nothing to repair

        if msg_type in [ct.AIC_TYPE_INTERNAL, ct.AIC_TYPE_WARNING, ct.AIC_TYPE_NEWTOPIC]:
            return ct.ROLE_INTERNAL, msg_type, True

        if msg_type == ct.AIC_TYPE_REASONING:
            return ct.ROLE_ASSISTANT, msg_type, True

        if role == ct.ROLE_INTERNAL:
            #an internal message carrying anything else (older builds allowed plain text here) is a
            #recorded command: keep the text, give it the type the role does accept
            return role, ct.AIC_TYPE_INTERNAL, True

        if ct.AIC_TYPE_TEXT in allowed_types:
            return role, ct.AIC_TYPE_TEXT, True

        return role, msg_type, False            #nothing sensible to do: let the loader report it


    def load_conversation(self, full_path_name:str) -> None:
        """ Replace this conversation with the one stored in full_path_name (JSON Lines).

            Nothing is destroyed until the file has been read: the messages are built into a separate
            list and only swapped in at the end, so a file that cannot be opened or read leaves this
            conversation exactly as it was.

            A line that fails is REPORTED AND SKIPPED rather than aborting the load: unparseable JSON,
            a missing required key or content a message type rejects. Blank lines are ignored.
        """
        loaded: list[AIMessage] = []
        line_number:int = 0
        migrated_count:int = 0

        with open(full_path_name, "r", encoding="utf-8") as file:
            for line in file:
                line_number += 1
                stripped_line:str = line.strip()
                if not stripped_line:
                    continue

                try:
                    message_dict = json.loads(stripped_line)
                    if not isinstance(message_dict, dict):
                        raise TypeError(f"expected a JSON object, got {type(message_dict).__name__}")

                    #migrate BEFORE constructing: an old (role, type) pair would be refused by the
                    #contract, and the message would be skipped instead of upgraded
                    new_role, new_type, was_migrated = self._migrate_legacy_message(
                        message_dict.get('role'), message_dict.get('msg_type', ct.AIC_TYPE_TEXT), message_dict.get('content_text', ""))
                    if was_migrated:
                        message_dict['role']     = new_role
                        message_dict['msg_type'] = new_type
                        migrated_count += 1

                    new_message = AIMessage.from_dict(message_dict)
                except (ValueError, KeyError, TypeError) as e:
                    #ValueError covers json.JSONDecodeError and every AIMessage validation failure
                    report(WARNING, logger, "CONV-003", f"Line {line_number} of {full_path_name} is unreadable: the chat "
                           f"is loaded without it, and the next save of the chat drops it ({e})",
                           f"Keep a copy of the file, or fix line {line_number} before saving the chat")
                    logger.debug("Wrong Line %s: %s", line_number, stripped_line[:200])
                    continue

                #same rule as add_message: one system prompt, always at the front. It REPLACES a
                #prompt already there, but never a real message that happens to sit at index 0
                if new_message.get_role() in [ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER]:
                    if loaded and loaded[0].get_role() in [ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER]:
                        loaded[0] = new_message
                    else:
                        loaded.insert(0, new_message)
                else:
                    loaded.append(new_message)

        if migrated_count:
            logger.info("%s: %s message(s) upgraded from an older format", full_path_name, migrated_count)
            notify(INFO, f"{migrated_count} message(s) upgraded from an older format "
                   f"(reasoning moved to the assistant role, /NEWTOPIC given its own type). "
                   f"Save the conversation to keep the new format.")

        #message 0 is always the system prompt: restart() and get_system_prompt() rely on it, so a
        #file that is empty, truncated or simply does not start with one gets the default
        if not loaded or loaded[0].get_role() not in [ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER]:
            logger.info("%s: no system message, the default prompt is used", full_path_name)
            notify(INFO, f"No system message found in {full_path_name}: the default prompt is used.")
            loaded.insert(0, AIMessage(ct.ROLE_SYSTEM, ct.AIC_DEFAULT_SYSTEM_PROMPT, ct.AIC_TYPE_TEXT, None, True))

        self.__restart_internal()
        self.__messages = loaded
        self.__apply_attachment_rules()
        self.recalculate_tokens()
        return

    def _file_lines(self) -> list[str]:
        """ the lines save_conversation() writes """
        return [json.dumps(message.to_dict()) + '\n' for message in self.__messages]

    def content_digest(self) -> str:
        """ a digest of what save_conversation() would write now: the one given to the save listener when the file
            holds the conversation as it is """
        return hashlib.sha1("".join(self._file_lines()).encode("utf-8")).hexdigest()

    def save_conversation(self, full_path_name:str, max_retries:int = 3) -> None:
        lines = self._file_lines()
        try:
            self._save_lines(full_path_name, lines, max_retries)
        except BaseException as e:
            if _save_listener is not None:
                _save_listener(full_path_name, None, e)
            raise
        if _save_listener is not None:
            _save_listener(full_path_name, hashlib.sha1("".join(lines).encode("utf-8")).hexdigest(), None)

    def _save_lines(self, full_path_name:str, lines: list[str], max_retries:int) -> None:
        temp_path = full_path_name + '.tmp'
        last_error = None

        for attempt in range(max_retries):
            try:
                with open(temp_path, "w", encoding="utf-8") as file:
                    file.writelines(lines)
                    file.flush()
                    os.fsync(file.fileno())

                # Atomic rename: replace original with temp file
                if os.path.exists(full_path_name):
                    os.replace(temp_path, full_path_name)
                else:
                    os.rename(temp_path, full_path_name)
                # Some network/sync filesystems (e.g. SMB shares of a remote
                # OneDrive folder) carry over a stale mtime through MoveFileEx,
                # so the file listing's "Last Modified" never refreshes.
                # Force-stamp the current time.
                try:
                    os.utime(full_path_name, None)
                except OSError:
                    pass
                return

            except (OSError, IOError) as e:
                last_error = e
                if attempt < max_retries - 1:
                    wait = 1 * (2 ** attempt)
                    logger.info("I/O error saving %s (attempt %s/%s), retrying in %ss: %s",
                                full_path_name, attempt + 1, max_retries, wait, e)
                    notify(PROGRESS, f"I/O error saving the chat (attempt {attempt + 1}/{max_retries}), retrying in {wait}s...")
                    time.sleep(wait)
                else:
                    raise RuntimeError(f"Failed to save conversation after {max_retries} attempts: {full_path_name}") from last_error
            finally:
                # Clean up temp file on failure
                if os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except OSError:
                        pass

    def change_system_message(self, new_system_message: str) -> None:
        if len(self.__messages) == 0:
            self.__messages.append(AIMessage(ct.ROLE_SYSTEM, new_system_message, ct.AIC_TYPE_TEXT, None, True))
        else:
            self.__messages[0] = AIMessage(ct.ROLE_SYSTEM, new_system_message, ct.AIC_TYPE_TEXT, None, True)
        self.recalculate_tokens()
        return

    def __restart_internal(self) -> None:
        """ Private method to allow removing all messages from the conversation INCLUDING the system message."""
        self.__messages = []
        self.__system_message_tokens = 0
        self.__user_tokens = 0
        self.__assistant_tokens = 0
        self.__total_tokens = 0
        self.__memory_user_tokens = 0
        self.__memory_assistant_tokens = 0
        self.__memory_total_tokens = 0
        self.__biggest_user_msg_tokens = 0          
        self.__biggest_assistant_msg_tokens = 0          

        return

    def new_topic(self) -> None:
        """ Draw a line under the conversation so far: append the AIC_TYPE_NEWTOPIC marker.

            From here on memory stops at this marker, so the model sees the system prompt plus only
            what follows it. Nothing is deleted: earlier messages stay in history, are still saved and
            are still shown by print().

            The marker has its OWN TYPE rather than being an AIC_TYPE_INTERNAL message recognised by
            its text. Text matching was fragile: any recorded note beginning with "/NEWTOPIC" looked
            like a marker without being one, and case differences could hide a real one. Now the only
            way to create a marker is to call this method.
        """
        self.add_message(ct.ROLE_INTERNAL, ct.AIC_COMMAND_NEWTOPIC, ct.AIC_TYPE_NEWTOPIC)
        return
    
    def add_comment(self, text:str) -> None:
        """ Record a note in the conversation: something that HAPPENED rather than something that was
            said. Stored as ROLE_INTERNAL + AIC_TYPE_INTERNAL, so it appears in the history and in the
            saved file, is never sent to a model, and costs no tokens.

            The application decides what is worth recording - a parameter change ("/MODEL:gpt-4o"), or
            any free text. The text is stored VERBATIM: this class does not parse it, whitelist it or
            change its case.

            (This used to be add_command(), which only stored strings beginning with one of six known
            prefixes and silently discarded everything else - so forgetting to register a new command
            in a list on the other side of the codebase made it vanish without a word. The class no
            longer needs that check: the one internal message it actually interprets is the topic
            marker, and new_topic() writes it with its own AIC_TYPE_NEWTOPIC.)
        """
        self.add_message(ct.ROLE_INTERNAL, text, ct.AIC_TYPE_INTERNAL)
        return


    def add_message(self, msg_role:str, msg_text:str, msg_type:str=ct.AIC_TYPE_TEXT, image_url:"str | None" = None, is_sticky = False, file_url:"str | None" = None, model:str = "", file_name:"str | None" = None,
                    tool_call_id:"str | None" = None, tool_name:"str | None" = None) -> None:
        """ You cannot add a system message after the first message has been added to the conversation.
            You can add as many user and assistant messages as you want.
            A system message will replace the one at the beginning of the conversation.
            Raise an exception for unsupported message types

            The (role, type) contract itself is NOT re-checked here: AIMessage enforces
            ct.AIC_ALLOWED_TYPES_BY_ROLE in its constructor, and duplicating the list of valid types in
            this method is exactly how it fell out of step with rom_const before.
        """
        #the prompt is always sticky, like the one installed by the constructor and change_system_message()
        is_still_sticky:bool = is_sticky or msg_role in [ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER]

        new_msg = AIMessage(msg_role, msg_text, msg_type, image_url, is_still_sticky, file_url, model, file_name, tool_call_id, tool_name)
        if msg_type in (ct.AIC_TYPE_IMAGE_URL, ct.AIC_TYPE_FILE):
            new_msg._set_attachment_rules(self.__image_rule, self.__file_rule)

        if msg_role in [ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER]:
            if len(self.__messages) >= 1:
                self.__messages[0] = new_msg
            else:
                self.__messages.append(new_msg)
        elif msg_role in [ct.ROLE_USER, ct.ROLE_ASSISTANT, ct.ROLE_TOOL, ct.ROLE_INTERNAL]:
            self.__messages.append(new_msg)

        self.recalculate_tokens()
        return
    
    @staticmethod
    def __may_enter_memory(message:AIMessage, add_reasoning:bool) -> bool:
        """ Can this message be part of memory at all?

            Internal messages never can: commands, warnings and the topic marker are things the
            application did, not conversation. Both role and type are checked - the constructor now
            refuses to pair an internal type with any other role, but a conversation saved before that
            rule existed can still hold one.

            Reasoning only when explicitly asked for. It is assistant output, but it records HOW an
            answer was reached rather than what was said, so it belongs to the record, not the dialogue.
        """
        result = True
        if message.get_role() == ct.ROLE_INTERNAL or message.get_type() in [ct.AIC_TYPE_INTERNAL, ct.AIC_TYPE_WARNING, ct.AIC_TYPE_NEWTOPIC]:
            result = False

        if message.get_type() == ct.AIC_TYPE_REASONING and not add_reasoning:
            result = False

        #agent notes are a record of what a pre-check / post-check agent replaced: never sent, no flag to change it
        if message.get_type() == ct.AIC_TYPE_AGENT:
            result = False

        return result


    def get_memory_messages(self, add_sticky:bool = True, add_reasoning:bool = False, strip_types:"set[str] | None" = None) -> list[AIMessage]:
        """
        Retrieve the list of messages that are part of the conversation memory.

        This method returns a subset of the conversation messages that fit within the memory limit (`__max_memory_messages`).
        It includes sticky messages and handles special cases, such as detecting a new topic.

        The function works as follows:
        - Iterates through the messages in reverse order (starting from the most recent).
        - Adds messages to the memory list until the memory limit is reached.
        - Includes sticky messages even if they exceed the memory limit.
        - Stops adding messages if an AIC_TYPE_NEWTOPIC marker is encountered.
        - Ensures the system message (first message in the conversation) is included if a new topic is found.
        - Takes in whole every tool call chain one of whose messages was selected (see get_tool_chains()), with
          the question it works on: memory may then hold more messages than the window.

        Internal messages (commands, warnings, the topic marker) are ALWAYS excluded: they are things the
        application did, never something to send. Reasoning messages are excluded too unless add_reasoning
        is True -- reasoning is assistant output, but it records HOW an answer was reached rather than what
        was said. Neither kind consumes a slot in the window when excluded, so hiding them makes room for
        more real conversation instead of wasting the budget.

        Args:
            add_sticky (bool): include sticky messages that fall outside the memory window. This EXPANDS
                the selection: it reaches outside the window and pulls messages back in.
            add_reasoning (bool): keep AIC_TYPE_REASONING messages. Unlike add_sticky this never expands
                the selection: it only stops excluding reasoning that is already inside the window, so a
                sticky reasoning message outside the window is still left out.
            strip_types (set[str] | None): the ct.AIC_TYPE_* values the CALLER knows the target model
                cannot accept. Only AIC_TYPE_IMAGE_URL and AIC_TYPE_FILE are meaningful -- they are the
                only types carrying an attachment. Matching messages are replaced by a text-only
                stand-in carrying their original text plus the placeholder from AIC_PLACEHOLDER_BY_TYPE;
                None or an empty set strips nothing, and any other value is never matched.
                Deciding what a model can accept is the caller's job: this class holds no model
                knowledge and never guesses. See AIModel.get_strip_types(), which builds the set from
                the model's own capability flags.

        Returns:
            list[AIMessage]: A list of `AIMessage` objects representing the conversation memory.

        Notes:
            - Sticky messages are always included in the memory, even if they exceed the memory limit.
            - If a "new topic" internal message is found, the system message is added to the memory.
            - Stripping NEVER alters stored history: substitutes are fresh objects, so the same
              conversation can be sent to a model with vision and one without, in any order.

        Example:
            memory_messages = conversation.get_memory_messages()
            for message in memory_messages:
                print(message.get_text())

            #target model is text only
            safe = conversation.get_memory_messages(strip_types={ct.AIC_TYPE_IMAGE_URL, ct.AIC_TYPE_FILE})

            #feed the model back its own reasoning
            with_thinking = conversation.get_memory_messages(add_reasoning=True)
        """
        temp_memory_list: list[AIMessage] = []
        new_topic_found: bool = False
        system_message_found = False

        for message in reversed(self.__messages):

            if message.get_type() == ct.AIC_TYPE_NEWTOPIC:
                new_topic_found = True
                break
            elif message.get_role() in [ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER]:
                system_message_found = True
                new_topic_found      = True
                temp_memory_list.append(message)
                break

            if len(temp_memory_list) < self.__max_memory_messages:
                #inside the window. Messages that may not enter memory are skipped WITHOUT using up a
                #window slot, so hiding them buys room for real conversation instead of wasting it
                if self.__may_enter_memory(message, add_reasoning):
                    temp_memory_list.append(message)
                continue
            else:
                #outside the window only STICKY messages are pulled back in, and never reasoning:
                #add_reasoning keeps reasoning already inside the window, it does not widen it
                if message.is_sticky() and add_sticky and self.__may_enter_memory(message, False):
                    temp_memory_list.append(message)
                continue
            
        if new_topic_found and not system_message_found:          #found a new topic (internal) message so we need to add system message
            temp_memory_list.append(self.__messages[0])

        temp_memory_list.reverse()
        temp_memory_list = self.__add_whole_tool_chains(temp_memory_list, add_reasoning)

        if strip_types:
            temp_memory_list = self.strip_message_types(temp_memory_list, strip_types)

        return temp_memory_list


    def __add_whole_tool_chains(self, memory:list[AIMessage], add_reasoning:bool) -> list[AIMessage]:
        """ `memory` with every tool call chain it touches taken in whole, in history order.

            A model refuses a tool result whose call is missing, and a call without its results; a
            window edge or a sticky message inside a chain would leave part of it out. So a chain with
            one message in memory is added whole (the window grows), each message under the usual
            rules of __may_enter_memory(), and with its question (__question_of_chain()): the tool
            messages of a few rounds fill the window, and a request without any user message is refused
            (Ollama: "no user query found in messages") or answered without knowing what was asked.
        """
        result: list[AIMessage] = memory
        chains: list[tuple[int, int]] = self.get_tool_chains()
        if chains:
            selected_ids: set[int] = {id(message) for message in memory}
            for first, last in chains:
                chain: list[AIMessage] = self.__messages[first:last + 1]
                chain_in_memory: bool = False
                for message in chain:
                    chain_in_memory = chain_in_memory or id(message) in selected_ids
                if chain_in_memory:
                    for message in chain:
                        if self.__may_enter_memory(message, add_reasoning):
                            selected_ids.add(id(message))
                    for message in self.__question_of_chain(first):
                        selected_ids.add(id(message))

            result = []
            for message in self.__messages:
                if id(message) in selected_ids:
                    result.append(message)
        return result


    def __question_of_chain(self, first:int) -> list[AIMessage]:
        """ The user messages the tool call chain starting at history index `first` works on: the ones just
            before it (an image and its question, several questions without an answer), back to the last
            answer or the start of the topic; at most the window size, the ones the first request of the
            turn sent. Notes and reasoning between them are passed over.
        """
        result: list[AIMessage] = []
        index: int = first - 1
        ended: bool = False
        while index > 0 and not ended and len(result) < self.__max_memory_messages:
            message: AIMessage = self.__messages[index]
            if message.get_type() == ct.AIC_TYPE_NEWTOPIC:
                ended = True
            elif self.__may_enter_memory(message, False):
                if message.get_role() == ct.ROLE_USER:
                    result.append(message)
                else:
                    ended = True
            index -= 1
        return result


    def get_tool_chains(self) -> list[tuple[int, int]]:
        """ The (first, last) history index of every tool call chain.

            A chain is the tool calls and results of one turn: between two user messages (or the
            system prompt, or a /NEWTOPIC), from the first tool message to the last one, every round
            of calls included with whatever lies between them (reasoning, a text the model wrote
            between two rounds, internal messages). The question before it and the answer after it
            are not part of it.

            A chain is one unit: memory holds all of it, with its question, or none
            (get_memory_messages()), and it is deleted whole (remove_tool_chain()) or not at all (remove_nth_message()).
        """
        chains: list[tuple[int, int]] = []
        first: int = -1
        last: int = -1
        for index, message in enumerate(self.__messages):
            if message.is_tool_message():
                if first < 0:
                    first = index
                last = index
            elif message.get_role() in [ct.ROLE_USER, ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER] or message.get_type() == ct.AIC_TYPE_NEWTOPIC:
                if first >= 0:
                    chains.append((first, last))
                first = -1
                last = -1
        if first >= 0:
            chains.append((first, last))
        return chains


    def get_tool_chain(self, nth:int) -> "tuple[int, int] | None":
        """ The (first, last) history index of the tool call chain holding message nth, None when it is in none """
        result: "tuple[int, int] | None" = None
        for first, last in self.get_tool_chains():
            if first <= nth <= last:
                result = (first, last)
        return result


    @staticmethod
    def strip_message_types(messages:list[AIMessage], strip_types:"set[str]") -> list[AIMessage]:
        """ Return a copy of `messages` in which every message whose type is in `strip_types` is
            replaced by a text-only stand-in. Messages of other types are passed through unchanged
            (same objects), so only the substitutes are new.

            Exposed as a static helper so a caller can apply the same stripping to a history payload
            or to a list it assembled itself.
        """
        stripped_list: list[AIMessage] = []

        for message in messages:
            if message.get_type() in strip_types:
                placeholder: str = ct.AIC_PLACEHOLDER_BY_TYPE.get(message.get_type(), ct.AIC_PLACEHOLDER_GENERIC)
                stripped_list.append(message.to_text_only_copy(placeholder))
            else:
                stripped_list.append(message)

        return stripped_list


    def count_memory_types(self, add_sticky:bool = True, add_reasoning:bool = False) -> dict[str, int]:
        """ Count the memory messages by content type, e.g. {"text": 4, "image_url": 2}.

            Lets a caller report "2 images omitted" BEFORE sending, instead of stripping silently.
            Counts what memory would actually contain, so internal messages never appear and
            reasoning appears only when asked for.
        """
        counts: dict[str, int] = {}

        for message in self.get_memory_messages(add_sticky=add_sticky, add_reasoning=add_reasoning):
            counts[message.get_type()] = counts.get(message.get_type(), 0) + 1

        return counts


    def get_history_messages(self, ignore_internals:bool = False) -> list[AIMessage]:
        """
        Retrieve the FULL conversation history (no memory limit, no sticky/new-topic logic).

        This is the human facing counterpart of get_memory_messages(): every message ever added to
        the conversation, in insertion order, starting with the system message at index 0.

        Args:
            ignore_internals (bool): If True, ROLE_INTERNAL messages (commands such as /MODEL, warnings
                and the /NEWTOPIC marker) are filtered out. Default is False, i.e. the history shows
                everything -- internal messages are part of the record of what happened.

        Reasoning messages are ALWAYS kept here whatever ignore_internals says: they carry ROLE_ASSISTANT
        and are a real part of the record. It is get_history_messages_for_ai() that drops them, because
        that view is a request payload rather than a record.

        Returns:
            list[AIMessage]: When ignore_internals is False the internal list is returned as-is
            (do not mutate it); when True a new filtered list is returned.
        """
        if not ignore_internals:
            return self.__messages

        return [message for message in self.__messages if message.get_role() != ct.ROLE_INTERNAL]


    @staticmethod
    def __to_ai_message_array(messages:list[AIMessage]) -> list[dict[str, Any]]:
        """ Single place where AIMessage objects turn into the plain role/content dicts an endpoint expects.
            Consecutive tool calls (the parallel calls of one model turn) become ONE assistant message: the
            API wants the results of every call right after the message holding the calls.
        """
        result: list[dict[str, Any]] = []
        for message in messages:
            payload: dict[str, Any] = message.get_message_payload()
            if "tool_calls" in payload and result and "tool_calls" in result[-1]:
                result[-1]["tool_calls"].extend(payload["tool_calls"])
            else:
                result.append(payload)
        return result


    def get_memory_messages_for_ai(self, add_sticky:bool = True, add_reasoning:bool = False, strip_types:"set[str] | None" = None) -> list[dict[str, Any]]:
        """ The conversation MEMORY as the messages array an AI endpoint expects:

                client.chat.completions.create(model=m, messages=conv.get_memory_messages_for_ai())

            Returns only the messages. Generation settings (model, temperature, top_p, max_tokens...)
            are deliberately NOT handled here: this class knows about conversations, not about how a
            given model has to be driven. The calling program assembles the request.

            Args:
                add_sticky: include sticky messages that fall outside the memory window.
                add_reasoning: keep AIC_TYPE_REASONING messages, which are excluded by default.
                strip_types: the ct.AIC_TYPE_* values the caller knows the target model cannot
                             accept. Only two are meaningful, because only these carry an
                             attachment that a text-only model chokes on:

                                 ct.AIC_TYPE_IMAGE_URL   an image
                                 ct.AIC_TYPE_FILE        a file attachment

                             Each matching message is replaced by a text-only stand-in holding its
                             original text plus the placeholder from ct.AIC_PLACEHOLDER_BY_TYPE.
                             None or an empty set strips nothing.

                             Any other value is simply never matched, so passing it is harmless but
                             pointless: AIC_TYPE_TEXT is what stripping produces, and the internal
                             types never reach memory in the first place.

                             The caller decides what to pass -- this class holds no model knowledge.
                             AIModel.get_strip_types() builds the set from a model's own capability
                             flags, and AIModel.get_messages_for_ai() passes it in for you.

            Internal messages are never included: memory is what the model may see.
        """
        return self.__to_ai_message_array(self.get_memory_messages(add_sticky=add_sticky,
                                                                   add_reasoning=add_reasoning,
                                                                   strip_types=strip_types))


    def get_history_messages_for_ai(self, add_reasoning:bool = False, strip_types:"set[str] | None" = None) -> list[dict[str, Any]]:
        """ The WHOLE conversation as the messages array an AI endpoint expects.

            Same contract as get_memory_messages_for_ai() but ignoring the memory window, so the
            entire conversation is sent. That defeats max_memory and grows without bound: prefer
            get_memory_messages_for_ai() unless you specifically need the full history.

            Internal messages (commands, warnings, topic markers) are always excluded: they are a
            record of what the application did, never something to send to a model. Reasoning is
            excluded too unless add_reasoning is True -- it carries ROLE_ASSISTANT, so the role filter
            alone would let it through.
        """
        history_messages:list[AIMessage] = [message for message in self.get_history_messages(ignore_internals=True)
                                            if self.__may_enter_memory(message, add_reasoning)]

        if strip_types:
            history_messages = self.strip_message_types(history_messages, strip_types)

        return self.__to_ai_message_array(history_messages)

    def get_messages(self)-> list[AIMessage]:
        return self.__messages

    def get_ith_message(self, i:int) -> AIMessage:
        """ Return the i-th message in the conversation. The system message is at index 0.
            Raise ValueError if the index is out of range.
        """
        length:int = len(self.__messages)
        if i < -length or i >= length:
            raise ValueError("Invalid message index: " + str(i))

        return self.__messages[i]

    def to_string(self, memory_only:bool = False, add_sticky:bool = True, ignore_internals:bool = False) -> str:
        """ The conversation as one human readable string.

            Args:
                memory_only: render the memory window instead of the whole history.
                add_sticky: with memory_only, include sticky messages from outside the window.
                ignore_internals: drop internal messages (commands, warnings, the topic marker).
                    Default False, i.e. the string shows everything, as it always has.
                    IGNORED when memory_only is True: memory never contains internal messages.
        """
        result:str = ""
        temp_memory_list:list[AIMessage] = []

        if memory_only:
            temp_memory_list = self.get_memory_messages(add_sticky=add_sticky)
        else:
            temp_memory_list = self.get_history_messages(ignore_internals=ignore_internals)

        for message in temp_memory_list:
            result = result + message.to_string() + "\n"
          
        return result

    def get_messages_copy(self) -> list[AIMessage]:
        """ Returns a copy of the list of messages in the conversation."""
        return self.__messages.copy()

    def count_non_sticky_messages(self) -> int:
        """ Count non sticky messages in the conversation.
        """
        count:int = 0
        for message in self.__messages:
            if not message.is_sticky():
                count += 1
        return count

    def count_sticky_messages(self) -> int:
        """ Count sticky messages in the conversation. 
        """
        count:int = 0
        for message in self.__messages:
            if message.is_sticky():
                count += 1
        return count

    def count_all_messages(self) -> int:
        """ Count all messages in the conversation. 
        """
        return len(self.__messages)

    def get_max_memory_messages(self) -> int:
        return self.__max_memory_messages

    def to_dict(self) -> dict[str, Any]:
        """ Serialise the conversation to plain data: a RECORD of what happened, using the same
            per-message shape save_conversation() writes. Internal messages are included.

            This is NOT something to send to a model - use get_memory_messages_for_ai() for that.
            (It used to return an AI request payload with hardcoded temperature/top_p/max_tokens,
            which made it an odd sibling of AIMessage.to_dict() and AIMessageContent.to_dict(), both
            of which serialise state, and left generation settings owned by a class that owns none.)

            NOTE: richer than the on-disk format - save_conversation() writes the 'messages' entries
            only, and load_conversation() never reads 'max_memory_messages' back. The window is
            reported here for inspection; restoring it is the caller's job, see from_file().
        """
        return {
            'max_memory_messages': self.__max_memory_messages,
            'messages': [message.to_dict() for message in self.__messages]
        }
    
    def set_max_memory_messages(self, max_memory:int) -> None:
        if max_memory <= 0:
            raise ValueError("Max memory must be > 0")
        self.__max_memory_messages = max_memory
        self.recalculate_tokens()
        return

    def remove_nth_message(self, nth:int) -> bool:
        """ Remove the nth message from the conversation.
            Return False if nth is out of range or zero, or if the message is part of a tool call chain:
            a chain is removed whole, with remove_tool_chain().
            SYSTEM_MESSAGE (history message 0) can NEVER be deleted.
        """
        result:bool = nth > 0 and nth < len(self.__messages) and self.get_tool_chain(nth) is None

        if result:
            self.__messages.pop(nth)
            self.recalculate_tokens()

        return result

    def remove_tool_chain(self, nth:int) -> int:
        """ Remove the whole tool call chain holding message nth (see get_tool_chains()).
            Return the number of messages removed: 0 when message nth is in no chain.
        """
        removed_count: int = 0
        chain: "tuple[int, int] | None" = self.get_tool_chain(nth)
        if chain is not None:
            first, last = chain
            del self.__messages[first:last + 1]
            removed_count = last - first + 1
            self.recalculate_tokens()
        return removed_count

    def remove_messages(self, remove_n_messages:int = 1, remove_sticky:bool = True) -> int:
        """ Remove the last n messages from the conversation.
            If remove_sticky is True, sticky messages will be removed as well.
            raise ValueError if you try to remove <0 messages.
            SYSTEM_MESSAGE (history message 0) can NEVER be deleted.
            Return the number of messages actually removed.
            The last n messages may start inside a tool call chain: the caller checks it with
            get_tool_chain() (the /delete command asks whether to delete the whole chain).
        """
        removed_count: int = 0
        if remove_n_messages < 0:
            raise ValueError("You cannot remove a negative number of messages")

        msgs_to_remove: int = min(remove_n_messages, len(self.__messages)-1)
        if msgs_to_remove > 0:

            if remove_sticky:
                self.__messages = self.__messages[:-msgs_to_remove]
                removed_count = msgs_to_remove
            else:
                removed_count = 0
                i = len(self.__messages) - 1
                while i > 0 and removed_count < remove_n_messages:
                    if not self.__messages[i].is_sticky():
                        self.__messages.pop(i)
                        removed_count += 1
                    i -= 1

        self.recalculate_tokens()
        return removed_count

    def remove_non_sticky_messages(self, remove_n_messages:int = 1) -> int:
        """ Remove the last n non-sticky messages from the conversation. 
            SYSTEM_MESSAGE is never removed.        
        """
        removed: int = self.remove_messages(remove_n_messages, False)
        return removed

    def restart(self) -> None:
        """ Remove all messages from the conversation except the system message.
            A conversation always has one, so this never empties the list.
        """
        if self.__messages:
            self.__messages = [self.__messages[0]]
        self.recalculate_tokens()
        return

    def set_attachment_rules(self, image_rule: str = DEFAULT_IMAGE_RULE, file_rule: str = DEFAULT_FILE_RULE) -> None:
        """ how the images and the files of the conversation are estimated: the rules of the model the conversation
            is sent to (romlib.aiconversation._attachments: "openai-patches 1.2", "claude 1568", "classes 300 1100 1600",
            "pages 3000", "none"...). ValueError for a rule that is not one: nothing changes. The estimates are
            computed again """
        parse_rule(image_rule, IMAGE_RULES)
        parse_rule(file_rule, FILE_RULES)
        self.__image_rule = image_rule
        self.__file_rule = file_rule
        self.__apply_attachment_rules()
        self.recalculate_tokens()

    def set_unreadable_types(self, unreadable_types: "set[str] | None" = None) -> None:
        """ the content types the model the conversation is sent to cannot read (AIC_TYPE_IMAGE_URL, AIC_TYPE_FILE):
            print() marks a message of those types in memory as not sent (a placeholder goes in its place,
            AIC_PLACEHOLDER_BY_TYPE). None = it reads them all. Only the printing: what is sent does not change """
        self.__unreadable_types = set(unreadable_types or ())

    def __apply_attachment_rules(self) -> None:
        for message in self.__messages:
            if message.get_type() in (ct.AIC_TYPE_IMAGE_URL, ct.AIC_TYPE_FILE):
                message._set_attachment_rules(self.__image_rule, self.__file_rule)

    def recalculate_tokens(self) -> None:
        self.__system_message_tokens = 0    #reset too: a conversation with no system message must
                                            #not keep reporting the previous one's cost
        self.__user_tokens = 0
        self.__assistant_tokens = 0
        self.__total_tokens = 0
        self.__memory_user_tokens = 0
        self.__memory_assistant_tokens = 0
        self.__memory_total_tokens = 0
        self.__biggest_user_msg_tokens = 0
        self.__biggest_assistant_msg_tokens = 0

        #history counters: every message in the conversation.
        #Reasoning is skipped explicitly: it carries ROLE_ASSISTANT, so without this it would be added
        #to the assistant and total counters. It is never sent as part of memory, so counting it would
        #inflate every displayed total with text no model ever receives.
        #Agent notes are skipped for the same reason: they carry ROLE_USER / ROLE_ASSISTANT but are never sent.
        for message in self.__messages:
            if message.get_type() in [ct.AIC_TYPE_REASONING, ct.AIC_TYPE_AGENT]:
                continue

            l_msg_tokens:int = message.get_estimated_tokens()

            if message.get_role() == ct.ROLE_USER:
                self.__user_tokens += l_msg_tokens
                self.__total_tokens += l_msg_tokens
                if l_msg_tokens > self.__biggest_user_msg_tokens:
                    self.__biggest_user_msg_tokens = l_msg_tokens

            elif message.get_role() == ct.ROLE_ASSISTANT:
                self.__assistant_tokens += l_msg_tokens
                self.__total_tokens += l_msg_tokens
                if l_msg_tokens > self.__biggest_assistant_msg_tokens:
                    self.__biggest_assistant_msg_tokens = l_msg_tokens

            elif message.get_role() in [ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER]:
                self.__system_message_tokens = l_msg_tokens
                self.__total_tokens += l_msg_tokens

            elif message.get_role() == ct.ROLE_TOOL:
                #a tool result is sent to the model like any message, but it is neither the user's nor the model's
                self.__total_tokens += l_msg_tokens

        #memory counters: exactly the messages get_memory_messages() will send to the AI.
        #Counting them here (instead of taking the last __max_memory_messages entries of
        #__messages) keeps the totals in sync with the payload when internal messages,
        #sticky messages outside the memory window or a /NEWTOPIC are in the conversation.
        for message in self.get_memory_messages(add_sticky=True):
            l_msg_tokens = message.get_estimated_tokens()
            self.__memory_total_tokens += l_msg_tokens

            if message.get_role() == ct.ROLE_USER:
                self.__memory_user_tokens += l_msg_tokens
            elif message.get_role() == ct.ROLE_ASSISTANT:
                self.__memory_assistant_tokens += l_msg_tokens
        return

    def get_system_prompt(self) -> str:
        result:str = ""
        if len(self.__messages) > 0:
            result = self.__messages[0].get_text()
        return result

    def get_messages_count(self, memory_only:bool=False, count_sticky:bool = False, count_internal:bool = True) -> int:
        """
        Return the number of messages in the conversation, including the system message.

        Args:
            memory_only (bool): If True, count only the messages in the memory window; otherwise count
                the whole history.
            count_sticky (bool): If True and memory_only is True, also count sticky messages that fall
                outside the memory window.
            count_internal (bool): If True (the default) internal messages -- recorded commands,
                warnings and the /NEWTOPIC marker -- are counted, as they always have been. Only
                meaningful when memory_only is False, since memory never contains them.

                CAREFUL: the history count doubles as the INDEX BOUND for /sticky and /delete, and
                those indices are positions in the full message list. Passing False here gives a
                number smaller than the highest valid index, so do not use it for bounds checking.

        Returns:
            int: The number of messages matching the requested view.
        """
        temp_message_list:list[AIMessage] = []
        result:int           = 0
        if memory_only:
            temp_message_list = self.get_memory_messages(add_sticky=count_sticky)
        else:
            temp_message_list = self.get_history_messages(ignore_internals=not count_internal)

        result = len(temp_message_list)

        return result

    def get_last_message_text(self) -> str:
        return self.__messages[-1].get_text()
    
    def set_last_message_stickiness(self, sticky:bool) -> None:
        self.__messages[-1].set_sticky(sticky)
        return
    
    def set_nth_message_stickiness(self, nth:int, sticky:bool) -> None:

        if (nth >= 1) and len(self.__messages) > nth:
            self.__messages[nth].set_sticky(sticky)   
        return


    def set_last_two_messages_stickiness(self, sticky:bool) -> None:
        current_len:int = len(self.__messages)
        if current_len >= 1:
            self.__messages[-1].set_sticky(sticky)
        if current_len >= 2:
            self.__messages[-2].set_sticky(sticky)
        return  
    

    def show_history(self)->int:
        """ Print everything that happened, internal commands included, with full headers. """
        return self.print(memory_only=False, add_sticky=True, add_internal=True, text_only=False)

    def show_memory(self)->int:
        """ Print only what a model would currently be shown, with full headers. """
        return self.print(memory_only=True, add_sticky=True, add_internal=False, text_only=False)

    def print(self, memory_only:bool = False, add_sticky:bool = True, add_internal:bool = False, text_only:bool = False) -> int:
        """
        Print the whole list of messages and return the number of elements actually printed.

        Args:
            memory_only (bool): If True, only print messages that are within the memory limit.
            add_sticky (bool): If True and memory_only is True, include sticky messages in the print (even if not in the memory limit).
            add_internal (bool): If True, print internal messages (recorded commands, warnings, the
                /NEWTOPIC marker). IGNORED when memory_only is True: memory never contains them.
            text_only (bool): If True, only print the text content of the messages without additional metadata.

        A message in memory of a type the model cannot read (set_unreadable_types()) gets a NOT SENT line.

        Returns:
            int: The number of messages actually printed.

        The method iterates through the list of messages and prints them based on the specified conditions.
        It uses ANSI escape codes to color the output based on the role of the message (user, assistant, system).
        If the message type is an image URL, it prints the URL differently based on its format.

        NOTE: this replaced the old print2(). The name was previously occupied by a do-nothing
        deprecation stub, which is why the real method had to be called print2.
        """

        my_add_internal:bool = add_internal
        if memory_only:
            my_add_internal = False
            temp_memory_list:list[AIMessage] = self.get_memory_messages(add_sticky=add_sticky)
        else:
            temp_memory_list = self.__messages

        RU_COLOR_YELLOW:str       = "\033[" + _COLOR_CODES["yellow"] + "m{}\033[00m"
        RU_COLOR_CYAN:str         = "\033[" + _COLOR_CODES["cyan"] + "m{}\033[00m"
        RU_COLOR_WHITE:str        = "\033[" + _COLOR_CODES["light_white"] + "m{}\033[00m"
        RU_COLOR_LIGHT_GREEN:str  = "\033[" + _COLOR_CODES["light_green"] + "m{}\033[00m"
        RU_COLOR_GRAY:str         = "\033[" + _COLOR_CODES["gray"] + "m{}\033[00m"
        RU_COLOR_ORANGE:str       = "\033[" + _COLOR_CODES["orange"] + "m{}\033[00m"
        

        history_indices = {id(message): index for index, message in enumerate(self.__messages)}
        not_sent_ids: set[int] = set()
        if self.__unreadable_types:
            for message in self.get_memory_messages(add_sticky=add_sticky):
                if message.get_type() in self.__unreadable_types:
                    not_sent_ids.add(id(message))
        printed_count:int = 0

        for message in temp_memory_list:
            
            current_role:str = message.get_role()
            if current_role == ct.ROLE_INTERNAL and not my_add_internal:
                continue

            THE_CONTENT_COLOR:str = RU_COLOR_WHITE

            if message.get_type() in [ct.AIC_TYPE_REASONING, ct.AIC_TYPE_AGENT]:
                THE_CONTENT_COLOR = RU_COLOR_GRAY
            elif current_role == ct.ROLE_USER:
                THE_CONTENT_COLOR = RU_COLOR_WHITE
            elif current_role == ct.ROLE_ASSISTANT:
                THE_CONTENT_COLOR = RU_COLOR_LIGHT_GREEN
            elif current_role in [ct.ROLE_SYSTEM, ct.ROLE_DEVELOPER]:
                THE_CONTENT_COLOR = RU_COLOR_YELLOW
            elif current_role == ct.ROLE_INTERNAL:
                THE_CONTENT_COLOR = RU_COLOR_ORANGE if message.get_type() == ct.AIC_TYPE_WARNING else RU_COLOR_GRAY
            else:
                THE_CONTENT_COLOR = RU_COLOR_WHITE

            # Preserve history indices even when memory or internal-message filters leave gaps.
            counter = history_indices[id(message)]
            text_content:str = message.get_text()
            if not text_only:
                model_str:str = f", model={message.get_model()}" if message.get_model() else ""
                tool_str:str = f", tool={message.get_tool_name()}, id={message.get_tool_call_id()}" if message.is_tool_message() else ""
                print(RU_COLOR_CYAN.format(f"{counter}. {message.get_role().upper()} (type={message.get_type()}, sticky={message.is_sticky()}{model_str}{tool_str}):"))
                if id(message) in not_sent_ids:
                    kind = "image" if message.get_type() == ct.AIC_TYPE_IMAGE_URL else "file"
                    print(RU_COLOR_ORANGE.format(f"NOT SENT: the model of this chat cannot read this {kind}, the requests "
                                                 "send a placeholder in its place"))
            else:
                print(RU_COLOR_CYAN.format(f"{message.get_role().upper()}:"), end="")

            print(THE_CONTENT_COLOR.format(f"{text_content}\n"))

            if message.get_type() == ct.AIC_TYPE_IMAGE_URL:
                image_url: str = message.get_url() or ""
                if image_url.startswith("data:image"):
                    print(THE_CONTENT_COLOR .format(f"{image_url[:30]}...{image_url[-30:]}"))
                else:
                    print(THE_CONTENT_COLOR .format(f"{image_url}"))
            elif message.get_type() == ct.AIC_TYPE_FILE:
                file_url: str = message.get_file_url() or ""
                if file_url.startswith("data:"):
                    print(THE_CONTENT_COLOR .format(f"{file_url[:30]}...{file_url[-30:]}"))
                else:
                    print(THE_CONTENT_COLOR .format(f"{file_url}"))
            printed_count += 1
            
        return printed_count


    def print_specific_message(self, index: int, text_only: bool = False) -> bool:
        """
        Print a specific message by index. Return False if the index-th message does not exist

        Args:
            index (int): The index of the message to print. Negative indices count from the end,
                as in get_ith_message(): -1 is the last message.
            text_only (bool): If True, only print the text content of the message without additional metadata.
        """
        result = False
        if -len(self.__messages) <= index < len(self.__messages):
            message = self.__messages[index]
            content_color = "light_white"  # Default to white
            if message.get_type() in [ct.AIC_TYPE_REASONING, ct.AIC_TYPE_AGENT]:
                content_color = "gray"
            elif message.get_role() == ct.ROLE_USER:
                content_color = "light_white"
            elif message.get_role() == ct.ROLE_ASSISTANT:
                content_color = "light_green"
            elif message.get_role() == ct.ROLE_SYSTEM:
                content_color = "light_yellow"

            if not text_only:
                tool_str:str = f", tool={message.get_tool_name()}, id={message.get_tool_call_id()}" if message.is_tool_message() else ""
                _print_color(f"{index} ------------------------------------------ {message.get_role().upper()} (type={message.get_type()}, sticky={message.is_sticky()}{tool_str}):", "light_cyan")
            _print_color(f"{message.get_text()}\n", content_color)

            if message.get_type() == ct.AIC_TYPE_IMAGE_URL:
                image_url: str = message.get_url() or ""
                if image_url.startswith("data:image"):
                    _print_color(f"{image_url[:30]}...{image_url[-30:]}", content_color)
                else:
                    _print_color(image_url, content_color)
            elif message.get_type() == ct.AIC_TYPE_FILE:
                file_url: str = message.get_file_url() or ""
                if file_url.startswith("data:"):
                    _print_color(f"{file_url[:30]}...{file_url[-30:]}", content_color)
                else:
                    _print_color(file_url, content_color)
            result = True
        else:
            _print_color(f"Invalid message index: {index}. Must be between {-len(self.__messages)} and {len(self.__messages) - 1}.", "yellow")
        return result


    def load_from_db(self, db_filename:str, chat_name:str)->None:
        """ Load the conversation from a SQLite database file.
        A read error, or a conversation not in the DB, raises and leaves the current conversation untouched.
        """
        my_db = None
        try:
            my_db = AIConversationDB(db_filename)
            rows = my_db.get_chat(chat_name)
        finally:
            if my_db:
                my_db.close()
        if not rows:
            raise ValueError(f"conversation '{chat_name}' is not in {db_filename}: nothing loaded")

        self.__restart_internal()

        i:int = 0
        migrated_count:int = 0
        for line in rows:
            try:
                # SELECT * column order (from conversations table):
                # line[0] = chat          (e.g. 'z_TEST - Agent Reply with Counter.hp')
                # line[1] = model         (e.g. 'gpt-o')
                # line[2] = msg_number    (e.g. 0)
                # line[3] = role          (e.g. 'system')
                # line[4] = msg_type      (e.g. 'text')
                # line[5] = content_text  (e.g. 'You are a test agent...')
                # line[6] = content_image_url (e.g. None)
                # line[7] = sticky        (e.g. 1)
                # line[8] = created_at    (e.g. '2024-11-27 22:22:35')
                # line[9] = content_file_name (e.g. 'report.pdf' - None for non file rows and older saves)
                # line[10] = tool_call_id  (e.g. 'call_1' - None for non tool rows and older saves)
                # line[11] = tool_name     (e.g. 'get_weather')
                # line[12] = usage         (JSON of AIMessage.get_usage() - None without one and for older saves)

                #add_message(self, msg_role:str, msg_text:str, msg_type:str=ct.AIC_TYPE_TEXT, image_url:str = None, is_sticky = False, file_url:str = None)
                l_msg_type = line[4]
                l_url      = line[6]
                l_model    = line[1]
                l_file_name = line[9] if len(line) > 9 else None
                l_tool_call_id = line[10] if len(line) > 10 else None
                l_tool_name    = line[11] if len(line) > 11 else None

                #same upgrade the file loader applies, so a conversation behaves identically whichever
                #store it came from. Without it an old internal+reasoning row would be refused by the
                #(role, type) contract, caught below, and silently dropped
                l_role, l_msg_type, was_migrated = self._migrate_legacy_message(line[3], l_msg_type, line[5])
                if was_migrated:
                    migrated_count += 1

                if l_msg_type == ct.AIC_TYPE_FILE:
                    self.add_message(l_role, line[5], l_msg_type, None, bool(line[7]), l_url, l_model, l_file_name)
                elif l_msg_type in [ct.AIC_TYPE_TOOL_CALL, ct.AIC_TYPE_TOOL_RESULT]:
                    self.add_message(l_role, line[5], l_msg_type, None, bool(line[7]), model=l_model,
                                     tool_call_id=l_tool_call_id, tool_name=l_tool_name)
                else:
                    self.add_message(l_role, line[5], l_msg_type, l_url, bool(line[7]), model=l_model)
                if len(line) > 12 and line[12]:
                    self.__messages[-1].set_usage(json.loads(line[12]))
                i+=1
            except ValueError as e:
                report(WARNING, logger, "CONV-004", f"Message {i} of the chat in the DB is unreadable: the chat is loaded "
                       f"without it ({e})", "Do not save over the chat file if you need that message: check the DB row")
                logger.debug("Wrong Line %s: %s", i, line)
                continue
            except Exception as e:
                raise e

        if migrated_count:
            logger.info("DB chat: %s message(s) upgraded from an older format", migrated_count)
            notify(INFO, f"{migrated_count} message(s) upgraded from an older format "
                   f"(reasoning moved to the assistant role, /NEWTOPIC given its own type). "
                   f"Save the conversation to keep the new format.")
        return

    def save_prompt_to_db(self, db_filename:str, chat_name:str, chat_model:str="", db:"AIPromptDB|None"=None)->None:
        """ Save only the prompt of a conversation to a SQLite database file.
            If an open `db` connection is supplied it is reused (and left open) so a caller
            can save many prompts over a single connection; otherwise one is opened and closed here.
        """
        my_db = db
        owns_db:bool = db is None
        try:
            if my_db is None:
                my_db = AIPromptDB(db_filename)
            # Insert a row of data

            the_role:str = self.__messages[0].get_role()

            if the_role == ct.ROLE_SYSTEM or the_role == ct.ROLE_DEVELOPER or the_role == ct.ROLE_ASSISTANT:
                my_db.insert_prompt(self.__messages[0].get_text(), chat_name, chat_model)
            else:
                report(ERROR, logger, "CONV-005", f"Prompt NOT saved to the DB: the first message is a {the_role} message, "
                       "not a system prompt", "Set a system prompt with /system, then save the prompt again")

        #the caller reports the error to the user
        except FileNotFoundError:
            logger.debug("Prompt NOT saved: DB file not found: %s", db_filename)
            raise

        except Exception as e:
            logger.debug("Prompt NOT saved to %s: %s", db_filename, e)
            raise

        finally:
            if owns_db and my_db:
                my_db.close()  # Ensure connection is closed
        return

    def save_to_db(self, db_filename:str, chat_name:str, chat_model:str="", db:"AIConversationDB|None"=None)->None:
        """ Save the conversation to a SQLite database file using batch operations.
            Ensure the WHOLE PATH exists. Folders in the db_filename will not be created!
            If an open `db` connection is supplied it is reused (and left open) so a caller
            can save many conversations over a single connection; otherwise one is opened and closed here.
        """
        my_db = db
        owns_db:bool = db is None
        try:
            if my_db is None:
                my_db = AIConversationDB(db_filename)

            # Build rows list for batch upsert
            rows = []
            for msg_no, message in enumerate(self.get_messages()):
                url = message.get_file_url() if message.get_type() == ct.AIC_TYPE_FILE else message.get_url()
                usage = message.get_usage()
                rows.append((msg_no, message.get_role(), message.get_type(), message.get_text(), url, message.is_sticky(), message.get_model(), message.get_file_name(),
                             message.get_tool_call_id(), message.get_tool_name(), json.dumps(usage) if usage else None))

            # Single-transaction batch: delete old + insert all new
            my_db.upsert_rows_batch(chat_name, chat_model, rows)

        #the caller reports the error to the user
        except FileNotFoundError:
            logger.debug("Chat NOT saved: DB file not found: %s", db_filename)
            raise

        except Exception as e:
            logger.debug("Chat NOT saved to %s: %s", db_filename, e)
            raise

        finally:
            if owns_db and my_db:
                my_db.close()

        return


    def delete_from_db(self, db_filename:str, chat_name:str)->None:
        """ Delete the conversation from a SQLite database file.
        """
        my_db = None
        try:
            my_db = AIConversationDB(db_filename)
            my_db.delete_chat(chat_name)
        finally:
            if my_db:
                my_db.close()
        return
    


if __name__ == '__main__':
    print("_conversation.py - not an executable module.")
