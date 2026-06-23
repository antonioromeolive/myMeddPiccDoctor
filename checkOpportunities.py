# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Authors:  Antonio Romeo, Thomas Lepatre
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
PROGRAM_NAME = "checkOpportunities.py"
PROGRAM_VERSION = "1.0"
PROGRAM_AUTHOR  = "Antonio Romeo"
#script to go trough a list of opportunities and check the status of MEDDPICC FIELDS
import os
import getopt
import sys
import sys
if sys.platform == "win32":
    import msvcrt
import time

#import re
from pathlib import Path
#import pandas as pd

import csv
import json
import rom_const as rc
import rom_util as ru
from decimal import Decimal, InvalidOperation
from rom_printing_utils import printColor, printPropertyValue, debugLog, printColorSameLine
from AIConversation import AIConversation
from AIModelAzure5 import AIModelAzure5
from AIModelAzure51 import AIModelAzure51
from AIModelAzure52 import AIModelAzure52
from AIModelAzure54 import AIModelAzure54
from AIModelAzure55 import AIModelAzure55
from AIModelAzure4o import AIModelAzure4o
from ai_model_factory import create_ai_model

from json_utils import fix_json_if_wrong, clean_json_from_fences, is_valid_json, add_field, clean_reportlab_text
from json_opportunity_utils import add_original_opportunity_data, update_meddpicc_with_qa, embed_original_text_in_sections, recompute_overall_score
from file_utils import clean_filename_simple, write_to_csv, read_and_clean_excel, get_qualified_filename, remap_dataframe_headers

from data_utils import null_data_cleaner, get_empty_json
from opportunity_classes import Opportunity, CloseEvent
from opportunity_report import MEDDPICCReport
from manual_metrics import (
    get_opportunity_recap,
    get_opportunity_metrics_rating, 
    get_opportunity_3why_rating, 
    get_opportunity_champion_rating, 
    get_opportunity_compelling_event_rating, 
    get_opportunity_procurement_process_rating,
    get_opportunity_decision_process_rating, 
    get_opportunity_decision_criteria_rating, 
    get_opportunity_identify_pain_rating, 
    get_opportunity_economic_buyer_rating
    )

from rom_timer import start_timer, stop_timer, print_summary_timer

###########################################################
###     GLOBAL VARIABLES                                ###
###########################################################

SOURCE_DIR:str    = rc.OPPORTUNITIES_SOURCE_DIR
REPORT_DIR:str    = rc.OPPORTUNITIES_REPORT_DIR
USE_AI_MAIN_VERSION:str   = rc.USE_AI_MAIN_VERSION
USE_AI_METRIC_VERSION:str = rc.USE_AI_METRIC_VERSION

os.makedirs(REPORT_DIR, exist_ok=True)

from checkOpportunities_PROMPT import system_prompt_v1, system_prompt_v2, system_prompt_v3, system_prompt_v4, system_prompt_v4_json, system_prompt_v4_schema, MEDDPICC_SCORECARD_SCHEMA
#change this to select the actual used prompt.
# ADOPTED: Variant 3 (strict json_schema). The main AI call below also passes the
# matching json_schema output_format, so the API enforces the exact MEDDPICC scorecard
# shape. To revert to the legacy prose flow, set this back to system_prompt_v4 AND drop
# the output_format on the main get_answer_from_messages() call.
# current_system_prompt: str = system_prompt_v4          # VARIANT 1 (prose) - legacy main-flow prompt
current_system_prompt: str = system_prompt_v4_schema     # VARIANT 3 (strict json_schema) - ACTIVE main-flow prompt

# Dictionary to store accounts
opportunity_dict = {}

def check_quit():
    """Check if 'q' key was pressed. Only works on Windows; returns False on other platforms."""
    result: bool = False
    if sys.platform == "win32":
        if msvcrt.kbhit():
            key = msvcrt.getch()
            if key in [b'q', b'Q']:
                result = True
    return result

def update_opportunity(opportunity_code: str, account_name:str, account_code:str)->None:
    """
    Update an existing opportunity. DO NOTHING if the opp does not exist
    """
    if opportunity_code in opportunity_dict:
        #update the account data of the opportunity
        opportunity_dict[opportunity_code].set_account_code(account_code)
        opportunity_dict[opportunity_code].set_account_name(account_name)
    else:
        #the opportunity does not exist, add it to the dictionary
        printColor(f"Opportunity {opportunity_code} NOT FOUND. Skipping update", "red")
    
def add_opportunity(opportunity_code: str, opportunity:Opportunity) -> None:
    """
    Add an opportunity to the global dictionary. Do nothing if the opp exists
    """
    if opportunity_code in opportunity_dict:
        printColor(f"Opportunity {opportunity_code} ALREADY IN. Skipping ADD", "red")
        #update the account data of the opportunity
        #opportunity_dict[opportunity_code].set_account_code(opportunity.account_code)
        #opportunity_dict[opportunity_code].set_account_name(opportunity.account_name)

    else:
        #the opportunity does not exist, add it to the dictionary
        opportunity_dict[opportunity_code] = opportunity

def add_close_event(opportunity_name:str, opportunity_code: str, close_event:CloseEvent) -> None:
    if opportunity_code in opportunity_dict:
        # opportunity exists, add the close event
        opportunity_dict[opportunity_code].add_close_event(close_event)
    else:
        # opportunity does not exist, create it and add the close event - DISCARD
        printColor(f"Opportunity {opportunity_code} NOT FOUND. CLOSE PLAN discarded", "red")
        """
        new_opp = Opportunity(opportunity_name, opportunity_code)
        new_opp.add_close_event(close_event)
        opportunity_dict[opportunity_code] = new_opp
        """

def dump_opportunities(filename:str = rc.PARSED_OPPORTUNITY_CSV_DUMP) -> None:
    """Dump all found opportunities to a CSV file."""
    printColor("Writing opportunities dump file...", "yellow")
    dump_csv_filename:str  = filename
    cleaned_dump_csv_filename:str = clean_filename_simple(dump_csv_filename)
    fully_qualified_dump_csv_filename:str = os.path.join(REPORT_DIR, cleaned_dump_csv_filename)

    with open(fully_qualified_dump_csv_filename, "w", encoding="utf-8") as f:
        f.write("Opportunity Code, Opportunity Name, Account Name, Account Code\n")
        for l_opp_code, the_opp in opportunity_dict.items():
            f.write(f"{l_opp_code},{the_opp.opportunity_name}, {the_opp.account_name}, {the_opp.account_code}\n")
    printColor(f"Wrote opportunities dump file: {fully_qualified_dump_csv_filename}", "green")


# #########################################################################
# ##  JSON-FORMAT COMPARISON EXPERIMENT  -  TEMPORARY HELPER             ###
# #########################################################################
# Runs the SAME post-processing the main flow applies to the v4 answer
# (embed Q&A, embed original text, add original data, recompute_overall_score,
# add recap), then writes a TotalJson AND generates a PDF report for a
# comparison variant. Purpose: produce TotalJson + report for variants 2 and 3
# so the three can be compared and backward-compatibility of the report
# pipeline can be tested against the json_object / json_schema outputs.
#
# >>> WHEN YOU PICK A FINAL VARIANT: delete this whole function and the two
#     calls to it in the opportunity loop (each call is extra disk + a PDF
#     render; the AI calls themselves are the experiment blocks in the loop).
# #########################################################################
def _experiment_build_variant_outputs(variant_suffix, response_str, the_opportunity,
                                       the_opp_name, the_opp_code, qa_map, recap_text,
                                       original_message, report_dir, pdf_dir):
    """EXPERIMENT-ONLY. Build TotalJson + PDF for a comparison variant.
    Returns the TotalJson path on success, else None. Never raises (so it can
    never disturb the main flow)."""
    if not (response_str and response_str.strip() and is_valid_json(response_str)):
        printColor(f"⚠ [{variant_suffix}] not valid JSON - skipping TotalJson/report", "yellow")
        return None
    try:
        current = response_str
        # Same Q&A embedding the main flow does (order matches the main flow).
        for section, qa in qa_map.items():
            current = update_meddpicc_with_qa(current, section, qa)

        original_texts = {
            'metrics': the_opportunity.metric,
            'economic_buyer': the_opportunity.economic_buyer,
            'decision_criteria': the_opportunity.decision_criteria,
            'decision_process': the_opportunity.decision_process,
            'procurement_process': the_opportunity.procurement_process,
            'identify_pain': the_opportunity.identify_pain,
            'compelling_event': the_opportunity.compelling_event,
            'champion': the_opportunity.champion,
            'why': the_opportunity.why_change,
            'why_now': the_opportunity.why_now,
            'why_us': the_opportunity.why_us,
        }
        current = embed_original_text_in_sections(current, original_texts)
        current = add_original_opportunity_data(current, original_message)
        current = recompute_overall_score(current)           # same code-side total fix
        current["opportunity_recap"] = recap_text
        current_string = json.dumps(current, ensure_ascii=False, indent=2)

        total_json_path = get_qualified_filename(
            the_opp_name, the_opp_code, f"TotalJson-{variant_suffix}", "json", report_dir
        )
        with open(total_json_path, "w", encoding="utf-8") as f:
            f.write(current_string)
        printColor(f"✓ [{variant_suffix}] Written TotalJson: {total_json_path}", "green")

        report_path = get_qualified_filename(
            the_opp_name, the_opp_code, f"OpportunityReport-{variant_suffix}", "pdf", pdf_dir
        )
        report = MEDDPICCReport(
            total_json_path, report_path,
            logo1_path=logo1 if os.path.exists(logo1) else None,
            logo2_path=logo2 if os.path.exists(logo2) else None
        )
        report.generate()
        printColor(f"✓ [{variant_suffix}] Generated PDF report: {report_path}", "green")
        return total_json_path
    except Exception as exp_err:
        # Backward-compat signal: a failure here means the report pipeline did
        # NOT accept this variant's JSON shape. Logged, never fatal.
        printColor(f"⚠ [{variant_suffix}] TotalJson/report build FAILED (main flow unaffected): {exp_err}", "yellow")
        return None
