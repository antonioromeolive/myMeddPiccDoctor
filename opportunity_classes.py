# ------------------------------------------------------------------------------
# File:          opportunity_classes.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
from data_utils import null_data_cleaner, null_bool_cleaner, format_text_field, format_text_field_advanced


class CloseEvent:
    def __init__(self, record_id:str, opportunity_name: str, opportunity_code: str, event_id:str, event_name:str) ->None:
        self.record_id:str = null_data_cleaner(record_id)
        self.opportunity_name: str = null_data_cleaner(opportunity_name)
        self.opportunity_code: str = null_data_cleaner(opportunity_code)
        self.event_id: str = null_data_cleaner(event_id)
        self.event_name:str = null_data_cleaner(event_name)

        self.actual_start:str = None
        self.actual_end:str = None
        self.completed:bool = False
        self.status:str = None
        self.closed_on:str  = None

    def set_record_id(self, record_id: str) -> None:
        self.record_id = null_data_cleaner(record_id)

    def set_closed_on(self, closed_on: str) -> None:
        self.closed_on = null_data_cleaner(closed_on)

    def set_opportunity_name(self, opportunity_name: str) -> None:
        self.opportunity_name = null_data_cleaner(opportunity_name)

    def set_opportunity_code(self, opportunity_code: str) -> None:
        self.opportunity_code = null_data_cleaner(opportunity_code)

    def set_event_id(self, event_id: str) -> None:
        self.event_id = null_data_cleaner(event_id)

    def set_event_name(self, event_name: str) -> None:
        self.event_name = null_data_cleaner(event_name)

    def set_actual_start(self, actual_start: str) -> None:
        self.actual_start = null_data_cleaner(actual_start)

    def set_actual_end(self, actual_end: str) -> None:
        self.actual_end = null_data_cleaner(actual_end)

    def set_completed(self, completed: bool) -> None:
        self.completed = null_bool_cleaner(completed)

    def set_status(self, status: str) -> None:
        self.status = null_data_cleaner(status)

    def __str__(self):

        event_name_string:str = format_text_field_advanced(str(self.event_name), preserve_paragraphs=True)
        #event_name_string:str = fix_encoding_issues(event_name_string)

        return (
            f"\n    Close Event Name: {event_name_string}\n"
            f"      Close Event ID  : {self.event_id}\n"
            f"          Actual Start: {str(self.actual_start)}\n"
            f"          Actual End: {str(self.actual_end)}\n"            
            f"          Completed: {str(self.completed)}\n"
            f"          Status: {str(self.status)}"
        )




