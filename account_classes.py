# ------------------------------------------------------------------------------
# File:          account_classes.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
from data_utils import null_data_cleaner, null_int_cleaner, null_float_cleaner, null_bool_cleaner, _is_null_value

class UseCase:
    def __init__(self, account_name: str, account_code: str, use_case_name: str, use_case_code: str = None, 
                 status: str = None, users_no_final: int = 0, annualized_savings_final: float = 0.0) -> None:
        self.account_name: str = null_data_cleaner(account_name)         #column C
        self.account_code: str = null_data_cleaner(account_code)         #column D
        self.use_case_name: str = null_data_cleaner(use_case_name)       #column A
        self.use_case_code: str = null_data_cleaner(use_case_code)       #column B
        self.status: str = null_data_cleaner(status)                     #column N
        self.users_no_final: int = null_int_cleaner(users_no_final)      #column W
        self.annualized_savings_final: float = null_float_cleaner(annualized_savings_final) #column X

        """ other fields from the use case tab
        self.associated_opportunity: str = None
        self.standard_use_case: str = None
        self.parent_status: str = None
        self.use_case_status: str = None
        self.use_case_filter: str = None
        self.override: bool = False
        self.override_users: int = 0
        self.override_annualized_savings: float = 0.0
        self.expected_users: int = 0
        self.expected_roi: float = 0.0
        self.project_start_date: str = None
        self.project_start_date_calculated: str = None
        self.go_live_date: str = None
        self.go_live_date_forecast: str = None
        self.milestone: str = None
        self.lob: str = None
        self.lob_app: str = None
        self.implemented_by: str = None
        self.implementation_partner: str = None
        self.implemented_at: str = None
        self.planned_use_cases_within_18_months: bool = False

        self.count: int = 0
        self.count_of_planned_not_sold: int = 0
        self.opportunity_code: str = None
        self.no_associated_opp_cf: str = None
        self.sfdc_id: str = None

        self.users: int = 0
        self.annualized_savings: float = 0.0
        self.annualized_savings_final: float = 0.0
        """

    def __str__(self):
        return (
            f"    Use Case Name: {self.use_case_name} (code: {self.use_case_code})\n"
            f"      Status: {self.status}\n"
            f"      Users: {self.users_no_final}\n"
            f"      Annualized Savings: ${self.annualized_savings_final:,.2f}"
        )
            
"""
f"      Standard Use Case: {self.standard_use_case}\n"
f"      Associated Opportunity: {self.associated_opportunity}\n"
f"      Parent Status: {self.parent_status}\n"
f"      Use Case Status: {self.use_case_status}\n"
f"      Use Case Filter: {self.use_case_filter}\n"
f"      Project Start Date: {self.project_start_date}\n"
f"      Project Start Date (Calculated): {self.project_start_date_calculated}\n"
f"      Go Live Date: {self.go_live_date}\n"
f"      Go Live Date (Forecast): {self.go_live_date_forecast}\n"
f"      Milestone: {self.milestone}\n"
f"      LOB: {self.lob} | LOB App: {self.lob_app}\n"
f"      Implemented By: {self.implemented_by}\n"
f"      Implementation Partner: {self.implementation_partner}\n"
f"      Implemented At: {self.implemented_at}\n"
f"      Planned Use Cases within 18 months: {self.planned_use_cases_within_18_months}\n"
f"      Override: {self.override} | Override Users: {self.override_users} | Override Annualized Savings: {self.override_annualized_savings}\n"
f"      Expected Users: {self.expected_users} | Expected ROI: {self.expected_roi}\n"
f"      Users: {self.users}\n"
f"      Annualized Savings: {self.annualized_savings} | Annualized Saving Final: {self.annualized_saving_final}\n"
f"      Count: {self.count} | Count of Planned Not Sold: {self.count_of_planned_not_sold}\n"
f"      Opportunity Code: {self.opportunity_code} | No Associated Opp CF: {self.no_associated_opp_cf}\n"
f"      SFDC ID: {self.sfdc_id}\n"
"""



