# ------------------------------------------------------------------------------
# File:          _property_list.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.56
# Last modified: 2026-11-04
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

class RomPropertyList:
    def __init__(self):
        self.sections = {}

    def insert_section(self, section_name:str) -> None:
        l_section: str = section_name.upper()
        if l_section not in self.sections:
            self.sections[l_section] = {}

    def insert_property(self, section_name, property_name, property_value) -> None:
        l_section: str = section_name.upper()
        l_property_name: str = property_name.lower()
        if l_section not in self.sections:
            self.sections[l_section] = {}
        self.sections[l_section][l_property_name] = property_value

    def read_value(self, section_name, property_name)->str |None:
        l_section: str = section_name.upper()
        l_property_name: str = property_name.lower()        
        if l_section in self.sections and l_property_name in self.sections[l_section]:
            return self.sections[l_section][l_property_name]
        return None

    def remove_section(self, section_name: str) -> None:
        self.sections.pop(section_name.upper(), None)

    def remove_property(self, section_name: str, property_name: str) -> None:
        self.sections.get(section_name.upper(), {}).pop(property_name.lower(), None)

    def getPropertyList(self) ->dict:
        return self.sections

if __name__ == '__main__':
    print("RomPropertyList.py - not an executable module.")