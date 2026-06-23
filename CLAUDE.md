# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run the two pipelines (each reads config.properties by default)
python checkOpportunities.py            # MEDDPICC / 3WHYs opportunity assessment
python checkAccountPlan.py              # account-plan quality assessment
python checkOpportunities.py -p other.properties   # use an alternative config

# Lint (configs already suppress most style noise; F401 etc. ignored)
flake8 .
pylint <file>.py
```

There is **no test suite, no build step, and no `requirements`-lock**. `pip install -r requirements.txt` installs runtime deps. Each `AIModelAzure*.py` and most utility modules have an `if __name__ == "__main__"` self-test block, but the two `check*.py` entry points are **not guarded** — importing them runs the whole pipeline (see below).

## Running requires Azure OpenAI env vars

Nothing runs without the Azure OpenAI environment variables for the selected model(s). Each model class declares its own required vars via `get_required_variables()`; instantiating an unconfigured model **raises** in its constructor (there is no fallback). Variable groups follow the pattern `AZURE_GPT<N>_{KEY,EP,DEP,MODEL,VER}` (e.g. `AZURE_GPT4O_KEY`, `AZURE_GPT54_DEP`). See README for the full list. `config.properties` is gitignored; copy `config.properties.template` to create it.

## Architecture

Two parallel, near-identical pipelines (`checkOpportunities.py` ≈ 1300 lines, `checkAccountPlan.py`) share the same supporting infrastructure. Understanding one transfers to the other. The flow per item: parse Excel → build domain object → optionally call AI → post-process JSON → render PDF → append to summary CSV.

### Entry points run at import time
`checkOpportunities.py` / `checkAccountPlan.py` have **no `main()` and no `if __name__` guard**. The argument parsing, file parsing, and the big processing loop all execute at module top level. The `-p/--properties` flag calls `rc.reload_config()` and then **manually re-binds** the module-level `SOURCE_DIR`, `REPORT_DIR`, `USE_AI_*` etc. globals (config values captured at import are stale after reload — this re-bind is why). When adding a new config-derived global, remember to re-bind it in that argument-handling block too.

### Config: `rom_const.py`
All runtime config + every constant lives here. Config values are read from `config.properties` (via `configparser`) into module-level constants **at import**. `reload_config(path)` re-reads and re-assigns the `global`s — any new config constant must be added in **both** the top-level assignment block **and** inside `reload_config()`. `HEADER_MAPPING` (from the `[header_mapping]` section, case-preserving) remaps Salesforce Excel column names to the code-expected names via `remap_dataframe_headers()`; this is how column renames are absorbed without touching parse code.

### AI model abstraction: `AIModel.py` + `AIModelAzure*.py`
`AIModel` is an ABC. Each `AIModelAzure{4o,5,51,52,54,55}` subclass only overrides class-level capability flags (`_IS_CHAT_SUPPORTED`, `_IS_RESPONSE_SUPPORTED`, `_IS_REASONING_SUPPORTED`, token limits, prices) and its env-var list. The model in use is selected **by string name** in config (`USE_AI_MAIN_VERSION` for the main scorecard call, `USE_AI_METRIC_VERSION` for the Q&A metric ratings) and instantiated through `ai_model_factory.create_ai_model(name)` — a single name→class registry. **Adding a new model means adding one line to `_MODEL_REGISTRY` in `ai_model_factory.py`**; all three callers (both entry points + `manual_metrics`) pick it up automatically. An unknown name logs a warning and falls back to `AIModelAzure4o`.

`get_answer_from_messages()` is the single ~570-line method that drives all three OpenAI API styles (chat / completion / responses), picking the first the model supports. It handles retries with backoff, rate-limit header parsing, `finish_reason`, optional `output_format` (translated between chat-shaped `response_format` and the Responses API's `text.format`), and token accounting. To add structured output, pass `output_format` here — callers use the chat-shaped `{"type": "json_schema", "json_schema": {...}}` and the method reshapes it for the Responses API.

### Conversation model: `AIConversation.py`
Builds the message payload sent to the model. Two message concepts matter:
- **sticky** messages survive memory trimming;
- **internal** (`ROLE_INTERNAL`) messages are stored for logging/recap but **never sent to the AI** and never counted in tokens.

`get_conversation_python_memory_payload()` produces the list-of-dicts payload passed to `get_answer_from_messages()`. Conversations can be persisted to `.conv.txt` (JSONL) or SQLite (`AIConversationDB`).

### The multi-call MEDDPICC flow (the expensive, non-obvious part)
For each non-empty opportunity, the loop in `checkOpportunities.py` makes **~10 separate AI calls** before the main scorecard call: one recap + one per MEDDPICC component + 3WHYs, all defined in `manual_metrics.py`. Each produces a Yes/No Q&A rating, is **cached to a `ManualMetric-*.txt` file**, and is added to the conversation as a sticky message. Then one **main call** (currently strict `json_schema`, `system_prompt_v4_schema`) generates the scorecard, after which Q&A, original text, and a recomputed total score are embedded (`json_opportunity_utils.py`).

The metric model is selected by `USE_AI_METRIC_VERSION`: each entry point builds one `metric_ai_model` via the factory and passes it into every `manual_metrics.*` function. Those functions take an optional `ai_model` argument and fall back to `AIModelAzure4o()` only when called with none (e.g. their `__main__` self-tests).

### Idempotency / resumability
Runs are resumable by design: if the `TotalJson-<model>.json` for an item already exists it is loaded and the AI calls are skipped; the per-component `ManualMetric-*.txt` caches are reused too. To force reprocessing, delete the relevant output files. Empty opportunities (all MEDDPICC + 3WHYs blank) get a minimal `No-AI` JSON without any AI call.

### Temporary "JSON-format comparison" experiment
`checkOpportunities.py` contains clearly-marked experiment scaffolding (`_experiment_build_variant_outputs` and two variant blocks in the loop) that makes **extra billed AI calls** to compare prose vs `json_object` vs `json_schema` output. Variant 3 (strict schema) was adopted as the main flow; the experiment blocks are flagged for deletion. Don't mistake this for production logic.

### Reports & utilities
- `opportunity_report.py` (`MEDDPICCReport`) / `account_plan_report.py` render the PDFs with ReportLab from the `TotalJson` file; color thresholds come from `[thresholds]` config.
- `file_utils.py` — Excel reading/cleaning, header remapping, `get_qualified_filename()` (the `{Name}-{Code}-{kind}-{model}.{ext}` convention for every output).
- `json_utils.py` / `json_opportunity_utils.py` — JSON validation, fence stripping, `json-repair`-based fixing of malformed AI output, and score recomputation.
- `data_utils.py` — null/`nan`/`N/A` cleaning and empty-JSON generation.
- `rom_printing_utils.py` — colored console output (`printColor`) and `debugLog` (gated by debug constants in `rom_const.py`).
- `openai_answers_decoder2.py` (`oad`) — extracts answer text, token counts, reasoning summaries, and content-filter results from the raw API response across the three API styles.

## Platform notes
Primary dev/run environment is Windows. The "press Q to quit the loop" feature uses `msvcrt` and is Windows-only (silently no-ops elsewhere). Output PDFs are written under nested `geo/region/pod` folders derived from the opportunity's area-of-account fields.
