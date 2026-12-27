# myMeddPiccDoctor

AI-powered quality assessment tools for sales account plans and opportunities. These programs analyze Salesforce data exports (Excel), evaluate them against proven sales methodologies, and generate detailed PDF reports with scorecards and recommendations.

- **myMeddPiccDoctor** is the window: choose the analysis, the Excel files and the AI models, start, follow the progress
- **checkAccountPlan** evaluates account plans across 5 quality criteria (alignment, clarity, measurability, solution fit, completeness)
- **checkOpportunities** evaluates opportunities against the MEDDPICC framework, 3WHYs, and close plan execution

The two analyses use AI models (Azure OpenAI by default) to perform the evaluation and produce professional PDF reports and CSV summaries.

## Table of Contents

- [Requirements](#requirements)
- [Installation](#installation)
- [Home Folder](#home-folder)
- [Environment Variables](#environment-variables)
- [Configuration](#configuration)
- [The Window](#the-window)
- [checkAccountPlan](#checkaccountplan)
  - [Input Files](#account-plan-input-files)
  - [Output Files](#account-plan-output-files)
  - [Scoring](#account-plan-scoring)
- [checkOpportunities](#checkopportunities)
  - [Input Files](#opportunity-input-files)
  - [Output Files](#opportunity-output-files)
  - [Scoring](#opportunity-scoring)
- [Processing Flow](#processing-flow)
- [Project Structure](#project-structure)
- [Development](#development)
- [License](#license)

---

## Requirements

- Python 3.12+
- Access to at least one AI provider: Azure AI Foundry (default), Claude on Azure, Anthropic, OpenAI or Ollama

**Platform support:** Windows, macOS, and Linux. On Windows, pressing `Q` during the main processing loop will gracefully stop execution. On macOS/Linux this feature is unavailable (the key press is simply ignored) but all other functionality works identically.

**Python dependencies** (`requirements.txt`, pinned versions): the AI clients used by `romlib`, `pandas` and `openpyxl` (Excel files), `reportlab` (PDF reports), `tiktoken` (token counting), `json-repair` (repair of malformed JSON answers), `keyboard` (the `Q` key), `pyside6-essentials` (the window).

## Installation

**On Windows without Python:** unzip `myMeddPiccDoctor-<version>-windows-x64.zip` and follow its `READ ME FIRST.txt`. The steps below are only for running the programs from their source.

### 1. Install Python

This project requires **Python 3.12 or later**.

**Check if Python is already installed:**

```bash
python --version
```

If not installed or the version is below 3.12, follow the instructions for your platform:

**Windows:**

1. Download the latest Python installer from [python.org/downloads](https://www.python.org/downloads/)
2. Run the installer and **check "Add python.exe to PATH"** before clicking Install
3. Verify: open a new terminal and run `python --version`

Alternatively, install via `winget`:

```powershell
winget install Python.Python.3.12
```

**macOS:**

```bash
brew install python@3.12
```

**Linux (Debian/Ubuntu):**

```bash
sudo apt update && sudo apt install python3 python3-pip python3-venv
```

### 2. Clone and set up the project

```bash
# Clone the repository
git clone <repository-url>
cd myMeddPiccDoctor

# Create a virtual environment (recommended)
python -m venv venv

# Activate the virtual environment
# On Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# On Windows (cmd):
venv\Scripts\activate.bat
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# First start: creates the home folder with its settings, models and sample files
python myMeddPiccDoctor.py
```

> **Tip:** Always activate the virtual environment before running the programs. Your terminal prompt will show `(venv)` when it is active.

## Home Folder

The programs read their settings and write everything in one folder, created at the first start:

| Path | Content |
|------|---------|
| `myMeddPiccDoctor.env` | Environment variables (keys and endpoints) |
| `config.properties` | Settings, copied from `config.properties.template` |
| `models/*.models.ini` | The AI models of each provider |
| `sources/opportunities`, `sources/accountplans` | Excel files to read (they start with the `TEST_*.xlsx` samples) |
| `reports/opportunities`, `reports/accountplans` | Everything produced: PDF, JSON, CSV, conversations |
| `logs/myMeddPiccDoctor.log` | Log file |
| `last_run.properties`, `window.ini` | Written by the window: the settings of its last run, the files and models chosen |

The folder is the one of `--home <folder>`, else the `MYMEDDPICCDOCTOR_HOME` system variable, else `~/.myMeddPiccDoctor`. Only the default folder is created when missing: a folder you choose must already exist.

## Environment Variables

Set them in the system or in `myMeddPiccDoctor.env` in the home folder. In that file:

| Line | Meaning |
|------|---------|
| `NAME=value` | This value is used, even when the system has another one |
| `NAME=$OTHER` | The value of the variable `OTHER` |
| `NAME=` | The value of the system |

You only need the variables of the provider you use:

| Variables | Provider (file in `models/`) |
|-----------|------------------------------|
| `AZURE_FOUNDRY_EP`, `AZURE_FOUNDRY_KEY` | Azure OpenAI / Azure AI Foundry (`azure.models.ini`), the default |
| `AZURE_CLAUDE_EP`, `AZURE_CLAUDE_KEY` (also `AZURE_CLAUDE45_*`, `AZURE_CLAUDE46_*`) | Claude on Azure AI Foundry (`claude-azure.models.ini`) |
| `ANTHROPIC_API_KEY` | Anthropic (`claude.models.ini`) |
| `OPENAI_API_KEY` | OpenAI (`openai.models.ini`) |
| `OLLAMA_API_BASE`, `OLLAMA_API_KEY`, `OLLAMA_FALLBACK_API_BASE` | Ollama (`ollama.models.ini`) |

`MYMEDDPICCDOCTOR_LOG_LEVEL` sets the level of the log file: `none`, `debug`, `info` (default), `warning`, `error`. With `debug` the log also holds the texts sent to the AI and its answers.

To see which ones are set and where from (`set (myMeddPiccDoctor.env)`, `set (system)` or `N/A`), never their values: **About…** in the window, or `python checkOpportunities.py --env`.

The `AZURE_GPT4O_*`, `AZURE_GPT5*_*` variables of the previous versions are no longer read.

---

## Configuration

Edit `config.properties` in the home folder. Relative folders are relative to the home folder.

### Configuration File Structure

```ini
[opportunities]
# Directory containing the source opportunity Excel files
OPPORTUNITIES_SOURCE_DIR = sources/opportunities
# Directory where opportunity reports are generated
OPPORTUNITIES_REPORT_DIR = reports/opportunities
# Main Salesforce opportunity export file
OPPORTUNITIES_EXCEL_FILE = my_opportunities.xlsx
# Close Plan Events export file
OPPORTUNITIES_CLOSE_PLANS = my_close_plans.xlsx
# Opportunity-to-Account mapping export file
SOURCE_OPPORTUNITY_ACCOUNTS = my_opp_to_account_mapping.xlsx
# Output CSV with parsed opportunity list
PARSED_OPPORTUNITY_CSV_DUMP = OpportunityParsedList.csv
# Output CSV with metrics appended
LISTWITHMETRICFILENAME = OpportunityListWithMetrics.csv
# Output CSV for opportunities with AI processing errors
OPPORTUNITIES_WITHAIERRORS = OpportunitiesWithAIERRORS.csv

# AI model for the main assessment
AI_MAIN_PROVIDER = azure
AI_MAIN_MODEL = gpt-6.2-sol
AI_MAIN_REASONING = high
# AI model for the individual metric ratings
AI_METRIC_PROVIDER = azure
AI_METRIC_MODEL = gpt-6-luna
AI_METRIC_REASONING = low

[accountplan]
# Directory containing the source account plan Excel files
ACCOUNT_PLAN_SOURCE_DIR = sources/accountplans
# Directory where account plan reports are generated
ACCOUNT_PLAN_REPORT_DIR = reports/accountplans
# Strategic Priorities export file
SOURCE_STRATEGIC_PRIORITIES = my_strategic_priorities.xlsx
# Relationship Map export file
SOURCE_RELATIONSHIP_MAP = my_relationship_map.xlsx
# Actions export file
SOURCE_ACTIONS = my_actions.xlsx
# Initiatives export file
SOURCE_INITIATIVES = my_initiatives.xlsx
# Partners export file
SOURCE_PARTNERS = my_partners.xlsx
# Use Cases export file
SOURCE_USE_CASES = my_use_cases.xlsx
# Output CSV with parsed account list
PARSED_ACCOUNT_CSV_DUMP = AccountList.csv
# Output CSV with metrics appended
ACCOUNTLISTWITHMETRICFILENAME = AccountListWithMetrics.csv
# Output CSV for accounts with AI processing errors
ACCOUNT_WITHAIERRORS_FILEPATH = AccountWithAIERRORS.csv

# AI model for the main assessment
AI_MAIN_PROVIDER = azure
AI_MAIN_MODEL = gpt-6.2-sol
AI_MAIN_REASONING = high
# AI model for the individual metric ratings
AI_METRIC_PROVIDER = azure
AI_METRIC_MODEL = gpt-6-luna
AI_METRIC_REASONING = low

[thresholds]
# Score color thresholds (percentage). >= HIGH → green, >= MID → orange, below → red
SCORE_THRESHOLD_HIGH = 70
SCORE_THRESHOLD_MID = 40

[branding]
# Logo files displayed in PDF reports
LOGO1 = elecar_logo.png
LOGO2 = elecar_presales_logo.png
```

### AI Models

Each section (`[opportunities]`, `[accountplan]`) chooses two models: `AI_MAIN_*` for the main assessment (the large call) and `AI_METRIC_*` for the individual Yes/No metric questions.

| Setting | Description |
|---------|-------------|
| `AI_MAIN_PROVIDER`, `AI_METRIC_PROVIDER` | The provider: the name of a `models/<provider>.models.ini` file |
| `AI_MAIN_MODEL`, `AI_METRIC_MODEL` | A model of that file, which must have `enabled = true` |
| `AI_MAIN_REASONING`, `AI_METRIC_REASONING` | Reasoning effort: `none`, `low`, `medium`, `high`, `xhigh`, `max` (the ones the model accepts) |

Defaults of both programs: `gpt-6.2-sol` with `high` and `gpt-6-luna` with `low`, both of `azure`.

The `USE_AI_MAIN_VERSION` and `USE_AI_METRIC_VERSION` settings of the previous versions mean nothing now: replace them with the `AI_*` ones.

They can be chosen in three places; the first one that gives a model wins:

1. **Command line**, for one run: `--main-provider`, `--main-model`, `--main-reasoning`, `--metric-provider`, `--metric-model`, `--metric-reasoning`. Each one replaces only its own setting: a model of another provider needs both `--main-provider` and `--main-model`.
2. **The window**: the lists of **AI models**, remembered for each analysis.
3. **`config.properties`**: the settings above.

```bash
python checkOpportunities.py --list-models
python checkOpportunities.py --main-provider claude --main-model <model> --metric-provider ollama --metric-model qwen3.5:4b --metric-reasoning none
```

#### Ollama

1. Turn the provider on: **Providers and models…** in the window, `ollama`, **Use this provider** (or `enabled = true` in `[provider]` of `models/ollama.models.ini`). It is off at first: its server is never asked.
2. The models installed on the server are found by themselves. The server is `OLLAMA_API_BASE`, or `http://localhost:11434` without it.

With a local model the data stays on your computer and costs nothing. A model whose name ends with `cloud` runs on ollama.com: your data goes there, and it may be billed. The context of a local model is at most 32,768 tokens: a yellow line in the output tells when an item is too large for it.

#### Adding a new model

In the window: **Providers and models…**, choose the provider, **Add model…**, then **Test**. Or by hand:

1. In the home folder, open `models/<provider>.models.ini` and add a section for the model: copy the TEMPLATE at the end of the file. A section lists only what differs from `[defaults]`.
2. Set `enabled = true` in the section. No code to write.
3. Set the variables of the provider, if they are new (see [Environment Variables](#environment-variables)).
4. Choose the model with `AI_MAIN_MODEL` and/or `AI_METRIC_MODEL` in `config.properties`.

The model must accept a strict JSON schema (`structured_output = true`) to be used for the main assessment.

> **Note:** scores depend on the model. Do not compare totals produced by different models: the model name is part of the report file names.

### Score Color Thresholds

The `[thresholds]` section controls the percentage breakpoints used to color-code scores in PDF report charts (gauges, score bars, status flags). Both `checkOpportunities` and `checkAccountPlan` share the same thresholds.

| Setting | Default | Description |
|---------|---------|-------------|
| `SCORE_THRESHOLD_HIGH` | `70` | Scores at or above this percentage are shown in **green** |
| `SCORE_THRESHOLD_MID` | `40` | Scores at or above this percentage (but below HIGH) are shown in **orange** |

Scores below `SCORE_THRESHOLD_MID` are shown in **red**.

---

## The Window

```bash
python myMeddPiccDoctor.py [--home <folder>]
```

1. Choose **Opportunities** or **Account plans**: the window lists the Excel files that analysis needs (3 or 6), with the ones of `config.properties` or your last choice.
2. Choose the files with **Browse…**. Each one is checked at once: file not found, missing columns, no rows. The names of `[header_mapping]` are used.
3. Choose the two **AI models**, each with its provider and reasoning effort: the one of the assessment and the one of the Yes/No questions. Only the models that can be used now are listed; **Refresh** looks for them again, for example after starting Ollama.
4. Choose the **reports folder**. An item that already has a result of the same assessment model there is not analysed again, even when its data or the model of the questions has changed: to analyse from the start, choose a new folder. For opportunities, the answers to the Yes/No questions saved there are used again also with another assessment model.
5. **Start** checks the files again, then runs the analysis. Nothing is sent to the AI while a file has a problem.
6. **Stop** ends after the item in progress; **Stop now** ends at once and loses its answers.

**Providers and models…** manages the providers (Azure, Claude, OpenAI, Ollama and the ones you add) and the files of the `models` folder: turn a provider or a model on or off, add or remove one, change the defaults of its models, test a model with one short request. Every change is written at once. Keys and endpoints are given as the name of a variable (`$NAME`), never as a value.

The window takes the same `--main-*` and `--metric-*` options as the programs: they choose its models for that start only.

`config.properties` is never changed: the filters and everything else are read from it. **Defaults** goes back to its files and models. The settings of the last run are in `last_run.properties` of the home folder: `python checkOpportunities.py -p last_run.properties` repeats it without the window.

---

## checkAccountPlan

Evaluates the quality and completeness of customer account plans by analyzing strategic priorities, initiatives, actions, partners, use cases, and relationship maps.

### Usage

```bash
# Run with config.properties of the home folder
python checkAccountPlan.py

# Run with an alternative configuration file
python checkAccountPlan.py -p /path/to/my_config.properties
```

### Parameters

| Parameter | Short | Required | Description |
|-----------|-------|----------|-------------|
| `--home` | | No | The home folder (see [Home Folder](#home-folder)) |
| `--properties` | `-p` | No | An alternative properties file, looked for in the current folder, then in the home folder (default: `config.properties` of the home folder) |
| `--stop-file` | | No | Stop before the next item when this file exists (used by the window) |
| `--env` | | No | Show where each environment variable comes from, never its value, and do nothing else |
| `--main-provider`, `--main-model`, `--main-reasoning` | | No | The model of the main assessment, instead of `AI_MAIN_*` (see [AI Models](#ai-models)) |
| `--metric-provider`, `--metric-model`, `--metric-reasoning` | | No | The model of the Yes/No questions, instead of `AI_METRIC_*` |
| `--list-models` | | No | List the models that can be used now with their reasoning efforts, and do nothing else |
| `--help` | `-h` | No | Show help message |

### Account Plan Input Files

All input files are Excel (`.xlsx`) exports from Salesforce, located in the directory specified by `ACCOUNT_PLAN_SOURCE_DIR`.

#### Strategic Priorities (`SOURCE_STRATEGIC_PRIORITIES`)

| Column | Description |
|--------|-------------|
| Account | Account name |
| Account Code | Unique account identifier |
| Priority Name | Name of the strategic priority |
| Description | Detailed description |
| Rank | Priority ranking |
| Vendor Help | How the vendor can help |
| Linked Initiatives | Comma-separated linked initiative names |
| Customer Owner | Customer-side owner |
| GTM Priority | Go-to-market priority flag |

#### Initiatives (`SOURCE_INITIATIVES`)

| Column | Description |
|--------|-------------|
| Target Account | Account name |
| Account Code | Unique account identifier |
| Initiative Name | Name of the initiative |
| Sales Play | Associated sales play |
| Rank | Initiative ranking |
| Strategic Priority | Parent strategic priority |
| Opportunity | Linked opportunity |
| GTMP Priority | GTM partner priority |

#### Actions (`SOURCE_ACTIONS`)

| Column | Description |
|--------|-------------|
| Account | Account name |
| Account Code | Unique account identifier |
| Action Name | Name of the action |
| Due Date | Target completion date |
| Description | Action description |
| Status | Current status |
| Vendor Owner | Vendor-side owner |
| Partner | Associated partner |
| Partner Owner | Partner-side owner |
| Open/Closed Flag | Whether the action is open or closed |

#### Partners (`SOURCE_PARTNERS`)

| Column | Description |
|--------|-------------|
| Account | Account name |
| Account Code | Unique account identifier |
| GTM Partner | Partner name |
| GTM Access Level | GTM access level |
| Vendor Access Level | Vendor access level |
| Business Area | Business area |
| Country | Country |
| Cloud Partner | Cloud provider partner flag |
| ARR | Annual recurring revenue |
| Open Opps | Number of open opportunities |
| Pipeline FY | Pipeline value for fiscal year |
| Won FY | Won value for fiscal year |
| Rank | Partner ranking |

#### Use Cases (`SOURCE_USE_CASES`)

| Column | Description |
|--------|-------------|
| Use Case Name | Name of the use case |
| Code | Use case code |
| Account | Account name |
| Status | Current status |
| Users Count | Number of users |
| Annualized Savings | Estimated annualized savings |

#### Relationship Map (`SOURCE_RELATIONSHIP_MAP`)

| Column | Description |
|--------|-------------|
| Account Code | Unique account identifier |
| Relationship Map URL | URL to the relationship map |

### Account Plan Output Files

All output files are written to the directory specified by `ACCOUNT_PLAN_REPORT_DIR`.

| File | Description |
|------|-------------|
| `{Account}-{Code}-TotalJson-{Model}.json` | Full AI-generated scorecard with embedded metrics |
| `{Account}-{Code}-OpportunityReport-{Model}.pdf` | Professional PDF report with scores and recommendations |
| `{Account}-{Code}-OriginalData-{Model}.txt` | Parsed account data as sent to the AI |
| `{Account}-{Code}-Conversation-{Model}.conv.txt` | Full AI conversation log with token counts |
| `AccountPlanListWithMetrics.csv` | Aggregate CSV with all account scores |
| `AccountPlanWithAIERRORS.csv` | Accounts where AI processing failed |
| `AccountPlanParsedList.csv` | Initial parsed account data |

### Account Plan Scoring

The AI evaluates each account plan across **5 criteria**, each scored 0-10:

| Criterion | What It Measures |
|-----------|-----------------|
| **Alignment with Customer Objectives** | How well the plan aligns with stated customer priorities |
| **Clarity and Specificity** | Whether priorities, initiatives, and actions are clearly defined |
| **Measurability** | Presence of quantifiable metrics and success criteria |
| **Solution Fit** | How well the vendor's solutions map to customer needs |
| **Completeness** | Coverage across all plan components (priorities, actions, partners, etc.) |

**Total Score**: 0-50 (sum of all 5 criteria)

| Rating | Score Range |
|--------|------------|
| Poor | 0 - 24 |
| Improvable | 25 - 30 |
| Good | 31 - 40 |
| Excellent | 41 - 50 |

Each strategic priority, initiative, use case, action, and partner also receives an individual rating (`Poor`, `Fair`, `Excellent`) with comments and areas for improvement.

---

## checkOpportunities

Evaluates sales opportunities against the MEDDPICC methodology, 3WHYs framework, and close plan execution quality.

### Usage

```bash
# Run with config.properties of the home folder
python checkOpportunities.py

# Run with an alternative configuration file
python checkOpportunities.py -p /path/to/my_config.properties
```

### Parameters

| Parameter | Short | Required | Description |
|-----------|-------|----------|-------------|
| `--home` | | No | The home folder (see [Home Folder](#home-folder)) |
| `--properties` | `-p` | No | An alternative properties file, looked for in the current folder, then in the home folder (default: `config.properties` of the home folder) |
| `--stop-file` | | No | Stop before the next item when this file exists (used by the window) |
| `--env` | | No | Show where each environment variable comes from, never its value, and do nothing else |
| `--main-provider`, `--main-model`, `--main-reasoning` | | No | The model of the main assessment, instead of `AI_MAIN_*` (see [AI Models](#ai-models)) |
| `--metric-provider`, `--metric-model`, `--metric-reasoning` | | No | The model of the Yes/No questions, instead of `AI_METRIC_*` |
| `--list-models` | | No | List the models that can be used now with their reasoning efforts, and do nothing else |
| `--help` | `-h` | No | Show help message |

### Opportunity Input Files

All input files are Excel (`.xlsx`) exports from Salesforce, located in the directory specified by `OPPORTUNITIES_SOURCE_DIR`.

#### Opportunities (`OPPORTUNITIES_EXCEL_FILE`)

| Column | Description |
|--------|-------------|
| Opportunity Name | Name of the opportunity |
| Code | Unique opportunity identifier |
| AccountId | Associated account ID |
| CloseDate | Expected close date |
| StageName | Current sales stage |
| Metric | MEDDPICC: Metrics (quantified business impact) |
| Economic Buyer | MEDDPICC: Economic Buyer (person with budget authority) |
| Decision Criteria | MEDDPICC: Decision Criteria (evaluation factors) |
| Decision Process | MEDDPICC: Decision Process (steps to decision) |
| Procurement Process | MEDDPICC: Procurement Process (procurement steps) |
| Identify Pain | MEDDPICC: Identify Pain (customer pain points) |
| Compelling Event | MEDDPICC: Compelling Event (urgency driver) |
| Champion | MEDDPICC: Champion (internal advocate) |
| Next_Steps__c | Next steps |
| Why_Change_c__c | 3WHYs: Why Change |
| Why_Us_c__c | 3WHYs: Why Us |
| Why_Now_c__c | 3WHYs: Why Now |

#### Close Plans (`OPPORTUNITIES_CLOSE_PLANS`)

| Column | Description |
|--------|-------------|
| Opportunity Name | Parent opportunity name |
| Opportunity ID | Parent opportunity ID |
| ID - 18 Digit | 18-digit Salesforce ID |
| CP: Event ID | Close plan event ID |
| Name | Event/milestone name |
| Actual Start | Actual start date |
| Actual End | Actual end date |
| Closed On | Date closed |
| Status | Event status |
| Closed | Whether the event is completed |

#### Opportunity-to-Account Mapping (`SOURCE_OPPORTUNITY_ACCOUNTS`)

| Column | Description |
|--------|-------------|
| Opportunity Name | Opportunity name |
| ID - 18 Digit | 18-digit opportunity ID |
| Account Name | Associated account name |
| 18 Digit Account ID | 18-digit account ID |

### Opportunity Output Files

All output files are written to the directory specified by `OPPORTUNITIES_REPORT_DIR`.

| File | Description |
|------|-------------|
| `{Opportunity}-{Code}-TotalJson-{Model}.json` | Full AI assessment with MEDDPICC scores, probability, and recommendations |
| `{Opportunity}-{Code}-OpportunityReport-{Model}.pdf` | Professional PDF report with MEDDPICC charts and narrative |
| `{Opportunity}-{Code}-OriginalOpportunityData.txt` | Parsed opportunity data as sent to the AI (model-independent) |
| `{Opportunity}-{Code}-Conversation-{Model}.conv.txt` | Full AI conversation log |
| `{Opportunity}-{Code}-FirstAIAnswer-{Model}.json` | Raw AI response before metric embedding |
| `OpportunityListWithMetrics.csv` | Aggregate CSV with all opportunity scores |
| `OpportunitiesWithAIERRORS.csv` | Opportunities where AI processing failed |
| `OpportunityParsedList.csv` | Initial parsed opportunity data |

### Opportunity Scoring

#### MEDDPICC Components (8 components, each scored 0-10)

| Component | What It Measures |
|-----------|-----------------|
| **Metrics** | Quantified business impact and ROI |
| **Economic Buyer** | Identification and engagement of budget authority |
| **Decision Criteria** | Understanding of evaluation factors |
| **Decision Process** | Clarity of steps, timeline, and stakeholders involved |
| **Procurement Process** | Understanding of procurement and legal steps |
| **Identify Pain** | Depth of understanding of customer pain points |
| **Compelling Event** | Urgency driver forcing a decision by a specific date |
| **Champion** | Presence of an internal advocate with power and influence |

#### 3WHYs (3 components, each scored 0-10)

| Component | What It Measures |
|-----------|-----------------|
| **Why Change** | Reason the customer needs to change from current state |
| **Why Now** | Urgency and timing drivers |
| **Why Us** | Competitive differentiation and vendor fit |

#### Probability Score

A 0-100 probability of winning the deal, based on the combined MEDDPICC and 3WHYs assessment, with rationale and actions to increase probability.

**Total Score**: 0-120 (8 MEDDPICC + 3 WHYs components, each 0-10)

| Rating | Score Range |
|--------|------------|
| Poor | 0 - 34 |
| Improvable | 35 - 64 |
| Good | 65 - 89 |
| Excellent | 90 - 120 |

Each MEDDPICC component also includes a **Q&A assessment** - a set of targeted Yes/No questions that validate the quality of the data entered.

### Special Cases

- **Empty Opportunities**: If all MEDDPICC and 3WHYs fields are empty, the opportunity is marked as `No-AI` and a minimal JSON is generated without calling the AI model.
- **Skipped Opportunities**: If a JSON report already exists for an opportunity, it is skipped (idempotent processing).

---

## Processing Flow

Both programs follow the same high-level flow:

```
Excel Files (Salesforce Export)
        |
        v
  Parse & Validate Data
        |
        v
  Build Data Objects (Account / Opportunity)
        |
        v
  Dump Parsed Data to CSV
        |
        v
  For each item:
    - Skip if report already exists
    - Skip if data is empty (generate empty JSON)
    - Call the AI model for the evaluation
    - Validate and repair JSON response
    - Embed computed metrics
    - Generate PDF report
    - Write JSON, conversation log, and original data
        |
        v
  Generate Summary CSV with all scores
        |
        v
  Print Statistics (tokens, cost, timing)
```

---

## Project Structure

```
myMeddPiccDoctor/
├── myMeddPiccDoctor.py          # The window
├── app_icon.py                  # The icon of the programs (icons/myMeddPiccDoctor.ico)
├── ai_models_gui.py             # The AI models in the window: the two lists, Providers and models…
├── source_files.py              # The Excel files of each analysis, their check
├── checkAccountPlan.py          # Main program: account plan evaluation
├── checkOpportunities.py        # Main program: opportunity evaluation
├── checkAccountPlan_PROMPT.py   # AI system prompts for account plans
├── checkOpportunities_PROMPT.py # AI system prompts for opportunities
├── account_classes.py           # Account, StrategicPriority, Initiative, etc.
├── opportunity_classes.py       # Opportunity, CloseEvent classes
├── account_plan_report.py       # PDF report generator for account plans
├── opportunity_report.py        # PDF report generator for opportunities
├── app_home.py                  # Home folder, environment file, logging
├── ai_access.py                 # AI models and calls of the two programs
├── romlib/                      # AI library copied from myLocalChat (never edit it here)
├── update_romlib.py             # Updates the romlib copy
├── manual_metrics.py            # MEDDPICC Q&A assessment via AI
├── metric_parser.py             # Metric embedding into JSON
├── data_utils.py                # Data cleaning and null handling
├── file_utils.py                # File I/O and Excel reading
├── json_utils.py                # JSON validation and repair
├── json_opportunity_utils.py    # Opportunity-specific JSON utilities
├── rom_const.py                 # Global constants and defaults
├── rom_util.py                  # General utilities
├── rom_printing_utils.py        # Console output with colors
├── rom_timer.py                 # Performance timing
├── config.properties.template   # Settings template
├── myMeddPiccDoctor.TEMPLATE.env  # Environment file template
├── requirements.txt             # Python dependencies
├── requirements_build.txt       # Dependencies of the build
├── build_dist.py                # Builds the distribution (myMeddPiccDoctor.spec)
├── dist_files/                  # Shipped in the zip: READ ME FIRST.txt, shortcut scripts
├── vscode_deploy.py             # Copies the zip and installs the build
├── tests/                       # Offline tests
├── data/                        # Sample Excel files
└── LICENSE                      # MIT License
```

## Development

**Tests** (no AI call, no key read, no change to the real home folder):

```bash
python -m unittest discover -s tests
```

**Build** (from a virtual environment with both requirements files):

```bash
pip install -r requirements.txt -r requirements_build.txt
python build_dist.py --no-deploy     # only dist/: nothing copied or installed elsewhere
python build_dist.py                 # also copies the zip and installs the build
```

It creates `dist/myMeddPiccDoctor` and its zip, the file to give to others: it runs on a Windows PC without Python. Beside the window (`myMeddPiccDoctor`), `checkOpportunities` and `checkAccountPlan` it holds, from `dist_files`:

- `READ ME FIRST.txt`: installing, writing the key, updating, removing. The programs aren't signed, so Windows may say "Windows protected your PC" the first time.
- `Create shortcuts.cmd`: unblocks the files (Windows marks those of a downloaded zip), then puts the window in the Start menu and, on request, on the desktop.
- `Remove shortcuts.cmd`: removes those shortcuts.

The zip never holds your home folder: no key, no settings, no reports. The icon is drawn by `app_icon.py`; after a change run `python app_icon.py`.

Without `--no-deploy` it also copies the zip to `MY_VSCODE_ZIP_DIR/myMeddPiccDoctor` and installs the build in `MY_VSCODE_INSTALL_DIR/myMeddPiccDoctor`; a variable that is not set skips its step. The version installed before is kept as a zip beside the others; while a program is running from that folder nothing is installed: close it and build again.

**Version**: `<major>.<minor>.<commits before this one>`, as in myLocalChat. At every commit `.githooks/pre-commit` writes `version.txt` and the `Version` / `Last modified` lines of the headers of the changed `.py` files: never edit them by hand, only `major.minor` in `version.txt`. Enable it once per clone with `git config core.hooksPath .githooks`. The programs, the exe details and the name of the zip all read `version.txt`: **commit first, then build**, so that each version is one commit. A tag like `v2.1.0_name` adds `name` to the name of the zip.

**romlib** is a copy of the packages of the myLocalChat project. Change them there, commit, then run `python update_romlib.py [folder of myLocalChat]` (default `../myLocalChat`). `romlib/SOURCE.txt` records the commit copied.

## License

MIT License - Copyright (c) 2026 Antonio Romeo. See [LICENSE](LICENSE) for details.
