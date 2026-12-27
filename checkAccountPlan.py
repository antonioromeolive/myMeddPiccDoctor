# ------------------------------------------------------------------------------
# File:          checkAccountPlan.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo, Thomas Lepatre
# Version:       2.1.20
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
PROGRAM_NAME = "checkAccountPlan.py"
PROGRAM_AUTHOR  = "Antonio Romeo"
#script to go trough a list of accounts and account plan information and check if everything is correct, assigning quality values.
import os
import getopt
import sys
import re
import time
import sys
if sys.platform == "win32":
    import msvcrt

import pandas as pd
import app_home
app_home.start()      # before rom_const, which reads the settings of the home folder when imported
PROGRAM_VERSION = app_home.program_version()      # version.txt, written by the pre-commit hook
import ai_access
import rom_util as ru
import rom_const as rc

from rom_printing_utils import printColor
from romlib.aiconversation import AIConversation


from pathlib import Path


import json
from json_utils import fix_json_if_wrong, clean_json_from_fences, is_valid_json, add_field, clean_reportlab_text
from file_utils import clean_filename_simple, get_qualified_filename, remap_dataframe_headers
from data_utils import  get_empty_account_json

from account_classes import StrategicPriority, Initiative, Partner, Account, Action, UseCase
from account_plan_report import AccountPlanReport, REPORT_SECTIONS
from manual_metrics import get_action_metrics, get_use_case_metrics, get_strategic_priorities_metrics, get_initiatives_metrics, get_partner_metrics

from metric_parser import embed_metrics_in_account_plan_json_string
from extract_fields import (
    get_overall_score,
    get_alignment_with_customer_objectives_score,
    get_alignment_with_customer_objectives_comments,
    get_alignment_with_customer_objectives_suggestions,
    get_clarity_and_specificity_score,
    get_clarity_and_specificity_comments,
    get_clarity_and_specificity_suggestions,
    get_measurability_score,
    get_measurability_comments,
    get_measurability_suggestions,
    get_solution_fit_score,
    get_solution_fit_comments,
    get_solution_fit_suggestions,
    get_completeness_score,
    get_completeness_comments,
    get_completeness_suggestions,
    get_overall_rating,
    get_data_quality_warnings,
    get_overall_assessment

)

from checkAccountPlan_PROMPT import system_prompt_v5, ACCOUNT_PLAN_SCORECARD_SCHEMA

############################################################
###     GLOBAL VARIABLES                                ###
############################################################
SOURCE_DIR:str    = rc.ACCOUNT_PLAN_SOURCE_DIR
REPORT_DIR:str    = rc.ACCOUNT_PLAN_REPORT_DIR
os.makedirs(REPORT_DIR, exist_ok=True)

# Dictionary to store accounts
accounts_dict = {}

def check_quit():
    """Check if 'q' key was pressed. Only works on Windows; returns False on other platforms."""
    if sys.platform != "win32":
        return False
    if msvcrt.kbhit():
        key = msvcrt.getch()
        if key in [b'q', b'Q']:
            return True
    return False


def add_use_case(account_name: str, account_code: str, use_case:UseCase) -> None:
    if account_code in accounts_dict:
        # Account exists, add the initiative
        accounts_dict[account_code].add_use_case(use_case)
    else:
        # Account does not exist, create it and add the initiative
        new_account = Account(account_name, account_code)
        new_account.add_use_case(use_case)
        accounts_dict[account_code] = new_account


def add_relationship_map(account_name: str, account_code: str, relationship_map:str) -> None:
    if account_code in accounts_dict:
        # Account exists, add the initiative
        accounts_dict[account_code].add_relationship_map(relationship_map)
    else:
        # Account does not exist, create it and add the initiative
        new_account = Account(account_name, account_code)
        new_account.add_relationship_map(relationship_map)
        accounts_dict[account_code] = new_account

# Function to add an account/initiative pair
def add_account_initiative(account_name: str, account_code: str, initiative: Initiative) -> None:
    if account_code in accounts_dict:
        # Account exists, add the initiative
        accounts_dict[account_code].add_initiative(initiative)
    else:
        # Account does not exist, create it and add the initiative
        new_account = Account(account_name, account_code)
        new_account.add_initiative(initiative)
        accounts_dict[account_code] = new_account

# Function to add an account/priority pair
def add_strategic_priority(account_name: str, account_code: str, priority: StrategicPriority):
    if account_code in accounts_dict:
        # Account exists, add the priority
        accounts_dict[account_code].add_strategic_priority(priority)
    else:
        # Account does not exist, create it and add the priority
        new_account = Account(account_name, account_code)
        new_account.add_strategic_priority(priority)
        accounts_dict[account_code] = new_account

# Function to add an account/priority pair
def add_action(account_name: str, account_code: str, action:Action):
    if account_code in accounts_dict:
        # Account exists, add the priority
        accounts_dict[account_code].add_action(action)
    else:
        # Account does not exist, create it and add the priority
        new_account = Account(account_name, account_code)
        new_account.add_action(action)
        accounts_dict[account_code] = new_account

# Function to add an account/priority pair
def add_partner(account_name: str, account_code: str, partner:Partner) -> None:
    if account_code in accounts_dict:
        # Account exists, add the priority
        accounts_dict[account_code].add_partner(partner)
    else:
        # Account does not exist, create it and add the priority
        new_account = Account(account_name, account_code)
        new_account.add_partner(partner)
        accounts_dict[account_code] = new_account


