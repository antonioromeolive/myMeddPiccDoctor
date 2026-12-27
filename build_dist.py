# ------------------------------------------------------------------------------
# File:          build_dist.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
build_dist.py - builds the distribution: a folder that runs without Python, and its zip file (same method as myLocalChat).

Run it with a Python where requirements.txt and requirements_build.txt are installed, best a new virtual environment:
    py -3.13 -m venv build\\venv
    build\\venv\\Scripts\\python -m pip install -r requirements.txt -r requirements_build.txt
    build\\venv\\Scripts\\python build_dist.py [--clean] [--no-deploy]
PyInstaller keeps its work in build/pyinstaller; --clean starts from nothing. --no-deploy stops after the zip: nothing
is copied or installed outside dist.
Result: dist/myMeddPiccDoctor (myMeddPiccDoctor, checkOpportunities, checkAccountPlan and their _internal folder, see
myMeddPiccDoctor.spec; README.md, LICENSE and the files of dist_files: READ ME FIRST.txt, Create shortcuts.cmd, Remove
shortcuts.cmd) and dist/myMeddPiccDoctor-<version>[-<name>]-<system>-<processor>.zip. Of the older zips of dist, only the one of the build
before is kept. Then, when it exists, the local file build/after_build.py (git-ignored) gets the zip.
Last, vscode_deploy.py copies the zip to the myMeddPiccDoctor folder of MY_VSCODE_ZIP_DIR and installs it in the
myMeddPiccDoctor folder of MY_VSCODE_INSTALL_DIR; a variable not set = that step skipped, with a notice. A value written
in myMeddPiccDoctor.env of the home folder wins over the system.
"""
import glob
import importlib.util
import os
import platform
import re
import shutil
import sys
import zipfile

import vscode_deploy

PROGRAM_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
BUILD_DIRECTORY   = os.path.join(PROGRAM_DIRECTORY, "build")
DIST_DIRECTORY    = os.path.join(PROGRAM_DIRECTORY, "dist")
DIST_NAME         = "myMeddPiccDoctor"
VERSION_FILE      = os.path.join(PROGRAM_DIRECTORY, "version.txt")
TIKTOKEN_CACHE    = os.path.join(BUILD_DIRECTORY, "tiktoken_cache")
TIKTOKEN_ENCODINGS = ("cl100k_base", "o200k_base")   #the encodings of rom_util / AIConversation and of the known models
AFTER_BUILD       = os.path.join(BUILD_DIRECTORY, "after_build.py")   #local steps after a build (git-ignored, optional)
TOP_FILES         = ("README.md", "LICENSE")   #copied beside the programs
DIST_FILES_DIRECTORY = os.path.join(PROGRAM_DIRECTORY, "dist_files")   #its files too, but those of INTERNAL_FILES
INTERNAL_FILES    = ("shortcuts.ps1",)   #put in the _internal folder by myMeddPiccDoctor.spec
SYSTEM_NAMES     = {"win32": "windows", "darwin": "macos"}   #sys.platform -> zip name (other systems: as is, linux)
MACHINE_NAMES     = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}   #platform.machine() -> zip name
ZIP_LEVEL         = 1   #deflate level of the zip: 3 times faster than the default 6, about 5% larger
CLEAN_OPTION      = "--clean"   #the build starts from nothing (PyInstaller's work folder and cache)
NO_DEPLOY_OPTION  = "--no-deploy"   #only dist: no local steps after the build, no copy, no installation


def fetch_tiktoken_encodings() -> None:
    """ downloads the encodings into TIKTOKEN_CACHE (the files tiktoken reads from its cache folder) """
    os.environ["TIKTOKEN_CACHE_DIR"] = TIKTOKEN_CACHE
    import tiktoken
    for name in TIKTOKEN_ENCODINGS:
        tiktoken.get_encoding(name)


def dist_version() -> str:
    """ the version of version.txt and the name of its label (the latest git tag without its version number), as a part
    of a file name: 2.0.46-using_ini for the tag v2.0.31_using_ini, 2.0.46 for a tag that is only a version or that is
    not of a version (stable-pre-jsonschema) """
    values = {}
    with open(VERSION_FILE, encoding="utf-8") as version_file:
        for line in version_file:
            if "=" in line:
                key, value = line.strip().split("=", 1)
                values[key] = value
    label = re.fullmatch(r"v?[0-9][0-9.]*[_-]?(.*)", values.get("label", ""))
    name = label.group(1) if label else ""
    version = values.get("version", "0.0.0")
    if name:
        version = f"{version}-{name}"
    result: str = re.sub(r"[^A-Za-z0-9._-]+", "-", version).strip("-")
    return result


def dist_platform() -> str:
    """ the system and the processor the build runs on, as a part of a file name: windows-x64, linux-x64, macos-arm64
    (sys.platform alone says win32 on every Windows, 64-bit too) """
    system = SYSTEM_NAMES.get(sys.platform, sys.platform)
    machine = platform.machine().lower()
    result: str = f"{system}-{MACHINE_NAMES.get(machine, machine)}"
    return result


def add_top_files(built: str) -> None:
    """ copies README.md, LICENSE and the files of dist_files into the built folder, beside the programs """
    sources = []
    for name in TOP_FILES:
        sources.append(os.path.join(PROGRAM_DIRECTORY, name))
    for name in sorted(os.listdir(DIST_FILES_DIRECTORY)):
        if name not in INTERNAL_FILES:
            sources.append(os.path.join(DIST_FILES_DIRECTORY, name))
    for source in sources:
        shutil.copyfile(source, os.path.join(built, os.path.basename(source)))


def make_zip(base: str) -> str:
    """ base.zip of the folder DIST_NAME of the dist folder, that folder at its top (as shutil.make_archive(base, "zip",
    DIST_DIRECTORY, DIST_NAME), at the level ZIP_LEVEL) """
    result: str = base + ".zip"
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED, compresslevel=ZIP_LEVEL) as zipped:
        for folder, sub_folders, files in os.walk(os.path.join(DIST_DIRECTORY, DIST_NAME)):
            sub_folders.sort()
            zipped.write(folder, os.path.relpath(folder, DIST_DIRECTORY))
            for name in sorted(files):
                path = os.path.join(folder, name)
                zipped.write(path, os.path.relpath(path, DIST_DIRECTORY))
    return result


def remove_old_archives(archive: str) -> None:
    """ deletes the zips of the dist folder but the new one and the one of the build before (the most recent of the
    others: a build of the same version overwrites its zip) """
    others = []
    for path in glob.glob(os.path.join(DIST_DIRECTORY, f"{DIST_NAME}-*.zip")):
        if os.path.normcase(os.path.abspath(path)) != os.path.normcase(os.path.abspath(archive)):
            others.append(path)
    others.sort(key=os.path.getmtime, reverse=True)
    for path in others[1:]:
        try:
            os.remove(path)
            print(f"Deleted the old build {os.path.basename(path)}")
        except OSError as e:
            print(f"The old build {path} could not be deleted ({type(e).__name__}: {e}): delete it by hand")


def run_after_build(archive: str) -> None:
    """ the local steps of this PC after a build: after_build(archive) of build/after_build.py, when it exists """
    if os.path.isfile(AFTER_BUILD):
        spec = importlib.util.spec_from_file_location("after_build", AFTER_BUILD)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.after_build(archive)
    else:
        print(f"No local steps after the build ({os.path.relpath(AFTER_BUILD, PROGRAM_DIRECTORY)} not found)")


def load_variables_file() -> None:
    """ the variables of myMeddPiccDoctor.env of the home folder, as the programs read it. No file: only the system's """
    import app_home
    env_file = os.path.join(app_home.home_directory(), app_home.ENV_FILE_NAME)
    if os.path.isfile(env_file):
        app_home.load_env_file(env_file)


def main() -> int:
    import PyInstaller.__main__
    load_variables_file()
    fetch_tiktoken_encodings()
    arguments = [os.path.join(PROGRAM_DIRECTORY, "myMeddPiccDoctor.spec"), "--noconfirm",
                 "--distpath", DIST_DIRECTORY, "--workpath", os.path.join(BUILD_DIRECTORY, "pyinstaller")]
    if CLEAN_OPTION in sys.argv[1:]:
        arguments.append(CLEAN_OPTION)
    PyInstaller.__main__.run(arguments)
    built = os.path.join(DIST_DIRECTORY, DIST_NAME)
    add_top_files(built)
    archive = make_zip(os.path.join(DIST_DIRECTORY, f"{DIST_NAME}-{dist_version()}-{dist_platform()}"))
    print(f"Built {built} and {archive}")
    remove_old_archives(archive)
    if NO_DEPLOY_OPTION in sys.argv[1:]:
        print(f"{NO_DEPLOY_OPTION}: nothing copied or installed outside {DIST_DIRECTORY}")
    else:
        run_after_build(archive)
        vscode_deploy.deploy(archive)
    result: int = 0
    return result


if __name__ == "__main__":
    sys.exit(main())
