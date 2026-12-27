# ------------------------------------------------------------------------------
# File:          json_utils.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
from json_repair import repair_json
import json

# Clean the text for ReportLab
def clean_reportlab_text(text:str) -> str:
    if text is None:
        return ""
    
    # Convert to string and escape XML characters
    from xml.sax.saxutils import escape
    text = str(text)
    
    # Fix corrupted UTF-8 characters from your JSON
    text = text.replace('â€™', "'")
    text = text.replace('â€œ', '"')
    text = text.replace('â€', '"')
    text = text.replace('â—‹', '•')
    
    # Remove any existing XML/HTML tags
    import re
    text = re.sub(r'<[^>]*>', '', text)
    
    # Escape XML special characters
    text = escape(text)
    return text

def add_field(json_str: str, key: str, value: str) -> str:
    """
    Takes a JSON string, adds a new field, and returns a new JSON string.

    Args:
        json_str (str): The original JSON string.
        key (str): The key to add.
        value (str): The value to assign to the new key.

    Returns:
        str: A new JSON string with the additional field.
    """
    try:
        # Parse into Python dict/list
        data = json.loads(json_str)
        
        if isinstance(data, dict):
            data[key] = value
        else:
            print(f"add_field() ERROR: Top-level JSON must be an object to add a key.")
        # Dump back to JSON string
        return json.dumps(data, ensure_ascii=False)
    
    except json.JSONDecodeError as e:
        print(f"add_field() ERROR: Invalid JSON input: {e}")

    return json_str

def is_valid_json(json_str: str) -> bool:
    """
    Checks if a string is valid JSON.

    Args:
        json_str (str): The JSON string to validate.

    Returns:
        bool: True if valid JSON, False otherwise.
    """
    try:
        json.loads(json_str)
        return True
    except json.JSONDecodeError:
        return False

def clean_json_from_fences(text_blob: str) -> str:
    """
    Extracts a JSON object string from a larger text block that might contain Markdown fences.

    This function finds the first occurrence of '{' and the last occurrence of '}'
    and returns the substring between them (inclusive). It's designed to reliably clean up
    outputs from Large Language Models that wrap JSON in ```json ... ``` or other text.

    Args:
        text_blob: The raw string which may contain JSON and surrounding text/fences.

    Returns:
        A string that is a clean, parsable JSON object. 
        None if the string is not a json object 
                i.e. if it does not start with "{" and end with "}"

    """
    # Find the index of the first opening curly brace
    start_index = text_blob.find('{')
    end_index = text_blob.rfind('}')

    if start_index == -1 or end_index ==-1 or end_index < start_index:
        json_string = None
    else:
        json_string = text_blob[start_index : end_index + 1]

    return json_string

def fix_json_if_wrong(the_json_string: str) -> str | None:
    """
    Checks if JSON is valid, and if not, attempts to repair it.
    
    Args:
        json_string (str): The JSON string to check and potentially fix.
    
    Returns:
        str: The original string if valid, repaired string if fixable, None if unfixable.
    """
    json_string: str=clean_json_from_fences(the_json_string)
    if not json_string or not json_string.strip():
        return None
        
    try:
        # Try normal parsing first
        json.loads(json_string)
        # Remove escaped quotes that may cause issues with reporting code
        json_string = json_string.replace('\\"', '')
        return json_string  # Already valid, return as-is
    except json.JSONDecodeError:
        # If that fails, try to repair and parse
        try:
            repaired = repair_json(json_string)
            # Verify the repair worked by attempting to parse

            json.loads(repaired)
            # Remove escaped quotes that may cause issues with reporting code
            repaired = repaired.replace('\\"', '')
            return repaired
        except Exception as e:
            print(f"fix_json_if_wrong() ERROR: Could not parse or repair JSON - {e}")
            return None

