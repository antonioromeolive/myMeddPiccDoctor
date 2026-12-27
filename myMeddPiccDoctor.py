# ------------------------------------------------------------------------------
# File:          myMeddPiccDoctor.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.1.20
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
myMeddPiccDoctor.py - the window: choose the analysis, its Excel files and its AI models, check them, start, follow, stop.

    python myMeddPiccDoctor.py [--home <folder>] [--main-provider, --main-model, --main-reasoning, --metric-provider,
                               --metric-model, --metric-reasoning <value>]

About… shows where each environment variable comes from, never its value. The analysis is done by checkOpportunities / checkAccountPlan, started as a separate program with -p <home>/last_run.properties:
config.properties with the files and the models chosen here (config.properties itself is never changed). The choices are
remembered in <home>/window.ini, for each analysis. Models given on the command line are for that start only.
"""
import codecs
import html
import os
import re
import sys
import tempfile

from PySide6.QtCore import QProcess, QProcessEnvironment, QSettings, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontDatabase, QPalette, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QApplication, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton,
                               QVBoxLayout, QWidget)

import app_home
import app_icon

RUN_FILE_NAME: str    = "last_run.properties"
WINDOW_FILE_NAME: str = "window.ini"
EXCEL_FILTER: str     = "Excel files (*.xlsx *.xlsm);;All files (*)"
MAX_LOG_LINES: int    = 20000

# the two models of an analysis: the start of their settings (ai_access.MAIN, METRIC), their name, what they do
MODEL_USES: tuple[tuple[str, str, str], ...] = (
    ("AI_MAIN", "Assessment", "One large request for each item: the scores and the comments of the report"),
    ("AI_METRIC", "Yes/No questions", "The small requests before the assessment, for each part of the data"))
MODEL_SETTINGS: tuple[str, ...] = ("PROVIDER", "MODEL", "REASONING")        # the order of rom_const.ai_settings()

OK: str    = "ok"           # the kinds of message with a colour
ERROR: str = "error"
MESSAGE_COLORS: dict[str, tuple[str, str]] = {OK: ("#1a7f37", "#3fb950"), ERROR: ("#cf222e", "#ff7b72")}    # light, dark theme

# the colours of romlib.console.rom_printing_utils on a dark background (the ones of the myLocalChat console)
LOG_STYLE: str = "QPlainTextEdit { background: #1e1e1e; color: #cccccc }"
ANSI_COLORS: dict[str, str] = {
    "30": "#666666", "31": "#cd3131", "32": "#0dbc79", "33": "#e5e510", "34": "#2472c8", "35": "#bc3fbc", "36": "#11a8cd",
    "37": "#e5e5e5", "90": "#808080", "91": "#f14c4c", "92": "#23d18b", "93": "#f5f543", "94": "#3b8eea", "95": "#d670d6",
    "96": "#29b8db", "97": "#ffffff", "38;5;208": "#ff8700"}
ANSI_CODE    = re.compile(r"\x1b\[([0-9;]*)m")

# what the programs print, used to follow them
PROGRESS     = re.compile(r"^(?:Opportunity|Processing Account) (\d+)/(\d+): (.*)")
COST         = re.compile(r"This run exchanged .* About USD ([\d.,]+)")
SUMMARY      = re.compile(r"\(AI-processed: (\d+) \+ skipped: (\d+) \+ empty: (\d+)\)")


def program_command(program: str) -> tuple[str, list[str]]:
    """ (executable, first arguments) of checkOpportunities or checkAccountPlan: beside this one in the distribution,
    else the script with this Python """
    result: tuple[str, list[str]] = (sys.executable, [os.path.join(app_home.PROGRAM_DIRECTORY, program + ".py")])
    if app_home.IS_DISTRIBUTION:
        extension = os.path.splitext(sys.executable)[1]
        result = (os.path.join(os.path.dirname(sys.executable), program + extension), [])
    return result


def program_environment() -> QProcessEnvironment:
    """ the variables of this program, with UTF-8 output """
    result = QProcessEnvironment.systemEnvironment()
    result.insert("PYTHONUTF8", "1")
    if app_home.IS_DISTRIBUTION:
        result.insert("PYINSTALLER_RESET_ENVIRONMENT", "1")     # another program, not a copy of this one
    return result


def message_style(kind: str) -> str:
    """ the style of a message, readable on the theme of the system; "" = the normal colour """
    result: str = ""
    if kind:
        is_dark: bool = QApplication.palette().window().color().lightness() < 128
        result = f"color: {MESSAGE_COLORS[kind][1 if is_dark else 0]}"
    return result


def about_text() -> str:
    """ the text of About…: where each variable comes from, never a value """
    home: str = app_home.home_directory()
    rows: str = ""
    for name, source in app_home.env_report():
        rows += f"<tr><td><code>{name}</code></td><td>&nbsp;&nbsp;{source}</td></tr>"
    result: str = (f"<h3>{app_home.APP_NAME} {app_home.program_version()}</h3><p>Author: Antonio Romeo - MIT License</p>"
                   f"<p>Home folder: <code>{html.escape(home)}</code></p>"
                   f"<p><b>Environment variables</b>: a value written in {app_home.ENV_FILE_NAME} of the home folder wins, an "
                   f"empty line uses the system's.<br>Values are never shown. Restart the program after a change.</p>"
                   f"<table>{rows}</table>")
    return result


class FilesCheck(QThread):
    """ checks the files away from the window: a large Excel file takes seconds """
    checked = Signal(int, dict)         # the number of the check; setting -> (problem, rows)

    def __init__(self, number: int, analysis, paths: dict[str, str], header_mapping: dict[str, str], parent) -> None:
        super().__init__(parent)
        self._number = number
        self._analysis = analysis
        self._paths = paths
        self._header_mapping = header_mapping

    def run(self) -> None:
        import source_files
        results: dict[str, tuple[str, int]] = {}
        for source in self._analysis.files:
            results[source.setting] = source_files.check_file(self._paths[source.setting], source,
                                                              self._analysis.strips_headers, self._header_mapping)
        self.checked.emit(self._number, results)


class DoctorWindow(QMainWindow):
    """ the only window of the program """

    def __init__(self) -> None:
        super().__init__()
        import rom_const                # after app_home.start(): it reads the settings when imported
        import ai_models_gui
        import source_files
        self._settings = rom_const
        self._ai_gui = ai_models_gui
        self._sources = source_files
        self._memory = QSettings(os.path.join(app_home.home_directory(), WINDOW_FILE_NAME), QSettings.Format.IniFormat)
        self._analysis = source_files.OPPORTUNITIES
        self._path_fields: dict[str, QLineEdit] = {}
        self._status_labels: dict[str, QLabel] = {}
        self._checks: set[FilesCheck] = set()
        self._check_number: int = 0         # only the answer of the last check counts
        self._start_when_checked: bool = False
        self._models: "dict[str, dict[str, list[str]]] | None" = None       # ai_access.usable_models(), None = being read
        self._models_error: str = ""
        self._session_models: dict[tuple[str, str], tuple[str, str, str]] = {}      # (section, use) -> chosen in this window
        self._process: "QProcess | None" = None
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._pending_text: str = ""        # the line being written by the program
        self._style = QTextCharFormat()     # the colour in use in the log
        self._log_follows: bool = True      # the log shows its last lines, until the user scrolls it up
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.timeout.connect(self._scroll_to_end)
        self._summary: dict[str, str] = {}
        self._stop_asked: bool = False
        self._killed: bool = False
        self._stop_file: str = os.path.join(tempfile.gettempdir(), f"{app_home.APP_NAME}-{os.getpid()}.stop")
        self._build()
        remembered = self._memory.value("analysis", "")
        for analysis in source_files.ANALYSES:
            if analysis.section == remembered:
                self._analysis = analysis
        self._show_analysis()
        self._read_models(False)

    # --- the content of the window ------------------------------------------------------------------------------------

    def _build(self) -> None:
        self.setWindowTitle(f"{app_home.APP_NAME} {app_home.program_version()}")
        self.resize(980, 760)
        choice = QHBoxLayout()
        choice.addWidget(QLabel("What do you want to check?"))
        self._analysis_buttons: dict[str, QRadioButton] = {}
        for analysis in self._sources.ANALYSES:
            button = QRadioButton(analysis.name)
            button.clicked.connect(lambda _checked=False, chosen=analysis: self._choose_analysis(chosen))
            self._analysis_buttons[analysis.section] = button
            choice.addWidget(button)
        choice.addStretch(1)
        self._defaults_button = QPushButton("&Defaults")
        self._defaults_button.setToolTip("Back to the files, the folder and the models of config.properties")
        self._defaults_button.clicked.connect(self._restore_defaults)
        choice.addWidget(self._defaults_button)
        about_button = QPushButton("&About…")
        about_button.setToolTip("The version, the home folder and where each environment variable comes from")
        about_button.clicked.connect(self._show_about)
        choice.addWidget(about_button)

        self._files_box = QGroupBox("Excel files")
        self._files_layout = QVBoxLayout(self._files_box)
        self._files_panel = QWidget()
        self._files_layout.addWidget(self._files_panel)

        self._models_box = QGroupBox("AI models")
        models_layout = QGridLayout(self._models_box)
        self._model_choices: dict = {}      # use -> ai_models_gui.ModelChoice
        for row, (use, name, tip) in enumerate(MODEL_USES):
            model_choice = self._ai_gui.ModelChoice(self, name)
            model_choice.changed.connect(self._remember_models)
            label = QLabel(name)
            label.setToolTip(tip)
            label.setBuddy(model_choice.provider)
            for column, widget in enumerate((label, model_choice.provider, model_choice.model, model_choice.effort)):
                models_layout.addWidget(widget, row, column)
            self._model_choices[use] = model_choice
        models_layout.setColumnStretch(2, 1)
        self._providers_button = QPushButton("&Providers and models…")
        self._providers_button.setToolTip("Turn providers (Azure, Claude, OpenAI, Ollama…) and their models on or off, add "
                                          "others, test them")
        self._providers_button.clicked.connect(self._show_providers)
        self._refresh_button = QPushButton("&Refresh")
        self._refresh_button.setToolTip("Look again for the models that can be used, for example after starting Ollama")
        self._refresh_button.clicked.connect(lambda: self._read_models(True))
        models_layout.addWidget(self._providers_button, 0, 4)
        models_layout.addWidget(self._refresh_button, 1, 4)
        self._models_state = QLabel("")
        self._models_state.setWordWrap(True)
        models_layout.addWidget(self._models_state, len(MODEL_USES), 1, 1, 4)

        self._report_box = QGroupBox("Reports folder")
        report_layout = QGridLayout(self._report_box)
        self._report_field = QLineEdit()
        self._report_field.editingFinished.connect(self._remember_report_folder)
        self._report_browse = QPushButton("Browse…")
        self._report_browse.clicked.connect(self._browse_report_folder)
        self._report_open = QPushButton("&Open folder")
        self._report_open.clicked.connect(self._open_report_folder)
        note = QLabel("An item that already has a result of the same assessment model in this folder is not analysed again, "
                      "even when its data or the model of the questions has changed. To analyse from the start, choose a "
                      "new folder.")
        note.setWordWrap(True)
        report_layout.addWidget(self._report_field, 0, 0)
        report_layout.addWidget(self._report_browse, 0, 1)
        report_layout.addWidget(self._report_open, 0, 2)
        report_layout.addWidget(note, 1, 0, 1, 3)

        self._start_button = QPushButton("&Start")
        self._start_button.setDefault(True)
        self._start_button.clicked.connect(self._start)
        self._stop_button = QPushButton("S&top")
        self._stop_button.setEnabled(False)
        self._stop_button.clicked.connect(self._stop)
        self._progress = QProgressBar()
        self._progress.setRange(0, 1)
        self._progress.setTextVisible(False)
        palette = self._progress.palette()      # the same colour when another window is active: there Windows makes it dark
        for role in (QPalette.ColorRole.Highlight, QPalette.ColorRole.Accent):
            palette.setColor(role, palette.color(QPalette.ColorGroup.Active, role))
        self._progress.setPalette(palette)
        actions = QHBoxLayout()
        actions.addWidget(self._start_button)
        actions.addWidget(self._stop_button)
        actions.addWidget(self._progress, 1)
        self._state = QLabel("")
        self._state.setWordWrap(True)
        self._state.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumBlockCount(MAX_LOG_LINES)
        self._log.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self._log.setStyleSheet(LOG_STYLE)
        # Qt counts the rows of long lines after they are written, and moves the bar itself while it does: the log is
        # scrolled once it has finished, and only actionTriggered (mouse, wheel, keys) tells what the user wants
        self._log.verticalScrollBar().rangeChanged.connect(lambda _low, _high: self._scroll_timer.start(0))
        self._log.verticalScrollBar().actionTriggered.connect(lambda _action: self._user_scrolled())

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.addLayout(choice)
        layout.addWidget(self._files_box)
        layout.addWidget(self._models_box)
        layout.addWidget(self._report_box)
        layout.addLayout(actions)
        layout.addWidget(self._state)
        layout.addWidget(self._log, 1)
        self.setCentralWidget(content)

    def _show_analysis(self) -> None:
        """ the files of the analysis chosen, then their check """
        self._analysis_buttons[self._analysis.section].setChecked(True)
        self._files_layout.removeWidget(self._files_panel)
        self._files_panel.hide()            # it is deleted later: not one more moment on the screen
        self._files_panel.deleteLater()
        self._files_panel = QWidget()
        self._files_layout.addWidget(self._files_panel)
        grid = QGridLayout(self._files_panel)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setColumnStretch(1, 1)
        self._path_fields = {}
        self._status_labels = {}
        for i, source in enumerate(self._analysis.files):
            field = QLineEdit(self._path_of(source.setting))
            field.editingFinished.connect(lambda setting=source.setting: self._path_edited(setting))
            browse = QPushButton("Browse…")
            browse.clicked.connect(lambda _checked=False, setting=source.setting: self._browse_file(setting))
            status = QLabel("")
            status.setWordWrap(True)
            label = QLabel(source.label)
            label.setBuddy(field)
            grid.addWidget(label, 2 * i, 0)
            grid.addWidget(field, 2 * i, 1)
            grid.addWidget(browse, 2 * i, 2)
            grid.addWidget(status, 2 * i + 1, 1, 1, 2)
            self._path_fields[source.setting] = field
            self._status_labels[source.setting] = status
        self._report_field.setText(self._path_of(self._analysis.report_folder_setting))
        for use, model_choice in self._model_choices.items():
            model_choice.set_choice(self._models_of(use))
        self._show_models_state()
        self._check()

    # --- the choices --------------------------------------------------------------------------------------------------

    def _default_path(self, setting: str) -> str:
        """ the file or folder of config.properties, as a full path """
        value: str = getattr(self._settings, setting)
        if setting != self._analysis.report_folder_setting:
            value = os.path.join(getattr(self._settings, self._analysis.source_folder_setting), value)
        result: str = os.path.normpath(value)
        return result

    def _path_of(self, setting: str) -> str:
        """ the path chosen the last time, else the one of config.properties """
        result: str = str(self._memory.value(f"{self._analysis.section}/{setting}", "")) or self._default_path(setting)
        return result

    def _remember(self, setting: str, path: str) -> None:
        """ only a choice different from config.properties is remembered: a change there is followed """
        key = f"{self._analysis.section}/{setting}"
        if path and path != self._default_path(setting):
            self._memory.setValue(key, path)
        else:
            self._memory.remove(key)

    def _choose_analysis(self, analysis) -> None:
        if analysis is not self._analysis:
            self._analysis = analysis
            self._memory.setValue("analysis", analysis.section)
            self._progress.setRange(0, 1)
            self._progress.setValue(0)
            self._show_analysis()

    def _restore_defaults(self) -> None:
        self._memory.remove(self._analysis.section)
        for use in self._model_choices:
            self._session_models.pop((self._analysis.section, use), None)
        self._show_analysis()

    def _path_edited(self, setting: str) -> None:
        path = self._path_fields[setting].text().strip().strip('"')     # "Copy as path" of Windows adds the quotes
        self._path_fields[setting].setText(path)
        if path != self._path_of(setting):
            self._remember(setting, path)
            self._check()

    def _browse_file(self, setting: str) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose the Excel file", self._path_fields[setting].text(), EXCEL_FILTER)
        if path:
            self._path_fields[setting].setText(os.path.normpath(path))
            self._remember(setting, os.path.normpath(path))
            self._check()

    def _remember_report_folder(self) -> None:
        self._remember(self._analysis.report_folder_setting, self._report_field.text().strip().strip('"'))
        self._report_field.setText(self._path_of(self._analysis.report_folder_setting))

    def _browse_report_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Choose the reports folder", self._report_field.text())
        if path:
            self._report_field.setText(os.path.normpath(path))
            self._remember_report_folder()

    def _open_report_folder(self) -> None:
        folder = self._report_field.text()
        if os.path.isdir(folder):
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        else:
            self._show_state(f"The folder does not exist yet: {folder}", ERROR)

    # --- the AI models ------------------------------------------------------------------------------------------------

    def _models_of(self, use: str) -> tuple[str, str, str]:
        """ (provider, model, reasoning effort) of the analysis: chosen in this window, else given on the command line,
        else chosen the last time, else the ones of config.properties """
        result: tuple[str, str, str] = self._settings.ai_settings(self._analysis.section, use)
        remembered: list[str] = []
        for setting in MODEL_SETTINGS:
            remembered.append(str(self._memory.value(f"{self._analysis.section}/{use}_{setting}", "")))
        if (self._analysis.section, use) in self._session_models:
            result = self._session_models[(self._analysis.section, use)]
        elif all(remembered) and not self._settings.has_ai_option(use):
            result = (remembered[0], remembered[1], remembered[2])
        return result

    def _remember_models(self) -> None:
        """ the three settings of a model go together: all remembered, or none when they are the ones of
        config.properties. With an option of the command line the choice is for this window only """
        for use, model_choice in self._model_choices.items():
            chosen = model_choice.choice()
            if chosen != self._models_of(use):
                self._session_models[(self._analysis.section, use)] = chosen
                if not self._settings.has_ai_option(use):
                    is_default: bool = chosen == self._settings.ai_settings(self._analysis.section, use)
                    for setting, value in zip(MODEL_SETTINGS, chosen):
                        key = f"{self._analysis.section}/{use}_{setting}"
                        if is_default:
                            self._memory.remove(key)
                        else:
                            self._memory.setValue(key, value)
        self._show_models_state()

    def _read_models(self, ask_again: bool) -> None:
        """ reads the models that can be used, away from the window: an Ollama server may take seconds to answer """
        import ai_access
        self._models = None
        self._show_models()
        reading = self._ai_gui.Behind(self, ai_access.usable_models, ask_again)
        reading.done.connect(self._models_read)
        reading.start()

    def _models_read(self, models: "dict[str, dict[str, list[str]]] | None", problem: str) -> None:
        self._models = models or {}
        self._models_error = problem
        self._show_models()

    def _show_models(self) -> None:
        for model_choice in self._model_choices.values():
            model_choice.set_models(self._models)
        self._providers_button.setEnabled(self._models is not None)     # one reader of the models files at a time
        self._refresh_button.setEnabled(self._models is not None)
        self._show_models_state()

    def _show_models_state(self) -> None:
        """ only told: the program checks the models itself, before it asks anything """
        problems: list[str] = []
        for model_choice in self._model_choices.values():
            problem: str = model_choice.problem()
            if problem and problem not in problems:
                problems.append(problem)
        if self._models is None:
            text, kind = "Looking for the models that can be used…", ""
        elif self._models_error:
            text, kind = f"✗ The models were not read: {self._models_error}", ERROR
        elif problems:
            text, kind = (f"✗ {'; '.join(problems)}: choose another model, or see its state in Providers and models…", ERROR)
        else:
            text, kind = "✓ Both models can be used", OK
        self._models_state.setStyleSheet(message_style(kind))
        self._models_state.setText(text)

    def _show_providers(self) -> None:
        dialog = self._ai_gui.ProvidersDialog(self, self._model_choices[MODEL_USES[0][0]].choice()[0])
        dialog.exec()
        dialog.deleteLater()
        self._read_models(False)

    def _show_state(self, text: str, kind: str = "") -> None:
        self._state.setStyleSheet(message_style(kind))
        self._state.setText(text)

    def _show_about(self) -> None:
        about = QMessageBox(self)
        about.setWindowTitle(f"About {app_home.APP_NAME}")
        about.setIconPixmap(app_icon.icon().pixmap(64, 64))
        about.setTextFormat(Qt.TextFormat.RichText)
        about.setText(about_text())
        about.exec()

    # --- the check of the files ---------------------------------------------------------------------------------------

    def _check(self) -> None:
        """ checks every file of the analysis: _show_check() gets the answer """
        paths: dict[str, str] = {}
        for setting, field in self._path_fields.items():
            paths[setting] = field.text()
            self._status_labels[setting].setStyleSheet("")
            self._status_labels[setting].setText("Checking…")
        self._show_state("Checking the files…")
        self._check_number += 1
        check = FilesCheck(self._check_number, self._analysis, paths, self._settings.HEADER_MAPPING, self)
        self._checks.add(check)
        check.checked.connect(self._show_check)
        check.finished.connect(lambda ended=check: self._checks.discard(ended))
        check.start()

    def _show_check(self, number: int, results: dict) -> None:
        if number == self._check_number:
            problems: int = 0
            for setting, (problem, rows) in results.items():
                label = self._status_labels[setting]
                if problem:
                    problems += 1
                    label.setStyleSheet(message_style(ERROR))
                    label.setText(f"✗ {problem}")
                else:
                    label.setStyleSheet(message_style(OK))
                    label.setText(f"✓ {rows:,} rows")
            start: bool = self._start_when_checked
            self._start_when_checked = False
            if problems:
                self._show_state(f"{problems} of {len(results)} files cannot be used: choose others, or correct them.",
                                 ERROR)
                self._enable_choices(True)
            elif start:
                self._run()
            else:
                self._show_state("The files are ready.", OK)

    def _enable_choices(self, enabled: bool) -> None:
        """ nothing can be chosen while a program runs """
        widgets = [self._files_box, self._models_box, self._report_field, self._report_browse, self._defaults_button,
                   self._start_button]
        for widget in widgets + list(self._analysis_buttons.values()):
            widget.setEnabled(enabled)

    # --- the program --------------------------------------------------------------------------------------------------

    def _start(self) -> None:
        """ checks the files again (they may have changed), then _run() """
        self._remember_report_folder()      # typed, then started from the keyboard: the field is still being edited
        self._start_when_checked = True
        self._enable_choices(False)
        self._check()

    def _run(self) -> None:
        paths: dict[str, str] = {self._analysis.report_folder_setting: self._report_field.text()}
        for setting, field in self._path_fields.items():
            paths[setting] = field.text()
        models: dict[str, str] = {}
        for use, model_choice in self._model_choices.items():
            for setting, value in zip(MODEL_SETTINGS, model_choice.choice()):
                models[f"{use}_{setting}"] = value
        run_file = os.path.join(app_home.home_directory(), RUN_FILE_NAME)
        problem: str = ""
        try:
            self._remove_stop_file()
            self._sources.write_run_settings(app_home.config_file(), run_file, self._analysis, paths, models)
        except (OSError, UnicodeError) as e:
            problem = f"{run_file} not written ({type(e).__name__}: {e})"
        if problem:
            self._show_state(problem, ERROR)
            self._enable_choices(True)
        else:
            self._log.clear()
            self._log_follows = True
            self._decoder.reset()
            self._pending_text = ""
            self._style = QTextCharFormat()
            self._summary = {}
            self._stop_asked = False
            self._killed = False
            self._progress.setRange(0, 0)       # busy: the number of items is not known yet
            self._show_state("Starting…")
            self._stop_button.setText("S&top")
            self._stop_button.setEnabled(True)
            executable, arguments = program_command(self._analysis.program)
            arguments += ["--home", app_home.home_directory(), "-p", run_file, "--stop-file", self._stop_file]
            process = QProcess(self)
            process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
            process.setProcessEnvironment(program_environment())
            process.setWorkingDirectory(app_home.home_directory())
            process.setStandardInputFile(QProcess.nullDevice())
            process.readyReadStandardOutput.connect(self._read_output)
            process.finished.connect(self._program_ended)
            process.errorOccurred.connect(self._program_error)
            self._process = process
            process.start(executable, arguments)

    def _stop(self) -> None:
        """ the first time after the item in progress, whose answer is already paid; the second time at once """
        if self._process is not None:
            if self._stop_asked:
                self._killed = True
                self._process.kill()
            else:
                self._stop_asked = True
                with open(self._stop_file, "w", encoding="utf-8") as stop_file:
                    stop_file.write("stop\n")
                self._stop_button.setText("S&top now")
                self._show_state("Stopping after the item in progress. \"Stop now\" does not wait: its answers are lost.")

    def _remove_stop_file(self) -> None:
        if os.path.exists(self._stop_file):
            os.remove(self._stop_file)

    def _read_output(self) -> None:
        if self._process is not None:
            self._add_output(self._decoder.decode(self._process.readAllStandardOutput().data()))

    def _add_output(self, text: str) -> None:
        """ whole lines only: a colour code or a line of the progress may arrive in two pieces """
        lines = (self._pending_text + text.replace("\r", "")).split("\n")
        self._pending_text = lines.pop()
        if lines:
            cursor = QTextCursor(self._log.document())
            cursor.movePosition(QTextCursor.MoveOperation.End)
            cursor.beginEditBlock()
            for line in lines:
                self._write_line(cursor, line)
                self._follow(ANSI_CODE.sub("", line))
            cursor.endEditBlock()
            self._scroll_timer.start(0)

    def _user_scrolled(self) -> None:
        """ the user moved the log: it follows the new lines only when left at its end """
        scroll_bar = self._log.verticalScrollBar()
        self._log_follows = scroll_bar.sliderPosition() >= scroll_bar.maximum()

    def _scroll_to_end(self) -> None:
        """ shows the last lines of the log, unless the user is reading above """
        if self._log_follows:
            scroll_bar = self._log.verticalScrollBar()
            scroll_bar.setValue(scroll_bar.maximum())

    def _write_line(self, cursor: QTextCursor, line: str) -> None:
        """ a line in the colours of its ANSI codes; a colour goes on in the next lines until its end code """
        parts = ANSI_CODE.split(line)       # text, code, text, code, text...
        for i, part in enumerate(parts):
            if i % 2 == 0:
                cursor.insertText(part, self._style)
            else:
                bold: bool = part == "1" or part.startswith("1;")
                color = ANSI_COLORS.get(part.removeprefix("1;"), "")
                self._style = QTextCharFormat()
                if color:
                    self._style.setForeground(QColor(color))
                if bold:
                    self._style.setFontWeight(QFont.Weight.Bold)
        cursor.insertText("\n", QTextCharFormat())

    def _follow(self, line: str) -> None:
        """ the progress and the final numbers, from the lines the programs print """
        progress = PROGRESS.search(line)
        cost = COST.search(line)
        summary = SUMMARY.search(line)
        if progress:
            number, total = int(progress.group(1)), int(progress.group(2))
            self._progress.setRange(0, total)
            self._progress.setValue(number - 1)
            if not self._stop_asked:
                self._show_state(f"{number} of {total}: {progress.group(3)}")
        elif cost:
            self._summary["cost"] = cost.group(1)
        elif summary:
            self._summary["analysed"], self._summary["skipped"], self._summary["empty"] = summary.groups()

    def _program_error(self, error: QProcess.ProcessError) -> None:
        """ only a program that does not start: every other end comes with finished """
        if error == QProcess.ProcessError.FailedToStart and self._process is not None:
            message = f"The program did not start: {self._process.errorString()}"
            self._end_run()
            self._show_state(message, ERROR)

    def _program_ended(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self._read_output()
        self._add_output(self._decoder.decode(b"", True) + "\n")
        done: bool = exit_code == 0 and "analysed" in self._summary
        if self._killed:
            text, kind = "Stopped at once: the item in progress has no report.", ERROR
        elif done:
            text, kind = self._result_text()
        else:
            text, kind = f"The program ended with an error (code {exit_code}): see the last lines below.", ERROR
        self._end_run()
        if done and not self._stop_asked:
            self._progress.setValue(self._progress.maximum())
        self._show_state(text, kind)

    def _result_text(self) -> tuple[str, str]:
        """ (what the run did, the kind of message) """
        errors_file = os.path.join(self._report_field.text(), getattr(self._settings, self._analysis.errors_file_setting))
        failed: int = self._sources.failed_items(errors_file)
        text: str = "Stopped" if self._stop_asked else "Finished"
        text += (f": {self._summary['analysed']} analysed, {self._summary['skipped']} already done, "
                 f"{self._summary['empty']} with no data. Cost: about USD {self._summary.get('cost', '?')}.")
        kind: str = OK
        if failed:
            text += f" {failed} failed: see {errors_file}"
            kind = ERROR
        result: tuple[str, str] = (text, kind)
        return result

    def _end_run(self) -> None:
        if self._process is not None:
            self._process.deleteLater()
        self._process = None
        self._remove_stop_file()
        self._stop_button.setText("S&top")
        self._stop_button.setEnabled(False)
        if self._progress.maximum() == 0:
            self._progress.setRange(0, 1)
        self._enable_choices(True)

    def closeEvent(self, event) -> None:        # pylint: disable=invalid-name
        close: bool = True
        if self._process is not None:
            answer = QMessageBox.question(self, app_home.APP_NAME, "An analysis is running. Stop it now and close?\n"
                                          "The item in progress will have no report.")
            close = answer == QMessageBox.StandardButton.Yes
        if close:
            if self._process is not None:       # it may have ended while the question was open
                self._process.finished.disconnect(self._program_ended)
                self._process.kill()
                self._process.waitForFinished(5000)
            self._remove_stop_file()
            for check in list(self._checks):
                check.wait()
            event.accept()
        else:
            event.ignore()


def main() -> int:
    app_icon.set_taskbar_identity(app_home.APP_NAME)
    app = QApplication(sys.argv)
    app.setApplicationName(app_home.APP_NAME)
    app.setWindowIcon(app_icon.icon())
    app.setStyle("Fusion")
    error: str = app_home.home_error()
    result: int = 1
    if error:           # told in a window: there may be no console
        QMessageBox.critical(None, app_home.APP_NAME, error)
    else:
        if sys.stdout is None:          # the distribution has no console: the AI library writes and flushes its messages
            sys.stdout = open(os.devnull, "w", encoding="utf-8")       # pylint: disable=consider-using-with
        app_home.start()
        import rom_const                # after start(): it reads the settings when imported
        for option in rom_const.AI_OPTIONS:
            rom_const.set_ai_option(option, app_home.argument(option))
        window = DoctorWindow()
        window.show()
        result = app.exec()
    return result


if __name__ == "__main__":
    sys.exit(main())
