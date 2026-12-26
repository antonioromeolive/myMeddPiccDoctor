# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build of the distribution: run it with  python build_dist.py  (it sets TIKTOKEN_CACHE_DIR).
# One folder, dist/MeddPiccChecker, two console programs sharing its _internal folder.
import os

TIKTOKEN_CACHE = os.environ["TIKTOKEN_CACHE_DIR"]

DATAS = [
    ("version.txt", "."),
    ("LICENSE", "."),
    ("config.properties.template", "."),        # copied to a new home (app_home.start())
    ("MeddPiccChecker.TEMPLATE.env", "."),
    ("elecar_logo.png", "."),
    ("elecar_presales_logo.png", "."),
    ("data/opportunities/*.xlsx", "data/opportunities"),
    ("data/accountplans/*.xlsx", "data/accountplans"),
    ("romlib/aimodel/models/*.models.ini", "romlib/aimodel/models"),
    (TIKTOKEN_CACHE, "tiktoken_cache"),
]
# romlib.aimodel imports its modules by name at their first use; tiktoken_ext: the encodings plugin (no hook)
HIDDEN_IMPORTS = ["romlib.aimodel." + name for name in ("_model", "_factory", "_azure", "_claude", "_ollama", "_fake", "_ini",
                                                        "_files", "_update", "_openai_decoder")]
HIDDEN_IMPORTS += ["tiktoken_ext", "tiktoken_ext.openai_public"]
EXCLUDES = ["tkinter", "matplotlib", "setuptools", "pkg_resources", "_distutils_hack", "__main__"]
OPTIONS = [("X utf8", None, "OPTION")]          # output sent to a file or a pipe is UTF-8, as in a console

SCRIPTS = {"checkOpportunities": "checkOpportunities.py", "checkAccountPlan": "checkAccountPlan.py"}


def program(analysis, pyz, name):
    """ the program: the bootstrap and run-time hooks of the analysis, then its own script only """
    scripts = []
    for entry in analysis.scripts:
        if entry[0] == name or entry[0] not in SCRIPTS:
            scripts.append(entry)
    result = EXE(pyz, scripts, OPTIONS, exclude_binaries=True, name=name, console=True, upx=False)
    return result


analysis = Analysis(list(SCRIPTS.values()), datas=DATAS, hiddenimports=HIDDEN_IMPORTS, excludes=EXCLUDES)
pyz = PYZ(analysis.pure)

COLLECT(program(analysis, pyz, "checkOpportunities"), program(analysis, pyz, "checkAccountPlan"),
        analysis.binaries, analysis.datas, name="MeddPiccChecker", upx=False)
