# CheckAccountPlan & CheckOpportunities

AI-powered quality assessment tools for sales account plans and opportunities. These programs analyze Salesforce data exports (Excel), evaluate them against proven sales methodologies, and generate detailed PDF reports with scorecards and recommendations.

- **checkAccountPlan** evaluates account plans across 5 quality criteria (alignment, clarity, measurability, solution fit, completeness)
- **checkOpportunities** evaluates opportunities against the MEDDPICC framework, 3WHYs, and close plan execution

Both programs use Azure OpenAI models to perform the evaluation and produce professional PDF reports and CSV summaries.

## Table of Contents

- [Requirements](#requirements)
- [Installation](#installation)
- [Azure OpenAI Environment Variables](#azure-openai-environment-variables)
- [Configuration](#configuration)
- [checkAccountPlan](#checkaccountplan)
  - [Input Files](#account-plan-input-files)
  - [Output Files](#account-plan-output-files)
  - [Scoring](#account-plan-scoring)
- [checkOpportunities](#checkopportunities)
  - [Input Files](#opportunity-input-files)
  - [Output Files](#opportunity-output-files)
  - [Scoring](#opportunity-scoring)
- [License](#license)

---

## Requirements

- Python 3.10+
- Azure OpenAI API access (GPT-4o / GPT-5.x deployments)

**Platform support:** Windows, macOS, and Linux. On Windows, pressing `Q` during the main processing loop will gracefully stop execution. On macOS/Linux this feature is unavailable (the key press is simply ignored) but all other functionality works identically.

**Python dependencies** (`requirements.txt`):

| Package | Purpose |
|---------|---------|
| `openai` | Azure OpenAI API client |
| `pandas` | Excel file parsing and data manipulation |
| `openpyxl` | Excel `.xlsx` file support for pandas |
| `reportlab` | PDF report generation |
| `tiktoken` | Token counting for cost estimation |
| `json-repair` | Automatic repair of malformed AI JSON responses |
| `pyperclip` | Clipboard utilities |
| `keyboard` | Keyboard input utilities |

## Installation

### 1. Install Python

This project requires **Python 3.10 or later**.

**Check if Python is already installed:**

```bash
python --version
```

If not installed or the version is below 3.10, follow the instructions for your platform:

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
cd checkAccountPlanV3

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

# Create your configuration file from the template
cp config.properties.template config.properties
# Edit config.properties with your paths and settings
```

> **Tip:** Always activate the virtual environment before running the programs. Your terminal prompt will show `(venv)` when it is active.

## Azure OpenAI Environment Variables

Each AI model requires a set of environment variables to be configured. Set these in your shell environment before running the programs.

### GPT-4o (default metric model for both programs; default main model for checkAccountPlan)

| Variable | Description | Example |
|----------|-------------|---------|
| `AZURE_GPT4O_KEY` | Azure OpenAI API key | `ab12cd34...` |
| `AZURE_GPT4O_EP` | Azure OpenAI endpoint URL | `https://my-resource.openai.azure.com` |
| `AZURE_GPT4O_DEP` | Deployment name | `gpt-4o-deployment` |
| `AZURE_GPT4O_MODEL` | Model name | `gpt-4o` |
| `AZURE_GPT4O_VER` | API version | `2024-12-01-preview` |

### GPT-5

| Variable | Description | Example |
|----------|-------------|---------|
| `AZURE_GPT5_KEY` | Azure OpenAI API key | `ab12cd34...` |
| `AZURE_GPT5_EP` | Azure OpenAI endpoint URL | `https://my-resource.openai.azure.com` |
| `AZURE_GPT5_DEP` | Deployment name | `gpt-5-deployment` |
| `AZURE_GPT5_MODEL` | Model name | `gpt-5` |
| `AZURE_GPT5_VER` | API version | `2024-12-01-preview` |

### GPT-5.1

| Variable | Description | Example |
|----------|-------------|---------|
| `AZURE_GPT51_KEY` | Azure OpenAI API key | `ab12cd34...` |
| `AZURE_GPT51_EP` | Azure OpenAI endpoint URL | `https://my-resource.openai.azure.com` |
| `AZURE_GPT51_DEP` | Deployment name | `gpt-51-deployment` |
| `AZURE_GPT51_MODEL` | Model name | `gpt-5.1` |
| `AZURE_GPT51_VER` | API version | `2024-12-01-preview` |

### GPT-5.2

| Variable | Description | Example |
|----------|-------------|---------|
| `AZURE_GPT52_KEY` | Azure OpenAI API key | `ab12cd34...` |
| `AZURE_GPT52_EP` | Azure OpenAI endpoint URL | `https://my-resource.openai.azure.com` |
| `AZURE_GPT52_DEP` | Deployment name | `gpt-52-deployment` |
| `AZURE_GPT52_MODEL` | Model name | `gpt-5.2` |
| `AZURE_GPT52_VER` | API version | `2024-12-01-preview` |

### GPT-5.4 (default main model for checkOpportunities)

| Variable | Description | Example |
|----------|-------------|---------|
| `AZURE_GPT54_KEY` | API key | `ab12cd34...` |
| `AZURE_GPT54_EP` | Endpoint URL (base URL, used with OpenAI client) | `https://my-resource.openai.azure.com/...` |
| `AZURE_GPT54_DEP` | Deployment name | `gpt-54-deployment` |
| `AZURE_GPT54_MODEL` | Model name | `gpt-5.4` |
| `AZURE_GPT54_VER` | API version | `2024-12-01-preview` |

### GPT-5.5

| Variable | Description | Example |
|----------|-------------|---------|
| `AZURE_GPT55_KEY` | API key | `ab12cd34...` |
| `AZURE_GPT55_EP` | Endpoint URL (base URL, used with OpenAI client) | `https://my-resource.openai.azure.com/...` |
| `AZURE_GPT55_DEP` | Deployment name | `gpt-55-deployment` |
| `AZURE_GPT55_MODEL` | Model name | `gpt-5.5` |
| `AZURE_GPT55_VER` | API version | `2024-12-01-preview` |

> **Note:** You only need to configure the environment variables for the model(s) you intend to use. The program checks which models are configured at startup. At minimum, configure GPT-5.4 and GPT-4o variables for `checkOpportunities` (main + metric models) and GPT-4o variables for `checkAccountPlan`.

**Example (bash):**

```bash
export AZURE_GPT4O_KEY="your-api-key-here"
export AZURE_GPT4O_EP="https://your-resource.openai.azure.com"
export AZURE_GPT4O_DEP="gpt-4o"
export AZURE_GPT4O_MODEL="gpt-4o"
export AZURE_GPT4O_VER="2024-12-01-preview"
```

**Example (PowerShell):**

```powershell
$env:AZURE_GPT4O_KEY = "your-api-key-here"
$env:AZURE_GPT4O_EP = "https://your-resource.openai.azure.com"
$env:AZURE_GPT4O_DEP = "gpt-4o"
$env:AZURE_GPT4O_MODEL = "gpt-4o"
$env:AZURE_GPT4O_VER = "2024-12-01-preview"
```

---

## Configuration

Copy `config.properties.template` to `config.properties` and edit the values. The `config.properties` file is gitignored and will not be committed.

### Configuration File Structure

```ini
[opportunities]
# Directory containing the source opportunity Excel files
OPPORTUNITIES_SOURCE_DIR = DATA/sources.meddpicc
# Directory where opportunity reports are generated
OPPORTUNITIES_REPORT_DIR = DATA/reports.meddpicc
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

# AI model for the main opportunity assessment
USE_AI_MAIN_VERSION = AIModelAzure54
# AI model for individual MEDDPICC metric ratings
USE_AI_METRIC_VERSION = AIModelAzure4o

[accountplan]
# Directory containing the source account plan Excel files
ACCOUNT_PLAN_SOURCE_DIR = DATA/sources.accountplans
# Directory where account plan reports are generated
ACCOUNT_PLAN_REPORT_DIR = DATA/reports.accountplans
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

# AI model for the main account plan assessment
USE_AI_MAIN_VERSION = AIModelAzure4o
# AI model for individual metric ratings
USE_AI_METRIC_VERSION = AIModelAzure4o

[thresholds]
# Score color thresholds (percentage). >= HIGH → green, >= MID → orange, below → red
SCORE_THRESHOLD_HIGH = 70
SCORE_THRESHOLD_MID = 40

[branding]
# Logo files displayed in PDF reports
LOGO1 = DATA/logo1.jpg
LOGO2 = DATA/logo2.png
```

### Azure OpenAI Configuration

AI model endpoints, deployments, and API keys are configured in the `AIModelAzure*.py` files. The active models are selected in the properties file via two settings per section:

| Setting | Description |
|---------|-------------|
| `USE_AI_MAIN_VERSION` | Model used for the main assessment call (the large Q&A evaluation) |
| `USE_AI_METRIC_VERSION` | Model used for the individual metric rating functions |

Supported values: `AIModelAzure4o` (GPT-4o), `AIModelAzure5` (GPT-5), `AIModelAzure51` (GPT-5.1), `AIModelAzure52` (GPT-5.2), `AIModelAzure54` (GPT-5.4), `AIModelAzure55` (GPT-5.5).

Defaults when not specified in the properties file:

| Program | `USE_AI_MAIN_VERSION` | `USE_AI_METRIC_VERSION` |
|---------|-----------------------|-------------------------|
| `checkOpportunities` | `AIModelAzure54` | `AIModelAzure4o` |
| `checkAccountPlan` | `AIModelAzure4o` | `AIModelAzure4o` |

#### Adding a new model

Model selection is centralized in `ai_model_factory.py`, so both `checkOpportunities` and `checkAccountPlan` (and `manual_metrics`) pick up a new model automatically. To add one:

1. **Create `AIModelAzure<N>.py`** — subclass `AIModel` and override only the per-model parts: the capability flags (`_IS_CHAT_SUPPORTED`, `_IS_RESPONSE_SUPPORTED`, `_IS_REASONING_SUPPORTED`), token limits, prices, and the model's `get_required_variables()` env-var list.
2. **Register it** — add an `import` and one entry to `_MODEL_REGISTRY` in `ai_model_factory.py`. The dictionary key string **must** match the value used in `config.properties` (an unknown name logs a warning and falls back to `AIModelAzure4o`).
3. **Configure its Azure environment variables** — `AZURE_GPT<N>_{KEY,EP,DEP,MODEL,VER}` (see [Azure OpenAI Environment Variables](#azure-openai-environment-variables)).
4. **Select it** (optional) — set `USE_AI_MAIN_VERSION` and/or `USE_AI_METRIC_VERSION` to the new name in the properties file.
5. **Update the docs** — add the new name to the *Supported values* list above and to the file-structure tree at the end of this README.

### Score Color Thresholds

The `[thresholds]` section controls the percentage breakpoints used to color-code scores in PDF report charts (gauges, score bars, status flags). Both `checkOpportunities` and `checkAccountPlan` share the same thresholds.

| Setting | Default | Description |
|---------|---------|-------------|
| `SCORE_THRESHOLD_HIGH` | `70` | Scores at or above this percentage are shown in **green** |
| `SCORE_THRESHOLD_MID` | `40` | Scores at or above this percentage (but below HIGH) are shown in **orange** |

Scores below `SCORE_THRESHOLD_MID` are shown in **red**.

---

## checkAccountPlan

Evaluates the quality and completeness of customer account plans by analyzing strategic priorities, initiatives, actions, partners, use cases, and relationship maps.

### Usage

```bash
# Run with default config.properties
python checkAccountPlan.py

# Run with an alternative configuration file
python checkAccountPlan.py -p /path/to/my_config.properties
```

### Parameters

| Parameter | Short | Required | Description |
|-----------|-------|----------|-------------|
| `--properties` | `-p` | No | Path to an alternative properties file (default: `config.properties`) |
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
| `AccountListWithMetrics.csv` | Aggregate CSV with all account scores |
| `AccountWithAIERRORS.csv` | Accounts where AI processing failed |
| `AccountList.csv` | Initial parsed account data |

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
# Run with default config.properties
python checkOpportunities.py

# Run with an alternative configuration file
python checkOpportunities.py -p /path/to/my_config.properties
```

### Parameters

| Parameter | Short | Required | Description |
|-----------|-------|----------|-------------|
| `--properties` | `-p` | No | Path to an alternative properties file (default: `config.properties`) |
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
| Poor | 0 - 59 |
| Improvable | 60 - 75 |
| Good | 76 - 100 |
| Excellent | 101 - 120 |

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
    - Call Azure OpenAI for AI evaluation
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
checkAccountPlanV3/
├── checkAccountPlan.py          # Main program: account plan evaluation
├── checkOpportunities.py        # Main program: opportunity evaluation
├── checkAccountPlan_PROMPT.py   # AI system prompts for account plans
├── checkOpportunities_PROMPT.py # AI system prompts for opportunities
├── account_classes.py           # Account, StrategicPriority, Initiative, etc.
├── opportunity_classes.py       # Opportunity, CloseEvent classes
├── account_plan_report.py       # PDF report generator for account plans
├── opportunity_report.py        # PDF report generator for opportunities
├── AIModel.py                   # Abstract base class for AI models
├── AIModelAzure4o.py            # Azure GPT-4o implementation
├── AIModelAzure5.py             # Azure GPT-5 implementation
├── AIModelAzure51.py            # Azure GPT-5.1 implementation
├── AIModelAzure52.py            # Azure GPT-5.2 implementation
├── AIModelAzure54.py            # Azure GPT-5.4 implementation
├── AIModelAzure55.py            # Azure GPT-5.5 implementation
├── ai_model_factory.py          # Maps the config model-name string to an AIModel instance
├── AIConversation.py            # Multi-turn conversation management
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
├── rom_exceptions.py            # Custom exceptions
├── config.properties.template   # Configuration template
├── config.properties            # Local configuration (gitignored)
├── requirements.txt             # Python dependencies
├── LICENSE                      # MIT License
└── DATA/
    ├── sources.meddpicc/        # Opportunity Excel source files
    ├── sources.accountplans/    # Account plan Excel source files
    ├── reports.meddpicc/        # Generated opportunity reports
    └── reports.accountplans/    # Generated account plan reports
```

## License

MIT License - Copyright (c) 2026 Antonio Romeo. See [LICENSE](LICENSE) for details.
