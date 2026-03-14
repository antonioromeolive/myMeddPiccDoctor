# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
import os
import RomPropertyList as rpl

RP_PROPERTYFILENAME:str = "RomProperties.properties"
loc_DEBUG_MODE:bool = False   #set to True to enable debug logging


def debugLog(any_variable, color_unused: str = "gray") -> None:
    if loc_DEBUG_MODE:
        print('DEBUG: ', end='')  
        print(str(any_variable))
    return


class RomProperties:
    _instance = None
    __my_property_list = None
    __comments = None
    __initialized:bool = False

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(RomProperties, cls).__new__(cls)
        return cls._instance
    
    def __init__(self, property_file:str = RP_PROPERTYFILENAME) -> None:
      
        if self.__initialized:
            return
        else:
            self.__initialized = True
        self.__comments = []
        self.__property_file: str = property_file
        self.__my_property_list   = rpl.RomPropertyList()

        #create a new property file if it does not exist
        if not os.path.isfile(self.__property_file):
            with open(self.__property_file, "w", encoding="utf-8") as f:
                f.write("#This is an automatically generate comment. You can add comments like this ONLY AT THEBEGINNING  of the file\n")

        #open the property file and read it into the property list
        line_number:int = 0
        with open(self.__property_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if len(line) > 0:

                    if line[0] == "#":
                        self.__comments.append((line_number, line))
                    elif line[0] == "[" and line[-1] == "]":
                        section_name = line[1:-1]
                        if section_name is None  or section_name == "":
                            debugLog("Error: Section name cannot be empty in property file: " + line, "red")
                        elif section_name not in self.__my_property_list.getPropertyList():
                            self.__my_property_list.insert_section(section_name)
                    elif "=" not in line:
                        debugLog("Info: Line ignored in property file: " + line, "Yellow")
                    else:
                        property_name:str = None
                        property_value:str = None
                        property_name, property_value = line.split("=", 1)
                        property_name = property_name.strip()
                        property_value = property_value.strip()
                        self.__my_property_list.insert_property(section_name, property_name, property_value)
                line_number += 1
        return

    def setProperty(self, section_name:str, property_name:str, property_value:str) -> None:
        debugLog("RomProperties.setProperty", "red")
        self.__my_property_list.insert_property(section_name, property_name, property_value)

        self.writePropertyFile()
        return

    def save(self) ->None:
        self.writePropertyFile()
        return

    def writePropertyFile(self) -> None:
        debugLog("RomProperties.writePropertyFile", "red")
        line_number:int = 0
        #write all properties to the property file rewriting it all
        with open(self.__property_file, "w", encoding="utf-8") as f:

            if self.__comments is not None:
                for comment in self.__comments:
                    f.write(comment[1] + "\n")
                    line_number = comment[0]

            for section_name in self.__my_property_list.getPropertyList():
                f.write("\n[" + section_name + "]\n")
                for property_name in self.__my_property_list.getPropertyList()[section_name]:
                    current_value = self.__my_property_list.read_value(section_name, property_name)
                    if current_value is None:
                        current_value = ""
                    else:
                        current_value = current_value.strip()
                        f.write(property_name + "=" + current_value + "\n")
            line_number += 1
        return
    
    def printProperties(self) -> None:
        debugLog("RomProperties.printProperties", "red")
        #print all properties in the property list
        for section_name in self.__my_property_list.getPropertyList():
            print("[" + section_name + "]")
            for property_name in self.__my_property_list.getPropertyList()[section_name]:
                current_value: str | None = self.__my_property_list.read_value(section_name, property_name)
                if current_value is None:
                    current_value = ""
                else:
                    print(property_name + "=" + self.__my_property_list.read_value(section_name, property_name))

        return
    
    def getProperty(self, section_name:str, property_name:str, property_default:str)->str:
        debugLog("RomProperties.getPropertyValue", "red")
        if section_name is None or section_name == "":
            debugLog("Error: Section name cannot be empty in property file: using default ", "red")
            section_name = "DEFAULT"

        result = self.__my_property_list.read_value(section_name, property_name)
        if (result) is None or (result==""):
            self.setProperty(section_name, property_name, property_default)
            result: str = property_default
        return result

    def getPropertyStringOrNone(self, section_name:str, property_name:str, property_default:str = "")->str:
        """ return 'None' or empty string or 'None'. Set value to '' if non existant or empty string"""
        debugLog("RomProperties.getPropertyValue", "red")
        
        result:str = property_default
        if section_name is None or section_name == "":
            debugLog("Error: Section name cannot be empty in property file: using DEFAULT ", "red")
            section_name = "DEFAULT"

        result = self.__my_property_list.read_value(section_name, property_name)
        if (result) is None or (result=="") or (result == "None"):
            the_value = "None"
            self.setProperty(section_name, property_name, the_value)
            result = ""
        return result


    def getPropertyInt(self, section_name:str, property_name:str, property_default:int=0)->int:
        """ Return 0 if not found or not a number """
        debugLog(f"RomProperties.getPropertyInt: section = {section_name}- property ={property_name}", "red")
        result: str | None = self.__my_property_list.read_value(section_name, property_name)
        result_int: int = property_default
        #if result is a number then return it as an int
        try:
            result_int = int(result)
        except Exception as e:
            debugLog("Error converting int value: " + str(e))
            result_int = property_default
            self.setPropertyInt(section_name, property_name, result_int)                

        return result_int
    
    def setPropertyInt(self, section_name:str, property_name:str, property_value:int) -> None:  
        debugLog(f"RomProperties.setPropertyInt - section = {section_name}- property ={property_name}", "red")
        self.setProperty(section_name, property_name, str(property_value))
        return
    
    def getPropertyFloat(self, section_name:str, property_name:str, property_default:float=0)->float:
        """ Return 0 if not found or not a number """
        debugLog(f"RomProperties.getPropertyFloat: section = {section_name}- property ={property_name}", "red")
        result: str | None = self.__my_property_list.read_value(section_name, property_name)
        result_float: float = property_default
        
        try:
            result_float = float(result)
        except Exception as e:
            debugLog("Error converting float value: " + str(e))
            result_float = property_default
            self.setPropertyFloat(section_name, property_name, result_float)            

        return result_float
    
    def setPropertyFloat(self, section_name:str, property_name:str, property_value:float) -> None:  
        debugLog(f"RomProperties.setPropertyFloat: section = {section_name}- property ={property_name}", "red")
        self.setProperty(section_name, property_name, str(property_value))
        return

    def setPropertyBool(self, section_name:str, property_name:str, property_value:bool) -> None:  
        debugLog("RomProperties.addPropertyBool", "red")
        self.setProperty(section_name, property_name, str(property_value))
        return
    
    def getPropertyBool(self, section_name:str, property_name:str, property_default:bool=False) -> bool:  
        debugLog("RomProperties.getPropertyBool", "red")
        result: str | None = self.__my_property_list.read_value(section_name, property_name)
        if (result) is None or (result==""):
            self.setProperty(section_name, property_name, str(property_default))
            result_bool:bool = property_default
        elif result.lower() == "true":
            result_bool:bool = True
        elif result.lower() == "false":
            result_bool:bool = False
        else:
            result_bool:bool = property_default

        return result_bool

    def getPropertyFilename(self)->str:
        return  self.__property_file
    
    def getPropertyFullPath(self)->str:
        return os.path.abspath(self.__property_file)

if __name__ == '__main__':
    print("RomProperties.py - not an executable module.")