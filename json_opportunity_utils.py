# ------------------------------------------------------------------------------
# File:          json_opportunity_utils.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
import json
import re

def add_original_opportunity_data(json_data, original_data_string):
    """
    Add a new 'original_opportunity_data' section to the JSON structure.
    
    Parameters:
    -----------
    json_data : dict or str
        The JSON data as a dictionary or JSON string
    original_data_string : str
        The string to be added in the 'original_opportunity_data' field
    
    Returns:
    --------
    dict
        The updated JSON data with the new section added
    """
    # If json_data is a string, parse it first
    if isinstance(json_data, str):
        data = json.loads(json_data)
    else:
        data = json_data.copy()
    
    # Add the new section at the end
    data['original_opportunity_data'] = original_data_string
    
    return data


def embed_original_text_in_sections(json_data, original_texts: dict):
    """
    Embed 'original_text' into each MEDDPICC and 3WHYs section of the JSON.

    Parameters:
    -----------
    json_data : dict or str
        The JSON data (AI response with MEDDPICC/3WHYs sections)
    original_texts : dict
        Mapping of section id -> original text from the opportunity.
        E.g. {'metrics': 'RFP to be launched...', 'economic_buyer': 'Patrick...',
               'why': '...', 'why_now': '...', 'why_us': '...'}

    Returns:
    --------
    str
        Updated JSON string with 'original_text' added to each matching section.
    """
    if isinstance(json_data, str):
        data = json.loads(json_data)
    elif isinstance(json_data, dict):
        data = json_data.copy()
    else:
        raise TypeError("json_data must be either a JSON string or a dictionary")

    # Embed in MEDDPICC sections
    if 'MEDDPICC' in data and isinstance(data['MEDDPICC'], list):
        for section in data['MEDDPICC']:
            if isinstance(section, dict):
                section_id = section.get('id', '')
                if section_id in original_texts:
                    section['original_text'] = str(original_texts[section_id]) if original_texts[section_id] else 'N/A'

    # Embed in 3WHYs sections
    if '3WHYs' in data:
        whys = data['3WHYs']
        if isinstance(whys, dict):
            # Check for details array (subsections)
            for key, value in whys.items():
                if isinstance(value, list):
                    for section in value:
                        if isinstance(section, dict):
                            section_id = section.get('id', '')
                            if section_id in original_texts:
                                section['original_text'] = str(original_texts[section_id]) if original_texts[section_id] else 'N/A'
        elif isinstance(whys, list):
            for section in whys:
                if isinstance(section, dict):
                    section_id = section.get('id', '')
                    if section_id in original_texts:
                        section['original_text'] = str(original_texts[section_id]) if original_texts[section_id] else 'N/A'

    return json.dumps(data, ensure_ascii=False, indent=2)


# Single source of truth for the scorecard total.
# total = 8 MEDDPICC section scores + 3 WHY-detail scores + Close Plan score.
# The 3WHYs PARENT score is a display-only roll-up and is intentionally NOT
# summed here (counting both it and its 3 details would double-count to 130).
OVERALL_SCORE_MAX: int = 120

# Rating bands, expressed as (inclusive_upper_bound, label) in ascending order.
_RATING_BANDS = [
    (34, "poor"),
    (64, "improvable"),
    (89, "good"),
    (OVERALL_SCORE_MAX, "excellent"),
]


def rating_for_total(total: int) -> str:
    """Map a recomputed total to its rating band (see _RATING_BANDS)."""
    for upper_bound, label in _RATING_BANDS:
        if total <= upper_bound:
            return label
    return _RATING_BANDS[-1][1]


def _score_of(section) -> int:
    """Best-effort integer score of a section dict; 0 if missing/non-numeric."""
    if not isinstance(section, dict):
        return 0
    try:
        return int(section.get("score", 0) or 0)
    except (TypeError, ValueError):
        return 0


def recompute_overall_score(json_data):
    """
    Recompute overall_score.total / .max and overall_rating from the section
    scores, so the report can never disagree with the parts the model returned.

    total = sum(8 MEDDPICC scores) + sum(why, why_now, why_us scores)
            + CLOSE_PLAN score
    The 3WHYs parent score is NOT included (it is a display roll-up only).

    Accepts a JSON string or a dict; returns the SAME type it was given.
    """
    was_string = isinstance(json_data, str)
    if was_string:
        data = json.loads(json_data)
    elif isinstance(json_data, dict):
        data = json_data
    else:
        raise TypeError("json_data must be either a JSON string or a dictionary")

    total = 0

    # 8 MEDDPICC section scores
    for section in data.get("MEDDPICC", []) or []:
        total += _score_of(section)

    # 3 WHY-detail scores (why, why_now, why_us) - NOT the 3WHYs parent.
    whys = data.get("3WHYs")
    detail_ids = {"why", "why_now", "why_us"}
    if isinstance(whys, dict):
        for value in whys.values():
            if isinstance(value, list):
                for detail in value:
                    if isinstance(detail, dict) and detail.get("id") in detail_ids:
                        total += _score_of(detail)
    elif isinstance(whys, list):
        for detail in whys:
            if isinstance(detail, dict) and detail.get("id") in detail_ids:
                total += _score_of(detail)

    # Close Plan parent score
    total += _score_of(data.get("CLOSE_PLAN"))

    data["overall_score"] = {"total": total, "max": OVERALL_SCORE_MAX}
    data["overall_rating"] = rating_for_total(total)

    if was_string:
        return json.dumps(data, ensure_ascii=False, indent=2)
    return data


