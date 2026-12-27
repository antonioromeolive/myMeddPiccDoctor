# ------------------------------------------------------------------------------
# File:          app_home.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.1.20
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
app_home.py - the home folder of the programs: ~/.myMeddPiccDoctor, the only place where they write.

The folder is --home <folder>, else the MYMEDDPICCDOCTOR_HOME variable, else ~/.myMeddPiccDoctor:
    myMeddPiccDoctor.env  the environment variables (an empty line = the value of the system)
    config.properties     the settings, copied from config.properties.template
    models/               the AI models (<provider>.models.ini, see romlib.aimodel)
    sources/              the Excel files read
    reports/              everything written: PDF, JSON, CSV, conversations
    logs/                 the log files
A program calls start() BEFORE it imports rom_const, which reads config.properties when imported. Importing this module
changes nothing: the tests never touch the real home nor read real keys.
"""
import configparser
import logging
import os
import re
import shutil
import stat
import sys

from romlib import aimodel
from romlib.console import env_refs, rom_logging, rom_platform
from romlib.console import rom_messages as rm
from romlib.console.rom_printing_utils import printColor

import vscode_deploy

logger = logging.getLogger(__name__)

APP_NAME: str              = "myMeddPiccDoctor"
HOME_ENV_VAR: str          = "MYMEDDPICCDOCTOR_HOME"
LOG_LEVEL_ENV_VAR: str     = "MYMEDDPICCDOCTOR_LOG_LEVEL"          # level of the log file: none, debug, info, warning, error
ENV_FILE_NAME: str         = APP_NAME + ".env"
ENV_TEMPLATE_NAME: str     = APP_NAME + ".TEMPLATE.env"
CONFIG_FILE_NAME: str      = "config.properties"
CONFIG_TEMPLATE_NAME: str  = "config.properties.template"
VERSION_FILE_NAME: str     = "version.txt"

# the program files: in the distribution (PyInstaller) they are in its _internal folder
PROGRAM_DIRECTORY: str     = os.path.dirname(os.path.abspath(__file__))
IS_DISTRIBUTION: bool      = getattr(sys, "frozen", False)

# folder of the home -> folder of the program whose .xlsx samples it starts with
SAMPLE_SOURCES: dict[str, str] = {os.path.join("sources", "opportunities"): os.path.join("data", "opportunities"),
                                  os.path.join("sources", "accountplans"): os.path.join("data", "accountplans")}
SAMPLE_LOGOS: tuple[str, ...]  = ("elecar_logo.png", "elecar_presales_logo.png")
WRITTEN_FOLDERS: tuple[str, ...] = (os.path.join("reports", "opportunities"), os.path.join("reports", "accountplans"), "logs")

ENV_FILE_SETTING     = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)[ \t]*=(.*)")
ENV_FILE_LISTED      = re.compile(r"(?m)^[# \t]*([A-Za-z_][A-Za-z0-9_]*)[ \t]*=")   # also a commented out line
MODELS_FILE_VARIABLE = re.compile(r"(?m)^[A-Za-z0-9_.]+[ \t]*=[ \t]*\$([A-Za-z_][A-Za-z0-9_]*)")
_env_file_names: set[str] = set()       # the variables whose value comes from the variables file (env_source())


# --- where the home is -------------------------------------------------------------------------------------------------

def argument(option: str) -> str:
    """ the value of <option> <value> / <option>=<value> in the command line, "" without it """
    result: str = ""
    for i, written in enumerate(sys.argv):
        if written == option and i + 1 < len(sys.argv):
            result = sys.argv[i + 1]
        elif written.startswith(option + "="):
            result = written.split("=", 1)[1]
    return result


def _home_argument() -> str:
    """ the folder of --home, "" without it """
    result: str = argument("--home")
    return result


def stop_requested() -> bool:
    """ the file of --stop-file exists: the window (myMeddPiccDoctor.py) asks to stop before the next item """
    stop_file: str = argument("--stop-file")
    result: bool = stop_file != "" and os.path.exists(stop_file)
    return result


def home_directory() -> str:
    """ the home folder, "" when none is given and there is no user profile folder """
    result: str = _home_argument() or os.getenv(HOME_ENV_VAR, "")
    if not result:
        profile = rom_platform.user_profile_folder()
        if profile:
            result = os.path.join(profile, "." + APP_NAME)
    if result:
        result = os.path.abspath(result)
    return result


def is_default_home() -> bool:
    """ no folder was given: only then the home folder itself is created when missing """
    result: bool = not (_home_argument() or os.getenv(HOME_ENV_VAR, ""))
    return result


def resolve_home_path(path: str) -> str:
    """ a folder or file of the settings as a full path: a rooted one (drive letter, "/", "\\") as it is, any other in
    the home folder """
    is_rooted: bool = os.path.splitdrive(path)[0] != "" or path.startswith(("/", "\\"))
    full_path: str = path if is_rooted else os.path.join(home_directory(), path)
    result: str = os.path.normpath(full_path)
    return result


def config_file() -> str:
    """ the settings file of the home folder """
    result: str = os.path.join(home_directory(), CONFIG_FILE_NAME)
    return result


def models_directory() -> str:
    """ the models files of the home folder """
    result: str = os.path.join(home_directory(), "models")
    return result


def program_version() -> str:
    """ the version in version.txt, "unknown" without it """
    result: str = "unknown"
    path = os.path.join(PROGRAM_DIRECTORY, VERSION_FILE_NAME)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as version_file:
            for line in version_file:
                if line.startswith("version="):
                    result = line.strip().split("=", 1)[1]
    return result


# --- the variables file (same rules as myLocalChat.env) -----------------------------------------------------------------

def parse_env_lines(lines: list[str]) -> tuple[dict[str, str], list[int]]:
    """ The NAME=value lines of a variables file: (name -> value, empty values too; the numbers of the lines that are
    neither a setting, a comment nor empty). The value is as written: spaces around it and one pair of quotes removed. """
    values: dict[str, str] = {}
    bad_lines: list[int] = []
    for number, line in enumerate(lines, 1):
        text = line.strip()
        if text and not text.startswith("#"):
            match = ENV_FILE_SETTING.fullmatch(text)
            if match:
                value = match.group(2).strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                values[match.group(1)] = value
            else:
                bad_lines.append(number)
    result = (values, bad_lines)
    return result


def env_file_value(name: str, values: dict[str, str]) -> str:
    """ The value of a variable of the file, with the system as it is before the file is applied: a written $OTHER is the
    value of OTHER in the file when it has one there (itself maybe a $NAME), else in the system. "" when it ends at a
    variable without a value or goes round in a loop. """
    result: str = ""
    seen: set[str] = {name}
    current: str = name
    pending: bool = True
    while pending:
        variable, value = env_refs.resolve(values[current])
        if variable is None or variable == current or not values.get(variable):
            result = value or ""
            pending = False
        elif variable in seen:
            pending = False
        else:
            seen.add(variable)
            current = variable
    return result


def load_env_file(env_file: str) -> None:
    """ Sets the variables written in the file: a value there wins over the system, an empty one leaves the system's.
    The messages name the line or the variable, never what is written after the =: it may be a key. """
    _env_file_names.clear()
    lines: list[str] = []
    try:
        with open(env_file, encoding="utf-8-sig") as env:
            lines = env.readlines()
    except (OSError, UnicodeError) as e:
        rm.warning(logger, "CFG-013", f"{env_file} NOT read ({type(e).__name__}): its variables are not set",
                   "Check that the file can be read and is saved as UTF-8")
    values, bad_lines = parse_env_lines(lines)
    if bad_lines:
        rm.warning(logger, "CFG-014", f"{env_file}: ignored line(s) {', '.join(str(n) for n in bad_lines)}, not NAME=value",
                   "Correct them, or start them with #")
    resolved: dict[str, str] = {}
    for name, written in values.items():
        if written and written != f"${name}":
            if name == HOME_ENV_VAR:
                rm.warning(logger, "CFG-016", f"{env_file}: {name} ignored, the home folder is chosen before this file is read",
                           f"Use --home or the {name} system variable, and leave this line empty")
            else:
                value = env_file_value(name, values)
                if value:
                    resolved[name] = value
                else:
                    rm.warning(logger, "CFG-015", f"{env_file}: {name} reads a variable that has no value: line not used",
                               "Set that variable, or correct the line (a value that really starts with $ is written $$)")
    for name, value in resolved.items():
        os.environ[name] = value
        _env_file_names.add(name)


def env_source(name: str) -> str:
    """ where the value of a variable comes from: "file" (myMeddPiccDoctor.env), "system", "" when it has none """
    result: str = ""
    if name in _env_file_names:
        result = "file"
    elif os.environ.get(name):
        result = "system"
    return result


def env_state(name: str) -> str:
    """ where the value of a variable comes from, as shown to the user; never the value """
    texts: dict[str, str] = {"file": f"set ({ENV_FILE_NAME})", "system": "set (system)", "": "N/A"}
    result: str = texts[env_source(name)]
    return result


def env_variables_in_use() -> list[str]:
    """ the names read by the models files of the home folder ($NAME values) """
    names: set[str] = set()
    try:
        for file_name in os.listdir(models_directory()):
            if file_name.endswith(aimodel.MODELS_FILE_EXTENSION):
                with open(os.path.join(models_directory(), file_name), encoding="utf-8") as models_file:
                    names.update(MODELS_FILE_VARIABLE.findall(models_file.read()))
    except (OSError, UnicodeError):
        logger.debug("A models file not read for its variables", exc_info=True)
    result: list[str] = sorted(names)
    return result


def env_report() -> list[tuple[str, str]]:
    """ (variable, where its value comes from, N/A without one) of every variable the programs read, after start().
    Never a value, not even of an endpoint: --env prints it and the window shows it """
    names: list[str] = [HOME_ENV_VAR, LOG_LEVEL_ENV_VAR]
    names += env_variables_in_use()
    if not IS_DISTRIBUTION:         # a distribution is not built
        names += [vscode_deploy.ZIP_DIR_ENV_VAR, vscode_deploy.INSTALL_DIR_ENV_VAR]
    result: list[tuple[str, str]] = []
    for name in names:
        result.append((name, env_state(name)))
    return result


def print_env_report() -> None:
    """ what --env prints """
    print(f"Variables: a value written in {os.path.join(home_directory(), ENV_FILE_NAME)} wins, "
          "an empty line uses the system's value")
    for name, source in env_report():
        print(f"  {name:<30} = {source}")


def update_env_file(template: str, env_file: str, names_in_use: list[str]) -> None:
    """ Copies the template when the file is missing (readable by its owner only), then adds at its end, empty, the names
    it does not list. Every line stays and no value is ever written. """
    try:
        if not os.path.exists(env_file):
            shutil.copyfile(template, env_file)
            os.chmod(env_file, stat.S_IRUSR | stat.S_IWUSR)
            printColor(f"Created {env_file}", "cyan")
        with open(template, encoding="utf-8-sig") as sample:
            wanted = list(parse_env_lines(sample.readlines())[0]) + names_in_use
        with open(env_file, encoding="utf-8-sig") as current:
            listed = set(ENV_FILE_LISTED.findall(current.read()))
        missing: list[str] = []
        for name in wanted:
            if name not in listed and name not in missing:
                missing.append(name)
        if missing:
            with open(env_file, "a", encoding="utf-8") as current:
                current.write(f"\n# Added by {APP_NAME}: read by this release or by your models files\n")
                for name in missing:
                    current.write(f"{name}=\n")
            printColor(f"Added to {env_file}: {', '.join(missing)}", "cyan")
    except (OSError, UnicodeError) as e:
        rm.warning(logger, "CFG-012", f"{env_file} NOT updated ({type(e).__name__})",
                   "Check that the file can be written and is saved as UTF-8")


# --- the content of the home --------------------------------------------------------------------------------------------

def _create_samples(home: str) -> None:
    """ a new sources folder starts with the sample Excel files of the program, a new home with the sample logos """
    for folder, samples in SAMPLE_SOURCES.items():
        target = os.path.join(home, folder)
        sample_folder = os.path.join(PROGRAM_DIRECTORY, samples)
        if not os.path.isdir(target):
            os.makedirs(target)
            if os.path.isdir(sample_folder):
                for file_name in sorted(os.listdir(sample_folder)):
                    if file_name.endswith(".xlsx"):
                        shutil.copyfile(os.path.join(sample_folder, file_name), os.path.join(target, file_name))
    if not os.path.exists(os.path.join(home, CONFIG_FILE_NAME)):
        for logo in SAMPLE_LOGOS:
            if os.path.isfile(os.path.join(PROGRAM_DIRECTORY, logo)) and not os.path.exists(os.path.join(home, logo)):
                shutil.copyfile(os.path.join(PROGRAM_DIRECTORY, logo), os.path.join(home, logo))


def _configured_models(path: str) -> list[tuple[str, str]]:
    """ (provider, model) of every model named in a settings file """
    settings = configparser.ConfigParser()
    settings.read(path, encoding="utf-8")
    result: list[tuple[str, str]] = []
    for section in settings.sections():
        for use in ("AI_MAIN", "AI_METRIC"):
            pair = (settings.get(section, use + "_PROVIDER", fallback=""), settings.get(section, use + "_MODEL", fallback=""))
            if all(pair) and pair not in result:
                result.append(pair)
    return result


def _create_models(home: str) -> None:
    """ the models files missing in the home are copied from the catalog of romlib, the others brought up to date. In a
    NEW models folder the models of config.properties are enabled (the catalog enables almost none); later only the
    user enables or disables a model """
    folder = os.path.join(home, "models")
    is_new: bool = not os.path.isdir(folder)
    os.makedirs(folder, exist_ok=True)
    for file_name in sorted(os.listdir(aimodel.CATALOG_DIRECTORY)):
        target = os.path.join(folder, file_name)
        if file_name.endswith(aimodel.MODELS_FILE_EXTENSION) and not os.path.exists(target):
            shutil.copyfile(os.path.join(aimodel.CATALOG_DIRECTORY, file_name), target)
            printColor(f"Created {target}", "cyan")
    aimodel.update_models_directory(aimodel.CATALOG_DIRECTORY, folder, program_version())
    if is_new:
        for provider, model in _configured_models(os.path.join(home, CONFIG_FILE_NAME)):
            try:
                aimodel.set_model_enabled(provider, model, True)
            except (OSError, ValueError) as e:
                rm.warning(logger, "CFG-020", f"The model {provider}/{model} of {CONFIG_FILE_NAME} was not enabled ({e})",
                           f"Check its name, or enable it in {folder}")


def home_error() -> str:
    """ why the home folder cannot be used, "" when it can """
    home = home_directory()
    how_to_choose = f"start with --home <folder> or set the {HOME_ENV_VAR} environment variable"
    result: str = ""
    if not home:
        result = f"There is no user profile folder. Choose a home folder: {how_to_choose}"
    elif not is_default_home() and not os.path.isdir(home):
        result = f"Home folder not found: {home}. Create it, or {how_to_choose} to an existing folder"
    return result


def start() -> None:
    """ Creates what is missing in the home folder, reads its variables and gives romlib.aimodel its models folder. The
    variables are read before anything uses them. Stops the program when the home folder cannot be used. """
    error = home_error()
    if error:
        rm.critical(logger, "CFG-003", "The home folder cannot be used: the program stops", error)
        sys.exit(1)
    home = home_directory()
    if sys.stdout is not None and not sys.stdout.isatty():      # read by the window: a line is sent as soon as it is written
        sys.stdout.reconfigure(line_buffering=True)
    if IS_DISTRIBUTION:       # the encodings of tiktoken come with the distribution: no download
        os.environ.setdefault("TIKTOKEN_CACHE_DIR", os.path.join(PROGRAM_DIRECTORY, "tiktoken_cache"))
    if not os.path.isdir(home):
        os.makedirs(home)
        printColor(f"Created home folder: {home}", "cyan")
    for folder in WRITTEN_FOLDERS:
        os.makedirs(os.path.join(home, folder), exist_ok=True)
    env_file = os.path.join(home, ENV_FILE_NAME)
    if os.path.isfile(env_file):
        load_env_file(env_file)
    rom_logging.setup_logging(os.path.join(home, "logs", APP_NAME + ".log"),
                              os.getenv(LOG_LEVEL_ENV_VAR, "") or rom_logging.LOG_FILE_LEVEL_DEFAULT)
    _create_samples(home)
    if not os.path.exists(config_file()):
        shutil.copyfile(os.path.join(PROGRAM_DIRECTORY, CONFIG_TEMPLATE_NAME), config_file())
        printColor(f"Created {config_file()}", "cyan")
    aimodel.configure(models_directory=models_directory)
    _create_models(home)
    update_env_file(os.path.join(PROGRAM_DIRECTORY, ENV_TEMPLATE_NAME), env_file, env_variables_in_use())
    printColor(f"Home folder: {home}", "cyan")


if __name__ == "__main__":
    print("app_home.py - not an executable module.")
