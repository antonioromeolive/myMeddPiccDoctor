# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------

__all__ = [
    "printColorSameLine",
    "printColor",
    "debugJson",
    "printPropertyValue",
    "printColorList",
    "printCredits",
    "debugLog",
    "debugLogArray",
]

import json
from datetime import datetime
import rom_const        as rc
from RomConfig        import RomConfig



def printColorSameLine(text: str, color:str="white"):
    """ funtion to print a text in color WITHOUT newline """
    if color.strip().lower() == "red":
        print(rc.RU_COLOR_RED .format(text), end="")
    elif color.strip().lower() == "green":
        print(rc.RU_COLOR_GREEN .format(text), end="")
    elif color.strip().lower() == "blue":
        print(rc.RU_COLOR_BLUE .format(text), end="")
    elif color.strip().lower() == "yellow":
        print(rc.RU_COLOR_YELLOW .format(text), end="")
    elif color.strip().lower() == "pink":
        print(rc.RU_COLOR_PINK .format(text), end="")
    elif color.strip().lower() == "cyan":
        print(rc.RU_COLOR_CYAN .format(text), end="")
    elif color.strip().lower() == "white":
        print(rc.RU_COLOR_WHITE .format(text), end="")
    elif color.strip().lower() == "black":
        print(rc.RU_COLOR_BLACK .format(text), end="")
    elif color.strip().lower() == "gray":
        print(rc.RU_COLOR_GRAY .format(text), end="")
    elif color.strip().lower() == "light_red":
        print(rc.RU_COLOR_LIGHT_RED .format(text), end="")
    elif color.strip().lower() == "light_green":
        print(rc.RU_COLOR_LIGHT_GREEN .format(text), end="")
    elif color.strip().lower() == "light_yellow":
        print(rc.RU_COLOR_LIGHT_YELLOW .format(text), end="")
    elif color.strip().lower() == "light_blue":
        print(rc.RU_COLOR_LIGHT_BLUE .format(text), end="")
    elif color.strip().lower() == "light_magenta":
        print(rc.RU_COLOR_LIGHT_MAGENTA .format(text), end="")
    elif color.strip().lower() == "light_cyan":
        print(rc.RU_COLOR_LIGHT_CYAN .format(text), end="")
    elif color.strip().lower() == "light_white":
        print(rc.RU_COLOR_LIGHT_WHITE .format(text), end="")

    else:
        print(text, end="")
    return


def printColor(text: str, color:str="white") -> None:
    """ print a text in the defined color """
    if color.strip().lower() == "red":
        print(rc.RU_COLOR_RED .format(text))
    elif color.strip().lower() == "green":
        print(rc.RU_COLOR_GREEN .format(text))
    elif color.strip().lower() == "blue":
        print(rc.RU_COLOR_BLUE .format(text))
    elif color.strip().lower() == "yellow":
        print(rc.RU_COLOR_YELLOW .format(text))
    elif color.strip().lower() == "pink":
        print(rc.RU_COLOR_PINK .format(text))
    elif color.strip().lower() == "cyan":
        print(rc.RU_COLOR_CYAN .format(text))
    elif color.strip().lower() == "white":
        print(rc.RU_COLOR_WHITE .format(text))
    elif color.strip().lower() == "black":
        print(rc.RU_COLOR_BLACK .format(text))
    elif color.strip().lower() == "gray":
        print(rc.RU_COLOR_GRAY .format(text))
    elif color.strip().lower() == "light_red":
        print(rc.RU_COLOR_LIGHT_RED .format(text))
    elif color.strip().lower() == "light_green":
        print(rc.RU_COLOR_LIGHT_GREEN .format(text))
    elif color.strip().lower() == "light_yellow":
        print(rc.RU_COLOR_LIGHT_YELLOW .format(text))
    elif color.strip().lower() == "light_blue":
        print(rc.RU_COLOR_LIGHT_BLUE .format(text))
    elif color.strip().lower() == "light_magenta":
        print(rc.RU_COLOR_LIGHT_MAGENTA .format(text))
    elif color.strip().lower() == "light_cyan":
        print(rc.RU_COLOR_LIGHT_CYAN .format(text))
    elif color.strip().lower() == "light_white":
        print(rc.RU_COLOR_LIGHT_WHITE .format(text))

    else:
        print(text)

    return