# #########################################################################
# ##  END TEMPORARY HELPER                                              ###
# #########################################################################


SOURCE_OPPORTUNITIES:str = rc.OPPORTUNITIES_EXCEL_FILE
def parse_opportunities() -> None:
    """ The excel containing OPPORTUNITIES. Expected format in comments below
    """

    filepath:str = os.path.join(SOURCE_DIR, SOURCE_OPPORTUNITIES)
    printColor("Extracting OPPORTUNITIES from file.................: " + filepath, "yellow")
    #read the csv file
    #df = pd.read_excel(filepath)

    df = read_and_clean_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)

    #get the number of rows and columns
    num_of_rows = df.shape[0]
    num_of_columns = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns}", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    printColor("Opportunity headers:", "yellow")
    for key in header_map:
        printColor(key, "blue")


    #print the header map
    printColor(f"Header map: {header_map}", "gray")

    printColor(f"OPPORTUNITIES - PROCESSING {num_of_rows} ROWS", "yellow")
    #iterate over the rows

    for i in range(num_of_rows):

        current_opp_name:str = df.iloc[i, header_map['Opportunity Name']]
        current_opp_code:str = df.iloc[i, header_map["Code"]]

        #printColor("REMOVING LAST THREE CHARS of the Opportunity CODE!!!", "red")
        #current_opp_code = current_opp_code[:-3] 

        printColor(f"Processing row {i} of {num_of_rows-1} - Opportunity {current_opp_code}-{current_opp_name}", "blue")
        #I create an strategic priority object from the excel columns
        #printColor(str(df.iloc[i]), "gray")

        current_opp = Opportunity(current_opp_name, current_opp_code)

        current_opp.set_account_name("N/A")
        current_opp.set_account_code(df.iloc[i, header_map["AccountId"]])
        current_opp.set_close_date(df.iloc[i, header_map["CloseDate"]])
        current_opp.set_stage_name(df.iloc[i, header_map["StageName"]])
        current_opp.set_metric(df.iloc[i, header_map["People AI - Metric"]])
        current_opp.set_economic_buyer(df.iloc[i, header_map["People AI - Economic Buyer"]])
        current_opp.set_decision_criteria(df.iloc[i, header_map["People AI - Decision Criteria"]])
        current_opp.set_decision_process(df.iloc[i, header_map["People AI - Decision Process"]])
        current_opp.set_procurement_process(df.iloc[i, header_map["People AI - Procurement Process"]])
        current_opp.set_identify_pain(df.iloc[i, header_map["People AI - Identify Pain"]])
        current_opp.set_compelling_event(df.iloc[i, header_map["People AI - Compelling Event"]])
        current_opp.set_champion(df.iloc[i, header_map["People AI - Champion"]])
        current_opp.set_next_steps(df.iloc[i, header_map["Next_Steps__c"]])
        
        current_opp.set_why_change(df.iloc[i, header_map["Why_Change_c__c"]])
        current_opp.set_why_us(df.iloc[i, header_map["Why_Us_c__c"]])
        current_opp.set_why_now(df.iloc[i, header_map["Why_Now_c__c"]])

        # Area-of-account fields - stored only, not sent to AI or output for now
        current_opp.set_aoa_geo(df.iloc[i, header_map["aoa_0_Geo"]])
        current_opp.set_aoa_pod(df.iloc[i, header_map["aoa_3_Pod"]])
        current_opp.set_aoa_region(df.iloc[i, header_map["aoa_2_Region"]])

        add_opportunity(current_opp.opportunity_code, current_opp)
    #Now I got the list of Opportunities
    printColor(f"THE END - Found {num_of_rows} PRIORITIES", "green")
    return

SOURCE_CLOSE_PLAN:str = rc.OPPORTUNITIES_CLOSE_PLANS
def parse_close_plans() -> None:
    """ The excel containing close events:
    Header map: {'Opportunity Name': 0, 'Opportunity ID': 1, 'ID - 18 Digit': 2, 'Account Name: Account Name': 3, 
    'CP: Event ID': 4, 'Name': 5, 'Start Date': 6, 'Actual Start': 7, 'End Date': 8, 'Actual End': 9, 
    'Closed On': 10, 'Status': 11, 'Previous Status': 12, 'Days to Close': 13, 'Closed': 14, 'Past Due': 15}
    """
    filepath:str = os.path.join(SOURCE_DIR, SOURCE_CLOSE_PLAN)
    printColor("Extracting CLOSE EVENTS MAPS from file...: " + filepath, "yellow")
    #read the csv file
    #df = pd.read_excel(filepath)
    df = read_and_clean_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)
    #get the number of rows and columns
    num_of_rows: int = df.shape[0]
    num_of_columns: int = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns} columns", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    #print the header map
    printColor(f"Header map: {header_map}", "gray")
    printColor(f"CLOSE EVENT - PROCESSING {num_of_rows} ROWS", "yellow")
    close_plan_count:int = 0
    previous_record_id:str = ""
    previous_opp_code:str = ""
    current_record_id:str = ""

    #iterate over the rows
    for i in range(num_of_rows):
        printColor(f"Processing row {i} of {num_of_rows-1} - Opportunity {df.iloc[i, header_map['ID - 18 Digit']]}", "blue")
        #I create an initiative object from the excel columns
        #Opportunity,Account,Account Code,One,Priority,Rank Text,Rank,Strategic Priority,Description,Customer Owner,How We Will Help,# Linked Initiatives,Delete?,GTMP Priority,Display Name
        """
        Header map: {'Opportunity Name': 0, 'Opportunity ID': 1, 'ID - 18 Digit': 2, 'Account Name: Account Name': 3, 
        'CP: Event ID': 4, 'Name': 5, 'Start Date': 6, 'Actual Start': 7, 'End Date': 8, 'Actual End': 9, 
        'Closed On': 10, 'Status': 11, 'Previous Status': 12, 'Days to Close': 13, 'Closed': 14, 'Past Due': 15}
        """

        #current_record_id:str = df.iloc[i, header_map["ClosePlan: Record ID"]]

        current_opp_code:str = df.iloc[i, header_map["ID - 18 Digit"]]
        current_opp_name:str = df.iloc[i, header_map["Opportunity Name"]]
        
        #WAS: if current_record_id != previous_record_id:
        if current_opp_code != previous_opp_code:
            current_record_id = str(i).zfill(10)
            close_plan_count+=1

        current_close_event_id:str = df.iloc[i, header_map["CP: Event ID"]]
        current_close_event_name:str = df.iloc[i, header_map["Name"]]

        close_event = CloseEvent(current_record_id, current_opp_name, current_opp_code, current_close_event_id, current_close_event_name)

        close_event.set_actual_start(df.iloc[i, header_map["Start Date"]])
        close_event.set_actual_end(df.iloc[i, header_map["End Date"]])
        close_event.set_closed_on(df.iloc[i, header_map["Closed On"]])
        close_event.set_completed(df.iloc[i, header_map["Closed"]])
        close_event.set_status(df.iloc[i, header_map["Status"]])

        add_close_event(current_opp_name, current_opp_code, close_event)
        previous_record_id = current_record_id
        previous_opp_code  = current_opp_code

    printColor(f"THE END - Found {num_of_rows} Close EVENTS for {close_plan_count} close plans", "green")

    return

