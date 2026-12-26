# ------------------------------------------------------------------------------
# File:          rom_platform.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.97
# Last modified: 2026-12-25
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
All the platform-specific code (Windows, Linux, macOS) lives here.
Each feature has one function per platform (_<feature>_windows / _linux / _macos) and one general
function choosing which to call: the rest of the program calls only the general functions.
Standard library only, and no import of other project modules, so that any module can use it.
"""
import os
import sys
import threading
import time

IS_WINDOWS:bool = sys.platform == "win32"
IS_MACOS:bool   = sys.platform == "darwin"


# ---------------------------------------------------------------------------- user profile folder

def _user_profile_folder_windows() -> str:
    return os.getenv("USERPROFILE") or ""

def _user_profile_folder_posix() -> str:
    return os.getenv("HOME") or ""

def user_profile_folder() -> str:
    """ Return the user profile folder: %USERPROFILE% on Windows, $HOME on Linux and macOS; "" when not set. """
    if IS_WINDOWS:
        profile = _user_profile_folder_windows()
    else:
        profile = _user_profile_folder_posix()
    return profile


# ---------------------------------------------------------------------------- space key

def _space_pressed_windows(timeout:float) -> bool:
    import msvcrt
    end = time.monotonic() + timeout
    pressed = False
    timed_out = False
    while not pressed and not timed_out:
        while not pressed and msvcrt.kbhit():
            pressed = msvcrt.getwch() == " "
        timed_out = time.monotonic() >= end
        if not pressed and not timed_out:
            time.sleep(0.01)
    return pressed

def _space_pressed_posix(timeout:float) -> bool:
    """ Linux and macOS: read stdin in cbreak mode (keys arrive one by one, no echo) for timeout seconds. """
    import select
    import termios  # pylint: disable=import-error  # Linux / macOS only
    import tty
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    end = time.monotonic() + timeout
    pressed = False
    timed_out = False
    try:
        tty.setcbreak(fd)
        while not pressed and not timed_out:
            ready, _, _ = select.select([fd], [], [], max(0.0, end - time.monotonic()))
            if ready:
                pressed = os.read(fd, 1) == b" "
            else:
                timed_out = True
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    return pressed

def space_pressed(timeout:float) -> bool:
    """ Wait up to timeout seconds; return True as soon as the space key is pressed in the console.
    Other keys are consumed and ignored. Without a console to read (GUI: the script runs outside the main
    thread; redirected stdin) it only waits and returns False.
    """
    if threading.current_thread() is not threading.main_thread() or sys.stdin is None or not sys.stdin.isatty():
        time.sleep(timeout)
        pressed = False
    elif IS_WINDOWS:
        pressed = _space_pressed_windows(timeout)
    else:
        pressed = _space_pressed_posix(timeout)
    return pressed


# ---------------------------------------------------------------------------- terminal colours

def _enable_ansi_colors_windows() -> None:
    import ctypes
    from ctypes import wintypes
    STD_OUTPUT_HANDLE = -11
    ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetStdHandle.argtypes = [wintypes.DWORD]
    kernel32.GetStdHandle.restype = wintypes.HANDLE
    kernel32.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    handle = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
    mode = wintypes.DWORD()
    if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):     # fails when the output is not a console
        kernel32.SetConsoleMode(handle, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING)

def enable_ansi_colors() -> None:
    """ Windows: make the console window interpret the ANSI colour codes: the classic one (conhost) prints them as text
    until a program asks for it, Windows Terminal always does it. Call it before the first coloured text. Nothing
    changes when the output is a file or a pipe. Linux and macOS terminals always interpret them: nothing to do. """
    if IS_WINDOWS:
        _enable_ansi_colors_windows()


# ---------------------------------------------------------------------------- taskbar identity

def _set_app_id_windows(app_id:str) -> None:
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)

def set_app_id(app_id:str) -> None:
    """ Windows: give the process its own taskbar identity, so the taskbar shows the window icon instead of the icon
    of python.exe. Call it before the first window. Linux and macOS show the window icon as is: nothing to do. """
    if IS_WINDOWS:
        _set_app_id_windows(app_id)

