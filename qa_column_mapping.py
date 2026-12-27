# ------------------------------------------------------------------------------
# File:          qa_column_mapping.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
Mapping between stable CSV column IDs and full Q&A question texts.

This file serves two purposes:
1. Provides stable, clean column names for CSV output (no truncation, no special chars)
2. Keeps the full question text available for display in reports and PDFs

Each section maps: column_id -> full_question_text
The column_id is used as the CSV column name (prefixed with section info).
The full_question_text is used to match AI output and for display.
"""

import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple


# =============================================================================
# MEDDPICC Q&A QUESTIONS
# =============================================================================

MEDDPICC_QA: Dict[str, List[Tuple[str, str]]] = {
    "metrics": [
        ("kpis_measurable",
         "Are the customers KPIs or metrics specific and measurable?"),
        ("more_than_two_kpis",
         "If the previous question is a yes is there more than two customers KPI mentioned?"),
        ("target_improvement_defined",
         "Is the target improvement clearly defined (e.g. %revenue growth - cost reduction)?"),
        ("roi_documented",
         "Is the potential ROI of the solution documented and tied to these metrics?"),
        ("differentiators_why_us",
         "Are metrics used as differentiators in the **Why Us** section?"),
    ],
    "economic_buyer": [
        ("buyer_identified",
         "Is the Economic Buyer identified and their role confirmed?"),
        ("buyer_priorities_captured",
         "Are the buyers personal priorities or concerns captured in the summary?"),
    ],
    "decision_criteria": [
        ("criteria_listed",
         "Are the evaluation criteria listed and assigned relative importance?"),
        ("mandatory_preferred_flagged",
         "Are both mandatory and preferred criteria flagged and justified?"),
        ("criteria_clear_complete",
         "Are all decision criteria clear and complete and consistent?"),
        ("criteria_aligned_why",
         "Is the criteria list aligned with the **Why do Anything?** qualification?"),
    ],
    "decision_process": [
        ("step_by_step_outline",
         "Is there a clear step-by-step outline of the decision process (stakeholders and milestones and timing)?"),
        ("approval_milestones",
         "Are major approval milestones and dependencies called out?"),
        ("process_owner_named",
         "Is the decision process owner named?"),
        ("blockers_anticipated",
         "Are blockers and bottlenecks or potential process delays anticipated or addressed?"),
        ("reflects_close_plan",
         "Is there a clear step-by-step outline of the decision process that reflects in the close plan (stakeholders and milestones and timing)?"),
        ("timing_agreed",
         "Is timing for each phase agreed upfront and considered credible?"),
    ],
    "procurement_process": [
        ("process_described",
         "Is the legal/procurement/contracting process described in detail?"),
        ("requirements_specified",
         "Are legal/procurement requirements and responsible parties specified?"),
        ("compliance_mapped",
         "Are administrative and policy and/or compliance requirements mapped out clearly?"),
        ("timing_in_close_plan",
         "Is the timing for the paper process included in the overall close plan?"),
        ("hurdles_managed",
         "Are hurdles or risks (e.g. compliance or signatures or vendor onboarding) proactively managed or detailed? If yes are steps to proactively prevent them described?"),
    ],
    "identify_pain": [
        ("pain_specific_quantified",
         "Is the pain statement specific and quantified and business-critical?"),
        ("urgency_documented",
         "Is the sense of urgency agreed upon and documented by the buyer?"),
        ("no_change_consequences",
         "Are the impact and consequences of **no change** described?"),
        ("pain_linked_objectives",
         "Is pain linked directly to prioritized business objectives or metrics?"),
    ],
    "compelling_event": [
        ("event_identified",
         "Is a specific and time-bound event or deadline clearly identified as creating urgency for this decision?"),
        ("relates_to_why_now",
         "If yes how does that relate to the **Why now**?"),
        ("external_or_internal",
         "Is the Compelling Event driven by an external factor (like regulation or market shift) or by a critical internal initiative (such as a product launch or strategic milestone)?"),
        ("consequences_articulated",
         "Has the prospect or buyer articulated the consequences of missing this deadline or event?"),
        ("prioritized_by_decision_makers",
         "Is there clear evidence that this event is recognized and prioritized by decision-makers?"),
        ("timeline_in_close_plan",
         "Has the timeline for this event been integrated into the close plan?"),
        ("must_have_driver",
         "Does the MEDDPICC qualification reference the compelling event as a **must-have driver** (not just a **nice-to-have**)?"),
    ],
    "champion": [
        ("champion_identified",
         "Is a champion identified by name and title and role within the account?"),
        ("influence_described",
         "Is the champion level of influence and support described?"),
    ],
}

# =============================================================================
# 3WHYs Q&A QUESTIONS
# =============================================================================

WHYS_QA: List[Tuple[str, str]] = [
    ("why_change",
     "Why Change - Is there a quantified business pain or executive mandate that current planning tools/processes cannot resolve and is it validated by an executive sponsor?"),
    ("why_now",
     "Why Now - Is there a time-bound trigger (e.g. planning cycle or transformation program or regulatory/market event) requiring a decision and initial value realization within the next two quarters?"),
    ("why_us_decision_criterion",
     "Why Us - Do the key decision-makers agree that enterprise-scale Integrated Planning\u2014cross-functional and real-time scenario modeling is a top decision criterion?"),
    ("why_us_differentiators",
     "Why Us - Are solution differentiators relevant for the customer?"),
]

# =============================================================================
# ACCOUNT PLAN Q&A QUESTIONS
# =============================================================================

ACCOUNT_PLAN_QA: Dict[str, List[Tuple[str, str]]] = {
    "strategic_priorities": [
        ("more_than_two_defined",
         "Are more than two strategic priorities defined?"),
        ("clear_kpis",
         "Do each strategic priorities include clear measurable or tangible KPIs?"),
        ("description_aligned",
         "Does each description in the strategic priority section align with its corresponding strategic priority?"),
        ("all_fields_answered",
         "Do all fields in the strategic priority section contain an answer?"),
        ("solution_support_explained",
         "Does each field in the strategic priority section explain how the solution will support the customer strategic priorities?"),
        ("how_we_help_linked",
         "The **How We Will Help** field of EVERY Strategic Priorities section clearly link each priority to a specific our solution/application?"),
        ("how_we_help_outcome",
         "The **How We Will Help** field of EVERY Strategic Priorities section clearly describe the relevant features of the our solution and show the business outcome?"),
    ],
    "initiatives": [
        ("associated_priority",
         "Is every initiative associated with a strategic priority from the STRATEGIC PRIORITIES section?"),
        ("all_priorities_represented",
         "Are all strategic priorities from the STRATEGIC PRIORITIES section represented here (associated to at least one initiative)?"),
        ("has_sales_play",
         "Does each initiative have a Sales Play associated with it in these fields?"),
        ("has_opportunity",
         "Does each initiative have an Opportunity associated with it in these fields?"),
        ("has_partner",
         "Does each initiative have a partner associated with it in these fields?"),
        ("has_use_case",
         "Does each initiative have a customer use case associated with it in these fields?"),
    ],
    "partners": [
        ("more_than_two_partners",
         "Are there more than two GTM Partners present here?"),
        ("app_has_partner",
         "Does each App have a GTM Partner associated with it in these fields?"),
        ("app_partner_access",
         "Does each App have a GTM Partner Access Level associated with it in these fields?"),
        ("app_vendor_access",
         "Does each App have a Vendor Access Level associated with it in these fields?"),
        ("partner_team_alignment",
         "Does each GTM Partner have a partner Client Team Alignment associated with it in these fields?"),
    ],
    "actions": [
        ("more_than_five_actions",
         "Are there more than five actions articulate here?"),
        ("scheduled_has_future_date",
         "Does EVERY Action **Scheduled** or **Pending** have a Due Date in the future associated with it?"),
        ("any_future_date",
         "Does any Action have a valid Due Date in the future?"),
        ("past_dates_complete",
         "Are there any actions with a valid Due Date in the past and are all of those actions in **Complete** status?"),
        ("has_vendor_owner",
         "Does EVERY Action have a Vendor Owner associated with it in these fields?"),
    ],
    "use_cases": [
        ("live_more_than_two",
         "Are there more than two Live/Productive use cases present here?"),
        ("planned_more_than_two",
         "Are there more than two Planned/ Not Sold use cases present here?"),
        ("has_savings",
         "Are there any number of annualised savings above 0$ present here?"),
        ("savings_coverage",
         "Does more than 50% of the Live/Productive Use use cases have a number of annualised savings associated with it in these fields?"),
        ("has_users",
         "Are there any number of associated users above 0 present here?"),
        ("users_coverage",
         "Does more than 50% of the Live/Productive Use use cases have a number of users associated with it in these fields?"),
    ],
}


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _normalize(text: str) -> str:
    """Normalize text for comparison: lowercase, strip punctuation, collapse whitespace."""
    text = text.lower()
    text = re.sub(r'[^\w\s]', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def _similarity(a: str, b: str) -> float:
    """Return similarity ratio between two strings (0.0 to 1.0)."""
    return SequenceMatcher(None, a, b).ratio()


def match_question_to_column_id(
    question: str,
    qa_list: List[Tuple[str, str]],
    threshold: float = 0.6
) -> Optional[str]:
    """
    Match an AI-generated question to its stable column ID.

    Args:
        question: The question text from AI output
        qa_list: List of (column_id, full_question_text) tuples
        threshold: Minimum similarity ratio to accept a match

    Returns:
        The column_id if a match is found, None otherwise
    """
    norm_question = _normalize(question)

    best_id = None
    best_score = 0.0

    for column_id, full_text in qa_list:
        norm_full = _normalize(full_text)
        score = _similarity(norm_question, norm_full)
        if score > best_score:
            best_score = score
            best_id = column_id

    if best_score >= threshold:
        return best_id
    return None


def get_meddpicc_column_name(section_id: str, question: str) -> Optional[str]:
    """
    Get the full CSV column name for a MEDDPICC Q&A question.

    Args:
        section_id: The MEDDPICC section (e.g. 'metrics', 'champion')
        question: The question text from AI output

    Returns:
        Column name like 'MEDDPICC_metrics_qa_kpis_measurable', or None if no match
    """
    qa_list = MEDDPICC_QA.get(section_id)
    if not qa_list:
        return None
    col_id = match_question_to_column_id(question, qa_list)
    if col_id:
        return f"MEDDPICC_{section_id}_qa_{col_id}"
    return None


def get_3whys_column_name(question: str) -> Optional[str]:
    """
    Get the full CSV column name for a 3WHYs Q&A question.

    Args:
        question: The question text from AI output

    Returns:
        Column name like '3whys_qa_why_change', or None if no match
    """
    col_id = match_question_to_column_id(question, WHYS_QA)
    if col_id:
        return f"3whys_qa_{col_id}"
    return None


def get_account_plan_column_name(section_id: str, question: str) -> Optional[str]:
    """
    Get the full CSV column name for an Account Plan Q&A question.

    Args:
        section_id: The account plan section (e.g. 'strategic_priorities', 'actions')
        question: The question text from AI output

    Returns:
        Column name like 'AP_strategic_priorities_qa_more_than_two_defined', or None
    """
    qa_list = ACCOUNT_PLAN_QA.get(section_id)
    if not qa_list:
        return None
    col_id = match_question_to_column_id(question, qa_list)
    if col_id:
        return f"AP_{section_id}_qa_{col_id}"
    return None


def get_all_meddpicc_qa_columns() -> List[str]:
    """Return all MEDDPICC Q&A column names in order."""
    columns = []
    for section_id, qa_list in MEDDPICC_QA.items():
        for col_id, _ in qa_list:
            columns.append(f"MEDDPICC_{section_id}_qa_{col_id}")
    return columns


def get_all_3whys_qa_columns() -> List[str]:
    """Return all 3WHYs Q&A column names in order."""
    return [f"3whys_qa_{col_id}" for col_id, _ in WHYS_QA]


def get_all_account_plan_qa_columns() -> List[str]:
    """Return all Account Plan Q&A column names in order."""
    columns = []
    for section_id, qa_list in ACCOUNT_PLAN_QA.items():
        for col_id, _ in qa_list:
            columns.append(f"AP_{section_id}_qa_{col_id}")
    return columns
