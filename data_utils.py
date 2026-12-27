# ------------------------------------------------------------------------------
# File:          data_utils.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
import json
def null_data_cleaner(value:any) -> str:
    """
        try to catch all "null" king of values and normalize to "N/A"
        return the original value AS STRING if not "nan", "nat", "n/a", "none", "unknown", "null", N/A otherwise
    """

    result:str = "N/A"
    
    if value is None or str(value).strip() == "" or str(value).lower() in ["nan", "nat", "n/a", "none", "unknown", "null"]:
        result = "N/A"
    else:
        result =  str(value).strip()
    return result


def _is_null_value(value) -> bool:
    """Check if a value is null-like (None, NaN, NaT, empty, etc.)."""
    if value is None:
        return True
    try:
        import pandas as pd
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return str(value).strip() == "" or str(value).lower() in ["nan", "nat", "n/a", "none", "unknown", "null"]


def null_int_cleaner(value, default: int = 0) -> int:
    """Clean a value and return it as int, or default if null-like."""
    if _is_null_value(value):
        return default
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return default


def null_float_cleaner(value, default: float = 0.0) -> float:
    """Clean a value and return it as float, or default if null-like."""
    if _is_null_value(value):
        return default
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def null_bool_cleaner(value, default: bool = False) -> bool:
    """Clean a value and return it as bool, or default if null-like."""
    if _is_null_value(value):
        return default
    if isinstance(value, bool):
        return value
    str_val = str(value).strip().lower()
    if str_val in ["true", "yes", "1", "y"]:
        return True
    if str_val in ["false", "no", "0", "n"]:
        return False
    return default


def format_text_field(text) -> str:
    """
    Formats text by:
    - Replacing double quotes with single quotes (preserves meaning)
    - Removing extra spaces and newlines
    - Replacing line breaks with ' - ' for readability
    - Wrapping the result in double quotes
    
    Args:
        text: Input text (string or any object that can be converted to string)
    
    Returns:
        Formatted string wrapped in double quotes
    """
    # Convert to string if needed
    text_str = str(text) if not isinstance(text, str) else text
    
    # Replace various quote types with single quotes
    for quote in ['"', '"', '"', '„', '‟', '″']:
        text_str = text_str.replace(quote, "'")
    
    # Replace newlines and carriage returns with a placeholder
    text_str = text_str.replace('\r\n', ' <BREAK> ')  # Windows newlines
    text_str = text_str.replace('\n', ' <BREAK> ')     # Unix newlines  
    text_str = text_str.replace('\r', ' <BREAK> ')     # Old Mac newlines
    
    # Replace multiple spaces with single space
    import re
    text_str = re.sub(r'\s+', ' ', text_str)
    
    # Replace break placeholders with ' - '
    text_str = text_str.replace(' <BREAK> ', ' - ')
    
    # Clean up multiple dashes that might have been created
    text_str = re.sub(r'(\s-\s){2,}', ' - ', text_str)
    
    # Remove leading/trailing whitespace and dashes
    text_str = text_str.strip(' -')
    
    # Wrap in double quotes
    return f'"{text_str}"'


# Enhanced version with more control
def format_text_field_advanced(text, separator=' - ', preserve_paragraphs=False):
    """
    Advanced formatting with more options.
    
    Args:
        text: Input text
        separator: What to use between lines (default: ' - ')
        preserve_paragraphs: If True, double newlines are replaced with ' | '
    
    Returns:
        Formatted string wrapped in double quotes
    """
    import re
    
    # Convert to string
    text_str = str(text) if not isinstance(text, str) else text
    
    # Replace various quote types with single quotes
    quote_replacements = {
        '"': "'",
        '"': "'",
        '"': "'", 
        '„': "'",
        '‟': "'",
        '″': "'",
        '``': "'",
        "''": "'",
    }
    for old, new in quote_replacements.items():
        text_str = text_str.replace(old, new)
    
    if preserve_paragraphs:
        # Replace double newlines with a special marker
        text_str = re.sub(r'\n\s*\n', ' <PARAGRAPH> ', text_str)
        # Replace single newlines with separator
        text_str = text_str.replace('\n', separator)
        # Replace paragraph markers with a different separator
        text_str = text_str.replace(' <PARAGRAPH> ', ' | ')
    else:
        # Replace all newlines with separator
        text_str = re.sub(r'[\r\n]+', separator, text_str)
    
    # Clean up multiple spaces
    text_str = re.sub(r'\s+', ' ', text_str)
    
    # Clean up multiple separators that might have been created
    if separator == ' - ':
        text_str = re.sub(r'(\s-\s){2,}', ' - ', text_str)
    
    # Remove leading/trailing whitespace and separators
    text_str = text_str.strip()
    if separator == ' - ':
        text_str = text_str.strip(' -')
    
    # Wrap in double quotes
    return f'"{text_str}"'


