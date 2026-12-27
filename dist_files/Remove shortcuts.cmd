@echo off
REM MIT License - Copyright (c) 2026 Antonio Romeo
REM
REM Removes the shortcuts "Create shortcuts.cmd" made (Start menu and desktop). The programs stay: to remove them too,
REM delete this folder afterwards; your settings and reports are in %USERPROFILE%\.myMeddPiccDoctor.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0_internal\shortcuts.ps1" -Action Remove %*
echo.
pause
