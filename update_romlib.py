# ------------------------------------------------------------------------------
# File:          update_romlib.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
update_romlib.py - copies romlib (the reusable packages of myLocalChat) into this project.

romlib/ is a copy: never edit it here. Change it in myLocalChat, commit there, then run:
    python update_romlib.py [folder of myLocalChat]      (default: ../myLocalChat)
Only what is committed there is copied. romlib/SOURCE.txt records the commit and the version of each package.
Stops when romlib/ has changes not committed here: they would be lost.
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile

PROGRAM_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
TARGET            = os.path.join(PROGRAM_DIRECTORY, "romlib")
SOURCE_FILE       = os.path.join(TARGET, "SOURCE.txt")
PARTS             = ("romlib/__init__.py", "romlib/aiconversation", "romlib/aimodel", "romlib/console", "romlib/ini")
VERSION_LINE      = re.compile(r'(?m)^__version__\s*=\s*"([^"]+)"')


def git(folder: str, *arguments: str) -> bytes:
    """ the output of a git command run in the folder """
    result: bytes = subprocess.run(["git", "-C", folder, *arguments], capture_output=True, check=True).stdout
    return result


def package_versions() -> list[str]:
    """ "name version" of every versioned package copied """
    result: list[str] = []
    for name in sorted(os.listdir(TARGET)):
        init_file = os.path.join(TARGET, name, "__init__.py")
        if os.path.isfile(init_file):
            with open(init_file, encoding="utf-8") as source:
                found = VERSION_LINE.search(source.read())
            if found:
                result.append(f"romlib.{name} {found.group(1)}")
    return result


def main() -> int:
    source = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROGRAM_DIRECTORY, "..", "myLocalChat")
    changed = os.path.isdir(TARGET) and git(PROGRAM_DIRECTORY, "status", "--porcelain", "--", "romlib").strip()
    if not os.path.isdir(os.path.join(source, "romlib")):
        print(f"romlib not found in {os.path.abspath(source)}: give the folder of myLocalChat")
        result = 1
    elif changed:
        print("romlib/ has changes not committed here, nothing copied: commit them or undo them first")
        result = 1
    else:
        archive = git(source, "archive", "--format=tar", "HEAD", *PARTS)   # read before the old copy is deleted
        commit = git(source, "log", "-1", "--format=%H %cs").decode().strip()
        if os.path.isdir(TARGET):
            shutil.rmtree(TARGET)
        with tarfile.open(fileobj=io.BytesIO(archive)) as packed:
            packed.extractall(PROGRAM_DIRECTORY, filter="data")
        lines = ["Copied from myLocalChat by update_romlib.py: do not edit the files of this folder.",
                 f"commit {commit}", *package_versions()]
        with open(SOURCE_FILE, "w", encoding="utf-8", newline="\n") as record:
            record.write("\n".join(lines) + "\n")
        print("\n".join(lines))
        result = 0
    return result


if __name__ == "__main__":
    sys.exit(main())
