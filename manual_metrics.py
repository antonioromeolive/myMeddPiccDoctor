# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo, , Thomas Lepatre
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
from datetime import date
from account_classes import StrategicPriority, Initiative, Partner, Account, Action
from rom_printing_utils import printColor, printColorSameLine, debugLog, debugLogArray, printCredits
import rom_const as rc
from AIConversation import AIConversation
from AIModelAzure5 import AIModelAzure5
from AIModelAzure4o import AIModelAzure4o

def get_opportunity_recap(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review salesforces opportunities. 
    Every time I give you an opportunity, give me a 3 sentences (max 120 words) summary of the opportunity.
    Always include: What it is about (what product or solution, what customer problem 
    or initiative) and the potential customer value (e.g. cost reduction, revenue growth, efficiency gain) if the opportunity is won and the
    expected timeline for the decision (closure date)
    Only give me the recap. do NOT include explanations, comments, special characters, bullet points.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)

    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(2000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_opportunity_metrics_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the MEDDPICC section of an opportunity and, more in detail, to evaluate the METRIC section of MEDDPICC. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    Every time I give you an opportunity, output exactly the following FIVE questions with Yes/No Answers, with no analysis or commentary:
    1) Are the customers KPIs or metrics specific and measurable?
    2) If the previous question is a yes is there more than two customers KPI mentioned?
    3) Is the target improvement clearly defined (e.g. %revenue growth - cost reduction)?
    4) Is the potential ROI of the solution documented and tied to these metrics?
    5) Are metrics used as differentiators in the **Why Us** section?

    Only output the five questions followed by the answers on the same line. Do not add any other text.
    """
    
    #5) Is there a consensus on the relevance of these metrics to the "Why Us" qualification?

    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result


def get_opportunity_economic_buyer_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the MEDDPICC section of an opportunity and, more in detail, to evaluate the ECONOMIC BUYER section of MEDDPICC. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    Every time I give you an opportunity, output exactly the following TWO questions with Yes/No Answers, with no analysis or commentary:
    1) Is the Economic Buyer identified and their role confirmed?
    2) Are the buyers personal priorities or concerns captured in the summary?

    Only output the two questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_opportunity_decision_criteria_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the MEDDPICC section of an opportunity and, more in detail, to evaluate the DECISION CRITERIA section of MEDDPICC. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    Every time I give you an opportunity, output exactly the following FOUR questions with Yes/No Answers, with no analysis or commentary:
    1) Are the evaluation criteria listed and assigned relative importance?
    2) Are both mandatory and preferred criteria flagged and justified?
    3) Are all decision criteria clear and complete and consistent?
    4) Is the criteria list aligned with the **Why do Anything?** qualification?

    Only output the FOUR questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result


def get_opportunity_decision_process_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the MEDDPICC section of an opportunity and, more in detail, 
    to evaluate the DECISION PROCESS section of MEDDPICC and the PAPER PROCESS inside it. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    
    Every time I give you an opportunity, output exactly the following SIX questions with Yes/No Answers, with no analysis or commentary:

    1) Is there a clear step-by-step outline of the decision process (stakeholders and milestones and timing)?
    2) Are major approval milestones and dependencies called out?
    3) Is the decision process owner named?
    4) Are blockers and bottlenecks or potential process delays anticipated or addressed?
    5) Is there a clear step-by-step outline of the decision process that reflects in the close plan (stakeholders and milestones and timing)?
    6) Is timing for each phase agreed upfront and considered credible?

    Only output the SIX questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_opportunity_procurement_process_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the MEDDPICC section of an opportunity and, more in detail, 
    to evaluate the DECISION PROCESS section of MEDDPICC and the PAPER PROCESS inside it. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    
    Every time I give you an opportunity, output exactly the following FIVE questions with Yes/No Answers, with no analysis or commentary:
    1) Is the legal/procurement/contracting process described in detail? 
    2) Are legal/procurement requirements and responsible parties specified?
    3) Are administrative and policy and/or compliance requirements mapped out clearly?
    4) Is the timing for the paper process included in the overall close plan?
    5) Are hurdles or risks (e.g. compliance or signatures or vendor onboarding) proactively managed or detailed? If yes are steps to proactively prevent them described?

    Only output the FIVE questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_opportunity_identify_pain_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the MEDDPICC section of an opportunity and, more in detail, to evaluate the IDENTIFY PAIN section of MEDDPICC. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    Every time I give you an opportunity, output exactly the following FOUR questions with Yes/No Answers, with no analysis or commentary:
    1) Is the pain statement specific and quantified and business-critical?
    2) Is the sense of urgency agreed upon and documented by the buyer?
    3) Are the impact and consequences of **no change** described?
    4) Is pain linked directly to prioritized business objectives or metrics?

    Only output the FOUR questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result


def get_opportunity_champion_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the MEDDPICC section of an opportunity and, more in detail, to evaluate the CHAMPION section of MEDDPICC. 
    Ignore empty fields, "null", "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    
    Every time I give you an opportunity, output exactly the following TWO questions with Yes/No Answers, with no analysis or commentary:
    1) Is a champion identified by name and title and role within the account?
    2) Is the champion level of influence and support described?

    Only output the TWO questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_opportunity_compelling_event_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the MEDDPICC section of an opportunity and, more in detail, to evaluate the COMPELLING EVENT section of MEDDPICC. 
    Ignore empty fields, "null", "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    
    Every time I give you an opportunity, output exactly the following SEVEN questions with Yes/No Answers, with no analysis or commentary:
    1) Is a specific and time-bound event or deadline clearly identified as creating urgency for this decision?
    2) If yes how does that relate to the **Why now**?
    3) Is the Compelling Event driven by an external factor (like regulation or market shift) or by a critical internal initiative (such as a product launch or strategic milestone)?
    4) Has the prospect or buyer articulated the consequences of missing this deadline or event?
    5) Is there clear evidence that this event is recognized and prioritized by decision-makers?
    6) Has the timeline for this event been integrated into the close plan?
    7) Does the MEDDPICC qualification reference the compelling event as a **must-have driver** (not just a **nice-to-have**)?

    Only output the SEVEN questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_opportunity_3why_rating(the_opportunity_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to review the 3WHYs section of an opportunity.
    Ignore empty fields, "null", "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    
    Every time I give you an opportunity, output exactly the following FOUR questions with Yes/No Answers, with no analysis or commentary:
    1) Why Change - Is there a quantified business pain or executive mandate that current planning tools/processes cannot resolve and is it validated by an executive sponsor?
    2) Why Now - Is there a time-bound trigger (e.g. planning cycle or transformation program or regulatory/market event) requiring a decision and initial value realization within the next two quarters?
    3) Why Us - Do the key decision-makers agree that enterprise-scale Integrated Planning—cross-functional and real-time scenario modeling is a top decision criterion?
    4) Why Us - Are solution differentiators relevant for the customer?
    
    Only output the FOUR questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_opportunity_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result


def get_strategic_priorities_metrics(the_account_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to prepares a standardized review checklist for STRATEGIC PRIORITIES in account plans. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    Every time I give you an account plan, output exactly the following seven questions with Yes/No Answers, with no analysis or commentary:
    1) Are more than two strategic priorities defined? 
    2) Do each strategic priorities include clear measurable or tangible KPIs?
    3) Does each description in the strategic priority section align with its corresponding strategic priority?
    4) Do all fields in the strategic priority section contain an answer? 
    5) Does each field in the strategic priority section explain how the solution will support the customer strategic priorities?
    6) The **How We Will Help** field of EVERY Strategic Priorities section clearly link each priority to a specific our solution/application?
    7) The **How We Will Help** field of EVERY Strategic Priorities section clearly describe the relevant features of the our solution and show the business outcome?

    Only output the seven questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_account_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_initiatives_metrics(the_account_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to prepares a standardized review checklist for the INITIATIVES in account plans. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    Every time I give you an account plan, output exactly the following six questions with Yes/No Answers, with no analysis or commentary:

    1) Is every initiative associated with a strategic priority from the STRATEGIC PRIORITIES section? 
    2) Are all strategic priorities from the STRATEGIC PRIORITIES section represented here (associated to at least one initiative)? 
    3) Does each initiative have a Sales Play associated with it in these fields?
    4) Does each initiative have an Opportunity associated with it in these fields?
    5) Does each initiative have a partner associated with it in these fields?
    6) Does each initiative have a customer use case associated with it in these fields?

    Only output the six questions followed by the answers on the same line. Do not add any other text.
    """
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_account_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_partner_metrics(the_account_text:str, ai_model=None) -> str:
    l_result:str = None


    system_prompt = """
    You are a sales operation manager helping to prepares a standardized review checklist for the PARTNERS alignement in account plans. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    Every time I give you an account plan, output exactly the following five questions with Yes/No Answers, with no analysis or commentary:
    1) Are there more than two GTM Partners present here?
    2) Does each App have a GTM Partner associated with it in these fields?
    3) Does each App have a GTM Partner Access Level associated with it in these fields?
    4) Does each App have a Vendor Access Level associated with it in these fields?
    5) Does each GTM Partner have a partner Client Team Alignement associated with it in these fields?
    Only output the five questions followed by the answers on the same line. Do not add any other text.
    """
    
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_account_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_action_metrics(the_account_text:str, ai_model=None) -> str:
    l_result:str = None


    oggi: date = date.today()
    data_str: str = oggi.strftime("%Y-%m-%d")
        
    system_prompt:str = f"""TODAY is: {data_str}
    You are a sales operation manager helping to prepares a standardized review checklist for the ACTIONS in account plans. 
    Ignore empty fields, "nan", "NaT", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.
    When comparing dates, use TODAY's date as reference and compare to dates following "Due date:" strings.
    All dates are in "YYYY-MM-DD" format.
    Example: 
        TODAY is: 2025-09-19
        Due date: 2026-07-01 --> future date
        Due date: 2024-05-01 --> past date
        Due Date: N/A  --> invalid date

    A valid date is a date in the format "YYYY-MM-DD" that corresponds to a real calendar date. 
    A valid Due Date in the future is a valid date that is after TODAY's date (i.e. "Is Past Date" = No)
    A valid Due Date in the past is a valid date that is before TODAY's date (i.e. "Is Past Date" = Yes)
        
    Answer No to any question related to a Date field if the date field is empty or invalid.

    Every time I give you an account plan, output exactly the following five questions with Yes/No Answers, with no analysis or commentary:
    1) Are there more than five actions articulate here?
    2) Does EVERY Action **Scheduled** or **Pending** have a Due Date in the future  associated with it?
    3) Does any Action have a valid Due Date in the future?
    4) Are there any actions with a valid Due Date in the past and are all of those actions in **Complete** status?
    5) Does EVERY Action have a Vendor Owner associated with it in these fields?
    
    Only output the five questions followed by the answers on the same line. Do not add any other text.
    """
    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_account_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result

