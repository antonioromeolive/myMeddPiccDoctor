# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
"""
Updated JSON to CSV flattener for new JSON format.
Preserves special characters like £ and ignores CLOSE_PLAN details subsection.
"""
import re
import unicodedata
import csv
import json
import os
from typing import Any, Dict, List, Union

import pandas as pd
import html


def remove_commas(text: str) -> str:
    """Remove all commas from text and replace with spaces."""
    if isinstance(text, str):
        return text.replace(',', ' ').strip()
    return str(text).replace(',', ' ').strip()


def get_qualified_filename(opp_name: str, opp_code: str, suffix: str,
                          extension: str, report_dir: str,
                          max_opp_name_length: int = 25) -> str:
    """
    Generate a single cleaned and fully qualified filename for an opportunity.

    Args:
        opp_name: Opportunity name
        opp_code: Opportunity code
        suffix: Trailing part (e.g., "OriginalOpportunityData-azure-gpt4")
        extension: File extension without dot (e.g., "txt", "pdf", "json")
        report_dir: Directory for reports
        max_opp_name_length: Maximum length for opportunity name (default: 50)

    Returns:
        Fully qualified, cleaned filename path
    """
    # Truncate opportunity name if too long
    truncated_opp_name = opp_name[:max_opp_name_length] if len(opp_name) > max_opp_name_length else opp_name

    # Build filename
    filename = f"{truncated_opp_name}-{opp_code}-{suffix}.{extension}"

    # Clean and qualify
    cleaned_filename = clean_filename_simple(filename)
    fully_qualified_filename = os.path.join(report_dir, cleaned_filename)

    return fully_qualified_filename


def clean_filename(filename: str, replacement: str = "_", max_length: int = 200) -> str:
    """
    Clean a string to make it safe for use as a filename.
    Pulisce una stringa per renderla sicura come nome file.

    This function is very conservative and removes/replaces:
    - All non-printable characters
    - Path separators: /
    - Reserved characters: < > : " | ? *
    - Control characters and Unicode categories that could cause issues
    - Leading/trailing dots and spaces
    - Reserved Windows names (CON, PRN, AUX, etc.)

    Args:
        filename (str): The string to clean
        replacement (str): Character to replace invalid characters with (default: "_")
        max_length (int): Maximum length for the cleaned filename (default: 200)

    Returns:
        str: A cleaned filename safe for use on most filesystems

    Examples:
        >>> clean_filename("Example Corp / Q3 Report <2024>")
        'Example_Corp___Q3_Report__2024_'

        >>> clean_filename("Account: Test & Analysis (Final).pdf")
        'Account__Test___Analysis__Final_.pdf'

        >>> clean_filename("Report\twith\nnewlines")
        'Report_with_newlines'

        >>> clean_filename("CON.txt")  # Reserved Windows name
        'CON_.txt'
    """

    if not filename or not isinstance(filename, str):
        return "unnamed_file"

    # Start with the original filename
    cleaned = filename.strip()

    # Remove or replace Unicode control characters and non-printable chars
    # This handles \t, \n, \r, and other control characters
    cleaned = ''.join(char if char.isprintable() and ord(char) >= 32 else replacement
                     for char in cleaned)

    # Normalize Unicode characters (convert accented chars to closest ASCII)
    cleaned = unicodedata.normalize('NFKD', cleaned)
    cleaned = ''.join(char for char in cleaned if ord(char) < 128)  # Keep only ASCII

    # Define characters that are definitely not allowed in filenames
    # Being very conservative here
    forbidden_chars = [
        '/', '\\',           # Path separators
        '<', '>', ':',       # Reserved characters
        '"', '|', '?', '*',  # Wildcards and quotes
        '\x00',              # Null character
    ]

    # Also remove other potentially problematic characters
    additional_forbidden = [
        '\t', '\n', '\r',    # Whitespace characters (should be handled above, but double-check)
        '\x01', '\x02', '\x03', '\x04', '\x05', '\x06', '\x07', '\x08',  # Control chars
        '\x0b', '\x0c', '\x0e', '\x0f', '\x10', '\x11', '\x12', '\x13',
        '\x14', '\x15', '\x16', '\x17', '\x18', '\x19', '\x1a', '\x1b',
        '\x1c', '\x1d', '\x1e', '\x1f', '\x7f'  # More control chars
    ]

    all_forbidden = forbidden_chars + additional_forbidden

    # Replace forbidden characters
    for char in all_forbidden:
        cleaned = cleaned.replace(char, replacement)

    # Remove any remaining non-ASCII, non-alphanumeric chars except common safe ones
    # Allow: letters, numbers, spaces, dots, hyphens, underscores, parentheses, brackets
    safe_pattern = re.compile(r'[^a-zA-Z0-9\s\.\-_\(\)\[\]]+')
    cleaned = safe_pattern.sub(replacement, cleaned)

    # Handle multiple consecutive replacement characters
    if replacement:
        # Replace multiple consecutive replacement chars with single one
        multiple_replacement = re.escape(replacement) + '+'
        cleaned = re.sub(multiple_replacement, replacement, cleaned)

    # Remove leading and trailing dots and spaces (problematic on Windows)
    cleaned = cleaned.strip('. ')

    # Handle reserved Windows filenames
    windows_reserved = [
        'CON', 'PRN', 'AUX', 'NUL',
        'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
        'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
    ]

    # Check if the filename (without extension) is a reserved name
    name_part = cleaned.split('.')[0].upper()
    if name_part in windows_reserved:
        cleaned = cleaned + replacement

    # Ensure the filename is not empty
    if not cleaned or cleaned == replacement:
        cleaned = "unnamed_file"

    # Truncate if too long, but preserve file extension if present
    if len(cleaned) > max_length:
        if '.' in cleaned:
            name, ext = cleaned.rsplit('.', 1)
            # Reserve space for extension + dot
            max_name_length = max_length - len(ext) - 1
            if max_name_length > 0:
                cleaned = name[:max_name_length] + '.' + ext
            else:
                # Extension is too long, just truncate everything
                cleaned = cleaned[:max_length]
        else:
            cleaned = cleaned[:max_length]

    # Final check: ensure we don't end with a dot or space
    cleaned = cleaned.rstrip('. ')

    # If somehow we ended up with an empty string, provide a default
    if not cleaned:
        cleaned = "unnamed_file"

    return cleaned


