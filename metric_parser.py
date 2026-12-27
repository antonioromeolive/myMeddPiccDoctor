# ------------------------------------------------------------------------------
# File:          metric_parser.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
import re
import json

def score_metrics(input_string):
    """
    Parse any single metrics section and return scored JSON with evaluation.
    """
    # Extract section title (first line that contains "METRICS")
    lines = input_string.split('\n')
    section_title = "METRICS"
    
    for line in lines:
        line = line.strip()
        if line and 'METRICS' in line.upper():
            section_title = line
            break
    
    # Extract questions and answers using regex
    pattern = r'(\d+)\)\s*([^?]+\?)\s*(Yes|No)'
    matches = re.findall(pattern, input_string, re.IGNORECASE)
    
    if not matches:
        return {"error": "No valid question-answer pairs found"}
    
    # Initialize results structure
    results = {
        "section_title": section_title,
        "metrics": {},
        "total_score": 0,
        "total_questions": len(matches),
        "average_score": 0.0,
        "evaluation": ""
    }
    
    # Process each question-answer pair
    for question_num, question_text, answer in matches:
        question_clean = question_text.strip()
        score = 1 if answer.lower() == 'yes' else 0
        
        results["metrics"][f"question_{question_num}"] = {
            "question": question_clean,
            "answer": answer,
            "score": score
        }
        
        results["total_score"] += score
    
    # Calculate average score
    results["average_score"] = round(results["total_score"] / results["total_questions"], 2)
    
    # Determine evaluation based on average score
    if results["average_score"] >= 0.8:
        results["evaluation"] = "Excellent"
    elif results["average_score"] >= 0.5:
        results["evaluation"] = "Fair"
    else:
        results["evaluation"] = "Poor"
    
    return results

def embed_metrics_in_account_plan(account_plan_json, metrics_data_dict, original_account_data=None):
    """
    Embed metric scores right after their corresponding sections in the account plan JSON.
    Maintains the original order and inserts metrics sections immediately after their related sections.
    Optionally adds original account data as a separate section.
    
    Args:
        account_plan_json (dict): The original account plan JSON structure
        metrics_data_dict (dict): Dictionary containing metric strings for each section
                                 Keys: 'strategic_priorities', 'initiatives', 'partners', 'use_cases', 'actions'
        original_account_data (str, optional): Original account data text to embed as a separate section
    
    Returns:
        dict: Updated account plan JSON with embedded metric scores and optional original data
    """
    
    # Define the mapping between metric types and JSON sections
    section_mapping = {
        'strategic_priorities': 'strategic_priorities',
        'initiatives': 'initiatives', 
        'partners': 'partners',
        'use_cases': 'use_cases',
        'actions': 'actions'
    }
    
    # Create ordered dictionary to maintain structure
    updated_json = {}
    
    # Process the original JSON in order and insert metrics after each corresponding section
    for key, value in account_plan_json.items():
        # Add the original section
        updated_json[key] = value
        
        # Check if this section has corresponding metrics to add
        for metric_type, json_section in section_mapping.items():
            if key == json_section and metric_type in metrics_data_dict:
                # Score the metrics
                metrics_result = score_metrics(metrics_data_dict[metric_type])
                
                # Insert metrics section right after the original section
                metrics_key = json_section + '_metrics'
                updated_json[metrics_key] = {
                    "metrics_summary": {
                        "section_title": metrics_result.get("section_title", ""),
                        "total_score": metrics_result.get("total_score", 0),
                        "total_questions": metrics_result.get("total_questions", 0),
                        "average_score": metrics_result.get("average_score", 0.0),
                        "evaluation": metrics_result.get("evaluation", "")
                    },
                    "detailed_metrics": metrics_result.get("metrics", {})
                }
                break  # Only add one metrics section per original section
    
    # Add original account data as the last section if provided
    if original_account_data:
        updated_json["original_account_data"] = {
            "description": "Original raw account plan data from the source system",
            "data": original_account_data
        }
    
    return updated_json