def get_empty_account_json(account_name:str, account_code:str)->str:
    template = {
        "account_name": account_name,
        "account_code": account_code,
        "overall_score": {
            "total": 0,
            "max": 50
        },
        "overall_rating": "poor",
        "overall_assessment": "The account plan for this account is missing all core content: no strategic priorities, initiatives, use cases, actions, or partners. With no goals, KPIs, or narratives, alignment, clarity, measurability, and our solution fit cannot be evaluated.",
        "relationship_map_present": False,
        "criteria": [
            {
            "id": "alignment_with_customer_objectives",
            "name": "Alignment with Customer Objectives",
            "score": 0,
            "max": 10,
            "comments": "No strategic priorities, initiatives, or use cases are documented",
            "areas_to_improve": [
                "Document 3–5 customer strategic priorities with executive owners.",
                "Map each priority to at least one initiative and 1–2 use cases.",
                "Capture customer pain points, KPIs, and desired outcomes per priority.",
                "Validate priorities and initiatives with customer stakeholders.",
                "Ensure each action directly supports a defined priority."
            ]
            },
            {
            "id": "clarity_and_specificity",
            "name": "Clarity and Specificity",
            "score": 0,
            "max": 10,
            "comments": "No SMART goals, narratives, scope, or timelines are provided.",
            "areas_to_improve": [
                "Draft a one-paragraph executive summary tying goals to business context.",
                "Define SMART targets with baseline and timeframe for each priority.",
                "Specify in-scope business units, geographies, and data domains.",
                "Outline decision cadence, RACI, and governance.",
                "List key dependencies and assumptions."
            ]
            },
            {
            "id": "measurability",
            "name": "Measurability",
            "score": 0,
            "max": 10,
            "comments": "No KPIs, targets, baselines, or success criteria are present",
            "areas_to_improve": [
                "Define 2–3 KPIs per priority with baseline and target.",
                "Quantify financial impact (savings, margin, working capital)."
            ]
            },
            {
            "id": "solution_fit",
            "name": "Solution Fit",
            "score": 0,
            "max": 10,
            "comments": "No our solutions, features, or value hypotheses are referenced",
            "areas_to_improve": [
                 "Map priorities to our solutions: IBP/S&OP, Demand & Supply Planning, FP&A, CapEx, Price & Margin, Workforce.",
                "Describe how features (Lifecycle Manager, Integrated Planning, SmartForecast, Workflow) drive outcomes."
            ]
            },
            {
            "id": "completeness",
            "name": "Completeness",
            "score": 0,
            "max": 10,
            "comments": "All core sections are missing",
            "areas_to_improve": [
                "Populate Strategic Priorities with descriptions, KPIs, and owners.",
                "Add at least 3 Initiatives with sales plays, opportunities, and GTM priority."

            ]
            }
        ],
        "strategic_priorities": [],  # ✅ Empty list or ["N/A"]
        "strategic_priorities_metrics": {
            "metrics_summary": {
            "section_title": "METRICS",
            "total_score": 0,
            "total_questions": 7,
            "average_score": 0.0,
            "evaluation": "Poor"
            },
            "detailed_metrics": {
            "question_1": {
                "question": "Are more than two strategic priorities defined?",
                "answer": "No",
                "score": 0
            },
            "question_2": {
                "question": "Do each strategic priorities include clear measurable or tangible KPIs?",
                "answer": "No",
                "score": 0
            },
            "question_3": {
                "question": "Does each description in the strategic priority section align with its corresponding strategic priority?",
                "answer": "No",
                "score": 1
            },
            "question_4": {
                "question": "Do all fields in the strategic priority section contain an answer?",
                "answer": "No",
                "score": 0
            },
            "question_5": {
                "question": "Does each field in the strategic priority section explain how the solution will support the customer's strategic priorities?",
                "answer": "No",
                "score": 0
            },
            "question_6": {
                "question": "The \"How We Will Help\" field of EVERY Strategic Priorities section clearly link each priority to a specific our solution/application?",
                "answer": "No",
                "score": 0
            },
            "question_7": {
                "question": "The \"How We Will Help\" field of EVERY Strategic Priorities section clearly describe the relevant features of the our solution , and show the business outcome?",
                "answer": "No",
                "score": 0
            }
            }
        },
        "initiatives": [],  
        "initiatives_metrics": {
            "metrics_summary": {
            "section_title": "METRICS",
            "total_score": 0,
            "total_questions": 6,
            "average_score": 0.0,
            "evaluation": "poor"
            },
            "detailed_metrics": {
            "question_1": {
                "question": "Is every initiative associated with a strategic priority from the STRATEGIC PRIORITIES section?",
                "answer": "No",
                "score": 0
            },
            "question_2": {
                "question": "Are all strategic priorities from the STRATEGIC PRIORITIES section represented here (associated to at least one initiative)?",
                "answer": "No",
                "score": 0
            },
            "question_3": {
                "question": "Does each initiative have a Sales Play associated with it in these fields?",
                "answer": "No",
                "score": 0
            },
            "question_4": {
                "question": "Does each initiative have an Opportunity associated with it in these fields?",
                "answer": "No",
                "score": 0
            },
            "question_5": {
                "question": "Does each initiative have a partner associated with it in these fields?",
                "answer": "No",
                "score": 0
            },
            "question_6": {
                "question": "Does each initiative have a customer use case associated with it in these fields?",
                "answer": "No",
                "score": 0
            }
            }
        },
        "use_cases": [],
        "use_cases_metrics": {
            "metrics_summary": {
            "section_title": "METRICS",
            "total_score": 0,
            "total_questions": 6,
            "average_score": 0.0,
            "evaluation": "Poor"
            },
            "detailed_metrics": {
            "question_1": {
                "question": "Are there more than two Live/Productive use cases present here?",
                "answer": "No",
                "score": 0
            },
            "question_2": {
                "question": "Are there more than two Planned/ Not Sold use cases present here?",
                "answer": "No",
                "score": 0
            },
            "question_3": {
                "question": "Are there any number of annualised savings above 0$ present here?",
                "answer": "No",
                "score": 0
            },
            "question_4": {
                "question": "Does more than 50% of the Live/Productive Use use cases have a number of annualised savings associated with it in these fields?",
                "answer": "No",
                "score": 0
            },
            "question_5": {
                "question": "Are there any number of associated users above 0 present here?",
                "answer": "No",
                "score": 0
            },
            "question_6": {
                "question": "Does more than 50% of the Live/Productive Use use cases have a number of users associted with it in these fields?",
                "answer": "No",
                "score": 0
            }
            }
        },
        "partners": [], 
        "partners_metrics": {
            "metrics_summary": {
            "section_title": "METRICS",
            "total_score": 0,
            "total_questions": 0,
            "average_score": 0.6,
            "evaluation": "Fair"
            },
            "detailed_metrics": {
            "question_1": {
                "question": "Are there more than two GTM Partners present here?",
                "answer": "No",
                "score": 0
            },
            "question_2": {
                "question": "Does each App have a GTM Partner associated with it in these fields?",
                "answer": "No",
                "score": 0
            },
            "question_3": {
                "question": "Does each App have a GTM Partner Access Level associated with it in these fields?",
                "answer": "No",
                "score": 0
            },
            "question_4": {
                "question": "Does each App have a Vendor Access Level associated with it in these fields?",
                "answer": "No",
                "score": 0
            },
            "question_5": {
                "question": "Does each GTM Partner have a partner Client Team Alignement associated with it in these fields?",
                "answer": "No",
                "score": 0
            }
            }
        },
        "actions": [],  
        "actions_metrics": {
            "metrics_summary": {
            "section_title": "METRICS",
            "total_score": 0,
            "total_questions": 5,
            "average_score": 0.0,
            "evaluation": "Poor"
            },
            "detailed_metrics": {
            "question_1": {
                "question": "Are there more than five actions articulate here?",
                "answer": "No",
                "score": 0
            },
            "question_2": {
                "question": "Does EVERY Action \"Scheduled\" or \"Pending\" have a Due Date in the future associated with it?",
                "answer": "No",
                "score": 0
            },
            "question_3": {
                "question": "Does any Action have a valid Due Date in the future?",
                "answer": "No",
                "score": 0
            },
            "question_4": {
                "question": "Are there any actions with a valid Due Date in the past, and are all of those actions in 'Complete' status?",
                "answer": "No",
                "score": 0
            },
            "question_5": {
                "question": "Does EVERY Action have a Vendor Owner associated with it in these fields?",
                "answer": "No",
                "score": 0
            }
            }
        },
        "data_quality_warnings": [
            "Adding something could be a good idea"
        ],
        "original_account_data": {
            "description": "Original raw account plan data from the source system",
            "data": "N/A"
        }
    }
    return json.dumps(template, ensure_ascii=False, indent=2)

