# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
"""
Printing in colour (romlib.console) and the debug log: debugLog() writes to the log file of the home folder
(logs/myMeddPiccDoctor.log) when MYMEDDPICCDOCTOR_LOG_LEVEL is debug.
"""
import logging

from romlib.console.rom_printing_utils import printColor, printColorSameLine, printCredits, printPropertyValue

__all__ = ["printColorSameLine", "printColor", "printPropertyValue", "printCredits", "debugLog"]

logger = logging.getLogger("myMeddPiccDoctor")


def debugLog(any_variable, color: str = "gray", calling_function: str = "") -> None:
    """ a line of the debug log; color is not used (kept for the callers) """
    logger.debug("%s - %s", calling_function, any_variable)