### NO LONGER USED
SOURCE_OPPORTUNITY_ACCOUNTS:str = rc.SOURCE_OPPORTUNITY_ACCOUNTS
def parse_opportunity_to_account() -> None:
    return
    filepath:str = os.path.join(SOURCE_DIR, SOURCE_OPPORTUNITY_ACCOUNTS)
    printColor("MAPPING OPPORTUNITIES to ACCOUNTs from file.................: " + filepath, "yellow")
    #read the csv file
    #df = pd.read_excel(filepath)
    df = read_and_clean_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)

    #get the number of rows and columns
    num_of_rows = df.shape[0]
    num_of_columns = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns} columns.", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    #print the header map
    printColor(f"Header map: {header_map}", "gray")

    printColor(f"OPPORTUNITIES TO ACCOUNTS MAPPING - PROCESSING {num_of_rows} ROWS", "yellow")
    #iterate over the rows

    for i in range(num_of_rows):
        #Header map: {'Opportunity Name': 0, 'Opportunity ID': 1, 'Account Name': 2, 'Account ID': 3}

        current_opp_name:str = df.iloc[i, header_map['Opportunity Name']]
        current_opp_code:str = df.iloc[i, header_map["ID - 18 Digit"]]
        printColor(f"Processing row {i} of {num_of_rows-1} - Opportunity {current_opp_name}", "blue")
        #I create an strategic priority object from the excel columns
        current_opp = Opportunity(current_opp_name, current_opp_code)
        current_opp.set_account_name(df.iloc[i, header_map["Account Name"]])
        current_opp.set_account_code(df.iloc[i, header_map["18 Digit Account ID"]])
    
        update_opportunity(current_opp.opportunity_code, current_opp.account_name, current_opp.account_code)

    return


def showHelp() -> None:
    print("""
    Usage: python checkOpportunities.py [OPTIONS]

    Options:
    -h, --help                      Show this help message and exit.
    -p, --properties <file>         Use an alternative properties file
                                    (default: config.properties).

    """)
    return

#########################################################################################################
###     MAIN                                                                                          ###
#########################################################################################################

printColor(f"{PROGRAM_NAME} Ver. {PROGRAM_VERSION} by {PROGRAM_AUTHOR}", "yellow")
# Remove 1st argument from the list of command line arguments
argumentList: list[str] = sys.argv[1:]
# Options
options = "hp:"
# Long options
long_options: list[str] = ["help", "properties="]


try:
    printColor("Parsing command line arguments....\n" + str(argumentList), "gray")
    # Parsing argument
    arguments, values = getopt.getopt(argumentList, options, long_options)
    for currentArgument, currentValue in arguments:
        printColor("currentArgument: " + currentArgument, "gray")

        if currentArgument in ("-h", "--help"):
            showHelp()
            os._exit(0)
        elif currentArgument in ("-p", "--properties"):
            if os.path.isfile(currentValue):
                printColor("Using properties file: " + currentValue, "green")
                rc.reload_config(currentValue)
                # Re-bind module-level variables that were set from rc before the reload
                SOURCE_DIR = rc.OPPORTUNITIES_SOURCE_DIR
                REPORT_DIR = rc.OPPORTUNITIES_REPORT_DIR
                SOURCE_OPPORTUNITIES = rc.OPPORTUNITIES_EXCEL_FILE
                SOURCE_CLOSE_PLAN = rc.OPPORTUNITIES_CLOSE_PLANS
                SOURCE_OPPORTUNITY_ACCOUNTS = rc.SOURCE_OPPORTUNITY_ACCOUNTS
                USE_AI_MAIN_VERSION = rc.USE_AI_MAIN_VERSION
                USE_AI_METRIC_VERSION = rc.USE_AI_METRIC_VERSION
                os.makedirs(REPORT_DIR, exist_ok=True)
            else:
                printColor("Properties file not found: " + currentValue, "red")
                showHelp()
                os._exit(1)
        else:
            printColor("Invalid argument: " + currentArgument, "red")
            showHelp()
            os._exit(2)
except getopt.error as err:
    # output error, and return with an error code
    printColor("Argument parsing error: " + str(err), "red")
    showHelp()
    os._exit(2)

printColor(f"Configuration file: {os.path.abspath(rc._CONFIG_FILE)}", "cyan")

def log_opportunities_with_no_ai_answer(opportunity_name:str, opportunity_code:str, received_answer:str, file_path:str, detailed_reason:str=""):
    def _strip_commas(value):
        return str(value).replace(",", " ")
    with open(file_path, "a", encoding="utf-8", newline="") as f2:
        csv.writer(f2).writerow([
            _strip_commas(opportunity_name),
            _strip_commas(opportunity_code),
            _strip_commas(received_answer),
            _strip_commas(detailed_reason),
        ])
    return


#####################################################################################################
####   I am going to scan all files and build a big account dictionary....
#####################################################################################################
#printColor("Press space to continue or CTRL-C to abort", "green")
#ru.waitForSpaceBar()

start_timer("1. Total Processing")

printColor("PROCESSING OPPORTUNITIES, CLOSE EVENTS, ACCOUNTS....", "yellow")    
# Create a list to store the results for the second sheet
start_timer("1.1 Parse Opportunities")
parse_opportunities()
stop_timer("1.1 Parse Opportunities")

start_timer("1.2 Parse Close Plans")
parse_close_plans()
stop_timer("1.2 Parse Close Plans")

start_timer("1.3 Parse Opportunity to Account Mapping")
parse_opportunity_to_account()
stop_timer("1.3 Parse Opportunity to Account Mapping")

start_timer("1.4 Dump Opportunities")
dump_opportunities(rc.PARSED_OPPORTUNITY_CSV_DUMP)
stop_timer("1.4 Dump Opportunities")

print("\n ")

# Main assessment model and per-component metric model are both selected from
# config (USE_AI_MAIN_VERSION / USE_AI_METRIC_VERSION) via the factory.
ai_model = create_ai_model(USE_AI_MAIN_VERSION)
ai_model.set_user_defined_response_tokens(32000)
ai_model_name:str = ai_model.get_model_name()

# Model used for the MEDDPICC / 3WHYs Q&A metric ratings (manual_metrics.*).
metric_ai_model = create_ai_model(USE_AI_METRIC_VERSION)
printColor(f"AI models → main: {ai_model_name} ({USE_AI_MAIN_VERSION}), "
           f"metric: {metric_ai_model.get_model_name()} ({USE_AI_METRIC_VERSION})", "cyan")
total_accounts = len(opportunity_dict)

logo1:str  = rc.LOGO1
logo2:str  = rc.LOGO2

#create a new OpportunityListWithMetrics.csv
LISTWITHMETRICFILENAME:str = os.path.join(REPORT_DIR, rc.LISTWITHMETRICFILENAME)

# Remove file if it exists
if os.path.exists(LISTWITHMETRICFILENAME):
    os.remove(LISTWITHMETRICFILENAME)
    print(f"File {LISTWITHMETRICFILENAME} removed successfully")

OPPORTUNITIES_WITHAIERRORS_FILEPATH:str = os.path.join(REPORT_DIR, rc.OPPORTUNITIES_WITHAIERRORS)
with open(OPPORTUNITIES_WITHAIERRORS_FILEPATH, "w", encoding="utf-8", newline="") as f:
    csv.writer(f).writerow(["Opportunity Name", "Opportunity Code", "AI Answer", "Detailed Reason"])

results_data:list      = []
dataframes_list:list   = []
# Current run stats (from API)
ai_completion_tokens_min:int = float('inf')
ai_completion_tokens_max:int = 0
ai_completion_tokens_sum:int = 0
ai_reasoning_tokens_min:int = float('inf')
ai_reasoning_tokens_max:int = 0
ai_reasoning_tokens_sum:int = 0
ai_generated_tokens_min:int = float('inf')
ai_generated_tokens_max:int = 0
ai_generated_tokens_sum:int = 0
ai_response_tokens_count:int = 0
# All runs stats (estimated from conversation files via tokenizer)
all_runs_completion_tokens_min:int = float('inf')
all_runs_completion_tokens_max:int = 0
all_runs_completion_tokens_sum:int = 0
all_runs_reasoning_tokens_min:int = float('inf')
all_runs_reasoning_tokens_max:int = 0
all_runs_reasoning_tokens_sum:int = 0
all_runs_generated_tokens_min:int = float('inf')
all_runs_generated_tokens_max:int = 0
all_runs_generated_tokens_sum:int = 0
all_runs_tokens_count:int = 0
current_opportunity_number:int = 0
total_opportunities:int = len(opportunity_dict)
no_data_opportunities:int = 0
with_data_opportunities:int = 0
skipped_opportunities:int = 0          # JSON already existed from a previous run
ai_processed_opportunities:int = 0     # Actually processed by AI this run
ai_processing_total_time:float = 0.0   # Cumulative AI processing wall-time (seconds)

