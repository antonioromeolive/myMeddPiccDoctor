@echo off
REM MIT License - Copyright (c) 2026 Antonio Romeo
REM
REM Puts myMeddPiccDoctor in the Start menu and, if you want, on the desktop; first it unblocks the files of this folder
REM (Windows marks those of a zip downloaded from the internet). After moving this folder, run it again.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0_internal\shortcuts.ps1" -Action Create %*
echo.
pause