def printPropertyValue(property_name:str, property_value:str, color_name:str="white", color_value:str="white")->None:
    """ print a property name and value in color """
    printColorSameLine(property_name + ": ", color_name)
    printColor(property_value, color_value)
    return


#print a list of strings in color
def printColorList(my_list, color:str="white") -> None:
    """ print a list in the defined color """
    for i in range(len(my_list)):
        printColor(my_list[i], color)
    return

def printCredits(program_name:str, version:str, author:str, date:str, copyritght:str, License:str)->None:

    printColor("\n " + program_name + " - Version: " + version, "cyan")
    printColorSameLine("Author      : ", "cyan")
    printColor(author, "blue")
    printColorSameLine("Date        : ", "cyan")
    printColor(date, "blue")
    printColorSameLine("Copyritght  : ", "cyan")
    printColor(copyritght, "blue")
    printColorSameLine("License     : ", "cyan")
    printColor(License, "blue")

    return


def debugLogArray(array_variable, color: str = "red", calling_function:str="") -> None:
    """ 
    debuglogArray function print an array of anything "stringable" in color
    if DEBUG_MODE=True. Also write on file if DEBUG_ON_FILE is True
    """
    my_config = RomConfig()
    DEBUG_MODE: bool = my_config.get_debug_mode()
    DEBUG_ON_FILE: bool = my_config.get_debug_on_file()
        
    if array_variable is None:
        if DEBUG_MODE: 
            debugLog("<None> passed to debugLog", color, calling_function)
    else:
        parm_lenght: int = len(array_variable)
        if DEBUG_MODE or DEBUG_ON_FILE: 
            #for loop L times
            for i in range(parm_lenght):
                debugLog(str(i) + "---", color, calling_function)
                debugLog(str(array_variable[i]), color, calling_function)
    return


def debugLog(any_variable, color: str = "gray", calling_function:str="") -> None:
    """ 
    print a stringin color if DEBUG_MODE=True. Also write on file if DEBUG_ON_FILE is True
    """
    my_config = RomConfig()
    DEBUG_MODE: bool    = my_config.get_debug_mode()
    DEBUG_ON_FILE: bool = my_config.get_debug_on_file()
    DEBUG_FILENAME:str  = my_config.get_debug_filename()

    timestamp: str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    debug_string:str = timestamp + " - " + calling_function + " - " + str(any_variable)
    if DEBUG_MODE:
        #print('DEBUG: ', end='')  
        printColor(debug_string, color)
    
    if DEBUG_ON_FILE:
        
        try:
            with open(DEBUG_FILENAME, "a", encoding="utf-8") as file:
                file.write(debug_string + "\n")
        except Exception:
            printColor("Error writing to file: " + DEBUG_FILENAME, "red")

    return

def debugJson(data, indent=0) -> None:
    """ print an object obtained with json.load """
    myconfig = RomConfig()
    DEBUG_MODE: bool = myconfig.get_debug_mode()
    DEBUG_ON_FILE: bool = myconfig.get_debug_on_file()
    DEBUG_FILENAME: str = myconfig.get_debug_filename()

    
    timestamp: str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    debug_string:str = timestamp 
    if DEBUG_MODE:
        printColor(json.dumps(data, indent=2, ensure_ascii=False), "cyan")
    
    if DEBUG_ON_FILE:
        with open(DEBUG_FILENAME, "a", encoding="utf-8") as file:
            file.write(debug_string + " - JSON BEGIN\n")
            file.write(str(data))
            file.write("\n" + debug_string + " - JSON END\n")
    return