def clean_filename_simple(filename: str) -> str:
    """
    Simplified version of filename cleaner with minimal options.
    Versione semplificata del pulitore di nomi file con opzioni minime.

    Args:
        filename (str): The string to clean

    Returns:
        str: A cleaned filename safe for use

    Example:
        >>> clean_filename_simple("Example Corp / Q3 Report <2024>")
        'Example_Corp___Q3_Report__2024_'
    """
    return clean_filename(filename, replacement="_", max_length=200)


def fix_encoding_issues(text):
    """Fix common encoding issues in text - comprehensive version"""
    if pd.isna(text):
        return text

    if not isinstance(text, str):
        return text

    # First, handle HTML entities
    text = html.unescape(text)

    # Common HTML entities that html.unescape handles:
    # &amp; -> &
    # &gt; -> >
    # &lt; -> <
    # &quot; -> "
    # &apos; -> '
    # &nbsp; -> (non-breaking space)
    # &#39; -> '
    # &#x27; -> '
    # And many more...

    # Comprehensive replacements for mojibake (garbled text)
    replacements = {
    # Punctuation and quotes
    '\u201a\u00c4\u00ec': '\u2014',  # em dash
    '\u201a\u00c4\u00ee': '\u2013',  # en dash
    '\u201a\u00c4\u00f4': "'",  # apostrophe
    '\u201a\u00c4\u00f9': '\u201d',  # right double quote
    '\u201a\u00c4\u00fa': '\u201c',  # alternative left double quote
    '\u201a\u00c4\u00fb': '\u201d',  # alternative right double quote
    '\u201a\u00c4\u00f2': '\u2018',  # left single quote
    '\u201a\u00c4\u00b6': '\u201c',  # another quote variant
    '\u201a\u00c4\u2020': ' ',  # non-breaking space
    '\u201a\u00c4\u00b0': '\u2026',  # ellipsis
    '\u201a\u00c4\u00a2': '\u2022',  # bullet point
    '\u201a\u25cb\u00e8': '\u25cf',  # filled circle
    '\u201a\u00f1\u221e': '\u00b7',  # middle dot

    # Arrows (all directions)
    '\u201a\u00dc\u00ed': '\u2192',  # right arrow
    '\u201a\u00dc\u00ea': '\u2190',  # left arrow
    '\u201a\u00dc\u00eb': '\u2191',  # up arrow
    '\u201a\u00dc\u00ec': '\u2193',  # down arrow
    '\u201a\u00e1\u00ed': '\u2194',  # left-right arrow
    '\u201a\u00e1\u00eb': '\u2195',  # up-down arrow
    '\u201a\u00e1\u00dc': '\u21d0',  # left double arrow
    '\u201a\u00e1\u00ec': '\u21d3',  # down double arrow
    '\u201a\u00e1\u00ee': '\u21d4',  # left-right double arrow
    '\u201a\u00dc\u00f1': '\u2196',  # northwest arrow
    '\u201a\u00dc\u00f3': '\u2197',  # northeast arrow
    '\u201a\u00dc\u00f4': '\u2198',  # southeast arrow
    '\u201a\u00dc\u00f2': '\u2199',  # southwest arrow

    # Mathematical and technical symbols
    '\u221a\u00f3': '\u00d7',   # multiplication sign
    '\u221a\u2211': '\u00f7',   # division sign
    '\u00ac\u00b1': '\u00b1',   # plus-minus
    '\u201a\u2030\u00e0': '\u2248',  # approximately equal
    '\u201a\u2030\u00a7': '\u2264',  # less than or equal
    '\u201a\u2030\u2022': '\u2265',  # greater than or equal
    '\u201a\u2030\u2020': '\u2260',  # not equal
    '\u201a\u2208\u00fb': '\u221e',  # infinity
    '\u201a\u2208\u00f6': '\u221a',  # square root
    '\u00ac\u221e': '\u00b0',   # degree symbol
    '\u00ac\u00b5': '\u00b5',   # micro sign
    '\u201a\u0132\u00a2': '\u2122',  # trademark
    '\u00ac\u00c6': '\u00ae',   # registered trademark
    '\u00ac\u00a9': '\u00a9',   # copyright

    # Currency symbols
    '\u201a\u00c7\u00a8': '\u20ac',  # euro
    '\u00ac\u00a3': '\u00a3',   # pound
    '\u00ac\u2022': '\u00a5',   # yen
    '\u00ac\u00a2': '\u00a2',   # cent
    '\u201a\u00c7\u03a9': '\u20b9',  # rupee

    # Common accented characters (French)
    '\u221a\u00a9': '\u00e9',   # e with acute
    '\u221a\u00ae': '\u00e8',   # e with grave
    '\u221a\u2122': '\u00ea',   # e with circumflex
    '\u221a\u00b4': '\u00eb',   # e with diaeresis
    '\u221a\u2020': '\u00e0',   # a with grave
    '\u221a\u00a2': '\u00e2',   # a with circumflex
    '\u221a\u00a7': '\u00e4',   # a with diaeresis
    '\u221a\u00df': '\u00e7',   # c with cedilla
    '\u221a\u00a5': '\u00ee',   # i with circumflex
    '\u221a\u00d8': '\u00ef',   # i with diaeresis
    '\u221a\u00a8': '\u00ed',   # i with acute
    '\u221a\u2202': '\u00f6',   # o with diaeresis
    '\u221a\u2264': '\u00f2',   # o with grave
    '\u221a\u2265': '\u00f3',   # o with acute
    '\u221a\u03c0': '\u00f9',   # u with grave
    '\u221a\u00aa': '\u00fb',   # u with circumflex
    '\u221a\u00ba': '\u00fc',   # u with diaeresis
    '\u221a\u222b': '\u00fa',   # u with acute
    '\u221a\u00b1': '\u00f1',   # n with tilde

    # Capital accented characters
    '\u221a\u00c4': '\u00c0',   # A with grave
    '\u221a\u00c7': '\u00c1',   # A with acute
    '\u221a\u00d1': '\u00c3',   # A with tilde
    '\u221a\u00e0': '\u00c8',   # E with grave
    '\u221a\u00e2': '\u00ca',   # E with circumflex
    '\u221a\u00e1': '\u00cb',   # E with diaeresis
    '\u221a\u00e7': '\u00c7',   # C with cedilla
    '\u221a\u00eb': '\u00ce',   # I with circumflex
    '\u221a\u00e8': '\u00cf',   # I with diaeresis
    '\u221a\u00ee': '\u00d4',   # O with circumflex
    '\u221a\u00f1': '\u00d6',   # O with diaeresis
    '\u221a\u00f4': '\u00d9',   # U with grave
    '\u221a\u00f5': '\u00da',   # U with acute
    '\u221a\u00f6': '\u00db',   # U with circumflex
    '\u221a\u00fa': '\u00dc',   # U with diaeresis

    # German characters
    '\u221a\u00fc': '\u00df',   # German sharp s

    # Spanish/Portuguese specific
    '\u221a\u00b0': '\u00e1',   # a with acute
    '\u221a\u00ac': '\u00ed',   # i with acute
    '\u221a\u00a3': '\u00e3',   # a with tilde
    '\u221a\u00b5': '\u00f5',   # o with tilde
    '\u00ac\u00b0': '\u00aa',   # feminine ordinal
    '\u00ac\u222b': '\u00ba',   # masculine ordinal

    # Pipe and box drawing characters
    '|': '|',    # pipe (sometimes gets corrupted)
    '\u201a\u00ee\u00c7': '\u2502',  # vertical line
    '\u201a\u00ee\u00c4': '\u2500',  # horizontal line
    '\u201a\u00ee\u00c9': '\u250c',  # top-left corner
    '\u201a\u00ee\u00c6': '\u2510',  # top-right corner
    '\u201a\u00ee\u00f6': '\u2514',  # bottom-left corner
    '\u201a\u00ee\u00f2': '\u2518',  # bottom-right corner
    '\u201a\u00ee\u00fa': '\u251c',  # left T
    '\u201a\u00ee\u00a7': '\u2524',  # right T
    '\u201a\u00ee\u00d8': '\u252c',  # top T
    '\u201a\u00ee\u2534': '\u2534',  # bottom T
    '\u201a\u00ee\u00ba': '\u253c',  # cross

    # Fractions and special numbers
    '\u00ac\u03a9': '\u00bd',   # one half
    '\u00ac\u00ba': '\u00bc',   # one quarter
    '\u00ac\u00e6': '\u00be',   # three quarters
    '\u201a\u2208\u00d6': '\u2153',  # one third
    '\u201a\u2208\u00dc': '\u2154',  # two thirds
    '\u201a\u2208\u00f5': '\u215b',  # one eighth

    # Other common symbols
    '\u00ac\u00df': '\u00a7',   # section sign
    '\u00ac\u2202': '\u00b6',   # pilcrow (paragraph sign)
    '\u00ac\u00a5': '\u00a6',   # broken bar
    '\u00ac\u00a8': '\u00ac',   # not sign
    '\u201a\u00f1\u2202': '\u25ca',  # lozenge
    '\u201a\u00f1\u00e3': '\u2666',  # diamond
    '\u201a\u2580\u00e4': '\u2660',  # spade
    '\u201a\u2580\u00e5': '\u2663',  # club
    '\u201a\u2580\u00c9': '\u2665',  # heart
    '\u201a\u2580\u00c7': '\u2666',  # diamond (alternative)

    # Check marks and X marks
    '\u201a\u0178\u00ec': '\u2713',  # check mark
    '\u201a\u0178\u00ee': '\u2717',  # X mark
    '\u201a\u0178\u00d6': '\u2714',  # heavy check mark
    '\u201a\u0178\u00f2': '\u2718',  # heavy X mark

    # Common emoji-like symbols
    '\u201a\u00f2\u00b1': '\u263a',  # smiley face
    '\u201a\u00f2\u2020': '\u2639',  # frowny face
    '\u201a\u00f2\u00dc': '\u2605'   # star
    }

    # Apply replacements
    for wrong, correct in replacements.items():
        text = text.replace(wrong, correct)

    # Additional cleanup for any remaining odd characters
    # Remove zero-width characters
    text = text.replace('\u200b', '')  # zero-width space
    text = text.replace('\ufeff', '')  # zero-width no-break space
    text = text.replace('\u200c', '')  # zero-width non-joiner
    text = text.replace('\u200d', '')  # zero-width joiner

    return text