def embed_metrics_in_account_plan_json_string(json_string, metrics_data_dict, original_account_data=None):
    """
    Wrapper function that accepts and returns JSON strings instead of Python dictionaries.
    
    Args:
        json_string (str): The original account plan as a JSON string
        metrics_data_dict (dict): Dictionary containing metric strings for each section
        original_account_data (str, optional): Original account data text to embed
    
    Returns:
        str: Updated account plan as a JSON string with embedded metrics
    """
    try:
        account_plan_dict = json.loads(json_string)
        
        # Use the existing function
        result_dict = embed_metrics_in_account_plan(account_plan_dict, metrics_data_dict, original_account_data)
        
        # Convert back to JSON string
        return json.dumps(result_dict, indent=2, ensure_ascii=False)
        
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON string provided: {e}")
    except Exception as e:
        raise Exception(f"Error processing account plan: {e}")
    


# Example usage with sample data
if __name__ == "__main__":
    # Full account plan JSON (as provided in the document)
    full_account_plan = {
        "account_name": "Example Home Products Corp",
        "account_code": "001XX00000EXMPL01",
        "overall_score": {
            "total": 38,
            "max": 50
        },
        "overall_rating": "good",
        "overall_assessment": "The account plan demonstrates strong alignment with customer objectives and provides substantial clarity and measurability of strategic priorities and initiatives. However, there are areas where partner alignment, use case savings, and relationship mapping could be improved to maximize impact.",
        "criteria": [
            {
                "id": "alignment_with_customer_objectives",
                "name": "Alignment with Customer Objectives",
                "score": 8,
                "max": 10,
                "comments": "The strategic priorities and initiatives align well with the customer's objectives, with clear links to business outcomes.",
                "areas_to_improve": [
                    "Ensure all initiatives have corresponding opportunities to demonstrate full alignment.",
                    "Increase focus on how partners support specific strategic priorities."
                ]
            },
            {
                "id": "clarity_and_specificity",
                "name": "Clarity and Specificity",
                "score": 8,
                "max": 10,
                "comments": "The account plan is well-structured, with clear strategic priorities and initiatives. Descriptions are concise and actionable.",
                "areas_to_improve": [
                    "Provide additional specificity in linking opportunities to strategic initiatives.",
                    "Clarify partner roles and their contributions to each initiative."
                ]
            },
            {
                "id": "measurability",
                "name": "Measurability",
                "score": 7,
                "max": 10,
                "comments": "While measurable use cases are present, not all initiatives have clear KPIs or associated users and savings.",
                "areas_to_improve": [
                    "Define KPIs with baselines and targets for all initiatives.",
                    "Ensure majority of use cases have tangible savings and user metrics."
                ]
            },
            {
                "id": "solution_fit",
                "name": "Solution Fit",
                "score": 8,
                "max": 10,
                "comments": "our solutions are well-integrated into priorities and initiatives, particularly in supporting AI and operational efficiency.",
                "areas_to_improve": [
                    "Expand on how our solutions directly address gaps in existing processes.",
                    "Demonstrate more concrete examples of solution outcomes in use cases."
                ]
            },
            {
                "id": "completeness",
                "name": "Completeness",
                "score": 7,
                "max": 10,
                "comments": "The plan is comprehensive but lacks a relationship map and complete alignment in some areas.",
                "areas_to_improve": [
                    "Create a detailed relationship map to strengthen stakeholder engagement.",
                    "Ensure all initiatives and actions have complete details, including partner alignment."
                ]
            }
        ],
        "strategic_priorities": [
            {
                "id": "1",
                "name": "Grow",
                "comments": "Clear focus on the core product lines and regions, with the solution aligning value delivery to these areas.",
                "areas_to_improve": [
                    "Expand on specific measurable outcomes for focus areas."
                ]
            },
            {
                "id": "2",
                "name": "Serve",
                "comments": "Addresses customer service effectively, with solution support for planning.",
                "areas_to_improve": [
                    "Provide more measurable KPIs tied to deliveries and stockouts."
                ]
            },
            {
                "id": "3",
                "name": "Simplify",
                "comments": "Focus on AI and shorter planning cycles is well-aligned with the needs of the planners.",
                "areas_to_improve": [
                    "Detail specific progress metrics for AI and for the planning cycle."
                ]
            }
        ],
        "initiatives": [
            {
                "id": "Initiative 1",
                "name": "Sales and Operations Planning",
                "comments": "Well-aligned with the 'Grow' priority, but lacks detailed KPIs.",
                "areas_to_improve": [
                    "Add measurable outcomes and baselines for better tracking."
                ],
                "rating": "Fair"
            },
            {
                "id": "Initiative 2",
                "name": "Supplier Cost Planning",
                "comments": "Addresses procurement challenges effectively under 'Simplify'.",
                "areas_to_improve": [
                    "Include more specific success metrics."
                ],
                "rating": "Fair"
            },
            {
                "id": "Initiative 3",
                "name": "Demand Forecasting",
                "comments": "Related to 'Serve', but lacks an associated opportunity.",
                "areas_to_improve": [
                    "Ensure opportunities are identified and linked."
                ],
                "rating": "Fair"
            },
            {
                "id": "Initiative 4",
                "name": "AI assistant for planners",
                "comments": "Strong alignment with 'Simplify' and shorter planning cycles.",
                "areas_to_improve": [
                    "Clarify progress tracking for the AI assistant."
                ],
                "rating": "Fair"
            },
            {
                "id": "Initiative 5",
                "name": "Workforce Planning",
                "comments": "Relevant to 'Simplify' but lacks concrete details.",
                "areas_to_improve": [
                    "Link this initiative to a clear opportunity or use case."
                ],
                "rating": "poor"
            }
        ],
        "use_cases": [
            {
                "name": "Supplier Cost Planning",
                "comments": "No annualized savings identified despite substantial user numbers.",
                "areas_to_improve": [
                    "Identify potential savings metrics for this use case."
                ],
                "rating": "Fair"
            },
            {
                "name": "Sales and Operations Planning - All Regions",
                "comments": "High annualized savings potential, but no associated users.",
                "areas_to_improve": [
                    "Identify user metrics to support ROI assessment."
                ],
                "rating": "Fair"
            },
            {
                "name": "Demand Forecasting - Pilot",
                "comments": "Significant savings, but lacks user data.",
                "areas_to_improve": [
                    "Clarify user adoption to ensure scalability."
                ],
                "rating": "Fair"
            }
        ],
        "partners": [
            {
                "name": "Example Integrators",
                "comments": "Strong partner alignment, but limited detail on specific contributions.",
                "areas_to_improve": [
                    "Clarify the role of Example Integrators in driving strategic initiatives."
                ],
                "rating": "Fair"
            },
            {
                "name": "Example Consulting",
                "comments": "Aligned with sales and marketing, but lacks specificity in contributions.",
                "areas_to_improve": [
                    "Define the impact of Example Consulting on measurable outcomes."
                ],
                "rating": "Fair"
            },
            {
                "name": "Example Advisory",
                "comments": "Good alignment with supply chain priorities, but contributions are vague.",
                "areas_to_improve": [
                    "Detail the support of Example Advisory in the planning process."
                ],
                "rating": "Fair"
            }
        ],
        "actions": [
            {
                "id": "Action 1",
                "name": "Waiting for partner feedback",
                "comments": "Action is scheduled but lacks a due date.",
                "areas_to_improve": [
                    "Set a clear timeline for this action."
                ],
                "rating": "poor"
            },
            {
                "id": "Action 2",
                "name": "Introduction to the partner team",
                "comments": "Pending action with a defined future due date.",
                "areas_to_improve": [
                    "Ensure follow-up to maintain engagement."
                ],
                "rating": "Fair"
            },
            {
                "id": "Action 3",
                "name": "Confirm the scope of inventory planning",
                "comments": "Pending action with a clear owner and due date.",
                "areas_to_improve": [
                    "Track updates from Example Consulting."
                ],
                "rating": "Fair"
            }
        ],
        "data_quality_warnings": [
            "Relationship map is missing, which impacts stakeholder alignment.",
            "Some initiatives lack opportunities or specific KPIs.",
            "Several use cases do not have user data or savings metrics."
        ]
    }
    
    # All metric groups as separate strings
    strategic_priorities_metrics = """STRATEGIC PRIORITIES METRICS
1) Are more than two strategic priorities defined? Yes  
2) Do each strategic priorities include clear measurable or tangible KPIs? No
3) Does each description in the strategic priority section align with its corresponding strategic priority? Yes
4) Do all fields in the strategic priority section contain an answer? Yes
5) Does each field in the strategic priority section explain how the solution will support the customer's strategic priorities? Yes
6) Does each explanation in the strategic priority section demonstrate how the solution's solutions address those priorities? Yes"""

    initiatives_metrics = """INITIATIVES METRICS
1) Are there more than two strategic priorities present here? Yes  
2) Are all strategic initiatives previously selected for this account represented here? Yes
3) Does each strategic initiative have a Sales Play associated with it in these fields? Yes
4) Does each strategic initiative have an Opportunity associated with it in these fields? No
5) Does each strategic initiative have a partner associated with it in these fields? No
6) Does each strategic initiative have a customer use case associated with it in these fields? No"""

    partners_metrics = """PARTNERS METRICS
1) Are there more than two GTM Partner present here? Yes  
2) Does each App have a GTM Partner associated with it in these fields? No
3) Does each App have a GTM Partner Access Level associated with it in these fields? No
4) Does each App have a Vendor Access Level associated with it in these fields? No
5) Does each GTM Partner have a partner Client Team Alignement associated with it in these fields? No"""

    actions_metrics = """ACTIONS METRICS
1) Are there more than five actions articulate here? Yes
2) Does any Action have a future looking Due Date associated with it? Yes
3) Does any Action have a past Due Date and is still under Status Pending? Yes
4) Does each Action have a Vendor Owner associated with it in these fields? Yes
5) Are there more than five Actions here with a future looking Due Date which are Pending and not Complete? Yes"""

    # Original account data from the text file
    original_account_text = """================================================================================
ACCOUNT: Example Home Products Corp (001XX00000EXMPL01)
================================================================================

SUMMARY:
  Strategic Priorities: 3
  Initiatives: 5
  Actions: 6
  Partners: 3
  Relationship Map NOT found!!!

----------------------------------------
STRATEGIC PRIORITIES (3)
----------------------------------------
    Priority #1: Grow
      Description: Grow in the core product lines and in the regions with the best margins
      GTM Priority: Customer Priority 1
      Customer Owner: CEO
      Linked Initiatives: 1
      Vendor Help: Show the value delivered so far and link the new projects to the growth areas

    Priority #2: Serve
      Description: Serve customers better with reliable deliveries and fewer stockouts
      GTM Priority: Customer Priority 2
      Customer Owner: Nora Sample, Chief Customer Officer
      Linked Initiatives: 1
      Vendor Help: Support the service teams with demand and inventory planning

    Priority #3: Simplify
      Description: Simplify the way of working: fewer spreadsheets, shorter planning cycles, use of AI
      GTM Priority: Customer Priority 3
      Customer Owner: COO: to be confirmed
      Linked Initiatives: 3
      Vendor Help: Link every initiative to time saved in the planning cycle


----------------------------------------
INITIATIVES (5)
----------------------------------------
    Initiative #nan: Initiative 1
      Sales Play: Sales and Operations Planning
      Strategic Priority: Grow
      Opportunity: Example Home Products - Planning Phase 2
      GTMP Priority: Customer Priority 1

    Initiative #nan: Initiative 2
      Sales Play: Supplier Cost Planning
      Strategic Priority: Simplify
      Opportunity: Example Home Products - Supplier Cost Planning
      GTMP Priority: Customer Priority 3

    Initiative #nan: Initiative 3
      Sales Play: Demand Forecasting
      Strategic Priority: Serve
      Opportunity: nan
      GTMP Priority: Customer Priority 2

    Initiative #nan: Initiative 4
      Sales Play: AI assistant for planners
      Strategic Priority: Simplify
      Opportunity: Example Home Products - AI Assistant
      GTMP Priority: Customer Priority 3

    Initiative #nan: Initiative 5
      Sales Play: Workforce Planning
      Strategic Priority: Simplify
      Opportunity: nan
      GTMP Priority: Customer Priority 3


----------------------------------------
USE CASES (5)
----------------------------------------
    Use Case : Finance - Monthly Consolidation
      Users: 30
      Annualized Savings: 0

    Use Case : Supplier Cost Planning
      Users: 120
      Annualized Savings: 0

    Use Case : Inventory Planning
      Users: 80
      Annualized Savings: 0

    Use Case : Demand Forecasting - Pilot
      Users: 0
      Annualized Savings: 1000000

    Use Case : Sales and Operations Planning - All Regions
      Users: 0
      Annualized Savings: 2000000


----------------------------------------
ACTIONS (6)
----------------------------------------
  Open Actions:
    [○] Action 1
      Status: Scheduled | Due: NaT
      Description: Waiting for feedback from the partner on the productivity workshop
      Vendor Owner: Dana Sample
      Partner: Example Consulting | Partner Owner: Oscar Example

    [○] Action 2
      Status: Pending | Due: 2026-02-15 00:00:00
      Description: Introduction to the partner team that works with the CFO office
      Vendor Owner: Dana Sample
      Partner: Example Integrators | Partner Owner: Irene Example

    [○] Action 3
      Status: Pending | Due: 2026-03-31 00:00:00
      Description: Confirm the scope of the inventory planning project
      Vendor Owner: Luis Sample
      Partner: Example Consulting | Partner Owner: Oscar Example

    [○] Action 4
      Status: Pending | Due: 2026-04-30 00:00:00
      Description: Collect the enhancement requests for Supplier Cost Planning
      Vendor Owner: Luis Sample
      Partner: nan | Partner Owner: nan

    [○] Action 5
      Status: Pending | Due: 2026-06-30 00:00:00
      Description: Complete the Demand Forecasting pilot
      Vendor Owner: Dana Sample
      Partner: Example Advisory | Partner Owner: nan

    [○] Action 6
      Status: Pending | Due: 2026-04-30 00:00:00
      Description: Design of the Sales and Operations Planning process
      Vendor Owner: Luis Sample
      Partner: nan | Partner Owner: nan


----------------------------------------
PARTNERS (3)
----------------------------------------
    Partner: Example Integrators (Rank: 8)
      Industry: Consumer Products / Home Products
      Location: Netherlands | HQ: Example Home Products Corp
      Business Area: Finance
      Cloud Partner: Example Cloud | Auditor: Example Audit
      Access Levels - GTM: CxO Access, Vendor: Low Level or Unknown Access
      Alignment: None
      ARR: $1,000,000.00
      Open Opportunities: 4
      Pipeline - FY25: $0.0 | FY26: $500,000.0
      Won - FY25: $100,000.0 | FY26: $0.0

    Partner: Example Consulting (Rank: 8)
      Industry: Consumer Products / Home Products
      Location: Netherlands | HQ: Example Home Products Corp
      Business Area: Sales and Marketing
      Cloud Partner: Example Cloud | Auditor: Example Audit
      Access Levels - GTM: CxO Access, Vendor: CxO - 1 Access
      Alignment: None
      ARR: $1,000,000.00
      Open Opportunities: 4
      Pipeline - FY25: $0.0 | FY26: $500,000.0
      Won - FY25: $100,000.0 | FY26: $0.0

    Partner: Example Advisory (Rank: 8)
      Industry: Consumer Products / Home Products
      Location: Netherlands | HQ: Example Home Products Corp
      Business Area: Supply Chain
      Cloud Partner: Example Cloud | Auditor: Example Audit
      Access Levels - GTM: CxO - 1 Access, Vendor: CxO - 1 Access
      Alignment: Agreed to Work, Agreed to Align
      ARR: $1,000,000.00
      Open Opportunities: 4
      Pipeline - FY25: $0.0 | FY26: $500,000.0
      Won - FY25: $100,000.0 | FY26: $0.0

================================================================================"""

    use_cases_metrics = """USE CASES METRICS
1) Are there more than two Live/Productive use cases present here? Yes  
2) Are there more than two Planned/Not Sold use cases present here? No  
3) Are there any number of annualised savings above 0$ present here? Yes  
4) Does more than 50% of the Live/Productive Use use cases have a number of annualised savings associated with it in these fields? No  
5) Are there any number of associated users above 1 present here? Yes  
6) Does more than 50% of the Live/Productive Use use cases have a number of users associated with it in these fields? No"""

    print("=== PROCESSING EACH METRIC GROUP SEPARATELY ===\n")
    
    # Step 1: Score each metric group individually
    print("1. Scoring Strategic Priorities Metrics:")
    strategic_priorities_result = score_metrics(strategic_priorities_metrics)
    print(f"   Score: {strategic_priorities_result['total_score']}/{strategic_priorities_result['total_questions']} - {strategic_priorities_result['evaluation']}")
    
    print("2. Scoring Initiatives Metrics:")
    initiatives_result = score_metrics(initiatives_metrics)
    print(f"   Score: {initiatives_result['total_score']}/{initiatives_result['total_questions']} - {initiatives_result['evaluation']}")
    
    print("3. Scoring Partners Metrics:")
    partners_result = score_metrics(partners_metrics)
    print(f"   Score: {partners_result['total_score']}/{partners_result['total_questions']} - {partners_result['evaluation']}")
    
    print("4. Scoring Actions Metrics:")
    actions_result = score_metrics(actions_metrics)
    print(f"   Score: {actions_result['total_score']}/{actions_result['total_questions']} - {actions_result['evaluation']}")
    
    print("5. Scoring Use Cases Metrics:")
    use_cases_result = score_metrics(use_cases_metrics)
    print(f"   Score: {use_cases_result['total_score']}/{use_cases_result['total_questions']} - {use_cases_result['evaluation']}")
    
    # Step 2: Embed each metric group separately (one by one)
    print("\n=== EMBEDDING METRICS ONE BY ONE ===\n")
    
    # Start with the original JSON
    current_json = full_account_plan.copy()
    
    # Embed Strategic Priorities Metrics
    print("Embedding Strategic Priorities Metrics...")
    current_json = embed_metrics_in_account_plan(current_json, {
        'strategic_priorities': strategic_priorities_metrics
    })
    
    # Embed Initiatives Metrics
    print("Embedding Initiatives Metrics...")
    current_json = embed_metrics_in_account_plan(current_json, {
        'initiatives': initiatives_metrics
    })
    
    # Embed Partners Metrics
    print("Embedding Partners Metrics...")
    current_json = embed_metrics_in_account_plan(current_json, {
        'partners': partners_metrics
    })
    
    # Embed Actions Metrics
    print("Embedding Actions Metrics...")
    current_json = embed_metrics_in_account_plan(current_json, {
        'actions': actions_metrics
    })
    
    # Embed Use Cases Metrics
    print("Embedding Use Cases Metrics...")
    current_json = embed_metrics_in_account_plan(current_json, {
        'use_cases': use_cases_metrics
    })
    
    # Add Original Account Data (separate step)
    print("Adding Original Account Data...")
    current_json = embed_metrics_in_account_plan(current_json, {}, 
                                                original_account_data=original_account_text)
    
    print("\n=== FINAL RESULT WITH ALL METRICS EMBEDDED ===")
    print("JSON structure with all metrics sections:")
    
    # Show just the keys to demonstrate the structure
    print("Main sections in order:")
    for i, key in enumerate(current_json.keys(), 1):
        if "_metrics" in key:
            indicator = "📊"
        elif "original_account_data" in key:
            indicator = "📄"
        else:
            indicator = "📁"
        print(f"{i:2d}. {indicator} {key}")
    
    # First, validate and create JSON string with comprehensive error handling
    print(f"\n=== JSON VALIDATION & CREATION ===")
    print(f"Total sections in JSON: {len(current_json.keys())}")
    
    # Check each section individually for problems
    print("Checking each section for JSON compatibility...")
    problematic_sections = []
    
    for key, value in current_json.items():
        try:
            # Test serializing each section individually
            section_json = json.dumps({key: value},  ensure_ascii=False, indent=2)
            print(f"✅ Section '{key}': OK ({len(section_json):,} chars)")
        except Exception as e:
            print(f"❌ Section '{key}': ERROR - {e}")
            problematic_sections.append(key)
            
            # For problematic sections, check deeper
            if isinstance(value, dict):
                print(f"   Checking sub-items in '{key}'...")
                for sub_key, sub_value in value.items():
                    try:
                        json.dumps({sub_key: sub_value}, ensure_ascii=False)
                    except Exception as sub_e:
                        print(f"     ❌ Sub-item '{sub_key}': {sub_e}")
            elif isinstance(value, list):
                print(f"   Checking list items in '{key}'...")
                for i, item in enumerate(value):
                    try:
                        json.dumps(item,  ensure_ascii=False)
                    except Exception as item_e:
                        print(f"     ❌ List item {i}: {item_e}")
    
    if problematic_sections:
        print(f"\n⚠️ Found {len(problematic_sections)} problematic sections: {problematic_sections}")
        print("Attempting to create JSON without problematic sections...")
        
        # Create a clean version without problematic sections
        clean_json = {}
        for key, value in current_json.items():
            if key not in problematic_sections:
                clean_json[key] = value
            else:
                # Try to salvage data from problematic sections
                clean_json[key + "_ERROR"] = f"Section had serialization error: {key}"
        
        current_json = clean_json
        print("Using cleaned JSON version...")
    
    try:
        # Create the JSON string
        print("Creating JSON string...")
        json_string = json.dumps(current_json, indent=2, ensure_ascii=False)
        print(f"✅ JSON string created successfully: {len(json_string):,} characters")
        
        # Validate by parsing back
        print("Validating JSON by parsing...")
        parsed_back = json.loads(json_string)
        print("✅ JSON validation successful!")
        
        # Check specific ending
        json_ending = json_string[-100:].strip()
        print(f"JSON ending (last 100 chars): '{json_ending}'")
        
        if json_string.strip().endswith('}'):
            print("✅ JSON ends properly with closing brace")
        else:
            print("❌ JSON does not end with closing brace - may be truncated!")
        
    except Exception as e:
        print(f"❌ JSON creation failed: {e}")
        print(f"Error type: {type(e).__name__}")
        
        # Emergency fallback - create minimal JSON
        emergency_json = {
            "error": "Failed to create full JSON",
            "account_name": current_json.get("account_name", "Unknown"),
            "sections_count": len(current_json),
            "error_details": str(e)
        }
        json_string = json.dumps(emergency_json,  ensure_ascii=False, indent=2)
        print("Created emergency minimal JSON instead")
    
    # Save to file with extra verification
    try:
        output_filename = "complete_account_plan_with_metrics.json"
        print(f"Saving to {output_filename}...")
        
        with open(output_filename, 'w', encoding='utf-8') as f:
            f.write(json_string)
        
        # Verify what was actually written
        with open(output_filename, 'r', encoding='utf-8') as f:
            file_content = f.read()
            
        print(f"File saved: {len(file_content):,} characters")
        print(f"Original string: {len(json_string):,} characters")
        
        if len(file_content) == len(json_string):
            print("✅ File matches original string exactly")
        else:
            print(f"❌ File size mismatch! Difference: {len(json_string) - len(file_content)} characters")
        
        # Check file ending
        file_ending = file_content[-50:].strip()
        print(f"File ending: '{file_ending}'")
        
        if file_content.strip().endswith('}'):
            print("✅ File ends properly")
        else:
            print("❌ File is incomplete!")
            
        # Try to parse the file content
        try:
            parsed_file = json.loads(file_content)
            print("✅ File contains valid JSON")
        except json.JSONDecodeError as parse_error:
            print(f"❌ File contains invalid JSON: {parse_error}")
            print(f"Error at position: {parse_error.pos}")
            
            if parse_error.pos > 0:
                error_context = file_content[max(0, parse_error.pos-50):parse_error.pos+50]
                print(f"Context around error: '{error_context}'")
            
    except Exception as file_error:
        print(f"❌ File save error: {file_error}")
    
    # Don't print to console - focus on file output
    print("\n=== FINAL STATUS ===")
    print("Check the saved file for the complete JSON.")
    print("Console output suppressed to avoid truncation issues.")
    