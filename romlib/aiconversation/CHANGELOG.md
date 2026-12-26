# romlib.aiconversation changelog

SemVer: MAJOR = a name of `__all__` removed or changed incompatibly, a vocabulary value changed, or a conversation file
/ DB that older versions cannot read; MINOR = something added; PATCH = a fix with the same interface. The interface is
`API.txt`.

## 1.4.1 (2026-12-21)
- Memory: a tool call chain is taken with the question it works on. The calls and results of a few rounds filled
  `max_memory` and pushed the question out: the request had no user message (Ollama: "no user query found in messages").

## 1.4.0 (2026-12-18)
- `AIConversation.set_unreadable_types(types)`: the content types the model of the chat cannot read (`image_url`,
  `file`); `print()` (`show_history()`, `show_memory()`) marks a message of those types in memory as not sent (a
  placeholder goes in its place). Only the printing: what is sent does not change.

## 1.3.0 (2026-11-04)
- Images and files estimated by the rules of the providers (`_attachments.py`): an image from its pixels (PNG, JPEG,
  GIF, WebP header) by `openai-patches F [SHORT]`, `openai-tiles B T`, `claude CAP`, `classes S M L`, `fixed N` or `none`; a
  file by `pages PER_PAGE` (a PDF: its pages; a text file: its text; another file: by size) or `none`. Before, an
  image was 1,024 tokens per 64 KB of file and a file 0.
- `AIConversation.set_attachment_rules(image_rule, file_rule)`: the rules of the model the conversation is sent to;
  `check_attachment_rule(text, kind)`; `DEFAULT_IMAGE_RULE` / `DEFAULT_FILE_RULE`.

## 1.2.0 (2026-11-04)
- `AIMessage.set_usage()` / `get_usage()`: the usage of the call that wrote an answer (`prompt`, `cached`, `response`,
  `reasoning` as reported, `estimated_prompt` the estimate made before the call). Saved as an optional `usage` key of
  the answer's line (older versions read the file and ignore it; they drop it when they save) and in the new nullable
  `usage` column of the conversations DB (added to an older DB when opened).
- `AIConversation.get_token_ratio(model)`: reported / estimated prompt of the last answer of that model with both
  and an estimate of at least 1,000 tokens (a short prompt is mostly the provider's fixed overhead), between 0.5 and
  3: the correction of the estimates for that model. None without one.

## 1.1.0 (2026-11-04)
- Standard library only: no other package of romlib, tiktoken optional (imported at the first count).
- `configure(reporter=..., token_counter=...)`: the program shows the messages of the package (every message is also
  logged, standard logging) and may count the tokens its own way.
- `count_tokens(text, model_name)`: the counter of the program, else tiktoken, else the UTF-8 length of the text
  (reported once, `CONV-006`).
- `DatabaseInUseError` is defined here (was in myLocalChat's `rom_exceptions`).
- Without a reporter nothing is printed but by `print()`.

## 1.0.0 (2026-11-04)
- First versioned release, taken out of myLocalChat: `AIConversation`, `AIMessage`, `AIMessageContent`,
  `set_save_listener` (was `AIConversation.py`), `AIConversationDB` (was `AIConversationDB.py`), `AIPromptDB` (was
  `AIPromptDB.py`), the vocabulary (`ROLE_*`, `AIC_TYPE_*`, `AIC_ALLOWED_TYPES_BY_ROLE`, placeholders, defaults; was in
  `rom_const.py`).
- The DB file is a required argument of `AIConversationDB` / `AIPromptDB`. `REBUILD_SCRIPT` (class attribute) is the
  program named in the message of a damaged DB.
- The SQLite helpers shared by the two DBs are in the private module `_sqlite`.