def fix_encoding_with_ftfy(text):
    """
    Use the ftfy library for the most robust fixing.
    Install with: pip install ftfy
    """
    try:
        import ftfy
        if pd.isna(text):
            return text
        if not isinstance(text, str):
            return text
        # First unescape HTML entities, then fix encoding
        text = html.unescape(text)
        return ftfy.fix_text(text)
    except ImportError:
        # Fall back to manual fix if ftfy not installed
        print("Consider installing ftfy for better results: pip install ftfy")
        return fix_encoding_issues(text)


def read_and_clean_excel(filepath, use_ftfy=False):
    """
    Read Excel file and clean all encoding issues

    Args:
        filepath: Path to Excel file
        use_ftfy: Use ftfy library if available (more comprehensive)
    """
    # Read the Excel file
    try:
        # First try with UTF-8
        df = pd.read_excel(filepath, engine='openpyxl')
    except:
        try:
            # If that fails, try with latin-1
            df = pd.read_excel(filepath, engine='openpyxl', encoding='latin-1')
        except:
            # Last resort - just read it and we'll fix encoding after
            df = pd.read_excel(filepath)

    # Strip whitespace from column names to avoid KeyError on lookups
    df.columns = df.columns.str.strip()

    # Choose the fixing function
    fix_func = fix_encoding_with_ftfy if use_ftfy else fix_encoding_issues

    # Apply the fix to all string columns
    for col in df.columns:
        if df[col].dtype == 'object':  # String columns
            df[col] = df[col].apply(fix_func)

    return df