def dump_accounts(filename:str = rc.PARSED_ACCOUNT_CSV_DUMP) -> None:
    """Dump all accounts to a CSV file."""
    printColor("Writing account dump file...", "yellow")
    account_dump_csv_filename:str  = filename
    cleaned_account_dump_csv_filename:str = clean_filename_simple(account_dump_csv_filename)
    fully_qualified_account_dump_csv_filename:str = os.path.join(REPORT_DIR, cleaned_account_dump_csv_filename)
    with open(fully_qualified_account_dump_csv_filename, "w", encoding="utf-8") as f:
        f.write("Account Name, Account Code\n")
        for the_account_name, the_account in accounts_dict.items():
            f.write(f"{the_account.account_name},{the_account.account_code}\n")
    printColor(f"Wrote account dump file: {fully_qualified_account_dump_csv_filename}", "green")

SOURCE_STRATEGIC_PRIORITIES:str = rc.SOURCE_STRATEGIC_PRIORITIES
def parse_strategic_priorities() -> None:
    """ The excel containing strategic priority should have this format:
    Account,	Account Code,	One,	Priority,	Rank Text,	Rank,
    Strategic Priority,	Description,	Customer Owner,	
    How We Will Help,	# Linked Initiatives,	Delete?,	
    GTMP Priority,	Display Name
    Some will be ignored. 
    """

    filepath:str = os.path.join(SOURCE_DIR, SOURCE_STRATEGIC_PRIORITIES)
    printColor("Extracting PRIORITIES from file.................: " + filepath, "yellow")
    #read the csv file
    df = pd.read_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)

    #get the number of rows and columns
    num_of_rows = df.shape[0]
    num_of_columns = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns}", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    #print the header map
    printColor(f"Header map: {header_map}", "gray")

    printColor(f"\nPRIORITIES - PROCESSING {num_of_rows} ROWS", "yellow")
    #iterate over the rows

    for i in range(num_of_rows):
        printColor(f"Processing row {i} of {num_of_rows-1} - Account {df.iloc[i, header_map['Account']]}", "blue")
        #I create an strategic priority object from the excel columns

        current_priority = StrategicPriority(
            df.iloc[i, header_map["Account"]],
            df.iloc[i, header_map["Account Code"]],
            df.iloc[i, header_map["Strategic Priority"]],
            df.iloc[i, header_map["Description"]],
            df.iloc[i, header_map["Rank"]],
            df.iloc[i, header_map["How We Will Help"]],
            df.iloc[i, header_map["# Linked Initiatives"]],
            df.iloc[i, header_map["Customer Owner"]],        
            df.iloc[i, header_map["GTMP Priority"]]
        ) 

        #add the initiative to the account
        add_strategic_priority(current_priority.account, current_priority.account_code, current_priority)
    #Now I got the list of accounts and priorities.....
    printColor(f"THE END - Found {num_of_rows} PRIORITIES", "green")
    return

SOURCE_RELATIONSHIP_MAP:str = rc.SOURCE_RELATIONSHIP_MAP
def parse_relationship_map() -> None:
    """ The excel containing actions should have this format:
    Account, Account Code, Paste link to Relationship Map
    """
    filepath:str = os.path.join(SOURCE_DIR, SOURCE_RELATIONSHIP_MAP)
    printColor("Extracting RELATIONSHIP MAPS from file.................: " + filepath, "yellow")
    #read the csv file
    df = pd.read_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)

    #get the number of rows and columns
    num_of_rows: int = df.shape[0]
    num_of_columns: int = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns}", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    #print the header map
    printColor(f"Header map: {header_map}", "gray")

    printColor(f"RELATIONSHIP MAP - PROCESSING {num_of_rows} ROWS", "yellow")
    #iterate over the rows
    for i in range(num_of_rows):
        printColor(f"Processing row {i} of {num_of_rows-1} - Account {df.iloc[i, header_map['Account']]}", "blue")
        #I create an initiative object from the excel columns
        #Opportunity,Account,Account Code,One,Priority,Rank Text,Rank,Strategic Priority,Description,Customer Owner,How We Will Help,# Linked Initiatives,Delete?,GTMP Priority,Display Name
        current_account:str = df.iloc[i, header_map["Account"]]
        current_account_code:str = df.iloc[i, header_map["Account Code"]]
        current_link_to_map:str = df.iloc[i, header_map["Paste link to Relationship Map"]]


        if pd.notna(current_link_to_map) and str(current_link_to_map).strip() != "":
            if current_account_code in accounts_dict:
                # Account exists, add the priority
                accounts_dict[current_account_code].has_relashionship_map = True
                accounts_dict[current_account_code].relationship_map_url = current_link_to_map
            else:
                # Account does not exist, create it and add the priority
                new_account = Account(current_account, current_account_code)
                new_account.has_relashionship_map = True
                new_account.relationship_map_url = current_link_to_map
                accounts_dict[current_account_code] = new_account

    printColor(f"THE END - Found {num_of_rows} RELATIONSHIP MAPS", "green")

    return

