# ------------------------------------------------------------------------------
# File:          extract_fields.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
import json

def safe_get(data: dict, *keys, default=None):
    """Safely navigate nested dictionaries."""
    try:
        result = data
        for key in keys:
            result = result[key]
        return result
    except (KeyError, TypeError, AttributeError):
        return default

def get_overall_score(json_string: str) -> int:
    """Get the overall score from the JSON data."""
    try:
        data = json.loads(json_string)
        return safe_get(data, 'overall_score', 'total', default=0)
    except (json.JSONDecodeError, TypeError):
        return 0
    
def get_overall_rating(json_string: str) -> str:
    """Get the overall score from the JSON data."""
    try:
        data = json.loads(json_string)
        return safe_get(data, 'overall_rating', default="N/A")
    except (json.JSONDecodeError, TypeError):
        return "N/A"
    
def get_overall_assessment(json_string: str) -> str:
    """Get the overall rating from the JSON data."""
    try:
        data = json.loads(json_string)
        return safe_get(data, 'overall_assessment', default="N/A")
    except (json.JSONDecodeError, TypeError):
        return "N/A"
    

def get_alignment_with_customer_objectives_score(json_string: str) -> int:
    """Get the alignment with customer objectives score."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'alignment_with_customer_objectives':
                    return safe_get(criterion, 'score', default=0)
        return 0
    except (json.JSONDecodeError, TypeError):
        return 0

def get_alignment_with_customer_objectives_comments(json_string: str) -> str:
    """Get the alignment with customer objectives comments."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'alignment_with_customer_objectives':
                    return safe_get(criterion, 'comments', default='')
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_alignment_with_customer_objectives_suggestions(json_string: str) -> str:
    """Get the alignment with customer objectives suggestions as a numbered list."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'alignment_with_customer_objectives':
                    areas = safe_get(criterion, 'areas_to_improve', default=[])
                    if areas:
                        numbered_suggestions = [f"{i+1}. {area}" for i, area in enumerate(areas)]
                        return ' '.join(numbered_suggestions)
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_clarity_and_specificity_score(json_string: str) -> int:
    """Get the clarity and specificity score."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'clarity_and_specificity':
                    return safe_get(criterion, 'score', default=0)
        return 0
    except (json.JSONDecodeError, TypeError):
        return 0

def get_clarity_and_specificity_comments(json_string: str) -> str:
    """Get the clarity and specificity comments."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'clarity_and_specificity':
                    return safe_get(criterion, 'comments', default='')
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_clarity_and_specificity_suggestions(json_string: str) -> str:
    """Get the clarity and specificity suggestions as a numbered list."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'clarity_and_specificity':
                    areas = safe_get(criterion, 'areas_to_improve', default=[])
                    if areas:
                        numbered_suggestions = [f"{i+1}. {area}" for i, area in enumerate(areas)]
                        return ' '.join(numbered_suggestions)
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_measurability_score(json_string: str) -> int:
    """Get the measurability score."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'measurability':
                    return safe_get(criterion, 'score', default=0)
        return 0
    except (json.JSONDecodeError, TypeError):
        return 0

def get_measurability_comments(json_string: str) -> str:
    """Get the measurability comments."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'measurability':
                    return safe_get(criterion, 'comments', default='')
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_measurability_suggestions(json_string: str) -> str:
    """Get the measurability suggestions as a numbered list."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'measurability':
                    areas = safe_get(criterion, 'areas_to_improve', default=[])
                    if areas:
                        numbered_suggestions = [f"{i+1}. {area}" for i, area in enumerate(areas)]
                        return ' '.join(numbered_suggestions)
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_solution_fit_score(json_string: str) -> int:
    """Get the our solution fit score."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'solution_fit':
                    return safe_get(criterion, 'score', default=0)
        return 0
    except (json.JSONDecodeError, TypeError):
        return 0

def get_solution_fit_comments(json_string: str) -> str:
    """Get the our solution fit comments."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'solution_fit':
                    return safe_get(criterion, 'comments', default='')
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_solution_fit_suggestions(json_string: str) -> str:
    """Get the our solution fit suggestions as a numbered list."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'solution_fit':
                    areas = safe_get(criterion, 'areas_to_improve', default=[])
                    if areas:
                        numbered_suggestions = [f"{i+1}. {area}" for i, area in enumerate(areas)]
                        return ' '.join(numbered_suggestions)
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_completeness_score(json_string: str) -> int:
    """Get the completeness score."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'completeness':
                    return safe_get(criterion, 'score', default=0)
        return 0
    except (json.JSONDecodeError, TypeError):
        return 0

def get_completeness_comments(json_string: str) -> str:
    """Get the completeness comments."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'completeness':
                    return safe_get(criterion, 'comments', default='')
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_completeness_suggestions(json_string: str) -> str:
    """Get the completeness suggestions as a numbered list."""
    try:
        data = json.loads(json_string)
        criteria = safe_get(data, 'criteria', default=[])
        if criteria:
            for criterion in criteria:
                if safe_get(criterion, 'id') == 'completeness':
                    areas = safe_get(criterion, 'areas_to_improve', default=[])
                    if areas:
                        numbered_suggestions = [f"{i+1}. {area}" for i, area in enumerate(areas)]
                        return ' '.join(numbered_suggestions)
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''

def get_data_quality_warnings(json_string: str) -> str:
    """Get all data quality warnings as a numbered list."""
    try:
        data = json.loads(json_string)
        warnings = safe_get(data, 'data_quality_warnings', default=[])
        if warnings:
            numbered_warnings = [f"{i+1}. {warning}" for i, warning in enumerate(warnings)]
            return ', '.join(numbered_warnings)
        return ''
    except (json.JSONDecodeError, TypeError):
        return ''


# Example usage and testing
if __name__ == "__main__":
    sample_json:str = ""
    with open("elecar.json", "r") as file:
        sample_json = file.read()

    print("Overall Score : ", get_overall_score(sample_json))
    print("Overall Rating: ", get_overall_rating(sample_json))
    print("Overall Asses.: ", get_overall_assessment(sample_json))
    print("\n" + "="*50 + "\n")    

    print("Alignment Score:", get_alignment_with_customer_objectives_score(sample_json))
    print("Alignment Comments:", get_alignment_with_customer_objectives_comments(sample_json))
    print("Alignment Suggestions:", get_alignment_with_customer_objectives_suggestions(sample_json))
    print("\n" + "="*50 + "\n")    
    

    #call all the get methods
    print("Clarity Score:", get_clarity_and_specificity_score(sample_json))
    print("Clarity Comments:", get_clarity_and_specificity_comments(sample_json))
    print("Clarity Suggestions:", get_clarity_and_specificity_suggestions(sample_json))
    print("\n" + "="*50 + "\n")    
    print("Measurability Score:", get_measurability_score(sample_json))
    print("Measurability Comments:", get_measurability_comments(sample_json))
    print("Measurability Suggestions:", get_measurability_suggestions(sample_json))
    print("\n" + "="*50 + "\n")
    print("Solution Fit Score:", get_solution_fit_score(sample_json))
    print("Solution Fit Comments:", get_solution_fit_comments(sample_json))
    print("Solution Fit Suggestions:", get_solution_fit_suggestions(sample_json))
    print("\n" + "="*50 + "\n")    
    print("Completeness Score:", get_completeness_score(sample_json))
    print("Completeness Comments:", get_completeness_comments(sample_json))
    print("Completeness Suggestions:", get_completeness_suggestions(sample_json))
    print("\n" + "="*50 + "\n")

    print("Data Quality Warnings:", get_data_quality_warnings(sample_json))