total_tokens:int=0
estimated_total_tokens:int=0 #for estimation only, take into account ALL "TOTAL JSON" files

the_opportunity:Opportunity = None

# Processing filters loaded from the [opportunities] config section.
# Each is a list of strings; empty = no filtering for that dimension.
# Matching is case-insensitive partial match, OR within a list and AND across lists.
GEO_FILTER_LIST :list[str] = rc.GEO_FILTER_LIST                #only process opportunities matching these geos
REGION_FILTER_LIST:list[str] = rc.REGION_FILTER_LIST           #only process opportunities matching these regions
POD_FILTER_LIST: list[str] = rc.POD_FILTER_LIST                #only process opportunities matching these pods
OPPORTUNITY_FILTER_LIST:list[str] = rc.OPPORTUNITY_FILTER_LIST #only process these opportunities (by name, code or account name)

def _matches_filter(value:str, filter_list:list[str]) -> bool:
    """True if filter_list is empty (no filter) or value partially matches any
    entry (case-insensitive). Used for the geo/region/pod processing filters."""
    if not filter_list:
        return True
    value_lower:str = (value or "").lower()
    return any(f.lower() in value_lower for f in filter_list)

if GEO_FILTER_LIST or REGION_FILTER_LIST or POD_FILTER_LIST:
    printColor(
        f"Active area-of-account filters → GEO={GEO_FILTER_LIST or 'ANY'}, "
        f"REGION={REGION_FILTER_LIST or 'ANY'}, POD={POD_FILTER_LIST or 'ANY'}",
        "cyan"
    )