class StrategicPriority:
    def __init__(self, account:str, account_code:str, strategic_priority:str, description:str, rank:int, vendor_help:str, linked_initiatives:int, customer_owner:str, gtm_priority:str):
        self.account: str = null_data_cleaner(account)
        self.account_code: str = null_data_cleaner(account_code)
        self.priority: str = null_data_cleaner(strategic_priority)
        self.description:str = null_data_cleaner(description)
        self.rank:int = null_int_cleaner(rank)
        self.linked_initiatives: int = null_int_cleaner(linked_initiatives)
        self.vendor_help: str = null_data_cleaner(vendor_help)
        self.customer_owner:str = null_data_cleaner(customer_owner)
        self.gtm_priority: str = null_data_cleaner(gtm_priority)
    
    def __str__(self):
        return (
            f"    Priority #{self.rank}: {self.priority}\n"
            f"      Description: {self.description}\n"
            f"      GTM Priority: {self.gtm_priority}\n"
            f"      Customer Owner: {self.customer_owner}\n"
            f"      Linked Initiatives: {self.linked_initiatives}\n"
            f"      How We Will Help: {self.vendor_help}"
        )


class Initiative:
    def __init__(self, target_account:str, target_account_code:str, initiative:str, sales_play:str, rank:int, strategic_priority:str, opportunity:str, gtmp_priority:str):
        self.account: str = null_data_cleaner(target_account)
        self.account_code: str = null_data_cleaner(target_account_code)
        self.initiative: str = null_data_cleaner(initiative)
        self.sales_play:str = null_data_cleaner(sales_play)
        self.priority: str = null_data_cleaner(strategic_priority)
        self.rank: int = null_int_cleaner(rank)
        self.strategic_priority: str = null_data_cleaner(strategic_priority)
        self.opportunity: str = null_data_cleaner(opportunity)
        self.gtmp_priority: str = null_data_cleaner(gtmp_priority)

    def __str__(self):
        return (
            f"    Initiative #{self.rank}: {self.initiative}\n"
            f"      Sales Play: {self.sales_play}\n"
            f"      Strategic Priority: {self.strategic_priority}\n"
            f"      Opportunity: {self.opportunity}\n"
            f"      GTMP Priority: {self.gtmp_priority}"
        )


class Action:
    def __init__(self, account:str, account_code:str, action:str, due_date:str, description:str, status:str, vendor_owner:str, partner:str, partner_owner:str, open_action:bool):
        self.account: str = null_data_cleaner(account)
        self.account_code: str = null_data_cleaner(account_code)
        self.action: str = null_data_cleaner(action)
        self.description:str = null_data_cleaner(description)
        self.vendor_owner:str = null_data_cleaner(vendor_owner)
        self.partner_owner:str = null_data_cleaner(partner_owner)
        self.partner: str = null_data_cleaner(partner)
        self.status: str = null_data_cleaner(status)
        self.open_action:bool = null_bool_cleaner(open_action)
        self.due_date: str = null_data_cleaner(due_date)
    
    def __str__(self):
        status_indicator = "✓" if not self.open_action else "○"

        is_past_date = "No"

        if self.due_date is None or str(self.due_date).strip() == "" or str(self.due_date).lower() in ["nan", "nat", "n/a", "none", "unknown"]:
            self.due_date = "N/A"
            is_past_date = "N/A"
        else:
            self.due_date = str(self.due_date).strip()
            from datetime import datetime
            try:
                due_date_obj = datetime.strptime(self.due_date, "%Y-%m-%d")
                if due_date_obj.date() < datetime.today().date():
                    is_past_date = "Yes"
            except ValueError:
                is_past_date = "N/A"
                self.due_date = "N/A"
        
        return (
            f"    [{status_indicator}] {self.action}\n"
            f"      Status: {self.status}\n"
            f"      Due date: {self.due_date.split()[0]}\n"
            f"      Is Past Date: {is_past_date}\n"
            f"      Description: {self.description}\n"
            f"      Vendor Owner: {self.vendor_owner}\n"
            f"      Partner: {self.partner} | \n"
            f"      Partner Owner: {self.partner_owner}"
        )