def remap_dataframe_headers(df, header_mapping: dict):
    """Rename DataFrame columns based on header_mapping {code_name: excel_name}.
    If the Excel column matches excel_name, it is renamed to code_name.
    Columns not in the mapping are left unchanged.

    Args:
        df: pandas DataFrame
        header_mapping: dict mapping code-expected name -> actual Excel header name

    Returns:
        The DataFrame with renamed columns (modified in-place)
    """
    if not header_mapping:
        return df
    # Build reverse map: {excel_name: code_name}
    rename_map = {}
    for code_name, excel_name in header_mapping.items():
        if excel_name in df.columns:
            rename_map[excel_name] = code_name
    if rename_map:
        df.rename(columns=rename_map, inplace=True)
    return df


def flatten_opportunity_to_row(data: Dict[str, Any]) -> Dict[str, str]:
    """
    Flatten opportunity JSON into a single row dictionary.

    Structure:
    - Basic info: opportunity_name, opportunity_code, account_name, account_code
    - Overall: overall_score, overall_rating, overall_assessment, close_plan_assessment
    - Probability: probability_score, probability_rationale, what_will_increase_probability_assessment
    - For each MEDDPICC section: {section}_score, {section}_comments, {section}_areas_to_improve + Q&A
    - For 3WHYs: 3whys_score, 3whys_comments, 3whys_areas_to_improve + individual scores + Q&A
    - For CLOSE_PLAN: close_plan_score, close_plan_comments, close_plan_areas_to_improve (ignoring details)

    Args:
        data: Opportunity data dictionary

    Returns:
        Flattened dictionary suitable for CSV row
    """
    row = {}

    # ===== 1. BASIC IDENTIFYING INFORMATION =====
    row['opportunity_name'] = remove_commas(data.get('opportunity_name', 'N/A'))
    row['opportunity_code'] = remove_commas(data.get('opportunity_code', 'N/A'))
    row['account_name'] = remove_commas(data.get('account_name', 'N/A'))
    row['account_code'] = remove_commas(data.get('account_code', 'N/A'))

    # ===== 2. OVERALL SCORES AND ASSESSMENTS =====
    overall_score = data.get('overall_score', {})
    if isinstance(overall_score, dict):
        row['overall_score'] = str(overall_score.get('total', 0))
        row['overall_max'] = str(overall_score.get('max', 120))
    else:
        row['overall_score'] = '0'
        row['overall_max'] = '120'

    row['overall_rating'] = remove_commas(data.get('overall_rating', 'N/A'))

    # Handle overall_assessment - can be dict or string
    overall_assessment = data.get('overall_assessment', 'N/A')
    if isinstance(overall_assessment, dict):
        working = overall_assessment.get('positive', '')
        to_review = overall_assessment.get('to_review', '')
        assessment_text = f"POSITIVE: {working} | TO REVIEW: {to_review}"
        row['overall_assessment'] = remove_commas(assessment_text)
    else:
        row['overall_assessment'] = remove_commas(overall_assessment)

    # Handle close_plan_assessment - can be dict or string
    close_plan_assessment = data.get('close_plan_assessment', 'N/A')
    if isinstance(close_plan_assessment, dict):
        working = close_plan_assessment.get('positive', '')
        to_review = close_plan_assessment.get('to_review', '')
        assessment_text = f"POSITIVE: {working} | TO REVIEW: {to_review}"
        row['close_plan_assessment'] = remove_commas(assessment_text)
    else:
        row['close_plan_assessment'] = remove_commas(close_plan_assessment)

    # ===== 3. PROBABILITY SCORES AND ASSESSMENTS =====
    probability_score = data.get('probability_score', {})
    if isinstance(probability_score, dict):
        row['probability_score'] = str(probability_score.get('probability', 0))
        row['probability_max'] = str(probability_score.get('max', 100))
        # Handle both "probability_rational" (typo) and "probability_rationale"
        row['probability_rationale'] = remove_commas(
            probability_score.get('probability_rational',
            probability_score.get('probability_rationale', 'N/A'))
        )

        # Handle what_will_increase_probability
        increase_prob = probability_score.get('what_will_increase_probability', [])
        if isinstance(increase_prob, list) and increase_prob:
            joined_areas = ' | '.join(remove_commas(a) for a in increase_prob if a)
            row['what_will_increase_probability_assessment'] = joined_areas
        else:
            row['what_will_increase_probability_assessment'] = 'N/A'
    else:
        row['probability_score'] = '0'
        row['probability_max'] = '100'
        row['probability_rationale'] = 'N/A'
        row['what_will_increase_probability_assessment'] = 'N/A'

    # ===== 4. MEDDPICC SECTIONS =====
    meddpicc_items = data.get('MEDDPICC', [])
    if isinstance(meddpicc_items, list):
        for item in meddpicc_items:
            if isinstance(item, dict):
                section_id = item.get('id', 'unknown')
                section_name = item.get('name', section_id)

                # Use MEDDPICC_ prefix for clarity
                prefix = f'MEDDPICC_{section_id}'

                # Score for this section
                row[f'{prefix}_score'] = str(item.get('score', -1))
                row[f'{prefix}_max'] = str(item.get('max', 10))

                # Comments for this section (AI assessment)
                comments = item.get('comments', '')
                row[f'{prefix}_comments'] = remove_commas(comments) if comments else 'N/A'

                # Areas to improve (suggestions)
                areas = item.get('areas_to_improve', [])
                if isinstance(areas, list) and areas:
                    joined_areas = ' | '.join(remove_commas(a) for a in areas if a)
                    row[f'{prefix}_areas_to_improve'] = joined_areas
                else:
                    row[f'{prefix}_areas_to_improve'] = 'N/A'

                # Examples
                examples = item.get('examples', [])
                if isinstance(examples, list) and examples:
                    joined_examples = ' | '.join(remove_commas(e) for e in examples if e)
                    row[f'{prefix}_examples'] = joined_examples
                else:
                    row[f'{prefix}_examples'] = 'N/A'

                # Manual Q&A percentage if available
                manual_score = item.get('manual_score', {})
                if isinstance(manual_score, dict):
                    row[f'{prefix}_qa_percentage'] = str(manual_score.get('percentage', -1))

                # Q&A assessment - questions become column names
                qa_assessment = item.get('qa_assessment', [])
                if isinstance(qa_assessment, list):
                    for qa in qa_assessment:
                        if isinstance(qa, dict) and 'question' in qa and 'answer' in qa:
                            # Simplify question for column name
                            question = qa['question']
                            # Create a shorter column name by removing common words
                            short_question = question.replace('?', '').replace("'", '')
                            short_question = short_question[:50] if len(short_question) > 50 else short_question
                            answer = remove_commas(qa['answer'])
                            column_name = f'{prefix}_qa_{short_question}'
                            row[column_name] = answer

    # ===== 5. 3WHYs SECTION =====
    whys_data = data.get('3WHYs', {})
    if isinstance(whys_data, dict):
        # Overall 3WHYs score
        row['3whys_score'] = str(whys_data.get('score', -1))
        row['3whys_max'] = str(whys_data.get('max', 30))

        # Overall 3WHYs comments (AI assessment)
        comments = whys_data.get('comments', '')
        row['3whys_comments'] = remove_commas(comments) if comments else 'N/A'

        # Overall 3WHYs areas to improve (suggestions)
        areas = whys_data.get('areas_to_improve', [])
        if isinstance(areas, list) and areas:
            joined_areas = ' | '.join(remove_commas(a) for a in areas if a)
            row['3whys_areas_to_improve'] = joined_areas
        else:
            row['3whys_areas_to_improve'] = 'N/A'

        # Examples
        examples = whys_data.get('examples', [])
        if isinstance(examples, list) and examples:
            joined_examples = ' | '.join(remove_commas(e) for e in examples if e)
            row['3whys_examples'] = joined_examples
        else:
            row['3whys_examples'] = 'N/A'

        # Manual Q&A percentage if available
        manual_score = whys_data.get('manual_score', {})
        if isinstance(manual_score, dict):
            row['3whys_qa_percentage'] = str(manual_score.get('percentage', 0))

        # Individual WHY scores and details from details array
        details = whys_data.get('details', [])
        if isinstance(details, list):
            for detail in details:
                if isinstance(detail, dict):
                    detail_id = detail.get('id', 'unknown')

                    # Score for this specific WHY
                    row[f'3whys_{detail_id}_score'] = str(detail.get('score', -1))

                    # Comments for this specific WHY
                    comments = detail.get('comments', '')
                    row[f'3whys_{detail_id}_comments'] = remove_commas(comments) if comments else 'N/A'

                    # Areas to improve for this specific WHY
                    areas = detail.get('areas_to_improve', [])
                    if isinstance(areas, list) and areas:
                        joined_areas = ' | '.join(remove_commas(a) for a in areas if a)
                        row[f'3whys_{detail_id}_areas_to_improve'] = joined_areas
                    else:
                        row[f'3whys_{detail_id}_areas_to_improve'] = 'N/A'

                    # Examples for this specific WHY
                    examples = detail.get('examples', [])
                    if isinstance(examples, list) and examples:
                        joined_examples = ' | '.join(remove_commas(e) for e in examples if e)
                        row[f'3whys_{detail_id}_examples'] = joined_examples

        # 3WHYs Q&A assessment
        qa_assessment = whys_data.get('qa_assessment', [])
        if isinstance(qa_assessment, list):
            for qa in qa_assessment:
                if isinstance(qa, dict) and 'question' in qa and 'answer' in qa:
                    # Simplify question for column name
                    question = qa['question']
                    short_question = question.replace('?', '').replace("'", '')
                    short_question = short_question[:50] if len(short_question) > 50 else short_question
                    answer = remove_commas(qa['answer'])
                    column_name = f'3whys_qa_{short_question}'
                    row[column_name] = answer

    # ===== 6. CLOSE_PLAN SECTION (WITHOUT DETAILS) =====
    close_plan = data.get('CLOSE_PLAN', {})
    if isinstance(close_plan, dict):
        # Overall CLOSE_PLAN score
        row['close_plan_score'] = str(close_plan.get('score', -1))
        row['close_plan_max'] = str(close_plan.get('max', 10))

        # CLOSE_PLAN comments
        comments = close_plan.get('comments', '')
        row['close_plan_comments'] = remove_commas(comments) if comments else 'N/A'

        # Areas to improve
        areas = close_plan.get('areas_to_improve', [])
        if isinstance(areas, list) and areas:
            joined_areas = ' | '.join(remove_commas(a) for a in areas if a)
            row['close_plan_areas_to_improve'] = joined_areas
        else:
            row['close_plan_areas_to_improve'] = 'N/A'

        # Examples
        examples = close_plan.get('examples', [])
        if isinstance(examples, list) and examples:
            joined_examples = ' | '.join(remove_commas(e) for e in examples if e)
            row['close_plan_examples'] = joined_examples
        else:
            row['close_plan_examples'] = 'N/A'

        # NOTE: Explicitly ignoring the 'details' subsection per requirement
        # We do NOT process close_plan.get('details', [])

    # ===== 7. DATA QUALITY WARNINGS =====
    warnings = data.get('data_quality_warnings', [])
    if isinstance(warnings, list) and warnings:
        joined_warnings = ' | '.join(remove_commas(w) for w in warnings if w)
        row['data_quality_warnings'] = joined_warnings
    else:
        row['data_quality_warnings'] = 'N/A'

    return row


