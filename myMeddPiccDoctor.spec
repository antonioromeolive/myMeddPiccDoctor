# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build of the distribution: run it with  python build_dist.py  (it sets TIKTOKEN_CACHE_DIR).
# One folder, dist/myMeddPiccDoctor: the window and the two console programs it starts, sharing its _internal folder.
# Beside them, from dist_files (build_dist.py): READ ME FIRST.txt and the two shortcut scripts, which run
# _internal/shortcuts.ps1.
import os

from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                 VarFileInfo, VarStruct, VSVersionInfo)

TIKTOKEN_CACHE = os.environ["TIKTOKEN_CACHE_DIR"]

DATAS = [
    ("version.txt", "."),
    ("LICENSE", "."),
    ("config.properties.template", "."),        # copied to a new home (app_home.start())
    ("myMeddPiccDoctor.TEMPLATE.env", "."),
    ("elecar_logo.png", "."),
    ("elecar_presales_logo.png", "."),
    ("data/opportunities/*.xlsx", "data/opportunities"),
    ("data/accountplans/*.xlsx", "data/accountplans"),
    ("romlib/aimodel/models/*.models.ini", "romlib/aimodel/models"),
    (TIKTOKEN_CACHE, "tiktoken_cache"),
    ("dist_files/shortcuts.ps1", "."),         # run by the two shortcut scripts
]
# romlib.aimodel imports its modules by name at their first use; tiktoken_ext: the encodings plugin (no hook)
HIDDEN_IMPORTS = ["romlib.aimodel." + name for name in ("_model", "_factory", "_azure", "_claude", "_ollama", "_fake", "_ini",
                                                        "_files", "_update", "_openai_decoder")]
HIDDEN_IMPORTS += ["tiktoken_ext", "tiktoken_ext.openai_public"]
EXCLUDES = ["tkinter", "matplotlib", "setuptools", "pkg_resources", "_distutils_hack", "PySide6.QtNetwork", "__main__"]
OPTIONS = [("X utf8", None, "OPTION")]          # output sent to a file or a pipe is UTF-8, as in a console

# Qt files the window never uses (~27 MB): the software OpenGL renderer and the translations of Qt itself
UNUSED_QT_FILES = ("opengl32sw.dll",)
UNUSED_QT_FOLDERS = (os.path.join("PySide6", "translations") + os.sep,)
ICON = "icons/myMeddPiccDoctor.ico"             # written by app_icon.py

SCRIPTS = {"myMeddPiccDoctor": "myMeddPiccDoctor.py", "checkOpportunities": "checkOpportunities.py", "checkAccountPlan": "checkAccountPlan.py"}
# Properties -> Details of each program (the description is also the name Task Manager shows)
DESCRIPTIONS = {"myMeddPiccDoctor": "myMeddPiccDoctor", "checkOpportunities": "myMeddPiccDoctor - opportunities (console)",
                "checkAccountPlan": "myMeddPiccDoctor - account plans (console)"}


def program_version():
    """ the version of version.txt: 2.0.11 """
    result = "0.0.0"
    with open("version.txt", encoding="utf-8") as version_file:
        for line in version_file:
            if line.startswith("version="):
                result = line.strip().split("=", 1)[1]
    return result


def version_info(name):
    """ the version resource of a program """
    version = program_version()
    numbers = tuple(int(number) for number in version.split(".")) + (0,)
    strings = [StringStruct("CompanyName", "Antonio Romeo"), StringStruct("FileDescription", DESCRIPTIONS[name]),
               StringStruct("FileVersion", version), StringStruct("InternalName", name),
               StringStruct("LegalCopyright", "Copyright (c) 2026 Antonio Romeo"),
               StringStruct("OriginalFilename", f"{name}.exe"), StringStruct("ProductName", "myMeddPiccDoctor"),
               StringStruct("ProductVersion", version)]
    result = VSVersionInfo(ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
                           kids=[StringFileInfo([StringTable("040904B0", strings)]),   # US English, Unicode
                                 VarFileInfo([VarStruct("Translation", [0x0409, 1200])])])
    return result


def used(entries):
    """ the entries (dest, source, kind) of a TOC but the unused Qt files """
    result = []
    for entry in entries:
        dest = os.path.normpath(entry[0])
        if os.path.basename(dest) not in UNUSED_QT_FILES and not dest.startswith(UNUSED_QT_FOLDERS):
            result.append(entry)
    return result


def program(analysis, pyz, name, console=True):
    """ the program: the bootstrap and run-time hooks of the analysis, then its own script only """
    scripts = []
    for entry in analysis.scripts:
        if entry[0] == name or entry[0] not in SCRIPTS:
            scripts.append(entry)
    result = EXE(pyz, scripts, OPTIONS, exclude_binaries=True, name=name, console=console, icon=ICON,
                 version=version_info(name), upx=False)
    return result


analysis = Analysis(list(SCRIPTS.values()), datas=DATAS, hiddenimports=HIDDEN_IMPORTS, excludes=EXCLUDES)
pyz = PYZ(analysis.pure)

COLLECT(program(analysis, pyz, "myMeddPiccDoctor", console=False), program(analysis, pyz, "checkOpportunities"),
        program(analysis, pyz, "checkAccountPlan"),
        used(analysis.binaries), used(analysis.datas), name="myMeddPiccDoctor", upx=False)