SOURCE_ACTIONS:str = rc.SOURCE_ACTIONS
def parse_actions() -> None:
    """ The excel containing actions should have this format:
    Account,	Action,	Account Code,	Country,	Pod,	Account Name,	Vendor AE,	ARR $,	FY25 Pipeline $,	FY25 Won $,	
    FY24 Won $,	Target Account,	Description,	Due Date,	Partner,	Status,	Vendor Owner,	Partner Owner,	Count	
    Action Count,	Status CF,	Open Action?,	Rank, Source	Rank,	â–¼User Filtersâ–¼,	Action User Filter,	Partner User Filter,	Partner Code"""

    filepath:str = os.path.join(SOURCE_DIR, SOURCE_ACTIONS)
    printColor("Extracting ACTIONS from file.................: " + filepath, "yellow")
    #read the csv file
    df = pd.read_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)

    #get the number of rows and columns
    num_of_rows: int = df.shape[0]
    num_of_columns: int = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns}", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    #print the header map
    printColor(f"Header map: {header_map}", "gray")

    printColor(f"\nACTIONS - PROCESSING {num_of_rows} ROWS", "yellow")
    #iterate over the rows
    for i in range(num_of_rows):
        printColor(f"Processing row {i} of {num_of_rows-1} - Account {df.iloc[i, header_map['Account Name']]}", "blue")
        #I create an initiative object from the excel columns
        #Opportunity,Account,Account Code,One,Priority,Rank Text,Rank,Strategic Priority,Description,Customer Owner,How We Will Help,# Linked Initiatives,Delete?,GTMP Priority,Display Name
        current_action = Action(
            df.iloc[i, header_map["Account Name"]],
            df.iloc[i, header_map["Account Code"]],
             df.iloc[i, header_map["Action"]],
            df.iloc[i, header_map["Due Date"]],
            df.iloc[i, header_map["Action"]],
            df.iloc[i, header_map["Status"]],
            df.iloc[i, header_map["Vendor Owner"]],
            df.iloc[i, header_map["Partner"]],            
            df.iloc[i, header_map["Partner Owner"]],
            df.iloc[i, header_map["Open Action?"]]
        ) 

        #add the action to the account
        add_action(current_action.account, current_action.account_code, current_action)
        #printColor(f"Added Action:\n{current_action}", "ref")
        #Now I got the list of accounts and actinos .....
    
    printColor(f"THE END - Found {num_of_rows} ACTIONS", "green")
    return

SOURCE_USE_CASES:str = rc.SOURCE_USE_CASES
def parse_use_cases() -> None:
    """ 
    Header map: {'Use Case': 0, 'Code': 1, 'Parent': 2, 'Parent Code': 3, 'CSOUT04a: Use Case Report': 4, 
    '[TEMP] Delete Use Case': 5, 'Remove from Use Case Honeycomb': 6, 'Select associated opportunity': 7, 
    'Selected Opp Code': 8, 'Is this an App Use Case?': 9, 'Linked Initiative Count': 10, 
    "'-Report Line Items-": 11, 'Standard Use Case': 12, 
    'Status': 13, 'Parent Status': 14, 'Use Case Status': 15, 'Use Case Filter': 16, 
    '# of Users': 17, 'Annualised Saving $': 18, '# Users (Override)': 19, 'Annualised Saving $ (Override)': 20,
     'Override?': 21, '# Users (Final)': 22, 'Annualised Savings (Final)': 23, '# Aggregate Users (Live/In Progress)': 24,
    '# Aggregate Users (Planned)': 25, 'Ann. Saving $ (Live & In Progress)': 26, 'Ann. Saving $ (Planned)': 27, 
    'Expected # of Users': 28, 'Expected ROI': 29, 'Project Start Date': 30, 'Project Start Date (Calculated where not provided )': 31, 
    'Go Live Date': 32, 'Go Live Date (Forecast)': 33, 'Milestone': 34, 'LOB': 35, 'LOB App': 36, 'Implemented by': 37, 
    'Implementation Partner': 38, 'Count': 39, 'Count of Planned/Not Sold': 40, 'Account Name': 41, 'SFDC ID': 42, 
    'Use Case CF': 43, 'No Associated Opp CF': 44, 'Planned Use Cases with Forecast Start within 18 months': 45}
    
    right now only reading a few:
        self.account_name: str = account_name         #column C
        self.account_code: str = account_code         #column D
        self.use_case_name: str = use_case_name       #column A
        self.use_case_code: str = use_case_code       #column B
        self.status: str = status                     #column N
        self.users_no_final: int = 0                  #column W
        self.annualized_savings_final: float = 0.0    #column X

    """

    filepath:str = os.path.join(SOURCE_DIR, SOURCE_USE_CASES)
    printColor("Extracting USE CASES from file.................: " + filepath, "yellow")
    #read the csv file
    df = pd.read_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)

    #get the number of rows and columns
    num_of_rows: int = df.shape[0]
    num_of_columns: int = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns}", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    #print the header map
    printColor(f"Header map: {header_map}", "gray")
 

    printColor(f"USE CASES - PROCESSING {num_of_rows} ROWS", "yellow")
    #iterate over the rows
    for i in range(num_of_rows):
        l_account_name:str = df.iloc[i, header_map["Parent"]]
        printColor(f"Processing row {i} of {num_of_rows-1} - {l_account_name}", "blue")

        l_account_code:str = df.iloc[i, header_map["Parent Code"]]

        if l_account_code in accounts_dict:
            # Account exists, add the priority
            l_account_name = accounts_dict[l_account_code].get_account_name()
            l_uc_code:str = df.iloc[i, header_map["Code"]]
            l_uc_name = df.iloc[i, header_map["Use Case Name"]]
            l_status:str = df.iloc[i, header_map["Status"]]
            l_userno_final:int = 0
            l_annualized_savings_final:float = 0
            
            try:
                l_userno_final:int = int(df.iloc[i, header_map["# Users (Final)"]])
            except (ValueError, TypeError):
                l_userno_final = 0

            try:
                l_annualized_savings_final: float = float(df.iloc[i, header_map["Annualised Savings (Final)"]]) if pd.notna(df.iloc[i, header_map["Annualised Savings (Final)"]]) else 0.0
            except (ValueError, TypeError):
                l_annualized_savings_final = 0.0


            current_uc = UseCase(
                l_account_name,
                l_account_code,
                l_uc_name,
                l_uc_code,
                l_status,
                l_userno_final,
                l_annualized_savings_final
            )
            
            #add the action to the account
            add_use_case(current_uc.account_name, current_uc.account_code, current_uc)
            #printColor(f"Added Use Case:\n{current_uc}", "ref")
        else:
            l_account_name = "N/A"

    printColor(f"THE END - Found {num_of_rows} USE CASES", "green")
    return