def update_meddpicc_with_qa(json_data, section_name, qa_string):
    """
    Updates a MEDDPICC JSON with Q&A data and manual scoring.
    
    Parameters:
    - json_data: Either a JSON string or dictionary containing MEDDPICc data
    - section_name: The section to update (e.g., 'identify_pain', 'economic_buyer')
    - qa_string: String containing questions and answers in format:
                 "1) Question text? Yes\n2) Question text? No\n..."
    
    Returns:
    - Updated JSON string with Q&A and manual score added to the section
    """
    
    # Parse the input JSON - handle both string and dict
    if isinstance(json_data, str):
        data = json.loads(json_data)
    elif isinstance(json_data, dict):
        data = json_data.copy()  # Make a copy to avoid modifying the original
    elif isinstance(json_data, list):
        data = json_data  # Will be unwrapped below
    else:
        raise TypeError("json_data must be either a JSON string or a dictionary")

    # Safety net: if the AI returned a JSON array instead of an object, extract the first element
    if isinstance(data, list):
        if len(data) > 0 and isinstance(data[0], dict):
            data = data[0].copy()
        else:
            raise ValueError("JSON data is an array but does not contain a valid object as first element")
    
    # Parse Q&A string
    qa_pairs = []
    yes_count = 0
    total_questions = 0
    
    # Pattern to match both formats:
    # - "number) question text? Answer"
    # - "number) label: Answer"
    # First try to capture Yes/No answers, then fall back to any text answer
    pattern_yesno = r'(\d+)\)\s*(.+?)[\?:]\s*(Yes|No)'
    pattern_any = r'(\d+)\)\s*(.+?)[\?:]\s*(.+?)(?=\s*\d+\)|$)'

    matches_yesno = re.findall(pattern_yesno, qa_string, re.IGNORECASE)
    matched_nums = {m[0] for m in matches_yesno}

    # Get any-text matches for questions not captured by Yes/No pattern
    matches_any = re.findall(pattern_any, qa_string, re.IGNORECASE | re.DOTALL)

    for match in matches_yesno:
        question_num, question_text, answer = match
        total_questions += 1

        # Normalize answer to Yes/No
        answer_normalized = "Yes" if answer.lower() == "yes" else "No"

        if answer_normalized == "Yes":
            yes_count += 1

        qa_pairs.append({
            "question": question_text.strip() + "?",
            "answer": answer_normalized
        })

    # Add non-Yes/No answers as text (don't count toward yes/no scoring)
    for match in matches_any:
        question_num, question_text, answer = match
        if question_num not in matched_nums:
            qa_pairs.append({
                "question": question_text.strip() + "?",
                "answer": answer.strip().replace(',', ' ')
            })
    
    # Calculate percentage
    percentage = (yes_count / total_questions * 100) if total_questions > 0 else 0
    
    # Create manual score object
    manual_score = {
        "yes_count": yes_count,
        "total_questions": total_questions,
        "percentage": round(percentage, 2)
    }
    
    # Find and update the appropriate section
    section_found = False
    
    # Special handling for overall "3WHYs" section
    if section_name == "3WHYs":
        if '3WHYs' in data:
            # Check if 3WHYs is a dict or list
            if isinstance(data['3WHYs'], dict):
                # Add Q&A assessment directly inside the 3WHYs object
                data['3WHYs']['qa_assessment'] = qa_pairs
                data['3WHYs']['manual_score'] = manual_score
                section_found = True
            elif isinstance(data['3WHYs'], list):
                # Convert list to dict structure
                data['3WHYs'] = {
                    'subsections': data['3WHYs'],
                    'qa_assessment': qa_pairs,
                    'manual_score': manual_score
                }
                section_found = True
    else:
        # Check MEDDPIC sections
        if 'MEDDPICC' in data:
            for section in data['MEDDPICC']:
                if section['id'] == section_name:
                    section['qa_assessment'] = qa_pairs
                    section['manual_score'] = manual_score
                    section_found = True
                    break
        
        # Check 3WHYs subsections if not found in MEDDPIC
        # The subsections are in an array within the 3WHYs object
        if not section_found and '3WHYs' in data:
            # Look for array of subsections within 3WHYs
            if isinstance(data['3WHYs'], dict):
                # Find the array within the dict (it should be a direct array inside)
                for key, value in data['3WHYs'].items():
                    if isinstance(value, list):
                        for section in value:
                            if isinstance(section, dict) and section.get('id') == section_name:
                                section['qa_assessment'] = qa_pairs
                                section['manual_score'] = manual_score
                                section_found = True
                                break
                        if section_found:
                            break
    
    if not section_found:
        raise ValueError(f"Section '{section_name}' not found in JSON data")
    
    # Return updated JSON as string
    return json.dumps(data,  ensure_ascii=False, indent=2)

   