def clean_json_header_for_csv(json_header: List[str]) -> list[str]:
    """
    Clean JSON header keys to be suitable for CSV column names.

    Args:
        json_header: List of JSON keys
    """
    cleaned_header = []
    i:int=0
    for key in json_header:
        i=i+1
        # Replace spaces and hyphens with underscores, convert to lowercase
        clean_key = key.replace(' ', '_').replace('-', '_').lower()
        # Remove commas and normalize whitespace
        clean_key = str(clean_key).replace(',', '').replace('\r', ' ').replace('\n', ' ').strip()
        clean_key = re.sub(r'\s+', ' ', clean_key)
        # Remove straight and smart double-quotes, then normalize spaces/hyphens to underscores
        clean_key = str(key).replace('\u201c', '').replace('\u201d', '').replace('"', '')
        clean_key = clean_key.replace(' ', '_').replace('-', '_').lower()
        # Collapse repeated underscores and strip leading/trailing underscores or dots
        clean_key = re.sub(r'_+', '_', clean_key).strip('_.')
        #truncate to 200 characters and add str(i) to make sure I do not have duplicates
        clean_key = clean_key[:200] + "-"+str(i)
        cleaned_header.append(clean_key)

    return cleaned_header


def write_to_csv(json_data: Union[str, Dict], output_filename: str,
                 exclude_keys: List[str] = None) -> bool:
    """
    Write opportunity JSON data to CSV file (one row per opportunity).
    Preserves special characters like £ in the output.

    CSV Structure per row:
    - Basic: opportunity_name, opportunity_code, account_name, account_code
    - Overall: overall_score, overall_rating, overall_assessment, close_plan_assessment
    - Probability: probability_score, probability_rationale, what_will_increase_probability_assessment
    - Per MEDDPICC section: {section}_score, {section}_comments, {section}_areas_to_improve, {section}_examples
    - Per Q&A: {section}_qa_{question} = answer
    - 3WHYs: overall + individual (why_change, why_now, why_us) with scores, comments, areas
    - CLOSE_PLAN: score, comments, areas_to_improve, examples (details ignored)

    Args:
        json_data: JSON string or dictionary to write
        output_filename: Path to the output CSV file
        exclude_keys: List of top-level keys to exclude (not used in this version)

    Returns:
        bool: True if successful, False otherwise
    """
    result:bool = False
    try:
        # Parse JSON if it's a string
        if isinstance(json_data, str):
            try:
                data = json.loads(json_data)
            except json.JSONDecodeError as e:
                print(f"write_to_csv()-Error: Invalid JSON string - {e}")
                return result
        elif isinstance(json_data, dict):
            data = json_data
        else:
            print(f"write_to_csv()-Error: json_data must be a string or dictionary, got {type(json_data)}")
            return result

        # Flatten the opportunity to a single row
        row_data: Dict[str, str] = flatten_opportunity_to_row(data)
        #print("Debug: Flattened row data keys:")
        key_list = list(row_data.keys())
        #print("json_header:list[str]=" + str(key_list))

        # Check if file exists and has content
        file_exists = os.path.isfile(output_filename)
        file_has_content = file_exists and os.path.getsize(output_filename) > 0

        print(f"Debug: File exists: {file_exists}, Has content: {file_has_content}")

        json_header:list[str] = []
        csv_header:list[str] = []

        json_header:list[str]=['opportunity_name', 'opportunity_code', 'account_name', 'account_code', 'overall_score', 'overall_max', 'overall_rating', 'overall_assessment', 'close_plan_assessment', 'probability_score', 'probability_max', 'probability_rationale', 'what_will_increase_probability_assessment', 'MEDDPICC_metrics_score', 'MEDDPICC_metrics_max', 'MEDDPICC_metrics_comments', 'MEDDPICC_metrics_areas_to_improve', 'MEDDPICC_metrics_examples', 'MEDDPICC_metrics_qa_percentage', 'MEDDPICC_metrics_qa_Are the customers KPIs or metrics specific and mea', 'MEDDPICC_metrics_qa_If the previous question is a yes is there more th', 'MEDDPICC_metrics_qa_Is the target improvement clearly defined (e.g. %r', 'MEDDPICC_metrics_qa_Is the potential ROI of the solution documented an', 'MEDDPICC_metrics_qa_Are metrics used as differentiators in the **Why A', 'MEDDPICC_economic_buyer_score', 'MEDDPICC_economic_buyer_max', 'MEDDPICC_economic_buyer_comments', 'MEDDPICC_economic_buyer_areas_to_improve', 'MEDDPICC_economic_buyer_examples', 'MEDDPICC_economic_buyer_qa_percentage', 'MEDDPICC_economic_buyer_qa_Is the Economic Buyer identified and their role co', 'MEDDPICC_economic_buyer_qa_Are the buyers personal priorities or concerns cap', 'MEDDPICC_decision_criteria_score', 'MEDDPICC_decision_criteria_max', 'MEDDPICC_decision_criteria_comments', 'MEDDPICC_decision_criteria_areas_to_improve', 'MEDDPICC_decision_criteria_examples', 'MEDDPICC_decision_criteria_qa_percentage', 'MEDDPICC_decision_criteria_qa_Are the evaluation criteria listed and assigned re', 'MEDDPICC_decision_criteria_qa_Are both mandatory and preferred criteria flagged ', 'MEDDPICC_decision_criteria_qa_Are all decision criteria clear and complete and c', 'MEDDPICC_decision_criteria_qa_Is the criteria list aligned with the **Why do Any', 'MEDDPICC_decision_process_score', 'MEDDPICC_decision_process_max', 'MEDDPICC_decision_process_comments', 'MEDDPICC_decision_process_areas_to_improve', 'MEDDPICC_decision_process_examples', 'MEDDPICC_decision_process_qa_percentage', 'MEDDPICC_decision_process_qa_Is there a clear step-by-step outline of the decis', 'MEDDPICC_decision_process_qa_Are major approval milestones and dependencies cal', 'MEDDPICC_decision_process_qa_Is the decision process owner named', 'MEDDPICC_decision_process_qa_Are blockers and bottlenecks or potential process ', 'MEDDPICC_decision_process_qa_Is timing for each phase agreed upfront and consid', 'MEDDPICC_procurement_process_score', 'MEDDPICC_procurement_process_max', 'MEDDPICC_procurement_process_comments', 'MEDDPICC_procurement_process_areas_to_improve', 'MEDDPICC_procurement_process_examples', 'MEDDPICC_procurement_process_qa_percentage', 'MEDDPICC_procurement_process_qa_Is the legal/procurement/contracting process descr', 'MEDDPICC_procurement_process_qa_Are legal/procurement requirements and responsible', 'MEDDPICC_procurement_process_qa_Are administrative and policy and/or compliance re', 'MEDDPICC_procurement_process_qa_Is the timing for the paper process included in th', 'MEDDPICC_procurement_process_qa_Are hurdles or risks (e.g. compliance or signature', 'MEDDPICC_identify_pain_score', 'MEDDPICC_identify_pain_max', 'MEDDPICC_identify_pain_comments', 'MEDDPICC_identify_pain_areas_to_improve', 'MEDDPICC_identify_pain_examples', 'MEDDPICC_identify_pain_qa_percentage', 'MEDDPICC_identify_pain_qa_Is the pain statement specific and quantified and ', 'MEDDPICC_identify_pain_qa_Is the sense of urgency agreed upon and documented', 'MEDDPICC_identify_pain_qa_Are the impact and consequences of **no change** d', 'MEDDPICC_identify_pain_qa_Is pain linked directly to prioritized business ob', 'MEDDPICC_compelling_event_score', 'MEDDPICC_compelling_event_max', 'MEDDPICC_compelling_event_comments', 'MEDDPICC_compelling_event_areas_to_improve', 'MEDDPICC_compelling_event_examples', 'MEDDPICC_compelling_event_qa_percentage', 'MEDDPICC_compelling_event_qa_Is a specific and time-bound event or deadline cle', 'MEDDPICC_compelling_event_qa_Has the prospect or buyer articulated the conseque', 'MEDDPICC_compelling_event_qa_Is there clear evidence that this event is recogni', 'MEDDPICC_compelling_event_qa_Has the timeline for this event been integrated in', 'MEDDPICC_compelling_event_qa_Does the MEDDPICC qualification reference the comp', 'MEDDPICC_champion_score', 'MEDDPICC_champion_max', 'MEDDPICC_champion_comments', 'MEDDPICC_champion_areas_to_improve', 'MEDDPICC_champion_examples', 'MEDDPICC_champion_qa_percentage', 'MEDDPICC_champion_qa_Is a champion identified by name and title and rol', 'MEDDPICC_champion_qa_Is the champion level of influence and support des', '3whys_score', '3whys_max', '3whys_comments', '3whys_areas_to_improve', '3whys_examples', '3whys_qa_percentage', '3whys_why_score', '3whys_why_comments', '3whys_why_areas_to_improve', '3whys_why_examples', '3whys_why_now_score', '3whys_why_now_comments', '3whys_why_now_areas_to_improve', '3whys_why_now_examples', '3whys_why_solution_fit_score', '3whys_why_us_comments', '3whys_why_us_areas_to_improve', '3whys_why_us_examples', '3whys_qa_Why Change - Is there a quantified business pain o', '3whys_qa_Why Now - Is there a time-bound trigger (e.g. plan', '3whys_qa_Why Us - Do the key decision-makers agree tha', '3whys_qa_Why Us - Are solution differentiators relevant', 'close_plan_score', 'close_plan_max', 'close_plan_comments', 'close_plan_areas_to_improve', 'close_plan_examples', 'data_quality_warnings']

        #sprint("\n*** HEADER OF THE CSV ************")
        csv_header = clean_json_header_for_csv(json_header)

        if not file_has_content:
            # Write header properly
            with open(output_filename, 'w', newline='', encoding='utf-8-sig') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=json_header)
                writer.writeheader()

        # Write data properly
        complete_row: Dict[str, str] = {}
        for header in json_header:
            if header.startswith('3whys'):
                pass
            val = row_data.get(header)  # returns None if key exists with None or key missing
            if val is None:
                complete_row[header] = 0
                print(f"DEBUG: header missing or None -> '{header}' (filled with '0')")
            else:
                complete_row[header] = val

        # Still remove commas if needed
        for key in complete_row:
            complete_row[key] = remove_commas(complete_row[key])

        with open(output_filename, 'a', newline='', encoding='utf-8-sig') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=json_header)
            writer.writerow(complete_row)

        return True

    except PermissionError:
        print(f"Error: Permission denied to write to {output_filename}")
        return False
    except IOError as e:
        print(f"Error: IO error occurred - {e}")
        return False
    except Exception as e:
        print(f"Error: Unexpected error occurred - {e}")
        import traceback
        traceback.print_exc()
        return False