SOURCE_INITIATIVES:str = rc.SOURCE_INITIATIVES
def parse_initiatives() -> None:
    """
    The excel containing initiatives should have this format:    
    Account, Initiatives,	Target Account,	Target Account Code,	
    Sales Play or Other Initiative,	Opportunity,	Partner,	Status,	Customer Use Case,	Standard Use Case,	
    Next Steps,	Initiatives,Strategic Priority,	Strategic Priority #	
    GTMP Priority Code
    Partner Code
    Opportunity Code	
    Customer Use Case Code
    """
    filepath:str = os.path.join(SOURCE_DIR, SOURCE_INITIATIVES)
    printColor("Extracting INITIATIVES from file.................: " + filepath, "yellow")
    #read the csv file
    df = pd.read_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)

    #get the number of rows and columns
    num_of_rows = df.shape[0]
    num_of_columns = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns}", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    #print the header map
    printColor(f"Header map: {header_map}", "gray")

    printColor(f"\nINITIATIVES - PROCESSING {num_of_rows} ROWS", "yellow")
    
    #iterate over the rows
    for i in range(num_of_rows):
        printColor(f"Processing row {i} of {num_of_rows-1} - Account {df.iloc[i, header_map['Target Account']]}", "blue")
        #I create an initiative object from the excel columns
        current_initiative = Initiative(
            df.iloc[i, header_map["Target Account"]],
            df.iloc[i, header_map["Target Account Code"]],
            df.iloc[i, header_map["Initiatives"]],
            df.iloc[i, header_map["Sales Play or Other Initiative"]],
            df.iloc[i, header_map["Strategic Priority #"]],       
            df.iloc[i, header_map["Strategic Priority"]],
            df.iloc[i, header_map["Opportunity"]],
            df.iloc[i, header_map["GTMP Priority Code"]]
        ) 
       

        #add the action to the account
        add_account_initiative(current_initiative.account, current_initiative.account_code, current_initiative)
        #printColor(f"Added Initiative:\n{current_initiative}", "ref")
        #Now I got the list of accounts and initiatives .....

    printColor(f"THE END - Found {num_of_rows} INITIATIVES", "green")
    return


SOURCE_PARTNERS:str = rc.SOURCE_PARTNERS
def parse_partners() -> None:
    """
    Account,	Business Area,	Account Code,	
    GTM Partner,	GTM Partner Access Level,	Vendor Access Level,	
    Partner agreed to work with Vendor?,	
    Partner agreed to align,
    Joint Action Plan in progress?	
    Joint Action Plan w. LoB Partner?	
    artner Client Team Alignment,
    Billing Country	
    Cloud Partner	
    Auditor	
    HQ Account,	Industry,	Sub-Industry,	FY25 Owner,	ARR,	
    # Open Opps,	FY26 Pipeline,	FY25 Pipeline,	FY26 Won,	FY25 Won,	FY24 Won,	FY23 Won,	FY22 Won,	Rank,
    # Partner Code
    """
    filepath:str =  os.path.join(SOURCE_DIR, SOURCE_PARTNERS)
    printColor("Extracting PARTNERS from file.................: " + filepath, "yellow")
    #read the csv file
    df = pd.read_excel(filepath)
    remap_dataframe_headers(df, rc.HEADER_MAPPING)

    #get the number of rows and columns
    num_of_rows = df.shape[0]
    num_of_columns = df.shape[1]
    printColor(f"Found {num_of_rows-1} lines and {num_of_columns}", "green")

    #read the header row in a key map
    header_row = df.iloc[0]
    #header_map = {col: i for i, col in enumerate(header_row)}
    header_map = {col: i for i, col in enumerate(df.columns)}

    #print the header map
    printColor(f"Header map: {header_map}", "gray")

    printColor(f"\nPARTNERS - PROCESSING {num_of_rows} ROWS", "yellow")
    

    #iterate over the rows
    for i in range(num_of_rows):
        printColor(f"Processing row {i} of {num_of_rows-1} - Account {df.iloc[i, header_map['Account']]}", "blue")
        #I create an initiative object from the excel columns
        current_partner = Partner(
            df.iloc[i, header_map["Account"]],
            df.iloc[i, header_map["Account Code"]],
            df.iloc[i, header_map["GTM Partner"]],
            df.iloc[i, header_map["GTM Partner Access Level"]],
            df.iloc[i, header_map["Vendor Access Level"]],    
            df.iloc[i, header_map["Partner agreed to work with Vendor?"]],               
            df.iloc[i, header_map["Partner agreed to align"]],               
            df.iloc[i, header_map["Joint Action Plan in progress?"]],               
            df.iloc[i, header_map["Joint Action Plan w. LoB Partner?"]],               
            df.iloc[i, header_map["Partner Client Team Alignment"]],               
            df.iloc[i, header_map["Business Area"]],               
            df.iloc[i, header_map["Billing Country"]],               
            df.iloc[i, header_map["Cloud Partner"]],               
            df.iloc[i, header_map["Auditor"]],               
            df.iloc[i, header_map["HQ Account"]],               
            df.iloc[i, header_map["Industry"]],      
            df.iloc[i, header_map["Sub-Industry"]],      
            df.iloc[i, header_map["ARR"]],      
            df.iloc[i, header_map["# Open Opps"]],               
            df.iloc[i, header_map["FY26 Pipeline"]],               
            df.iloc[i, header_map["FY25 Pipeline"]],               
            df.iloc[i, header_map["FY26 Won"]],               
            df.iloc[i, header_map["FY25 Won"]],               
            df.iloc[i, header_map["Rank"]],               
        ) 

        #add the partner to the account
        add_partner(current_partner.account, current_partner.account_code, current_partner)

    printColor(f"THE END - Found {num_of_rows} PARTNERS", "green")
    return