# Example usage:
if __name__ == "__main__":
    # Load the example JSON
    example_json = {
    "account_name": "Example Retail Ltd",
    "account_code": "n/a",
    "opportunity_code": "006XX0000000EXMPL1",
    "oportunity_name": "Example Retail Ltd - Demand Planning",
    "overall_score": {
        "total": 65,
        "max": 110
    },
    "overall_rating": "good",
    "overall_assessment": "The opportunity shows potential with clear identification of the Economic Buyer and Champion, as well as a quantified pain statement and urgency. However, there is limited information on metrics, decision criteria, and decision processes due to the RFP not yet being fully launched. Procurement and compelling events need more clarity and alignment with close plan details. The 3WHYs are well articulated but could improve alignment with the solution's differentiators.",
    "MEDDPICC": [
        {
        "id": "metrics",
        "name": "Alignment with Customer Objectives",
        "score": 4,
        "max": 10,
        "comments": "Metrics are mentioned only briefly, tied to the RFP launch, without specific KPIs or measurable targets.",
        "areas_to_improve": ["Define customer-specific KPIs and measurable targets.", "Align metrics with business objectives."]
        },
        {
        "id": "economic_buyer",
        "name": "Clarity and Specificity",
        "score": 8,
        "max": 10,
        "comments": "Economic Buyer is identified as Alex Sample, Interim CFO, which is a strong indicator of clarity.",
        "areas_to_improve": ["Capture buyer's personal priorities and concerns."]
        },
        {
        "id": "decision_criteria",
        "name": "Decision Criteria",
        "score": 4,
        "max": 10,
        "comments": "Decision criteria are vaguely tied to the RFP launch, with no detailed evaluation framework provided.",
        "areas_to_improve": ["Clarify mandatory and preferred criteria.", "Align criteria with 'Why Change' and 'Why Us'."]
        },
        {
        "id": "decision_process",
        "name": "Decision Process",
        "score": 6,
        "max": 10,
        "comments": "RFP process is outlined but lacks detailed steps, milestones, and timing.",
        "areas_to_improve": ["Map out a clear decision timeline.", "Address potential bottlenecks and blockers."]
        },
        {
        "id": "procurement_process",
        "name": "Procurement Process",
        "score": 5,
        "max": 10,
        "comments": "Legal and procurement processes are in progress but lack detailed timing and risk mitigation steps.",
        "areas_to_improve": ["Include timing for procurement in the overall close plan.", "Identify potential hurdles and proactive measures."]
        },
        {
        "id": "identify_pain",
        "name": "Identify Pain",
        "score": 7,
        "max": 10,
        "comments": "Pain is quantified as €2.4M annual loss due to stockouts, creating urgency.",
        "areas_to_improve": ["Link pain more explicitly to RFP and decision criteria."]
        },
        {
        "id": "compelling_event",
        "name": "Compelling Event",
        "score": 6,
        "max": 10,
        "comments": "The RFP timeline creates some urgency, but the event could be better tied to a must-have driver.",
        "areas_to_improve": ["Integrate the compelling event more clearly into the close plan.", "Ensure all decision-makers recognize and prioritize the event."]
        },
        {
        "id": "champion",
        "name": "Champion",
        "score": 9,
        "max": 10,
        "comments": "Alex Sample, Interim CFO, is identified as the champion with clear support.",
        "areas_to_improve": ["Strengthen the champion's role in influencing internal stakeholders."]
        }
    ],
    "3WHYs": [
        {
        "id": "why",
        "name": "Why",
        "score": 7,
        "max": 10,
        "comments": "The need for a robust and flexible planning system is well-articulated due to growth and outdated systems.",
        "areas_to_improve": ["Provide more specific outcomes tied to 'Why Change'."]
        },
        {
        "id": "why_now",
        "name": "why_now",
        "score": 8,
        "max": 10,
        "comments": "The quantified loss of €200,000 per month creates urgency for change.",
        "areas_to_improve": ["Tie the timing urgency more closely to the compelling event."]
        },
        {
        "id": "why_us",
        "name": "why_us",
        "score": 7,
        "max": 10,
        "comments": "Strong case for the solution's unique ability to integrate with the planning system of the group and cover the local needs.",
        "areas_to_improve": ["Expand on how the solution's differentiators align with decision criteria."]
        }
    ],
    "data_quality_warnings": ["Metrics, decision criteria, and process details are vague and reliant on RFP launch.", "Procurement process lacks detailed timing and risks."]
    }
        
    # Add original opportunity data
    original_text = """
    Opportunity Name: Example Retail Ltd - Demand Planning
    Opportunity Code: 006XX0000000EXMPL1
          Next Steps: "Update requested

    12/01/26 : Waiting for the RFP launch.
    08/12/25 : First call with the planning team."
            Close Date: 2026-06-30 00:00:00
      
    MEDDIPICC:
            Metric: RFP to be launched in March. Little information at the moment.
            Economic Buyer: Alex Sample - Interim CFO
            Decision Criteria: RFP to be launched in March. Little information at the moment.
            Decision Process: RFP to be launched in March. Little information at the moment.
            Identify Pain: RFP to be launched in March. Little information at the moment.
            Compelling Event: RFP to be launched in March. Little information at the moment.
            Champion: Alex Sample - Interim CFO
        
    3 WHYs:
            Why Us: The solution connects to the planning system of the group and covers the local needs of the company.
            Why Change: The current planning system is old and does not support the growth of the company.
            Why Now: The company estimates a loss of 2.4M€ / year due to out of stocks: each month without a change costs 200 000€.
        
    CLOSE PLAN:
            
        Close Event Name: Contract Signature
        Close Event ID  : aEV000000000000006
            Actual Start: N/A
            Actual End: N/A
            Completed: False
            Status: Not Started

        Close Event Name: Legal Contract Review
        Close Event ID  : aEV000000000000005
            Actual Start: 20/04/2026
            Actual End: N/A
            Completed: False
            Status: In Progress

        Close Event Name: Final Pricing Submission
        Close Event ID  : aEV000000000000004
            Actual Start: 07/04/2026
            Actual End: N/A
            Completed: True
            Status: Completed

        Close Event Name: RFP Demonstration
        Close Event ID  : aEV000000000000003
            Actual Start: 24/03/2026
            Actual End: N/A
            Completed: True
            Status: Completed

        Close Event Name: RFP Submission
        Close Event ID  : aEV000000000000002
            Actual Start: 16/03/2026
            Actual End: N/A
            Completed: True
            Status: Completed

        Close Event Name: Introductory Call
        Close Event ID  : aEV000000000000001
            Actual Start: 08/12/2025
            Actual End: N/A
            Completed: True
            Status: Completed

    """
    updated_json = add_original_opportunity_data(example_json, original_text)
    
    # Print the result
    print(json.dumps(updated_json, indent=2))
    
    # You can also work with JSON strings
    json_string = json.dumps(example_json,  ensure_ascii=False)
    updated_json_2 = add_original_opportunity_data(json_string, original_text)
    print("\nFrom string input:")
    print(json.dumps(updated_json_2,  ensure_ascii=False, indent=2))


    print("************************************************")
    print("*******  TEST EMBED Q&A   **********************")
    print("************************************************")
    
    # Sample Q&A string
    qa_input = """1) Is the pain statement specific, quantified, and business-critical? No  
    2) Is the sense of urgency agreed upon and documented by the buyer? No
    3) Are the impact and consequences of "no change" described? Yes
    4) Is pain linked directly to prioritized business objectives or metrics? Yes"""

    # Update the JSON
    result = update_meddpicc_with_qa(example_json, "metrics", qa_input)

    result = update_meddpicc_with_qa(example_json, "identify_pain", qa_input)

    result = update_meddpicc_with_qa(example_json, "economic_buyer", qa_input)

    result = update_meddpicc_with_qa(example_json, "decision_process", qa_input)

    result = update_meddpicc_with_qa(example_json, "decision_criteria", qa_input)

    result = update_meddpicc_with_qa(example_json, "procurement_process", qa_input)

    result = update_meddpicc_with_qa(example_json, "identify_pain", qa_input)

    result = update_meddpicc_with_qa(example_json, "compelling_event", qa_input)

    result = update_meddpicc_with_qa(example_json, "champion", qa_input)

    qa_input = """1) Question 1 about 3WHYs? No  
    2) Question 2 about 3WHYs? No
    3) Question 1 about 3WHYs? Yes
    """
    result = update_meddpicc_with_qa(example_json, "3WHYs", qa_input)
    print(result)
