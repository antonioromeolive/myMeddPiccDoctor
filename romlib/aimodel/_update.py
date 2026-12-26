# ------------------------------------------------------------------------------
# File:          _update.py
# Project:       myLocalChat
# Author:        Antonio Romeo
# Version:       2.0.91
# Last modified: 2026-12-18
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE.TXT in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------

"""
The models files of a new release reach an existing home (rom_util.ensure_home_directory(), at every start, after the
copy of the missing files). From ANY older release, not only the previous one:

- **Format migrations**: the first line of a file is its format (AIModelIni.FORMAT_LINE, none = 1). A home file of a
  lower format than AIModelIni.MODELS_FORMAT runs every step of MIGRATIONS in order (one function per format change,
  kept forever: a change of syntax, or anything the merge cannot express, like a key or a section renamed). A step
  works on the lines, keeps the values of the user where they move and leaves a comment where a key was dropped. A
  home file of a higher format is never written (and not loaded, AIModelIni.load_model_files()).
- **Three-way merge of the content**: the base is the shipped file the home was last updated from, kept in
  models/.shipped/ (whatever release it was). Per key: unchanged by the user and changed in the release -> updated;
  changed by the user -> the user's value kept, with a comment giving the release's value. A new section -> added,
  turned off (enabled = false). A section gone from the release -> kept, with a comment. A section the user added or
  removed -> left as it is. A home without .shipped/ (from before this module): only the new sections are added, then
  the base is kept.

Before the first change of a file in a release: a backup models/.bak/<file>.<release>.bak; one cyan line and one INFO line per
file changed. Only the home copy is written, never the program DAT folder.
"""
import logging
import os
import shutil
from collections import Counter
from typing import Callable

from .. import ini as ril
from ..console import rom_messages as rm
from ..console.rom_printing_utils import printColor
from . import _const as const
from . import _ini as AIModelIni

logger = logging.getLogger(__name__)

SHIPPED_FOLDER: str = ".shipped"
BACKUP_FOLDER: str = ".bak"

_NOT_MODELS: tuple[str, ...] = (AIModelIni.PROVIDER_SECTION, AIModelIni.DEFAULTS_SECTION)

# format 2: the Ollama models of the release are named as ollama list shows them (their model_name; a local model
# without tag = name:latest, as Ollama reads it): the sections of format 1, frozen (never changed: the step must give
# the same result in every release)
OLLAMA_SECTIONS_FORMAT_2: dict[str, str] = {
    "phi4": "phi4:latest",
    "llama3.2": "llama3.2:latest",
    "llama3.3": "llama3.3:latest",
    "qwen2.5": "qwen2.5:latest",
    "mistral": "mistral:latest",
    "codellama": "codellama:latest",
    "deepseek-r1": "deepseek-r1:latest",
    "qwen3-coder-next": "qwen3-coder-next:latest",
    "dolphin3": "dolphin3:latest",
    "deepseek-v4.1-flash-cloud": "deepseek-v4.1-flash:cloud",
    "deepseek-v4-pro-cloud": "deepseek-v4-pro:cloud",
    "gemma4-cloud": "gemma4:cloud",
    "gemma4-31b-cloud": "gemma4:31b-cloud",
    "glm-5.3-cloud": "glm-5.3:cloud",
    "glm-5.3-flash-cloud": "glm-5.3-flash:cloud",
    "glm-5.2-cloud": "glm-5.2:cloud",
    "gpt-oss-120b-cloud": "gpt-oss:120b-cloud",
    "gpt-oss-20b-cloud": "gpt-oss:20b-cloud",
    "kimi-k3-cloud": "kimi-k3:cloud",
    "kimi-k2.7-code-cloud": "kimi-k2.7-code:cloud",
    "kimi-k2.6-cloud": "kimi-k2.6:cloud",
    "minimax-m3.1-flash-cloud": "minimax-m3.1-flash:cloud",
    "minimax-m3-cloud": "minimax-m3:cloud",
    "minimax-m2.7-cloud": "minimax-m2.7:cloud",
    "mistral-large-4-cloud": "mistral-large-4:cloud",
    "mistral-large-3-cloud": "mistral-large-3:cloud",
    "muse-spark-open-cloud": "muse-spark-open:cloud",
    "nemotron-3-nano-cloud": "nemotron-3-nano:cloud",
    "nemotron-3-super-cloud": "nemotron-3-super:cloud",
    "nemotron-3-ultra-cloud": "nemotron-3-ultra:cloud",
}


def _format_1_to_2(lines: ril.IniLines, provider: str) -> None:
    """ an Ollama file: each section of the release takes its new name, and every base = naming one too; a
        section whose new name the file already has (written by the user) keeps its name. The model_name of a local
        model without tag (phi4) comes with the merge (phi4:latest: the same model for Ollama) """
    if AIModelIni.api_of(provider) == "ollama":
        existing: set[str] = set()
        for section in lines.sections():
            existing.add(section.strip().lower())
        renamed: dict[str, str] = {}
        for section in lines.sections():
            new_name = OLLAMA_SECTIONS_FORMAT_2.get(section.strip().lower())
            if new_name is not None and new_name not in existing:
                lines.rename_section(section, new_name)
                renamed[section.strip().lower()] = new_name
        for section in lines.sections():
            base = (lines.get(section, AIModelIni.BASE_KEY) or "").strip().lower()
            if base in renamed:
                lines.set(section, AIModelIni.BASE_KEY, renamed[base])


# format N -> N + 1, on the lines of a home file (and of its base) of the provider named
MIGRATIONS: dict[int, Callable[[ril.IniLines, str], None]] = {1: _format_1_to_2}