def main():
    """Test suite for all JSON utility functions."""
    print("=" * 60)
    print("JSON UTILITIES TEST SUITE")
    print("=" * 60)
    
    # Test 1: add_field function
    print("\n1. Testing add_field function:")
    print("-" * 30)
    
    valid_json = '{"name": "Alice", "age": 25}'
    result = add_field(valid_json, "city", "New York")
    print(f"Original: {valid_json}")
    print(f"Added field 'city': {result}")
    
    # Test with invalid JSON for add_field
    try:
        invalid_json = '{"name": "Bob", age: 30,}'  # malformed
        add_field(invalid_json, "job", "Engineer")
    except ValueError as e:
        print(f"Expected error with malformed JSON: {e}")
    
    # Test 2: is_valid_json function
    print("\n2. Testing is_valid_json function:")
    print("-" * 30)
    
    test_cases = [
        ('{"valid": true}', "Valid JSON"),
        ('{"name": "John", "age": 30}', "Valid JSON"),
        ('{"invalid": }', "Invalid JSON - missing value"),
        ('{"name": "John", age: 30}', "Invalid JSON - unquoted key"),
        ('[1, 2, 3]', "Valid JSON array"),
        ('not json at all', "Invalid JSON - not JSON"),
    ]
    
    for json_str, description in test_cases:
        is_valid = is_valid_json(json_str)
        print(f"{description}: {json_str[:30]:<30} -> {'✓ Valid' if is_valid else '✗ Invalid'}")
    
    # Test 3: clean_json_from_fences function
    print("\n3. Testing clean_json_from_fences function:")
    print("-" * 30)
    
    fence_examples = [
        '```json\n{"name": "John", "age": 30}\n```',
        'Here is some JSON: {"user": "Alice", "role": "admin"} and that\'s it.',
        'Some text before\n{"data": [1, 2, 3], "status": "ok"}\nSome text after',
        '```\n{"config": {"debug": true, "version": "1.0"}}\n```',
    ]
    
    for i, text_blob in enumerate(fence_examples, 1):

        cleaned = clean_json_from_fences(text_blob)

        if cleaned is not None:
            print(f"Example {i}:")
            print(f"  Input: {repr(text_blob[:50])}...")
            print(f"  Extracted: {cleaned}")
        else:
            print(f"Example {i}: Error - NO bracckets found in JSON")
    
    # Test 4: Integration test - combining functions
    print("\n4. Integration Test:")
    print("-" * 30)

    # Simulate LLM output with malformed JSON in fences
    llm_output = '''
    Here's the user data you requested:

    ```json
    {
        name: "Sarah",
        age: 28,
        skills: ["Python", "JavaScript", "Go",],
        active: true,
    }
    ```

    This should work for your application.
    '''

    try:
        # Step 1: Clean from fences
        cleaned = clean_json_from_fences(llm_output)

        if cleaned is not None:
            print(f"Step 1 - Cleaned from fences: {cleaned}")

            # Step 2: Fix and verify
            fixed = fix_json_if_wrong(cleaned)
            if fixed:
                print(f"Step 2 - Fixed JSON: {fixed}")

                # Step 3: Add a field
                json_with_field = add_field(fixed, "department", "Engineering")
                print(f"Step 3 - Added department field: {json_with_field}")

                # Step 4: Verify it's valid
                is_valid = is_valid_json(json_with_field)
                print(f"Step 4 - Final validation: {'✓ Valid' if is_valid else '✗ Invalid'}")
        else:
            print("Error: not a valid JSON contained in the string")

    except Exception as e:
        print(f"Integration test failed: {e}")

    # Test 5: fix_json_if_wrong function
    print("\n5. Testing fix_json_if_wrong function:")
    print("-" * 30)
    
    fix_test_cases = [
        # Valid JSON - should return unchanged
        ('{"name": "John", "age": 30}', "Valid JSON (should return unchanged)"),
        ('[1, 2, 3, 4]', "Valid JSON array (should return unchanged)"),
        ('true', "Valid JSON boolean (should return unchanged)"),
        ('"hello world"', "Valid JSON string (should return unchanged)"),
        ('42', "Valid JSON number (should return unchanged)"),
        
        # Fixable JSON - should return repaired version
        ('{"name": "John", age: 30}', "Missing quotes around key"),
        ('{"name": "John", "age": 30,}', "Trailing comma in object"),
        ('[1, 2, 3,]', "Trailing comma in array"),
        ('{name: "John", age: 30}', "Multiple unquoted keys"),
        ('{"name": \'John\', "age": 30}', "Single quotes in values"),
        ('{"a": 1, "b": 2, "c": [1, 2, 3,], "d": true,}', "Multiple issues"),
        
        # Edge cases
        ('', "Empty string"),
        ('   ', "Whitespace only"),
        ('null', "Valid null"),
        ('{}', "Empty object"),
        ('[]', "Empty array"),
        
        # Unfixable cases
        ('{totally broken json', "Severely malformed JSON"),
        ('{"unclosed": "string}', "Unclosed string"),
        ('random text not json', "Not JSON at all"),
        ('{{{nested badly}', "Badly nested braces"),
    ]
    
    for json_str, description in fix_test_cases:
        print(f"\nTesting: {description}")
        print(f"Input: {repr(json_str)}")
        
        result = fix_json_if_wrong(json_str)
        
        if result is None:
            print("Result: None (unfixable)")
        elif result == json_str:
            print("Result: Unchanged (was already valid)")
            # Verify it's actually valid
            if is_valid_json(result):
                print("✓ Confirmed: Original was valid JSON")
            else:
                print("✗ Error: Function claims valid but JSON is invalid!")
        else:
            print(f"Result: Fixed to {repr(result)}")
            # Verify the fix worked
            if is_valid_json(result):
                print("✓ Confirmed: Fixed JSON is valid")
            else:
                print("✗ Error: Fixed JSON is still invalid!")
    
    print("\n" + "=" * 60)
    print("TEST SUITE COMPLETED")
    print("=" * 60)

if __name__ == "__main__":
    main()