class Partner:
    def __init__(self,
                 account: str,
                 account_code: str,
                 gtm_partner: str,
                 gtm_partner_access_level: str,
                 vendor_access_level: str,
                 partner_agreed_to_work_with_vendor: bool,
                 partner_agreed_to_align: bool,
                 joint_action_plan_in_progress: bool,
                 joint_action_plan_with_lob: bool,
                 partner_client_team_alignment: bool,
                 business_area: str,
                 billing_country: str,
                 cloud_partner: str,
                 auditor: str,
                 hq_account: str,
                 industry: str,
                 sub_industry: str,
                 arr: float,
                 open_opportunities: int,
                 FY26_pipeline: int,
                 FY25_pipeline: int,
                 FY26_won: int,
                 FY25_won: int,
                 rank: str):

        self.account: str = null_data_cleaner(account)
        self.account_code: str = null_data_cleaner(account_code)
        self.gtm_partner: str = null_data_cleaner(gtm_partner)
        self.gtm_partner_access_level: str = null_data_cleaner(gtm_partner_access_level)
        self.vendor_access_level: str = null_data_cleaner(vendor_access_level)
        self.partner_agreed_to_work_with_vendor: bool = null_bool_cleaner(partner_agreed_to_work_with_vendor)
        self.partner_agreed_to_align: bool = null_bool_cleaner(partner_agreed_to_align)
        self.joint_action_plan_in_progress: bool = null_bool_cleaner(joint_action_plan_in_progress)
        self.joint_action_plan_with_lob: bool = null_bool_cleaner(joint_action_plan_with_lob)
        self.partner_client_team_alignment: bool = null_bool_cleaner(partner_client_team_alignment)
        self.business_area: str = null_data_cleaner(business_area)
        self.billing_country: str = null_data_cleaner(billing_country)
        self.cloud_partner: str = null_data_cleaner(cloud_partner)
        self.auditor: str = null_data_cleaner(auditor)
        self.hq_account: str = null_data_cleaner(hq_account)
        self.industry: str = null_data_cleaner(industry)
        self.sub_industry: str = null_data_cleaner(sub_industry)
        self.arr: float = null_float_cleaner(arr)
        self.open_opportunities: int = null_int_cleaner(open_opportunities)
        self.FY26_pipeline: int = null_int_cleaner(FY26_pipeline)
        self.FY25_pipeline: int = null_int_cleaner(FY25_pipeline)
        self.FY26_won: int = null_int_cleaner(FY26_won)
        self.FY25_won: int = null_int_cleaner(FY25_won)
        self.rank: str = null_data_cleaner(rank)
    
    def __str__(self):
        alignment_status = []
        if self.partner_agreed_to_work_with_vendor:
            alignment_status.append("Agreed to Work")
        if self.partner_agreed_to_align:
            alignment_status.append("Agreed to Align")
        if self.joint_action_plan_in_progress:
            alignment_status.append("JAP in Progress")
        
        return (
            f"    Partner: {self.gtm_partner} (Rank: {self.rank})\n"
            f"      Industry: {self.industry} / {self.sub_industry}\n"
            f"      Location: {self.billing_country} | HQ: {self.hq_account}\n"
            f"      Business Area: {self.business_area}\n"
            f"      Cloud Partner: {self.cloud_partner} | Auditor: {self.auditor}\n"
            f"      Access Levels - GTM: {self.gtm_partner_access_level}, Vendor: {self.vendor_access_level}\n"
            f"      Alignment: {', '.join(alignment_status) if alignment_status else 'None'}\n"
            f"      ARR: ${self.arr:,.2f}\n"
            f"      Open Opportunities: {self.open_opportunities}\n"
            f"      Pipeline - FY25: ${self.FY25_pipeline:,} | FY26: ${self.FY26_pipeline:,}\n"
            f"      Won - FY25: ${self.FY25_won:,} | FY26: ${self.FY26_won:,}"
        )