start_timer("1.6 Processing Opportunities LOOP")
for the_opp_code, the_opportunity in opportunity_dict.items():
    print("\n")
    start_timer("1.6.1 Processing Single Opportunity")
    current_opportunity_number += 1
    the_opp_name: str = the_opportunity.opportunity_name



    if OPPORTUNITY_FILTER_LIST:
        is_in_filter: bool = False
        for OPPORTUNITY_FILTER in OPPORTUNITY_FILTER_LIST:
            filter_lower = OPPORTUNITY_FILTER.lower()
            is_in_filter = is_in_filter or (filter_lower in the_opp_name.lower()) or (filter_lower in the_opp_code.lower()) or (filter_lower in the_opportunity.account_name.lower())

        if not is_in_filter:
            printColor(f"⚠ Skipping opportunity {the_opp_name} due to filter '{str(OPPORTUNITY_FILTER_LIST)}'", "yellow")
            continue
        else:
            printColor(f"✓ Processing opportunity {the_opp_name} as it matches filter '{str(OPPORTUNITY_FILTER_LIST)}'", "green")

    # Area-of-account filters: an opportunity must match ALL active geo/region/pod filters.
    if GEO_FILTER_LIST or REGION_FILTER_LIST or POD_FILTER_LIST:
        if not (_matches_filter(the_opportunity.aoa_geo, GEO_FILTER_LIST)
                and _matches_filter(the_opportunity.aoa_region, REGION_FILTER_LIST)
                and _matches_filter(the_opportunity.aoa_pod, POD_FILTER_LIST)):
            printColor(
                f"⚠ Skipping opportunity {the_opp_name} due to geo/region/pod filter "
                f"(geo='{the_opportunity.aoa_geo}', region='{the_opportunity.aoa_region}', pod='{the_opportunity.aoa_pod}')",
                "yellow"
            )
            continue
        else:
            printColor(
                f"✓ Processing opportunity {the_opp_name} - matches geo/region/pod filter "
                f"(geo='{the_opportunity.aoa_geo}', region='{the_opportunity.aoa_region}', pod='{the_opportunity.aoa_pod}')",
                "green"
            )

    print(f"\n{'='*80}")
    printColor(f"Opportunity {current_opportunity_number}/{total_opportunities}: {the_opp_name}", "green")
    print(f"{'='*80}")
    
    # Initialize final_json
    final_json:str = None
    
    # Determine if opportunity is empty
    is_empty:bool = the_opportunity.is_meddpicc_NA() and the_opportunity.is_3whys_NA()
    model_suffix:str = "No-AI" if is_empty else ai_model_name

    if is_empty:
        no_data_opportunities += 1
    else:
        with_data_opportunities += 1
    
    # Generate all filenames
    fully_qualified_datapassedfilename = get_qualified_filename(
        the_opp_name, the_opp_code, "OriginalOpportunityData", "txt", REPORT_DIR
    )
    fully_qualified_totaljsonfilename = get_qualified_filename(
        the_opp_name, the_opp_code, f"TotalJson-{model_suffix}", "json", REPORT_DIR
    )
    # Build a geo/region/pod folder hierarchy for the PDF, cleaning each level
    # for filesystem safety. Skip any level that is empty or "N/A".
    pdf_report_dir = REPORT_DIR
    for aoa_level in (the_opportunity.aoa_geo, the_opportunity.aoa_region, the_opportunity.aoa_pod):
        if aoa_level and aoa_level != "N/A":
            pdf_report_dir = os.path.join(pdf_report_dir, clean_filename_simple(aoa_level))
    os.makedirs(pdf_report_dir, exist_ok=True)

    fully_qualified_reportfilename = get_qualified_filename(
        the_opp_name, the_opp_code, f"OpportunityReport-{model_suffix}", "pdf", pdf_report_dir
    )
    fully_qualified_conversation_filename = get_qualified_filename(
        the_opp_name, the_opp_code, f"Conversation-{model_suffix}", "conv.txt", REPORT_DIR
    )

    # ========== STEP 1: Get or Create JSON ==========
    json_path = Path(fully_qualified_totaljsonfilename)
    
    if json_path.exists():
        # JSON already exists - load it
        skipped_opportunities += 1
        printColor(f"✓ Total JSON already exists, loading: {json_path.name}", "gray")
        with open(fully_qualified_totaljsonfilename, "r", encoding="utf-8") as f:
            final_json = f.read()
        estimated_total_tokens += ru.num_tokens_from_string(final_json, ai_model.get_model_name())
        # Estimate AI tokens from conversation file (last two messages: reasoning + answer)
        conv_path = fully_qualified_conversation_filename
        if Path(conv_path).exists():
            with open(conv_path, "r", encoding="utf-8") as f:
                conv_lines = f.readlines()
            # Read last two messages: reasoning (internal/reasoning) and answer (assistant/text)
            est_completion = 0
            est_reasoning = 0
            for line in reversed(conv_lines):
                msg = json.loads(line.strip())
                if msg["role"] == rc.ROLE_ASSISTANT and msg["msg_type"] == rc.AIC_TYPE_TEXT and est_completion == 0:
                    est_completion = ru.num_tokens_from_string(msg["content_text"], ai_model_name)
                elif msg["role"] == rc.ROLE_INTERNAL and msg["msg_type"] == rc.AIC_TYPE_REASONING and est_reasoning == 0:
                    est_reasoning = ru.num_tokens_from_string(msg["content_text"], ai_model_name)
                if est_completion > 0 and est_reasoning > 0:
                    break
            if est_completion > 0:
                all_runs_completion_tokens_min = min(all_runs_completion_tokens_min, est_completion)
                all_runs_completion_tokens_max = max(all_runs_completion_tokens_max, est_completion)
                all_runs_completion_tokens_sum += est_completion
                all_runs_reasoning_tokens_min = min(all_runs_reasoning_tokens_min, est_reasoning)
                all_runs_reasoning_tokens_max = max(all_runs_reasoning_tokens_max, est_reasoning)
                all_runs_reasoning_tokens_sum += est_reasoning
                est_generated = est_completion + est_reasoning
                all_runs_generated_tokens_min = min(all_runs_generated_tokens_min, est_generated)
                all_runs_generated_tokens_max = max(all_runs_generated_tokens_max, est_generated)
                all_runs_generated_tokens_sum += est_generated
                all_runs_tokens_count += 1
            
    elif is_empty:
        # Empty opportunity - create empty JSON without AI call
        printColor(f"⚠ Empty opportunity (skipping AI): {the_opp_name}", "yellow")
        the_account_name = the_opportunity.account_name
        the_account_code = the_opportunity.account_code
        final_json = get_empty_json(the_opp_name, the_opp_code, the_account_name, the_account_code)
        
        # Write empty JSON
        with open(fully_qualified_totaljsonfilename, 'w', encoding='utf-8') as f:
            f.write(final_json)
        printColor(f"✓ Written empty JSON for opportunity {the_opp_name}", "green")
        # Write original data (even though empty) only if not already present
        final_message_to_AI = str(the_opportunity)
        if not Path(fully_qualified_datapassedfilename).exists():
            with open(fully_qualified_datapassedfilename, "w", encoding="utf-8") as f:
                f.write(final_message_to_AI)
    
    else:
        ai_processed_opportunities += 1
        start_timer("1.6.1 AI - Calling AI for Non-Empty Opportunity")
        # Non-empty opportunity - call AI to generate JSON
        printColorSameLine(f"{the_opp_name} - ", "pink")
        printColor("📊 Processing non-empty opportunity with AI:", "cyan")
        # Prepare message for AI
        final_message_to_AI = str(the_opportunity)
        
        # Write or load original data file
        data_path = Path(fully_qualified_datapassedfilename)
        if data_path.exists():
            with open(fully_qualified_datapassedfilename, "r", encoding="utf-8") as f:
                final_message_to_AI = f.read()
            printColor(f"✓ Loaded existing original data: {the_opp_name}", "gray")
        else:
            with open(fully_qualified_datapassedfilename, "w", encoding="utf-8") as f:
                f.write(final_message_to_AI)
            printColor(f"✓ Written original data: {the_opp_name}", "green")
        
        # Create conversation and collect metrics
        conversation = AIConversation(current_system_prompt)
        
        printColorSameLine(f"{the_opp_name} - ", "pink")
        printColor("🤖 Getting Q/A assessent from AI...", "cyan")
        # Collect all MEDDPICC metrics
        start_timer("1.6.1 AI Collect MEDDPICC Metrics from manual input")

        cache_recap: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-recap", "txt", REPORT_DIR)
        if Path(cache_recap).exists():
            with open(cache_recap, "r", encoding="utf-8") as f:
                the_meddpicc_recap = f.read()
            printColor(f"✓ Loaded cached ManualMetric-recap: {Path(cache_recap).name}", "gray")
        else:
            the_meddpicc_recap = get_opportunity_recap(final_message_to_AI, metric_ai_model)
            with open(cache_recap, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_recap)
        #since the recap will not be used by AI anymore add to the conversation as "INTERNAL" message, to keep it separated from the USER messages containing the actual opportunity data and metrics that AI will use to generate the final JSON. also set it as sticky so that it is always visible at the top of the conversation
        conversation.add_message(rc.ROLE_INTERNAL, f"MEDDPICC Recap:\n{the_meddpicc_recap}\n", is_sticky=True)

        cache_metrics: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-metrics", "txt", REPORT_DIR)
        if Path(cache_metrics).exists():
            with open(cache_metrics, "r", encoding="utf-8") as f:
                the_meddpicc_metrics = f.read()
            printColor(f"✓ Loaded cached ManualMetric-metrics: {Path(cache_metrics).name}", "gray")
        else:
            the_meddpicc_metrics = get_opportunity_metrics_rating(final_message_to_AI, metric_ai_model)
            with open(cache_metrics, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_metrics)
        conversation.add_message(rc.ROLE_USER, f"MEDDPICC Metrics:\n{the_meddpicc_metrics}\n", is_sticky=True)

        cache_economic_buyer: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-economic_buyer", "txt", REPORT_DIR)
        if Path(cache_economic_buyer).exists():
            with open(cache_economic_buyer, "r", encoding="utf-8") as f:
                the_meddpicc_economic_buyer = f.read()
            printColor(f"✓ Loaded cached ManualMetric-economic_buyer: {Path(cache_economic_buyer).name}", "gray")
        else:
            the_meddpicc_economic_buyer = get_opportunity_economic_buyer_rating(final_message_to_AI, metric_ai_model)
            with open(cache_economic_buyer, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_economic_buyer)
        conversation.add_message(rc.ROLE_USER, f"MEDDPICC ECONOMIC BUYER:\n{the_meddpicc_economic_buyer}\n", is_sticky=True)

        cache_decision_criteria = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-decision_criteria", "txt", REPORT_DIR)
        if Path(cache_decision_criteria).exists():
            with open(cache_decision_criteria, "r", encoding="utf-8") as f:
                the_meddpicc_decision_criteria = f.read()
            printColor(f"✓ Loaded cached ManualMetric-decision_criteria: {Path(cache_decision_criteria).name}", "gray")
        else:
            the_meddpicc_decision_criteria = get_opportunity_decision_criteria_rating(final_message_to_AI, metric_ai_model)
            with open(cache_decision_criteria, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_decision_criteria)
        conversation.add_message(rc.ROLE_USER, f"MEDDPICC DECISION CRITERIA:\n{the_meddpicc_decision_criteria}\n", is_sticky=True)

        cache_decision_process: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-decision_process", "txt", REPORT_DIR)
        if Path(cache_decision_process).exists():
            with open(cache_decision_process, "r", encoding="utf-8") as f:
                the_meddpicc_decision_process = f.read()
            printColor(f"✓ Loaded cached ManualMetric-decision_process: {Path(cache_decision_process).name}", "gray")
        else:
            the_meddpicc_decision_process = get_opportunity_decision_process_rating(final_message_to_AI, metric_ai_model)
            with open(cache_decision_process, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_decision_process)
        conversation.add_message(rc.ROLE_USER, f"MEDDPICC DECISION PROCESS:\n{the_meddpicc_decision_process}\n", is_sticky=True)

        cache_procurement_process: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-procurement_process", "txt", REPORT_DIR)
        if Path(cache_procurement_process).exists():
            with open(cache_procurement_process, "r", encoding="utf-8") as f:
                the_meddpicc_procurement_process = f.read()
            printColor(f"✓ Loaded cached ManualMetric-procurement_process: {Path(cache_procurement_process).name}", "gray")
        else:
            the_meddpicc_procurement_process = get_opportunity_procurement_process_rating(final_message_to_AI, metric_ai_model)
            with open(cache_procurement_process, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_procurement_process)
        conversation.add_message(rc.ROLE_USER, f"MEDDPICC PROCUREMENT PROCESS:\n{the_meddpicc_procurement_process}\n", is_sticky=True)

        cache_identify_pain: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-identify_pain", "txt", REPORT_DIR)
        if Path(cache_identify_pain).exists():
            with open(cache_identify_pain, "r", encoding="utf-8") as f:
                the_meddpicc_identify_pain = f.read()
            printColor(f"✓ Loaded cached ManualMetric-identify_pain: {Path(cache_identify_pain).name}", "gray")
        else:
            the_meddpicc_identify_pain = get_opportunity_identify_pain_rating(final_message_to_AI, metric_ai_model)
            with open(cache_identify_pain, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_identify_pain)
        conversation.add_message(rc.ROLE_USER, f"MEDDPICC IDENTIFY PAIN:\n{the_meddpicc_identify_pain}\n", is_sticky=True)

        cache_compelling_event: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-compelling_event", "txt", REPORT_DIR)
        if Path(cache_compelling_event).exists():
            with open(cache_compelling_event, "r", encoding="utf-8") as f:
                the_meddpicc_compelling_event = f.read()
            printColor(f"✓ Loaded cached ManualMetric-compelling_event: {Path(cache_compelling_event).name}", "gray")
        else:
            the_meddpicc_compelling_event = get_opportunity_compelling_event_rating(final_message_to_AI, metric_ai_model)
            with open(cache_compelling_event, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_compelling_event)
        conversation.add_message(rc.ROLE_USER, f"MEDDPICC COMPELLING EVENT:\n{the_meddpicc_compelling_event}\n", is_sticky=True)

        cache_champion: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-champion", "txt", REPORT_DIR)
        if Path(cache_champion).exists():
            with open(cache_champion, "r", encoding="utf-8") as f:
                the_meddpicc_champion = f.read()
            printColor(f"✓ Loaded cached ManualMetric-champion: {Path(cache_champion).name}", "gray")
        else:
            the_meddpicc_champion = get_opportunity_champion_rating(final_message_to_AI, metric_ai_model)
            with open(cache_champion, "w", encoding="utf-8") as f:
                f.write(the_meddpicc_champion)
        conversation.add_message(rc.ROLE_USER, f"MEDDPICC CHAMPION:\n{the_meddpicc_champion}\n", is_sticky=True)

        cache_3whys: str = get_qualified_filename(the_opp_name, the_opp_code, "ManualMetric-3whys", "txt", REPORT_DIR)
        if Path(cache_3whys).exists():
            with open(cache_3whys, "r", encoding="utf-8") as f:
                the_3_whys = f.read()
            printColor(f"✓ Loaded cached ManualMetric-3whys: {Path(cache_3whys).name}", "gray")
        else:
            the_3_whys = get_opportunity_3why_rating(final_message_to_AI, metric_ai_model)
            with open(cache_3whys, "w", encoding="utf-8") as f:
                f.write(the_3_whys)
        conversation.add_message(rc.ROLE_USER, f"3WHYS:\n{the_3_whys}\n", is_sticky=True)

        stop_timer("1.6.1 AI Collect MEDDPICC Metrics from manual input")
        # Add the main opportunity data
        conversation.add_message(rc.ROLE_USER, final_message_to_AI)
        
        # Call AI
        start_timer(f"1.6.1.2 AI Call to {ai_model_name}")
        printColorSameLine(f"{current_opportunity_number}/{total_opportunities} - {the_opp_name} - ", "pink")
        printColor(f"🤖 Querying {ai_model_name} with {conversation.get_total_tokens()} tokens...", "cyan")

        # Variant 3 (strict json_schema) is the production format: the schema enforces the
        # exact MEDDPICC scorecard shape on the Responses API. Conversation already carries
        # system_prompt_v4_schema (current_system_prompt above). To revert to legacy prose,
        # remove output_format here and set current_system_prompt = system_prompt_v4.
        ai_response: str = ai_model.get_answer_from_messages(
            conversation.get_conversation_python_memory_payload(),
            output_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "meddpicc_scorecard",
                    "strict": True,
                    "schema": MEDDPICC_SCORECARD_SCHEMA,
                },
            },
        )
        ai_reasoning: str = ai_model.get_last_reasoning_summary()

        ai_response = fix_json_if_wrong(ai_response)
        ai_elapsed = stop_timer(f"1.6.1.2 AI Call to {ai_model_name}")
        last_call_prompt_tokens = ai_model.get_last_call_prompt_tokens()
        last_call_response_tokens = ai_model.get_last_call_response_tokens()
        last_call_reasoning_tokens = ai_model.get_last_call_reasoning_tokens()
        last_call_total_tokens = ai_model.get_last_call_total_tokens()

        # Log token usage and timing for this AI call
        printColor(
            f"   Tokens → prompt: {last_call_prompt_tokens}, "
            f"completion: {last_call_response_tokens}, "
            f"reasoning: {last_call_reasoning_tokens}, "
            f"total: {last_call_total_tokens} | "
            f"Elapsed: {ai_elapsed:.1f}s",
            "yellow"
        )

        # #####################################################################
        # ##  JSON-FORMAT COMPARISON EXPERIMENT  -  TEMPORARY                ###
        # #####################################################################
        # We produce THREE outputs per opportunity to decide how to force JSON:
        #
        #   PROMPT / ENFORCEMENT                       FILES PRODUCED
        #   v4         prose only          (VARIANT 1) FirstAIAnswer / TotalJson / OpportunityReport-<model>   <- MAIN FLOW
        #   v4_json    json_object         (VARIANT 2) FirstAIAnswer / TotalJson / OpportunityReport-JSONMODE-<model>
        #   v4_schema  json_schema strict  (VARIANT 3) FirstAIAnswer / TotalJson / OpportunityReport-SCHEMA-<model>
        #
        # Each variant block below: (1) makes its extra AI call, (2) saves its raw
        # FirstAIAnswer, (3) runs the SAME post-processing as the main flow and
        # emits its own TotalJson + PDF report (via _experiment_build_variant_outputs)
        # so all three can be compared AND the report pipeline's backward
        # compatibility with json_object / json_schema output can be verified.
        # These blocks are COMPARISON-ONLY: nothing downstream reads their files;
        # the rest of the program keeps using `ai_response`.
        #
        # >>> WHEN YOU DECIDE WHICH ONE TO KEEP (then this whole experiment) <<<
        #   * Keep VARIANT 1 (current)  -> COMMENT OUT both blocks below
        #                                  (and the v4_json / v4_schema imports).
        #   * Adopt VARIANT 2 (json mode) -> in the MAIN call at line ~811 add
        #       output_format={"type": "json_object"} and set
        #       current_system_prompt = system_prompt_v4_json; delete both blocks.
        #   * Adopt VARIANT 3 (strict schema) -> in the MAIN call add the
        #       json_schema output_format shown in the VARIANT 3 block, set
        #       current_system_prompt = system_prompt_v4_schema; delete both blocks.
        # In all cases the two blocks below are TEMPORARY and should be removed
        # once the decision is made (each one is an extra billed AI call).
        # #####################################################################

        # #####################################################################
        # ##  JSON-FORMAT COMPARISON EXPERIMENT  -  DISABLED                  ##
        # ##  Variant 3 (strict json_schema) has been ADOPTED as the main     ##
        # ##  flow (see current_system_prompt = system_prompt_v4_schema and    ##
        # ##  the json_schema output_format on the main AI call above).        ##
        # ##                                                                   ##
        # ##  The two comparison blocks below (Variant 2 = json_object,        ##
        # ##  Variant 3 = json_schema) are kept VERBATIM but disabled by the   ##
        # ##  surrounding triple-quoted string. TO RE-ENABLE FOR A QUICK TEST: ##
        # ##  delete the r''' line just below AND the matching ''' line just   ##
        # ##  after '---- END VARIANT 3 ----'.                                 ##
        # #####################################################################
        r'''
        # ---- VARIANT 2 : native JSON mode (json_object) --- COMMENT OUT TO DROP
        try:
            printColor(f"🤖 Querying JSON MODE {ai_model_name} with {conversation.get_total_tokens()} tokens...", "cyan")

            # Clone the exact same payload, then swap the system prompt (index 0)
            # for the JSON variant. Copy the dicts so the original conversation
            # payload is left untouched.
            json_payload = [dict(m) for m in conversation.get_conversation_python_memory_payload()]
            if json_payload:
                json_payload[0]["content"] = system_prompt_v4_json

            start_timer(f"1.6.1.2-JSONMODE AI Call to {ai_model_name}")
            json_ai_response: str = ai_model.get_answer_from_messages(
                json_payload, output_format={"type": "json_object"}
            )
            json_mode_elapsed = stop_timer(f"1.6.1.2-JSONMODE AI Call to {ai_model_name}")
            printColor(
                f"   JSON MODE → total tokens: {ai_model.get_last_call_total_tokens()} | "
                f"Elapsed: {json_mode_elapsed:.1f}s "
                f"(main flow was {ai_elapsed:.1f}s)",
                "yellow"
            )
            json_ai_response = fix_json_if_wrong(json_ai_response)

            fully_qualified_json_ai_answer: str = get_qualified_filename(
                the_opp_name, the_opp_code, f"FirstAIAnswer-JSONMODE-{model_suffix}", "json", REPORT_DIR
            )
            with open(fully_qualified_json_ai_answer, "w", encoding="utf-8") as f:
                f.write(json_ai_response)
            printColor(f"✓ Written JSON-mode comparison answer: {fully_qualified_json_ai_answer}", "green")

            # Full post-processing + TotalJson + PDF report for this variant.
            _experiment_build_variant_outputs(
                f"JSONMODE-{model_suffix}", json_ai_response, the_opportunity,
                the_opp_name, the_opp_code,
                {
                    'metrics': the_meddpicc_metrics,
                    'economic_buyer': the_meddpicc_economic_buyer,
                    'decision_criteria': the_meddpicc_decision_criteria,
                    'decision_process': the_meddpicc_decision_process,
                    'procurement_process': the_meddpicc_procurement_process,
                    'identify_pain': the_meddpicc_identify_pain,
                    'compelling_event': the_meddpicc_compelling_event,
                    'champion': the_meddpicc_champion,
                    '3WHYs': the_3_whys,
                },
                the_meddpicc_recap, final_message_to_AI, REPORT_DIR, pdf_report_dir,
            )
        except Exception as json_mode_err:
            printColor(f"⚠ JSON-mode comparison call failed (main flow unaffected): {json_mode_err}", "yellow")
        # ---- END VARIANT 2 ---------------------------------------------------

        # ---- VARIANT 3 : strict Structured Outputs (json_schema) - COMMENT OUT TO DROP
        try:
            printColor(f"🤖 Querying SCHEMA MODE {ai_model_name} with {conversation.get_total_tokens()} tokens...", "cyan")
            # Same payload, swap in the lean schema-oriented prompt.
            schema_payload = [dict(m) for m in conversation.get_conversation_python_memory_payload()]
            if schema_payload:
                schema_payload[0]["content"] = system_prompt_v4_schema

            start_timer(f"1.6.1.2-SCHEMA AI Call to {ai_model_name}")
            schema_ai_response: str = ai_model.get_answer_from_messages(
                schema_payload,
                output_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "meddpicc_scorecard",
                        "strict": True,
                        "schema": MEDDPICC_SCORECARD_SCHEMA,
                    },
                },
            )
            schema_mode_elapsed = stop_timer(f"1.6.1.2-SCHEMA AI Call to {ai_model_name}")
            printColor(
                f"   SCHEMA MODE → total tokens: {ai_model.get_last_call_total_tokens()} | "
                f"Elapsed: {schema_mode_elapsed:.1f}s "
                f"(main flow was {ai_elapsed:.1f}s)",
                "yellow"
            )
            schema_ai_response = fix_json_if_wrong(schema_ai_response)

            fully_qualified_schema_ai_answer: str = get_qualified_filename(
                the_opp_name, the_opp_code, f"FirstAIAnswer-SCHEMA-{model_suffix}", "json", REPORT_DIR
            )
            with open(fully_qualified_schema_ai_answer, "w", encoding="utf-8") as f:
                f.write(schema_ai_response)
            printColor(f"✓ Written schema-mode comparison answer: {fully_qualified_schema_ai_answer}", "green")

            # Full post-processing + TotalJson + PDF report for this variant.
            _experiment_build_variant_outputs(
                f"SCHEMA-{model_suffix}", schema_ai_response, the_opportunity,
                the_opp_name, the_opp_code,
                {
                    'metrics': the_meddpicc_metrics,
                    'economic_buyer': the_meddpicc_economic_buyer,
                    'decision_criteria': the_meddpicc_decision_criteria,
                    'decision_process': the_meddpicc_decision_process,
                    'procurement_process': the_meddpicc_procurement_process,
                    'identify_pain': the_meddpicc_identify_pain,
                    'compelling_event': the_meddpicc_compelling_event,
                    'champion': the_meddpicc_champion,
                    '3WHYs': the_3_whys,
                },
                the_meddpicc_recap, final_message_to_AI, REPORT_DIR, pdf_report_dir,
            )
        except Exception as schema_mode_err:
            printColor(f"⚠ Schema-mode comparison call failed (main flow unaffected): {schema_mode_err}", "yellow")
        # ---- END VARIANT 3 ---------------------------------------------------
        '''
        # ^^^^ END DISABLED JSON-FORMAT EXPERIMENT (delete the r''' opener above and
        #      this ''' closer to re-enable Variant 2 / Variant 3 comparison blocks).
        # #####################################################################
        # ##  END JSON-FORMAT COMPARISON EXPERIMENT                          ###
        # #####################################################################

        # Validate and process AI response
        if ai_response and ai_response.strip() and is_valid_json(ai_response):
            try:
                printColor(f"✓ Valid JSON received from AI: {the_opp_name}", "green")
                
                fully_qualified_first_ai_answer: str = get_qualified_filename(
                    the_opp_name, the_opp_code, f"FirstAIAnswer-{model_suffix}", "json", REPORT_DIR
                )

                with open(fully_qualified_first_ai_answer, "w", encoding="utf-8") as f:
                    f.write(ai_response)
                # Track AI response token counts from API (completion + reasoning)
                ai_completion_tokens_min = min(ai_completion_tokens_min, last_call_response_tokens)
                ai_completion_tokens_max = max(ai_completion_tokens_max, last_call_response_tokens)
                ai_completion_tokens_sum += last_call_response_tokens
                ai_reasoning_tokens_min = min(ai_reasoning_tokens_min, last_call_reasoning_tokens)
                ai_reasoning_tokens_max = max(ai_reasoning_tokens_max, last_call_reasoning_tokens)
                ai_reasoning_tokens_sum += last_call_reasoning_tokens
                ai_call_generated = last_call_response_tokens + last_call_reasoning_tokens
                ai_generated_tokens_min = min(ai_generated_tokens_min, ai_call_generated)
                ai_generated_tokens_max = max(ai_generated_tokens_max, ai_call_generated)
                ai_generated_tokens_sum += ai_call_generated
                ai_response_tokens_count += 1
                # Also track for all-runs stats (using exact API values)
                all_runs_completion_tokens_min = min(all_runs_completion_tokens_min, last_call_response_tokens)
                all_runs_completion_tokens_max = max(all_runs_completion_tokens_max, last_call_response_tokens)
                all_runs_completion_tokens_sum += last_call_response_tokens
                all_runs_reasoning_tokens_min = min(all_runs_reasoning_tokens_min, last_call_reasoning_tokens)
                all_runs_reasoning_tokens_max = max(all_runs_reasoning_tokens_max, last_call_reasoning_tokens)
                all_runs_reasoning_tokens_sum += last_call_reasoning_tokens
                all_runs_call_generated = last_call_response_tokens + last_call_reasoning_tokens
                all_runs_generated_tokens_min = min(all_runs_generated_tokens_min, all_runs_call_generated)
                all_runs_generated_tokens_max = max(all_runs_generated_tokens_max, all_runs_call_generated)
                all_runs_generated_tokens_sum += all_runs_call_generated
                all_runs_tokens_count += 1
                # Start with AI response
                current_json: str = ai_response
                #printColor(f"AI Result:\n{current_json}\n", "green")

                # Embed all metrics
                current_json = update_meddpicc_with_qa(current_json, 'metrics', the_meddpicc_metrics)
                current_json = update_meddpicc_with_qa(current_json, 'economic_buyer', the_meddpicc_economic_buyer)
                current_json = update_meddpicc_with_qa(current_json, 'decision_criteria', the_meddpicc_decision_criteria)
                current_json = update_meddpicc_with_qa(current_json, 'decision_process', the_meddpicc_decision_process)
                current_json = update_meddpicc_with_qa(current_json, 'procurement_process', the_meddpicc_procurement_process)
                current_json = update_meddpicc_with_qa(current_json, 'identify_pain', the_meddpicc_identify_pain)
                current_json = update_meddpicc_with_qa(current_json, 'compelling_event', the_meddpicc_compelling_event)
                current_json = update_meddpicc_with_qa(current_json, 'champion', the_meddpicc_champion)
                current_json = update_meddpicc_with_qa(current_json, '3WHYs', the_3_whys)

                # Embed original opportunity text into each scored section
                original_texts = {
                    'metrics': the_opportunity.metric,
                    'economic_buyer': the_opportunity.economic_buyer,
                    'decision_criteria': the_opportunity.decision_criteria,
                    'decision_process': the_opportunity.decision_process,
                    'procurement_process': the_opportunity.procurement_process,
                    'identify_pain': the_opportunity.identify_pain,
                    'compelling_event': the_opportunity.compelling_event,
                    'champion': the_opportunity.champion,
                    'why': the_opportunity.why_change,
                    'why_now': the_opportunity.why_now,
                    'why_us': the_opportunity.why_us,
                }
                current_json = embed_original_text_in_sections(current_json, original_texts)

                if ai_reasoning and ai_reasoning.strip():
                    conversation.add_message(rc.ROLE_INTERNAL, ai_reasoning.strip(), msg_type=rc.AIC_TYPE_REASONING, is_sticky=False)
                
                conversation.add_message(rc.ROLE_ASSISTANT, ai_response.strip(), msg_type=rc.AIC_TYPE_TEXT, is_sticky=True)

                conversation.save_conversation(fully_qualified_conversation_filename)
                total_tokens += conversation.get_total_tokens()
                printColor(f"✓ Written {conversation.get_total_tokens()} tokens to CONVERSATION file: {fully_qualified_conversation_filename}", "pink")
                
                # Add original opportunity data
                current_json = add_original_opportunity_data(current_json, final_message_to_AI)

                # Recompute overall_score.total/.max and overall_rating from the
                # section scores so the report never disagrees with the parts.
                current_json = recompute_overall_score(current_json)

                # Add opportunity recap to JSON for report cover page
                current_json["opportunity_recap"] = the_meddpicc_recap
                
                # Convert to string for writing
                current_json_string: str = json.dumps(current_json, ensure_ascii=False, indent=2)
                
                # Write final JSON
                with open(fully_qualified_totaljsonfilename, "w", encoding="utf-8") as f:
                    f.write(current_json_string)
                estimated_total_tokens += ru.num_tokens_from_string(current_json_string, ai_model.get_model_name())
                printColor(f"✓ Written total JSON file: {fully_qualified_totaljsonfilename}", "green")
                
                final_json = current_json_string
                
            except Exception as e:
                printColor(f"✗ ERROR embedding metrics: {e} in opportunity {the_opp_name}", "red")
                conversation.add_message(rc.ROLE_INTERNAL,
                                         f"EXCEPTION DURING METRIC EMBEDDING: {type(e).__name__}: {e}",
                                         msg_type=rc.AIC_TYPE_INTERNAL, is_sticky=False)
                conversation.save_conversation(fully_qualified_conversation_filename)
                printColor(f"✓ Written CONVERSATION file (with failure marker): {fully_qualified_conversation_filename}", "pink")
                log_opportunities_with_no_ai_answer(the_opp_name, the_opp_code,
                                               f"{e} | NO PDF GENERATED", OPPORTUNITIES_WITHAIERRORS_FILEPATH,
                                               detailed_reason=type(e).__name__)
                final_json = None

        else:
            # AI call failed
            if ai_response is None:
                returned_message = "AI CALL RETURNED NONE"
            elif not ai_response.strip():
                returned_message = "AI CALL RETURNED EMPTY RESPONSE"
            else:
                returned_message = f"INVALID JSON FROM AI: {ai_response[:500]}"
            printColor(f"✗ ERROR: Invalid AI response for opportunity {the_opp_name}", "red")
            printColor(f"  Message: {returned_message[:200]}...", "red")
            conversation.add_message(rc.ROLE_INTERNAL,
                                     f"AI CALL FAILED: {returned_message}",
                                     msg_type=rc.AIC_TYPE_INTERNAL, is_sticky=False)
            conversation.save_conversation(fully_qualified_conversation_filename)
            printColor(f"✓ Written CONVERSATION file (with failure marker): {fully_qualified_conversation_filename}", "pink")
            log_opportunities_with_no_ai_answer(the_opp_name, the_opp_code,
                                               f"{returned_message} | NO PDF GENERATED", OPPORTUNITIES_WITHAIERRORS_FILEPATH,
                                               detailed_reason=ai_model.get_last_error_message() or "")
            final_json = None
        ai_opp_elapsed = stop_timer("1.6.1 AI - Calling AI for Non-Empty Opportunity")
        ai_processing_total_time += ai_opp_elapsed
    is_empty:bool = the_opportunity.is_meddpicc_NA() and the_opportunity.is_3whys_NA()    
    # ========== STEP 2: Write CSV Line (only if valid JSON) ==========
    if final_json and not is_empty:
        success = write_to_csv(final_json, LISTWITHMETRICFILENAME)
        if success:
            printColor(f"✓ Written CSV line. Opportunity {the_opp_name}", "green")
        else:
            printColor(f"✗ Failed to write CSV line. Opportunity {the_opp_name}", "red")
    else:
        printColor(f"⚠ Skipping CSV line - no valid JSON available. Opportunity {the_opp_name} is_empty = {is_empty}", "yellow")

        if is_empty:
            # AI-failure branches already logged a specific reason; only log the empty case here.
            log_opportunities_with_no_ai_answer(the_opp_name, the_opp_code,
                                                "EMPTY OPPORTUNITY - NO AI CALL",
                                                OPPORTUNITIES_WITHAIERRORS_FILEPATH)

        continue  # Skip PDF generation too
    
    # ========== STEP 3: Generate PDF Report if Missing ==========
    pdf_path = Path(fully_qualified_reportfilename)
    
    if pdf_path.exists():
        printColor(f"✓ PDF report already exists: {pdf_path.name}", "gray")
    else:
        printColor(f"📄 Generating PDF report: {pdf_path.name}", "cyan")
        try:
            start_timer("1.6.1.3 Generating PDF for Opportunity")
            report = MEDDPICCReport(
                fully_qualified_totaljsonfilename,
                fully_qualified_reportfilename,
                logo1_path=logo1 if os.path.exists(logo1) else None,
                logo2_path=logo2 if os.path.exists(logo2) else None
            )
            report.generate()
            printColor(f"✓ Generated PDF: {fully_qualified_reportfilename}", "green")
            stop_timer("1.6.1.3 Generating PDF for Opportunity")
        except Exception as e:
            printColor(f"✗ ERROR generating PDF: {e}", "red")
    printColor(f"Finished processing opportunity {current_opportunity_number}/{total_opportunities}: {the_opp_name}", "green")   
    stop_timer("1.6.1 Processing Single Opportunity")
    printColor("================================================================================", "white")


    if check_quit():
        printColor("Quit signal received. Exiting...", "red")
        break