def showHelp() -> None:
    print("""
    Usage: python checkAccountPlanV2.py [OPTIONS]

    Options:
    -h, --help                      Show this help message and exit.
    -p, --properties <file>         Use an alternative properties file
                                    (default: config.properties of the home folder).
        --home <folder>             The home folder: settings, models, sources, reports, logs
                                    (default: MYMEDDPICCDOCTOR_HOME, else ~/.myMeddPiccDoctor).
        --stop-file <file>          Stop before the next item when this file exists.
        --env                       Show where each environment variable comes from, never its value.

    The AI models (default: the AI_MAIN_* and AI_METRIC_* settings of the properties file):
        --main-provider <name>      Provider of the assessment: azure, claude, claude-azure, openai, ollama...
        --main-model <name>         Its model.
        --main-reasoning <effort>   none, low, medium, high, xhigh or max.
        --metric-provider <name>    The same for the model of the Yes/No questions.
        --metric-model <name>
        --metric-reasoning <effort>
        --list-models               List the models that can be used now.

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
long_options: list[str] = ["help", "properties=", "home=", "stop-file=", "env", "list-models"]
for ai_option in rc.AI_OPTIONS:
    long_options.append(ai_option.removeprefix("--") + "=")

try:
    printColor("Parsing command line arguments....\n" + str(argumentList), "gray")
    # Parsing argument
    arguments, values = getopt.getopt(argumentList, options, long_options)
    for currentArgument, currentValue in arguments:
        printColor("currentArgument: " + currentArgument, "gray")

        if currentArgument in ("-h", "--help"):
            showHelp()
            os._exit(0)
        elif currentArgument == "--env":
            app_home.print_env_report()
            sys.exit(0)
        elif currentArgument == "--list-models":
            ai_access.print_models()
            sys.exit(0)
        elif currentArgument in rc.AI_OPTIONS:
            rc.set_ai_option(currentArgument, currentValue)
        elif currentArgument in ("--home", "--stop-file"):
            pass        # read by app_home
        elif currentArgument in ("-p", "--properties"):
            if not os.path.isfile(currentValue):
                currentValue = app_home.resolve_home_path(currentValue)     # not in the current folder: in the home
            if os.path.isfile(currentValue):
                printColor("Using properties file: " + currentValue, "green")
                rc.reload_config(currentValue)
                # Re-bind module-level variables that were set from rc before the reload
                SOURCE_DIR = rc.ACCOUNT_PLAN_SOURCE_DIR
                REPORT_DIR = rc.ACCOUNT_PLAN_REPORT_DIR
                SOURCE_STRATEGIC_PRIORITIES = rc.SOURCE_STRATEGIC_PRIORITIES
                SOURCE_RELATIONSHIP_MAP = rc.SOURCE_RELATIONSHIP_MAP
                SOURCE_ACTIONS = rc.SOURCE_ACTIONS
                SOURCE_USE_CASES = rc.SOURCE_USE_CASES
                SOURCE_INITIATIVES = rc.SOURCE_INITIATIVES
                SOURCE_PARTNERS = rc.SOURCE_PARTNERS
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



def add_line_from_json_to_csv_file(account_name:str, account_code:str,  file_path:str, json_string:str) -> None:
    """
    Account Name, 
    Account Code,
    Overall Score, 
    Overall Rating,
    Overall Assessment,
    Data Quality Warnings,
    Alignment Score, Alignment Comments, Alignment Suggestions, 
    Clarity Score, Clarity Comments, Clarity Suggestions, 
    Measurability Score, Measurability Comments, Measurability Suggestions, 
    Solution Fit Score, Solution Fit Comments, Solution Fit Suggestions, 
    Completeness Score, Completeness Comments, Completeness Suggestions
    Measurability Score, Measurability Comments, Measurability Suggestions, 
    Solution Fit Score, Solution Fit Comments, Solution Fit Suggestions, 
    Completeness Score, Completeness Comments, Completeness Suggestions
    """

    overall_line: str = account_name.replace(",", ";") + "," + account_code.replace(",", ";") 

    temp_string: str = str(get_overall_score(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line  = overall_line + "," + temp_string

    temp_string: str = str(get_overall_rating(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line  = overall_line + "," + temp_string   

    temp_string: str = str(get_overall_assessment(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line  = overall_line + "," + temp_string  

    temp_string: str = str(get_data_quality_warnings(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line  = overall_line + "," + temp_string   
    
    temp_string = str(get_alignment_with_customer_objectives_score(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string
    
    temp_string = str(get_alignment_with_customer_objectives_comments(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_alignment_with_customer_objectives_suggestions(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_clarity_and_specificity_score(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_clarity_and_specificity_comments(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_clarity_and_specificity_suggestions(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_measurability_score(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_measurability_comments(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_measurability_suggestions(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_solution_fit_score(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_solution_fit_comments(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_solution_fit_suggestions(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_completeness_score(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_completeness_comments(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string

    temp_string = str(get_completeness_suggestions(json_string))
    temp_string = temp_string.replace(",", ";")
    overall_line = overall_line + "," + temp_string + "\n"

    with open(file_path, "a", encoding="utf-8") as f:
        f.write(overall_line)
    
    return #add_line_from_json_to_csv_file


def log_account_with_no_ai_answer(account_name:str, account_code:str, received_answer:str, file_path:str):

    overall_line = str(account_name) + "," + str(account_code) + "," + received_answer + "\n"
    with open(file_path, "a", encoding="utf-8") as f:
        f.write(overall_line)
    return


#####################################################################################################
####   I am going to scan all files and build a big account dictionary....
#####################################################################################################
#printColor("Press space to continue or CTRL-C to abort", "green")
#ru.waitForSpaceBar()

printColor("PROCESSING ACCOUNTS, PRIORITIES, INITIATIVES, ACTIONS, PARTNERS....", "yellow")    
# Create a list to store the results for the second sheet
parse_strategic_priorities()
#dump_accounts("AccountDump_01-AfterPriorities.csv")
parse_actions()
#dump_accounts("AccountDump_02-AfterActions.csv")
parse_initiatives()
#dump_accounts("AccountDump_03-AfterInitiatives.csv")
parse_partners()
#dump_accounts("AccountDump_04-AfterPartners.csv")
parse_relationship_map()
#dump_accounts("AccountDump_05-AfterRelationshipMap.csv")
parse_use_cases()
#dump_accounts("AccountDump_06-AfterUseCases.csv")

results_data:list      = []
dataframes_list:list   = []

print("\n ")

try:
    ai_model = ai_access.create_model("accountplan", ai_access.MAIN, 64000)
    metric_ai_model = ai_access.create_model("accountplan", ai_access.METRIC, ai_access.METRIC_RESPONSE_TOKENS)   # stop now, not halfway
except ai_access.AIConfigurationError as e:
    printColor(f"✗ ERROR: {e}", "red")
    sys.exit(1)
ai_model_name:str = ai_model.get_model_name()

printColor(f"AI models → main: {ai_model_name}, metric: {metric_ai_model.get_model_name()}", "cyan")
total_accounts = len(accounts_dict)

logo1:str = rc.LOGO1
logo2:str = rc.LOGO2

# Toggle sections on/off as needed
REPORT_SECTIONS.update({
    'executive_summary': True,
    'overall_scores': True,
    'strategic_priorities': True,
    'initiatives': True,
    'use_cases': True,
    'partners': True,
    'actions': True,
    'metrics_details': True,  # Detailed metrics questions
    'original_data': True  # Original text data at the end
})

dump_accounts(rc.PARSED_ACCOUNT_CSV_DUMP)

#create a new AccountListWithMetrics.csv
ACCOUNTLISTWITHMETRICFILENAME:str = os.path.join(REPORT_DIR, rc.ACCOUNTLISTWITHMETRICFILENAME)
labels:str = "Account Name, Account Code, Overall Score, Overall Rating, Overall Assessment, Data Quality Wornings, Alignment Score,Alignment Comments,Alignment Suggestions,Clarity Score,Clarity Comments,Clarity Suggestions,Measurability Score,Measurability Comments,Measurability Suggestions,Solution Fit Score,Solution Fit Comments,Solution Fit Suggestions,Completeness Score,Completeness Comments,Completeness Suggestions\n"
with open(ACCOUNTLISTWITHMETRICFILENAME, "w", encoding="utf-8") as f:
    f.write(labels)

ACCOUNT_WITHAIERRORS_FILEPATH:str = os.path.join(REPORT_DIR, rc.ACCOUNT_WITHAIERRORS_FILEPATH)
labels:str = "Account Name, Account Code, AI Answer\n"
with open(ACCOUNT_WITHAIERRORS_FILEPATH, "w", encoding="utf-8") as f:
    f.write(labels)

total_tokens: int = 0
total_cost: float = 0.0
estimated_total_tokens: int = 0
estimated_total_cost: float = 0.0
current_account_number:int = 0
no_data_accounts:int = 0
with_data_accounts:int = 0
skipped_accounts:int = 0              # JSON already existed from a previous run
ai_processed_accounts:int = 0         # Actually processed by AI this run
ai_processing_total_time:float = 0.0  # Cumulative AI processing wall-time (seconds)

ACCOUNT_FILTER_LIST:list[str] = [] #if not empty, only process these accounts (by name or code)

for the_account_code, the_account in accounts_dict.items():
    if app_home.stop_requested():
        printColor("Stop requested. Exiting...", "red")
        break
    
    the_account_name: str = the_account.get_account_name()
    
    if ACCOUNT_FILTER_LIST:
        is_in_filter: bool = False
        for ACCOUNT_FILTER in ACCOUNT_FILTER_LIST:
            filter_lower = ACCOUNT_FILTER.lower()
            is_in_filter = is_in_filter or (filter_lower in the_account_name.lower()) or (filter_lower in the_account_code.lower())

        if not is_in_filter:
            printColor(f"⚠ Skipping opportunity {the_account_name} due to filter '{str(ACCOUNT_FILTER_LIST)}'", "yellow")
            continue
        else:
            printColor(f"✓ Processing opportunity {the_account_name} as it matches filter '{str(ACCOUNT_FILTER_LIST)}'", "green")    

    
    current_account_number += 1
    
    print(f"\n{'='*80}")
    print(f"Processing Account {current_account_number}/{total_accounts}: {the_account_name}")
    print(f"{'='*80}")
    
    # Determine AI model suffix based on whether account is empty
    model_suffix = "No-AI" if the_account.is_empty_account() else ai_model_name
    
    # Generate all filenames
    fully_qualified_datapassedfilename = get_qualified_filename(
        the_account_name, the_account_code, f"OriginalData-{model_suffix}", "txt", REPORT_DIR
    )
    fully_qualified_totaljsonfilename = get_qualified_filename(
        the_account_name, the_account_code, f"TotalJson-{model_suffix}", "json", REPORT_DIR
    )
    fully_qualified_reportfilename = get_qualified_filename(
        the_account_name, the_account_code, f"AccountPlanReport-{model_suffix}", "pdf", REPORT_DIR
    )
    
    # ========== STEP 1: Get or Create JSON ==========
    json_path = Path(fully_qualified_totaljsonfilename)
    final_json:str = ""
    if json_path.exists():
        # JSON already exists - load it
        skipped_accounts += 1
        printColor(f"✓ Total JSON already exists, loading: {json_path.name}", "gray")
        with open(fully_qualified_totaljsonfilename, "r", encoding="utf-8") as f:
            final_json = f.read()
        estimated_total_tokens += ru.num_tokens_from_string(final_json, ai_model.get_model_name())
    elif the_account.is_empty_account():
        # Empty account - create empty JSON without AI call
        printColor(f"⚠ Empty account detected - creating empty JSON ({the_account_name})", "yellow")
        final_json = get_empty_account_json(the_account_name, the_account_code)
        
        # Write empty JSON
        with open(fully_qualified_totaljsonfilename, "w", encoding="utf-8") as f:
            f.write(final_json)
        printColor(f"✓ Written empty JSON: {fully_qualified_totaljsonfilename}", "green")
        no_data_accounts += 1        
        # Also write the original data file (even though it's empty)
        final_message_to_AI = str(the_account)
        with open(fully_qualified_datapassedfilename, "w", encoding="utf-8") as f:
            f.write(final_message_to_AI)
    
    else:
        # Non-empty account - call AI to generate JSON
        ai_processed_accounts += 1
        ai_start_time = time.time()
        printColor(f"📊 Processing non-empty account with AI ({the_account_name})", "blue")
        
        # Prepare the message for AI
        final_message_to_AI:str = None
        final_message_to_AI_cleaned = None
        
        # Write or load original data file
        data_path = Path(fully_qualified_datapassedfilename)
        if data_path.exists():
            with open(fully_qualified_datapassedfilename, "r", encoding="utf-8") as f:
                final_message_to_AI = f.read()
            final_message_to_AI_cleaned = clean_reportlab_text(final_message_to_AI)
        else:
            final_message_to_AI = str(the_account).strip()
            final_message_to_AI_cleaned = clean_reportlab_text(final_message_to_AI)
            with open(fully_qualified_datapassedfilename, "w", encoding="utf-8") as f:
                f.write(final_message_to_AI_cleaned)
            printColor(f"✓ Written original data: {fully_qualified_datapassedfilename}", "green")
        
        final_message_to_AI = final_message_to_AI_cleaned
        # Create conversation and add metrics
        conversation = AIConversation(system_prompt_v5)
        conversation.add_message(rc.ROLE_USER, final_message_to_AI, is_sticky = True)
        
        # Add all metrics to conversation
        metrics_error: str = ""
        ai_response = ""
        try:
            sp_metrics = get_strategic_priorities_metrics(final_message_to_AI)
            conversation.add_message(rc.ROLE_USER, f"Strategic Priorities Metrics:\n{sp_metrics}\n", is_sticky=True)
            initiatives_metrics = get_initiatives_metrics(final_message_to_AI)
            conversation.add_message(rc.ROLE_USER, f"Initiatives Metrics:\n{initiatives_metrics}\n", is_sticky=True)
            partners_metrics = get_partner_metrics(final_message_to_AI)
            conversation.add_message(rc.ROLE_USER, f"Partners Metrics:\n{partners_metrics}\n", is_sticky=True)
            actions_metrics = get_action_metrics(final_message_to_AI)
            conversation.add_message(rc.ROLE_USER, f"Actions Metrics:\n{actions_metrics}\n", is_sticky=True)
            use_cases_metrics = get_use_case_metrics(final_message_to_AI)
            conversation.add_message(rc.ROLE_USER, f"Use Cases Metrics:\n{use_cases_metrics}\n", is_sticky=True)
        except ai_access.AIAnswerError as e:
            metrics_error = str(e)
            printColor(f"✗ ERROR: {metrics_error}", "red")

        # Call AI (without all the metrics the assessment is not asked: the account goes to the errors file)
        if not metrics_error:
            printColor(f"🤖 Querying {ai_model_name}...", "cyan")
            # Strict json_schema (Structured Outputs) enforces the exact account-plan
            # scorecard shape on the API side, mirroring the opportunities pipeline.
            # To revert to prompt-only JSON, drop the output format argument below.
            ai_response = ai_access.ask(ai_model, conversation, {
                "type": "json_schema",
                "json_schema": {
                    "name": "account_plan_scorecard",
                    "strict": True,
                    "schema": ACCOUNT_PLAN_SCORECARD_SCHEMA,
                },
            })
        ai_response = fix_json_if_wrong(ai_response)
        
        # Validate AI response
        if ai_response and ai_response.strip() and is_valid_json(ai_response):
            printColor("✓ Valid JSON received from AI", "green")
            
            fully_qualified_conversation_filename: str = get_qualified_filename(
                the_account_name, the_account_code, f"Conversation-{model_suffix}", rc.CHAT_EXTENSION_DEFAULT, REPORT_DIR
            )
            conversation.add_message(rc.ROLE_ASSISTANT, ai_response, is_sticky=True)
            conversation.save_conversation(fully_qualified_conversation_filename)
            printColor(f"✓ Written Conversation: {fully_qualified_conversation_filename}", "green")            
            total_tokens += conversation.get_total_tokens()
            # Embed metrics into JSON
            current_json = ai_response
            current_json = embed_metrics_in_account_plan_json_string(current_json, {
                'strategic_priorities': sp_metrics,
                'initiatives': initiatives_metrics,
                'partners': partners_metrics,
                'actions': actions_metrics,
                'use_cases': use_cases_metrics
            }, original_account_data=final_message_to_AI)
            
            # Write final JSON
            with open(fully_qualified_totaljsonfilename, "w", encoding="utf-8") as f:
                f.write(current_json)
            printColor(f"✓ Written total JSON: {fully_qualified_totaljsonfilename}", "green")
        
            final_json = current_json
            estimated_total_tokens += ru.num_tokens_from_string(final_json, ai_model.get_model_name())
        else:
            # AI call failed
            returned_message = metrics_error or ai_response or ai_model.get_last_error_message() or "NO VALID ANSWER FROM AI"
            printColor(f"✗ ERROR: Invalid AI response for account:{the_account_name}", "red")
            printColor(f"  Message: {returned_message[:200]}...", "red")
            log_account_with_no_ai_answer(the_account_name, the_account_code, 
                                         returned_message, ACCOUNT_WITHAIERRORS_FILEPATH)
            continue  # Skip to next account
        ai_processing_total_time += time.time() - ai_start_time

    # ========== STEP 2: Write CSV Line (only if we have valid JSON) ==========
    if final_json is not None:
        add_line_from_json_to_csv_file(the_account_name, the_account_code, 
                                    ACCOUNTLISTWITHMETRICFILENAME, final_json)
        printColor(f"✓ Written CSV line for account {the_account_name}", "green")
    else:
        printColor(f"⚠ Skipping CSV line - no valid JSON available - {current_account_number}-{the_account_name}-{the_account_code}", "red")
        log_account_with_no_ai_answer(the_account_name, the_account_code, "No valid AI JSON FILE", ACCOUNT_WITHAIERRORS_FILEPATH)        
        continue  # Skip PDF generation too
    # ========== STEP 3: Generate PDF Report if Missing ==========
    pdf_path = Path(fully_qualified_reportfilename)
    
    if pdf_path.exists():
        printColor(f"✓ PDF report already exists: {pdf_path.name}", "gray")
    else:
        printColor(f"📄 Generating PDF report: {pdf_path.name}", "cyan")
        try:
            report = AccountPlanReport(
                json_file_path=fully_qualified_totaljsonfilename,
                output_path=fully_qualified_reportfilename,
                logo1_path=logo1 if os.path.exists(logo1) else None,
                logo2_path=logo2 if os.path.exists(logo2) else None
            )
            report.generate_report()
            printColor(f"✓ Generated PDF: {fully_qualified_reportfilename}", "green")
        except Exception as e:
            printColor(f"✗ ERROR generating PDF: {e}", "red")

    if check_quit():
        printColor("Quit signal received. Exiting...", "red")
        break

printColor("\n🎉 That's All Folks", "pink")

# every call of this run, metrics included: tokens reported by the provider, prices of the models files
total_tokens = ai_access.session_tokens()
total_usd: float = float(ai_access.session_cost())

# Calculate averages and projections - using only AI-processed accounts for accurate averages
avg_cost_per_ai_account:float = total_usd / ai_processed_accounts if ai_processed_accounts > 0 else 0
avg_ai_time_per_account:float = ai_processing_total_time / ai_processed_accounts if ai_processed_accounts > 0 else 0
expected_total_cost:float = avg_cost_per_ai_account * (total_accounts - no_data_accounts)

printColor("===========================================================================", "yellow")
printColor(f"\n🎉 That's all folks! This run exchanged {total_tokens:,} tokens in total. About USD {total_usd:,.2f}", "green")
printColor(f"💰 Average cost per AI-processed account: USD {avg_cost_per_ai_account:,.2f} (based on {ai_processed_accounts:,} AI-processed accounts)", "green")
printColor(f"⏱️  Average AI processing time per account: {avg_ai_time_per_account:,.1f}s (based on {ai_processed_accounts:,} AI-processed accounts)", "green")
printColor(f"💸 Expected total cost for all {total_accounts - no_data_accounts:,} non-empty accounts: USD {expected_total_cost:,.2f}", "green")
printColor(f"⚠ Accounts with NO DATA (skipped AI): {no_data_accounts}", "yellow")
printColor(f"✅ Accounts AI-processed this run: {ai_processed_accounts}", "green")
printColor(f"♻️  Accounts skipped (report already existed): {skipped_accounts}", "gray")
printColor(f"✅ Total accounts in scope: {total_accounts} (AI-processed: {ai_processed_accounts} + skipped: {skipped_accounts} + empty: {no_data_accounts})", "green")