class Opportunity():
    def __init__(self, opportunity_name: str, opportunity_code: str)->None:
        self.opportunity_name: str = null_data_cleaner(opportunity_name)
        self.opportunity_code: str = null_data_cleaner(opportunity_code)

        self.account_name: str = "N/A"       
        self.account_code: str = "N/A"         

        self.metric:str = None
        self.economic_buyer:str = None
        self.decision_criteria:str = None
        self.decision_process:str = None
        self.procurement_process:str = None
        self.identify_pain:str = None
        self.compelling_event:str = None
        self.champion:str = None
        
        self.why_us:str = None
        self.why_change:str = None
        self.why_now:str = None
        
        self.next_steps:str = None
        self.close_date:str = None
        self.stage_name:str = None

        # Area-of-account fields from the original opportunity file.
        # Stored only; not (yet) sent to AI or included in any output.
        self.aoa_geo:str = None
        self.aoa_pod:str = None
        self.aoa_region:str = None

        self.close_plan:list[CloseEvent] = []

    def is_meddpicc_NA(self)->bool:
        result:bool = (self.metric is None or self.metric == "N/A")
        result = result and (self.economic_buyer is None or self.economic_buyer == "N/A")
        result = result and (self.decision_criteria is None or self.decision_criteria == "N/A")
        result = result and (self.decision_process is None or self.decision_process == "N/A")
        result = result and (self.procurement_process is None or self.procurement_process == "N/A")
        result = result and (self.identify_pain is None or self.identify_pain == "N/A")
        result = result and (self.compelling_event is None or self.compelling_event == "N/A")
        result = result and (self.champion is None or self.champion == "N/A")
        
        return result

    def is_3whys_NA(self)->bool:
        result:bool = (self.why_us is None or self.why_us == "N/A")
        result = result and (self.why_change is None or self.why_change == "N/A")
        result = result and (self.why_now is None or self.why_now == "N/A")

        return result

    def is_close_plan_NA(self)->bool:
        result:bool = (len(self.close_plan)==0)
        return result
        
    def is_all_NA(self)->bool:
        result:bool = self.is_close_plan_NA() and self.is_3whys_NA() and self.is_meddpicc_NA() 
        return result

    def set_stage_name(self, stage_name:str)->None:
        self.stage_name = null_data_cleaner(stage_name)

    def set_opportunity_name(self, opportunity_name: str) -> None:
        self.opportunity_name = null_data_cleaner(opportunity_name)

    def set_opportunity_code(self, opportunity_code: str) -> None:
        self.opportunity_code = null_data_cleaner(opportunity_code)

    def set_account_name(self, account_name: str) -> None:
        self.account_name = null_data_cleaner(account_name)

    def set_account_code(self, account_code: str) -> None:
        self.account_code = null_data_cleaner(account_code)

    def set_metric(self, metric: str) -> None:
        self.metric = null_data_cleaner(metric)

    def set_economic_buyer(self, economic_buyer: str) -> None:
        self.economic_buyer = null_data_cleaner(economic_buyer)

    def set_decision_criteria(self, decision_criteria: str) -> None:
        self.decision_criteria = null_data_cleaner(decision_criteria)

    def set_decision_process(self, decision_process: str) -> None:
        self.decision_process = null_data_cleaner(decision_process)

    def set_procurement_process(self, procurement_process: str) -> None:
        self.procurement_process = null_data_cleaner(procurement_process)

    def set_identify_pain(self, identify_pain: str) -> None:
        self.identify_pain = null_data_cleaner(identify_pain)

    def set_compelling_event(self, compelling_event: str) -> None:
        self.compelling_event = null_data_cleaner(compelling_event)

    def set_champion(self, champion: str) -> None:
        self.champion = null_data_cleaner(champion)

    def set_why_us(self, why_us: str) -> None:
        self.why_us = null_data_cleaner(why_us)

    def set_why_change(self, why_change: str) -> None:
        self.why_change = null_data_cleaner(why_change)

    def set_why_now(self, why_now: str) -> None:
        self.why_now = null_data_cleaner(why_now)

    def set_next_steps(self, next_steps: str) -> None:
        self.next_steps = null_data_cleaner(next_steps)

    def set_aoa_geo(self, aoa_geo: str) -> None:
        self.aoa_geo = null_data_cleaner(aoa_geo)

    def set_aoa_pod(self, aoa_pod: str) -> None:
        self.aoa_pod = null_data_cleaner(aoa_pod)

    def set_aoa_region(self, aoa_region: str) -> None:
        self.aoa_region = null_data_cleaner(aoa_region)

    def set_close_date(self, close_date: str) -> None:
        self.close_date = null_data_cleaner(close_date)

    def add_close_event(self, close_event:CloseEvent)-> None:
        self.close_plan.append(close_event)


    def __str__(self) -> str:

        next_steps_string:str = format_text_field_advanced(str(self.next_steps), preserve_paragraphs=True)
        #next_steps_string:str = fix_encoding_issues(next_steps_string)

        close_plan_string:str = ""
        if len(self.close_plan)>0:
            close_plan_string = "     Close plan Events BEGIN\n"
            for event in self.close_plan:
                close_plan_string  = close_plan_string + str(event) + "\n"
            
            close_plan_string = close_plan_string + "Close plan Events END\n"                     
        else:
            close_plan_string = (
                "     Close plan Events BEGIN\n"
                "     (no close plan events present)\n"
                "Close plan Events END\n"
            )

        return (
            f"Account Name: {self.account_name}\n"
            f"Account Code: {self.account_code}\n"
            f"Opportunity Name: {self.opportunity_name}\n"
            f"Opportunity Code: {self.opportunity_code}\n"
            f"      Next Steps: {next_steps_string}\n"            
            f"      Close Date: {str(self.close_date)}\n"            
            f"  \nMEDDIPICC:\n"
            f"      Metrics: {str(self.metric)}\n"
            f"      Economic Buyer: {str(self.economic_buyer)}\n"
            f"      Decision Criteria: {str(self.decision_criteria)}\n"
            f"      Decision Process: {str(self.decision_process)}\n"
            f"      Procurement Process: {str(self.procurement_process)}\n"                        
            f"      Identify Pain: {str(self.identify_pain)}\n"            
            f"      Compelling Event: {str(self.compelling_event)}\n"            
            f"      Champion: {str(self.champion)}\n"           
            f"  \n3 WHYs:\n"            
            f"      Why Us: {str(self.why_us)}\n"            
            f"      Why Change: {str(self.why_change)}\n"                                    
            f"      Why Now: {str(self.why_now)}\n"            
            f"  \nCLOSE PLAN:\n"
            f"         {close_plan_string}\n" 
        )

if __name__ == "__main__":
    print("this is a non-executable file... run checkOpportunities.py instead.")