def get_empty_json(opportunity_name: str, opportunity_code: str, account_name: str, account_id: str) -> str:
    template = {
        "account_name": account_name,
        "account_code": account_id,
        "opportunity_name": opportunity_name,
        "opportunity_code": opportunity_code,
        "overall_score": {
            "total": 0,
            "max": 120
        },
        "probability_score": {
            "probability": 0,
            "max": 100,
            "probability_rational": "No data available",
            "what_will_increase_probability": [
            "Add some information"
            ]
        },
        "overall_rating": "poor",
        "overall_assessment": "NO MEDDPICC nor 3WHYs is present",
        "close_plan_assessment": "No CLOSE PLAN",
        "MEDDPIC": [
            {
                "id": "metrics",
                "name": "Metrics",
                "score": 0,
                "max": 10,
                "comments": "no comment",
                "areas_to_improve": ["Everything"],
                "qa_assessment": [
                    {"question": "Are the customer's KPIs or metrics specific and measurable?", "answer": "No"},
                    {"question": "If the previous question is a yes, is there more than two customer's KPI mentioned?", "answer": "No"},
                    {"question": "Is the target improvement clearly defined (e.g., % revenue growth, cost reduction)?", "answer": "No"},
                    {"question": "Is the potential ROI of the solution documented and tied to these metrics?", "answer": "No"},
                    {"question": "Is there a consensus on the relevance of these metrics to the \"Why Us\" qualification?", "answer": "No"}
                ],
                "manual_score": {"yes_count": 0, "total_questions": 5, "percentage": 0.0}
            },
            {
                "id": "economic_buyer",
                "name": "Economic Buyer",
                "score": 0,
                "max": 10,
                "comments": "No EB identified",
                "areas_to_improve": ["Everythinh"],
                "qa_assessment": [
                    {"question": "Is the Economic Buyer identified and their role confirmed?", "answer": "No"},
                    {"question": "Are the buyer's personal priorities or concerns captured in the summary?", "answer": "No"}
                ],
                "manual_score": {"yes_count": 0, "total_questions": 2, "percentage": 0.0}
            },
            {
                "id": "decision_criteria",
                "name": "Decision Criteria",
                "score": 0,
                "max": 10,
                "comments": "No decision criteria or weighting documented;",
                "areas_to_improve": ["Everything"],
                "qa_assessment": [
                    {"question": "Are the evaluation criteria listed and assigned relative importance?", "answer": "No"},
                    {"question": "Are both mandatory and preferred criteria flagged and justified?", "answer": "No"},
                    {"question": "Are all decision criteria clear, complete, and consistent?", "answer": "No"},
                    {"question": "Is the criteria list aligned with the \"Why do Anything?\" qualification?", "answer": "No"}
                ],
                "manual_score": {"yes_count": 1, "total_questions": 4, "percentage": 25.0}
            },
            {
                "id": "decision_process",
                "name": "Decision Process",
                "score": 0,
                "max": 10,
                "comments": "No step-by-step process, owners, milestones, or timing; blockers not anticipated; not reflected in close plan.",
                "areas_to_improve": ["Everything"],
                "qa_assessment": [
                    {"question": "Is there a clear step-by-step outline of the decision process (stakeholders, milestones, timing)?", "answer": "No"},
                    {"question": "Are major approval milestones and dependencies called out?", "answer": "No"},
                    {"question": "Is the decision process owner named?", "answer": "No"},
                    {"question": "Are blockers, bottlenecks, or potential process delays anticipated or addressed?", "answer": "No"},
                    {"question": "Is there a clear step-by-step outline of the decision process that reflects in the close plan (stakeholders, milestones, timing)?", "answer": "No"},
                    {"question": "Is timing for each phase agreed upfront and considered credible?", "answer": "No"}
                ],
                "manual_score": {"yes_count": 0, "total_questions": 6, "percentage": 0.0}
            },
            {
                "id": "procurement_process",
                "name": "Procurement Process",
                "score": 0,
                "max": 10,
                "comments": "No paper/procurement path defined (contracts, legal, security, vendor onboarding).",
                "areas_to_improve": ["Everything"],
                "qa_assessment": [
                    {"question": "Is there a clear step-by-step outline of the decision process (stakeholders, milestones, timing)?", "answer": "No"},
                    {"question": "Are major approval milestones and dependencies called out?", "answer": "No"},
                    {"question": "Is the decision process owner named?", "answer": "No"},
                    {"question": "Are blockers, bottlenecks, or potential process delays anticipated or addressed?", "answer": "No"},
                    {"question": "Is there a clear step-by-step outline of the decision process that reflects in the close plan (stakeholders, milestones, timing)?", "answer": "No"},
                    {"question": "Is timing for each phase agreed upfront and considered credible?", "answer": "No"}
                ],
                "manual_score": {"yes_count": 0, "total_questions": 6, "percentage": 0.0}
            },
            {
                "id": "identify_pain",
                "name": "Identify Pain",
                "score": 0,
                "max": 10,
                "comments": "No pain or value gap identified; urgency and impact of inaction are unknown.",
                "areas_to_improve": ["Everything"],
                "qa_assessment": [
                    {"question": "Is the pain statement specific, quantified, and business-critical?", "answer": "No"},
                    {"question": "Is the sense of urgency agreed upon and documented by the buyer?", "answer": "No"},
                    {"question": "Are the impact and consequences of \"no change\" described?", "answer": "No"},
                    {"question": "Is pain linked directly to prioritized business objectives or metrics?", "answer": "No"}
                ],
                "manual_score": {"yes_count": 0, "total_questions": 4, "percentage": 0.0}
            },
            {
                "id": "compelling_event",
                "name": "Compelling Event",
                "score": 0,
                "max": 10,
                "comments": "No compelling event documented; renewal deadline not leveraged as a must-have driver.",
                "areas_to_improve": ["Everything"],
                "qa_assessment": [
                    {"question": "Is a specific, time-bound event or deadline clearly identified as creating urgency for this decision?", "answer": "No"},
                    {"question": "If yes, how does that relate to the \"Why now\"?", "answer": "No"},
                    {"question": "Is the Compelling Event driven by an external factor (like regulation or market shift) or by a critical internal initiative (such as a product launch or strategic milestone)?", "answer": "No"},
                    {"question": "Has the prospect or buyer articulated the consequences of missing this deadline or event?", "answer": "No"},
                    {"question": "Is there clear evidence that this event is recognized and prioritized by decision-makers?", "answer": "No"},
                    {"question": "Has the timeline for this event been integrated into the close plan?", "answer": "No"},
                    {"question": "Does the MEDDPICC qualification reference the compelling event as a \"must-have driver\" (not just a \"nice-to-have\")?", "answer": "No"}
                ],
                "manual_score": {"yes_count": 0, "total_questions": 7, "percentage": 0.0}
            },
            {
                "id": "champion",
                "name": "Champion",
                "score": 0,
                "max": 10,
                "comments": "No champion identified or tested for influence and access to the EB.",
                "areas_to_improve": ["Everything"],
                "qa_assessment": [
                    {"question": "Is a champion identified by name, title, and role within the account?", "answer": "No"},
                    {"question": "Is the champion's level of influence and support described?", "answer": "No"}
                ],
                "manual_score": {"yes_count": 0, "total_questions": 2, "percentage": 0.0}
            }
        ],
        "3WHYs": {
            "id": "3whys",
            "name": "3 WHYs",
            "score": 0,
            "max": 10,
            "comments": "No Why Change, Why Now, or Why Us narratives are captured.",
            "areas_to_improve": ["Everything"],
            "details": [

                {
                    "id": "why",
                    "name": "Why",
                    "score": 0,
                    "max": 10,
                    "comments": "No change rationale or value gap captured.",
                    "areas_to_improve": [
                        "Everything"
                    ]
                },
                {
                    "id": "why_now",
                    "name": "why_now",
                    "score": 0,
                    "max": 10,
                    "comments": "No urgency or deadline articulated.",
                    "areas_to_improve": [
                        "Everything"
                    ]
                },
                {
                    "id": "why_us",
                    "name": "why_us",
                    "score": 0,
                    "max": 10,
                    "comments": "No platform differentiation stated.",
                    "areas_to_improve": [
                        "Everything"
                    ]
                }
            ],
            "qa_assessment": [],
            "manual_score": {"yes_count": 0, "total_questions": 0, "percentage": 0}
        },
        "data_quality_warnings": [
            "Metrics, Economic Buyer, Decision Criteria, Decision Process, Procurement Process, Identify Pain, Compelling Event, and Champion are all missing",
            "3 WHYs are all missing"
        ],
        "original_opportunity_data": "N/A"
    }
    
    return json.dumps(template,  ensure_ascii=False, indent=2)