stop_timer("1.6 Processing Opportunities LOOP")
# ========== END OF OPPORTUNITY LOOP ==========
price_per_1000 = float(ai_model.get_price_x_1000_completion_tokens())
total_usd: float = total_tokens / 1000 * price_per_1000
estimated_grand_total_usd: float = estimated_total_tokens / 1000 * price_per_1000

# Calculate averages and projections - using only AI-processed opportunities for accurate averages
avg_cost_per_ai_opportunity:float = total_usd / ai_processed_opportunities if ai_processed_opportunities > 0 else 0
avg_ai_time_per_opportunity:float = ai_processing_total_time / ai_processed_opportunities if ai_processed_opportunities > 0 else 0
expected_total_cost:float = avg_cost_per_ai_opportunity * (total_opportunities - no_data_opportunities)
stop_timer("1. Total Processing")
print_summary_timer()
printColor("===========================================================================", "yellow")
printColor(f"\n🎉 That's all folks! This run exchanged {total_tokens:,} tokens in total. About USD {total_usd:,.2f}", "green")
#printColor(f"🎉                   All runs exchanged {estimated_total_tokens:,} tokens in total. About USD {estimated_grand_total_usd:,.2f}", "green")
printColor(f"💰 Average cost per AI-processed opportunity: USD {avg_cost_per_ai_opportunity:,.2f} (based on {ai_processed_opportunities:,} AI-processed opportunities)", "green")
printColor(f"⏱️  Average AI processing time per opportunity: {avg_ai_time_per_opportunity:,.1f}s (based on {ai_processed_opportunities:,} AI-processed opportunities)", "green")
printColor(f"💸 Expected total cost for all {total_opportunities - no_data_opportunities:,} non-empty opportunities: USD {expected_total_cost:,.2f}", "green")
if ai_response_tokens_count > 0:
    printColor(f"📝 AI completion token stats (this run): min={ai_completion_tokens_min:,}, avg={ai_completion_tokens_sum//ai_response_tokens_count:,}, max={ai_completion_tokens_max:,} (over {ai_response_tokens_count} responses)", "green")
    printColor(f"🧠 AI reasoning token stats  (this run): min={ai_reasoning_tokens_min:,}, avg={ai_reasoning_tokens_sum//ai_response_tokens_count:,}, max={ai_reasoning_tokens_max:,} (over {ai_response_tokens_count} responses)", "green")
    printColor(f"🔢 AI generated token stats  (this run): min={ai_generated_tokens_min:,}, avg={ai_generated_tokens_sum//ai_response_tokens_count:,}, max={ai_generated_tokens_max:,} (over {ai_response_tokens_count} responses)", "green")