class Account:
    def __init__(self, account_name:str, account_code:str):
        self.account_name: str = null_data_cleaner(account_name)
        self.account_code: str = null_data_cleaner(account_code)
        self.initiatives:list[Initiative] = []
        self.strategic_priorities:list[StrategicPriority] = []
        self.actions:list[Action] = []
        self.partners:list[Partner] = []
        self.use_cases:list[UseCase] = []
        self.has_relashionship_map:bool = False
        self.relationship_map_url:str = None

    def is_empty_account(self)-> bool:
        result:bool = (len(self.initiatives) == 0 )
        result = result and (len(self.strategic_priorities) == 0)
        result = result and (len(self.partners) == 0)
        result = result and (len(self.actions) == 0)
        result = result and (len(self.use_cases) == 0)
        #result = result and (not self.has_relashionship_map)
        return result

    def add_relationship_map(self, rel_map:str):
        if _is_null_value(rel_map):
            self.relationship_map_url = None
            self.has_relashionship_map = False
        else:
            self.relationship_map_url = rel_map.strip()
            self.has_relashionship_map = True

    def add_initiative(self, initiative:Initiative):
        self.initiatives.append(initiative)

    def get_initiatives(self) -> list[Initiative]:
        return self.initiatives

    def add_strategic_priority(self, priority:StrategicPriority):
        self.strategic_priorities.append(priority)

    def get_strategic_priorities(self) -> list[StrategicPriority]:  # Fixed return type
        return self.strategic_priorities  # Fixed to return strategic_priorities

    def add_action(self, action:Action):
        self.actions.append(action)

    def get_actions(self) -> list[Action]:
        return self.actions

    def add_use_case(self, uc:UseCase):
        self.use_cases.append(uc)

    def get_use_cases(self) -> list[UseCase]:
        return self.use_cases

    def add_partner(self, partner:Partner):
        self.partners.append(partner)  # Fixed to append to partners

    def get_partners(self) -> list[Partner]:
        return self.partners

    def get_account_name(self) -> str:
        return self.account_name

    def get_account_code(self) -> str:
        return self.account_code

    def count_actions(self)->int:
        return len(self.actions)

    def count_initiatives(self) -> int:
        return len(self.initiatives)

    def count_strategic_priorities(self) -> int:
        return len(self.strategic_priorities)
    
    def count_use_cases(self) -> int:
        return len(self.use_cases)

    def __str__(self):
        """Generate a formatted string representation of the Account."""
        separator = "=" * 80
        sub_separator = "-" * 40
        
        # Build the output string
        output = []
        output.append(separator)
        output.append(f"ACCOUNT: {self.account_name} ({self.account_code})")
        output.append(separator)
        
        # Summary section
        output.append("\nSUMMARY:")
        output.append(f"  Strategic Priorities: {self.count_strategic_priorities()}")
        output.append(f"  Initiatives: {self.count_initiatives()}")
        output.append(f"  Actions: {self.count_actions()}")
        output.append(f"  Partners: {len(self.partners)}")
        if self.has_relashionship_map:
            output.append(f"  Relationship Map: {self.relationship_map_url}")
        else:
            output.append("  Relationship Map NOT found!!!")
        
        # Strategic Priorities section
        if self.strategic_priorities:
            output.append(f"\n{sub_separator}")
            output.append(f"STRATEGIC PRIORITIES ({len(self.strategic_priorities)})")
            output.append(sub_separator)
            # Sort by rank for display
            #sorted_priorities = sorted(self.strategic_priorities, key=lambda x: x.rank)
            for priority in self.strategic_priorities:
                output.append(str(priority))
                output.append("")  # Add blank line between items
        else:
            output.append(f"\n{sub_separator}")
            output.append("STRATEGIC PRIORITIES NOT found!!!")
            output.append(sub_separator)
        
        # Initiatives section
        if self.initiatives:
            output.append(f"\n{sub_separator}")
            output.append(f"INITIATIVES ({len(self.initiatives)})")
            output.append(sub_separator)
            # Sort by rank for display
            #sorted_initiatives = sorted(self.initiatives, key=lambda x: x.rank)
            for initiative in self.initiatives:
                output.append(str(initiative))
                output.append("")  # Add blank line between items
        else:
            output.append(f"\n{sub_separator}")
            output.append("INITIATIVES not found!!!")
            output.append(sub_separator)

        if self.use_cases:
            output.append(f"\n{sub_separator}")
            output.append(f"USE CASES ({len(self.use_cases)})")
            output.append(sub_separator)
            # Sort by rank for display
            #sorted_priorities = sorted(self.strategic_priorities, key=lambda x: x.rank)
            for uc in self.use_cases:
                output.append(str(uc))
                output.append("")  # Add blank line between items
        else:
            output.append(f"\n{sub_separator}")
            output.append("USE CASES NOT found!!!")
            output.append(sub_separator)

        # Actions section
        if self.actions:
            output.append(f"\n{sub_separator}")
            output.append(f"ACTIONS ({len(self.actions)})")
            output.append(sub_separator)
            # Group by status
            open_actions = [a for a in self.actions if a.open_action]
            closed_actions = [a for a in self.actions if not a.open_action]
            
            if open_actions:
                output.append("  Open Actions:")
                for action in open_actions:
                    output.append(str(action))
                    output.append("")
            
            if closed_actions:
                output.append("  Completed Actions:")
                for action in closed_actions:
                    output.append(str(action))
                    output.append("")
        else:
            output.append(f"\n{sub_separator}")
            output.append("ACTIONS not found!!!")
            output.append(sub_separator)
        
        # Partners section
        if self.partners:
            output.append(f"\n{sub_separator}")
            output.append(f"PARTNERS ({len(self.partners)})")
            output.append(sub_separator)
            for partner in self.partners:
                output.append(str(partner))
                output.append("")  # Add blank line between items
        else:
            output.append(f"\n{sub_separator}")
            output.append("PARTNERS not found!!!")
            output.append(sub_separator)

        output.append(separator)
        
        return "\n".join(output)
    
if __name__ == "__main__":
    print("this is a non-executable file... run checkAccountPlanV2 instead.")