def get_use_case_metrics(the_account_text:str, ai_model=None) -> str:
    l_result:str = None
    
    system_prompt = """
    You are a sales operation manager helping to prepares a standardized review checklist for the USE CASES in account plans. 
    Ignore empty fields, "nan", empty, "N/A",  "None", "unknown" and similar when considering if a field is filled or not.

    Every time I give you an account plan, output exactly the following six questions with Yes/No Answers, with no analysis or commentary:
    1) Are there more than two Live/Productive use cases present here?
    2) Are there more than two Planned/ Not Sold use cases present here?
    3) Are there any number of annualised savings above 0$ present here?
    4) Does more than 50% of the Live/Productive Use use cases have a number of annualised savings associated with it in these fields?
    5) Are there any number of associated users above 0 present here?
    6) Does more than 50% of the Live/Productive Use use cases have a number of users associted with it in these fields?
    Only output the six questions followed by the answers on the same line. Do not add any other text.
    """

    conversation:AIConversation = AIConversation(system_prompt)
    conversation.add_message(rc.ROLE_USER, the_account_text)
    
    if ai_model is None:
        ai_model = AIModelAzure4o()
    ai_model.set_user_defined_response_tokens(4000)
    #ai_model_name:str = ai_model.get_model_name()
    l_result:str = ai_model.get_answer_from_messages(conversation.get_conversation_python_memory_payload())

    return l_result


if __name__ == "__main__":
    # Sample JSON data 
    sample_report = """
    ================================================================================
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

    ================================================================================
    """

    printColor("STRATEGIC PRIORITIES", "green")
    result:str = get_strategic_priorities_metrics(sample_report)
    printColor(result, "white")
    printColor("*******************************", "blue")
    printColor("INITIATIVES", "green")
    result:str = get_initiatives_metrics(sample_report)
    printColor(result, "white")
    printColor("*******************************", "blue")
    printColor("PARTNERS", "green")
    result:str = get_partner_metrics(sample_report)
    printColor(result, "white")
    printColor("*******************************", "blue")
    printColor("ACTIONS", "green")
    result:str = get_action_metrics(sample_report)
    printColor(result, "white")
    printColor("*******************************", "blue")
    printColor("USE CASES", "green")
    result:str = get_use_case_metrics(sample_report)
    printColor(result, "white")


    print("That's All Folks")