if all_runs_tokens_count > 0:
    estimated_label:str = "" if all_runs_tokens_count == ai_response_tokens_count else " - includes estimates from prior runs"
    printColor(f"📝 AI completion token stats (all runs{estimated_label}): min={all_runs_completion_tokens_min:,}, avg={all_runs_completion_tokens_sum//all_runs_tokens_count:,}, max={all_runs_completion_tokens_max:,} (over {all_runs_tokens_count} responses)", "green")
    printColor(f"🧠 AI reasoning token stats  (all runs{estimated_label}): min={all_runs_reasoning_tokens_min:,}, avg={all_runs_reasoning_tokens_sum//all_runs_tokens_count:,}, max={all_runs_reasoning_tokens_max:,} (over {all_runs_tokens_count} responses)", "green")
    printColor(f"🔢 AI generated token stats  (all runs{estimated_label}): min={all_runs_generated_tokens_min:,}, avg={all_runs_generated_tokens_sum//all_runs_tokens_count:,}, max={all_runs_generated_tokens_max:,} (over {all_runs_tokens_count} responses)", "green")
printColor(f"⚠ Opportunities with NO DATA (skipped AI): {no_data_opportunities}", "yellow")
printColor(f"✅ Opportunities AI-processed this run: {ai_processed_opportunities}", "green")
printColor(f"♻️  Opportunities skipped (report already existed): {skipped_opportunities}", "gray")
printColor(f"✅ Total opportunities in scope: {total_opportunities} (AI-processed: {ai_processed_opportunities} + skipped: {skipped_opportunities} + empty: {no_data_opportunities})", "green")


