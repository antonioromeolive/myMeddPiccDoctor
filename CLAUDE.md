# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# The window: choose the Excel files, start one of the two pipelines
python myMeddPiccDoctor.py

# Run the two pipelines (settings: config.properties of the home folder)
python checkOpportunities.py            # MEDDPICC / 3WHYs opportunity assessment
python checkAccountPlan.py              # account-plan quality assessment
python checkOpportunities.py -p other.properties   # use an alternative config
python checkOpportunities.py --home <folder>       # another home folder (it must exist)
python checkOpportunities.py --main-provider ollama --main-model qwen3.5:4b   # other models (also --metric-*, --*-reasoning)
python checkOpportunities.py --list-models         # the models that can be used now

# Tests: offline, the AI is replaced, temporary home folders
python -m unittest discover -s tests

# Build (needs requirements_build.txt); it also DEPLOYS to MY_VSCODE_ZIP_DIR and MY_VSCODE_INSTALL_DIR
python build_dist.py
python build_dist.py --no-deploy        # only dist/: the folder and the zip to give to others

# Update the copy of romlib from ../myLocalChat (committed files only)
python update_romlib.py

# Lint (configs already suppress most style noise; F401 etc. ignored)
flake8 .
pylint <file>.py
```

`requirements.txt` is pinned. The two `check*.py` entry points are **not guarded**: importing them runs the whole pipeline (see below).

## Versioning, build and installation

The same mechanism as the other local projects (myLocalChat, myCalibreTools). When it changes there, bring it here; never invent another one.

- **Version**: `version.txt` (`major.minor.<commits>`), and the `File` / `Version` / `Last modified` header lines of the committed `.py` files, are written by `.githooks/pre-commit`. Never edit them by hand (only `major.minor`). Every new `.py` file starts with the standard header (copy it from another file). `app_home.program_version()` is the only reader: no version constant in the code.
- **Hook**: `core.hooksPath` of the clone, `.githooks` or the owner's private guard, which refuses protected files (`.gitignore`, `.githooks/`, `.vscode/`) and private-looking ones, then runs `.githooks/pre-commit`. When it refuses, check the change and report it to the user before using its `ALLOW_...` variable. Never `--no-verify`.
- **Order**: tests, commit, then `python build_dist.py`: a build of uncommitted code would carry the number of another version. It makes the zip, copies it to `MY_VSCODE_ZIP_DIR/myMeddPiccDoctor` and installs it in `MY_VSCODE_INSTALL_DIR/myMeddPiccDoctor`. `--no-deploy` only for a trial.
- **`vscode_deploy.py`** is a copy, the same file in every project: change it there, then copy it here (now the one of myCalibreTools, the newest).
- **`dist_files/`**: what the user of the zip gets beside the programs, as in myCalibreTools.

## Home folder and environment variables

Everything the programs read or write is in the home folder: `--home`, else `MYMEDDPICCDOCTOR_HOME`, else `~/.myMeddPiccDoctor` (`app_home.py`). It holds `myMeddPiccDoctor.env`, `config.properties`, `models/*.models.ini`, `sources/`, `reports/` and `logs/`. Entry points call `app_home.start()` **before** importing `rom_const`, which reads the settings at import.

A value written in `myMeddPiccDoctor.env` wins over the system one; an empty line uses the system one. The default models need `AZURE_FOUNDRY_EP` and `AZURE_FOUNDRY_KEY`. See the README for the other providers. The mechanism is the one of myLocalChat (`load_env_file()`, `env_source()`). Never print the value of these variables: `env_report()` (`--env`, About… of the window) says only where each one comes from. Before a commit check that no key, endpoint or personal data is in it.

## Architecture

Two parallel, near-identical pipelines (`checkOpportunities.py` ≈ 1300 lines, `checkAccountPlan.py`) share the same supporting infrastructure. Understanding one transfers to the other. The flow per item: parse Excel → build domain object → optionally call AI → post-process JSON → render PDF → append to summary CSV.

### The window: `myMeddPiccDoctor.py` and `source_files.py`
The window (PySide6) never imports a pipeline: it starts it as a separate process with `-p <home>/last_run.properties` (a copy of `config.properties` with the files chosen) and `--stop-file`. It follows the run by reading the printed lines `Opportunity n/m:`, `Processing Account n/m:`, `This run exchanged ... About USD` and `(AI-processed: ...)`: when you change one of them, change the regular expressions of the window too. The two models chosen in it are written in `last_run.properties` too.

`ai_models_gui.py` has the lists of the models (`ModelChoice`) and the dialog **Providers and models…** (`ProvidersDialog`), the counterpart of Settings > Providers of myLocalChat, but here each change is written at once with the functions of `romlib.aimodel`. Whatever may ask an Ollama server runs in `Behind`, never in the thread of the window. It shows no value of a variable, not even of an endpoint.

`source_files.py` lists the columns each `parse_*()` function reads; `tests/test_gui.py` fails when the two differ.

### Entry points run at import time
`checkOpportunities.py` / `checkAccountPlan.py` have **no `main()` and no `if __name__` guard**. The argument parsing, file parsing, and the big processing loop all execute at module top level. The `-p/--properties` flag calls `rc.reload_config()` and then **manually re-binds** the module-level `SOURCE_DIR`, `REPORT_DIR` etc. globals (config values captured at import are stale after reload — this re-bind is why). When adding a new config-derived global, remember to re-bind it in that argument-handling block too.

### Config: `rom_const.py`
All runtime config + every constant lives here. Config values are read from `config.properties` (via `configparser`) into module-level constants **at import**. `reload_config(path)` re-reads and re-assigns the `global`s — any new config constant must be added in **both** the top-level assignment block **and** inside `reload_config()`. `HEADER_MAPPING` (from the `[header_mapping]` section, case-preserving) remaps Salesforce Excel column names to the code-expected names via `remap_dataframe_headers()`; this is how column renames are absorbed without touching parse code.

### AI library: `romlib/` (a copy) and `ai_access.py`
`romlib/` holds the packages `aimodel`, `aiconversation` and `ini` of the myLocalChat project. **Never edit it here**: change it in myLocalChat, commit there, then run `update_romlib.py`. `romlib/SOURCE.txt` records the commit copied.

`ai_access.py` is the only place where the programs create and call models:
- `create_model(section, use, response_tokens)` reads `AI_MAIN_*` / `AI_METRIC_*` (`PROVIDER`, `MODEL`, `REASONING`) of the section and raises `AIConfigurationError` when the model cannot be used. There is no fallback model. The options `--main-*` / `--metric-*` (`rom_const.AI_OPTIONS`) win over the properties file, also after `reload_config()`.
- `usable_models()`, `read_provider()` and `test_model()` serve the window and `--list-models`; with Ollama on they ask its server.
- `ask(model, conversation, output_format)` makes the main call and returns `""` without an answer.
- `ask_metric(section, system_prompt, text)` makes a metric call and raises `AIAnswerError` without an answer, so that a failure is never cached as an answer.

Models are defined in `models/<provider>.models.ini` of the home folder, not in code: a new model is a new section with `enabled = true`.

### Conversations: `romlib.aiconversation`
**Sticky** messages survive memory trimming. **Internal** ones (`ROLE_INTERNAL`) are saved in the `.conv.txt` file (JSONL) but never sent to the AI.

### The multi-call MEDDPICC flow (the expensive, non-obvious part)
For each non-empty opportunity, the loop in `checkOpportunities.py` makes **~10 separate AI calls** before the main scorecard call: one recap + one per MEDDPICC component + 3WHYs, all defined in `manual_metrics.py`. Each produces a Yes/No Q&A rating, is **cached to a `ManualMetric-*.txt` file**, and is added to the conversation as a sticky message. Then one **main call** (currently strict `json_schema`, `system_prompt_v4_schema`) generates the scorecard, after which Q&A, original text, and a recomputed total score are embedded (`json_opportunity_utils.py`).

The metric model is `AI_METRIC_*`; the functions of `manual_metrics.py` call `ai_access.ask_metric()`. When a metric fails, the main call is not made and the item goes to the errors CSV.

`checkAccountPlan.py` works in the same way (5 metric calls, not cached) and asks for `ACCOUNT_PLAN_SCORECARD_SCHEMA`. The `rating` values of that schema must keep the casing of the style names of `account_plan_report.py` (`RatingPoor`...).

### Idempotency / resumability
Runs are resumable by design: if the `TotalJson-<model>.json` for an item already exists it is loaded and the AI calls are skipped; the per-component `ManualMetric-*.txt` caches are reused too. To force reprocessing, delete the relevant output files. Empty opportunities (all MEDDPICC + 3WHYs blank) get a minimal `No-AI` JSON without any AI call.

### Temporary "JSON-format comparison" experiment
`checkOpportunities.py` contains clearly-marked experiment scaffolding (`_experiment_build_variant_outputs` and two variant blocks in the loop) that, when enabled, makes **extra billed AI calls** (now disabled by a triple-quoted string) to compare prose vs `json_object` vs `json_schema` output. Variant 3 (strict schema) was adopted as the main flow; the experiment blocks are flagged for deletion. Don't mistake this for production logic.

### Reports & utilities
- `opportunity_report.py` (`MEDDPICCReport`) / `account_plan_report.py` render the PDFs with ReportLab from the `TotalJson` file; color thresholds come from `[thresholds]` config.
- `file_utils.py` — Excel reading/cleaning, header remapping, `get_qualified_filename()` (the `{Name}-{Code}-{kind}-{model}.{ext}` convention for every output).
- `json_utils.py` / `json_opportunity_utils.py` — JSON validation, fence stripping, `json-repair`-based fixing of malformed AI output, and score recomputation.
- `data_utils.py` — null/`nan`/`N/A` cleaning and empty-JSON generation.
- `rom_printing_utils.py` — colored console output (`printColor`) and `debugLog` (written to the log file of the home folder with `MYMEDDPICCDOCTOR_LOG_LEVEL=debug`).

## Platform notes
Primary dev/run environment is Windows. The "press Q to quit the loop" feature uses `msvcrt` and is Windows-only (silently no-ops elsewhere). Output PDFs are written under nested `geo/region/pod` folders derived from the opportunity's area-of-account fields.