def _set_format(lines: ril.IniLines, file_format: int) -> None:
    """ the format line as the first line (replacing the one there) """
    line = AIModelIni.FORMAT_LINE.format(format=file_format)
    if lines.lines and AIModelIni.has_format_line(lines.lines[0]):
        lines.lines[0] = line
    else:
        lines.lines.insert(0, line)


def _migrate(lines: ril.IniLines, provider: str, report: Counter) -> None:
    """ the steps from the format of the file to the current one, then the format line """
    file_format = AIModelIni.file_format(lines.text())
    while file_format < AIModelIni.MODELS_FORMAT:
        MIGRATIONS[file_format](lines, provider)
        file_format += 1
        report["migrated"] += 1
    if lines.lines[:1] != [AIModelIni.FORMAT_LINE.format(format=AIModelIni.MODELS_FORMAT)]:
        _set_format(lines, AIModelIni.MODELS_FORMAT)


def _add_section(home: ril.IniLines, shipped: ril.IniLines, section: str, report: Counter) -> None:
    """ a section of the release the home has never had: added as written in the release, a model turned off """
    home.append_block(shipped.section_block(section))
    if section.lower() not in _NOT_MODELS:
        home.set(section, "enabled", "false")
        report["models added (off)"] += 1
    else:
        report["sections added"] += 1


def _merge(home: ril.IniLines, base: "ril.IniLines | None", shipped: ril.IniLines, release: str, report: Counter) -> None:
    in_home = home.snapshot()
    in_base = base.snapshot() if base is not None else None
    in_shipped = shipped.snapshot()
    for section in shipped.sections():
        name = section.strip().lower()
        if name not in in_home:
            if in_base is None or name not in in_base:
                _add_section(home, shipped, section, report)
        elif in_base is not None:
            base_values = in_base.get(name, {})
            for key, new_value in in_shipped[name].items():
                home_value = in_home[name].get(key)
                base_value = base_values.get(key)
                if new_value == base_value:
                    pass                                    # not changed by the release
                elif home_value == base_value:
                    home.set(section, key, new_value)
                    report["values updated"] += 1
                elif home_value != new_value:
                    if home.comment_above(section, key, f"release {release}: {key} = {new_value} (your value kept)"):
                        report["kept (your value)"] += 1
            for key, base_value in base_values.items():
                if key not in in_shipped[name] and in_home[name].get(key) == base_value:
                    home.remove(section, key)
                    report["keys removed"] += 1
    if in_base is not None:
        for name in in_base:
            if name not in in_shipped and name in in_home and name not in _NOT_MODELS:
                if home.comment_above(name, None, f"no longer shipped since release {release}"):
                    report["no longer shipped"] += 1


def update_file(shipped_path: str, home_path: str, release: str) -> Counter:
    """ bring one home models file up to date with the shipped one (see the module); returns what changed """
    report: Counter = Counter()
    base_path = os.path.join(os.path.dirname(home_path), SHIPPED_FOLDER, os.path.basename(home_path))
    shipped = ril.read_file(shipped_path, ril.MODELS)
    home = ril.read_file(home_path, ril.MODELS)
    base = ril.read_file(base_path, ril.MODELS) if os.path.isfile(base_path) else None
    home_format = AIModelIni.file_format(home.text())
    if home_format > AIModelIni.MODELS_FORMAT:
        rm.error(logger, "INI-010", f"{home_path} is of format {home_format}, newer than this program "
                 f"({AIModelIni.MODELS_FORMAT}): not updated, not loaded", "Use the newer version of myLocalChat that wrote it")
    else:
        before = home.text()
        provider = os.path.basename(home_path)[:-len(const.MODELS_FILE_EXTENSION)]
        _migrate(home, provider, report)
        if base is not None:            # the base of an older release: in the format of the home, for the merge
            _migrate(base, provider, Counter())
        if base is None or base.text() != shipped.text():
            _merge(home, base, shipped, release, report)
        if home.text() != before:
            backup_name = os.path.join(BACKUP_FOLDER, f"{os.path.basename(home_path)}.{release}.bak")
            backup = os.path.join(os.path.dirname(home_path), backup_name)
            if report and not os.path.exists(backup):
                os.makedirs(os.path.dirname(backup), exist_ok=True)
                shutil.copyfile(home_path, backup)
            ril.write_file(home_path, home)
            if report:
                done = ", ".join(f"{count} {what}" for what, count in report.items())
                printColor(f"{os.path.basename(home_path)}: updated to release {release}: {done} (backup: "
                           f"{backup_name})", "cyan")
                logger.info("Models file %s updated to release %s: %s", home_path, release, done)
        if base is None or base.text() != shipped.text():
            os.makedirs(os.path.dirname(base_path), exist_ok=True)
            shutil.copyfile(shipped_path, base_path)
    return report


def update_models_directory(sample_folder: str, models_folder: str, release: str) -> None:
    """ every models file of sample_folder (the catalog of a release) that models_folder has: brought up to date (a
        missing one is copied by the program before); a file that cannot be updated is reported and left as it is """
    for file_name in sorted(os.listdir(sample_folder)):
        home_path = os.path.join(models_folder, file_name)
        if file_name.endswith(const.MODELS_FILE_EXTENSION) and os.path.isfile(home_path):
            try:
                update_file(os.path.join(sample_folder, file_name), home_path, release)
            except OSError as exc:
                rm.warning(logger, "INI-011", f"{home_path} was not updated to release {release} ({exc}): it is used "
                           "as it is", "Check that the models folder of the home is writable, then start again")
