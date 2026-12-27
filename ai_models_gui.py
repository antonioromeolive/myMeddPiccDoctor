# ------------------------------------------------------------------------------
# File:          ai_models_gui.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.1.20
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""
ai_models_gui.py - the AI models in the window (myMeddPiccDoctor.py):

- ModelChoice: the provider, the model and the reasoning effort of one use (assessment, Yes/No questions).
- ProvidersDialog: the providers and their models files, as Settings > Providers of myLocalChat: on / off, the defaults
  of the models, the models, their test. Every change is written at once (romlib.aimodel checks it first).
- Behind: what may take seconds (an Ollama server, a test) runs away from the window.
No value of a variable is ever shown: only its name and where the value comes from.
"""
import os
import threading
from typing import Any, Callable

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView,
                               QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

import ai_access        # after app_home.start(): it reads the settings when imported
import app_home
from romlib import aimodel

NO_REASONING: str = aimodel.NONE_REASONING_EFFORT


class Behind(QObject):
    """ runs a function in a thread, then sends (its result, "") or (None, why it failed). Connect done to a method of
    a QObject: only then it is called in the thread of the window """
    done = Signal(object, str)

    def __init__(self, parent: QObject, function: Callable[..., Any], *arguments: Any) -> None:
        super().__init__(parent)
        self._function = function
        self._arguments = arguments

    def start(self) -> None:
        # a daemon: a server that does not answer never keeps the program open
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        result: Any = None
        problem: str = ""
        try:
            result = self._function(*self._arguments)
        except Exception as e:      # whatever it raises is told in the window
            problem = str(e) or type(e).__name__
        try:
            self.done.emit(result, problem)
        except RuntimeError:        # the window was closed in the meantime
            pass


def nearest_effort(wanted: str, accepted: list[str]) -> str:
    """ the effort a model uses for the one wanted, the rule of AIModel.set_reasoning_effort(): itself, else the next
    stronger one, else its strongest; none for a model without reasoning """
    order = aimodel.REASONING_EFFORT_ORDER
    result: str = NO_REASONING
    if wanted in accepted:
        result = wanted
    elif accepted:
        result = accepted[-1]
        if wanted in order:
            for effort in reversed(accepted):
                if order.index(effort) > order.index(wanted):
                    result = effort
    return result


class ModelChoice(QObject):
    """ the three lists of one use. The choice stays the one of the settings until the user changes a list, also when
    that model cannot be used now """
    changed = Signal()      # by the user

    def __init__(self, parent: QWidget, name: str) -> None:
        super().__init__(parent)
        self.provider = QComboBox()
        self.model = QComboBox()
        self.effort = QComboBox()
        for combo, what in ((self.provider, "provider"), (self.model, "model"), (self.effort, "reasoning effort")):
            combo.setAccessibleName(f"{name}: {what}")
            combo.setToolTip(f"{name}: {what}")
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.provider.setMinimumContentsLength(len("claude-azure"))
        self.effort.setMinimumContentsLength(len("medium"))
        self.provider.activated.connect(self._provider_chosen)
        self.model.activated.connect(self._model_chosen)
        self.effort.activated.connect(self._effort_chosen)
        self._models: "dict[str, dict[str, list[str]]] | None" = None       # ai_access.usable_models(), None = being read
        self._choice: tuple[str, str, str] = ("", "", "")
        self._wanted_effort: str = ""       # kept while a model that does not accept it is chosen

    def choice(self) -> tuple[str, str, str]:
        """ (provider, model, reasoning effort) """
        return self._choice

    def set_choice(self, choice: tuple[str, str, str]) -> None:
        self._choice = choice
        self._wanted_effort = choice[2]
        self._show()

    def set_models(self, models: "dict[str, dict[str, list[str]]] | None") -> None:
        self._models = models
        self._show()

    def problem(self) -> str:
        """ why the model chosen cannot be used, "" when it can or it is not known yet """
        provider, model, _effort = self._choice
        result: str = ""
        if self._models is not None and self._listed_name() not in self._models.get(provider, {}):
            result = f"{provider}/{model} cannot be used now"
        return result

    def _listed_name(self) -> str:
        """ the model chosen, with the name it has in the list """
        provider, model, _effort = self._choice
        result: str = model.lower()
        if provider in (self._models or {}):        # its server was asked already: nothing to wait for
            result = ai_access.registered_name(provider, model)
        return result

    def _show(self) -> None:
        provider, model, effort = self._choice
        models = self._models or {}
        name: str = self._listed_name()
        self._fill(self.provider, list(models), provider)
        self._fill(self.model, list(models.get(provider, {})), name if name in models.get(provider, {}) else model)
        known: bool = name in models.get(provider, {})
        efforts: list[str] = models.get(provider, {}).get(name, [])
        self._fill(self.effort, efforts, nearest_effort(effort, efforts) if known else effort)
        self.provider.setEnabled(self._models is not None)
        self.model.setEnabled(self._models is not None)
        self.effort.setEnabled(len(efforts) > 0)

    @staticmethod
    def _fill(combo: QComboBox, names: list[str], current: str) -> None:
        """ the names, and the current one also when it is not among them (activated is only for the user) """
        combo.clear()
        combo.addItems(names)
        if current not in names:
            combo.insertItem(0, current)
        combo.setCurrentText(current)

    def _choose(self, provider: str, model: str, wanted_effort: str) -> None:
        models = (self._models or {}).get(provider, {})
        effort: str = nearest_effort(wanted_effort, models[model]) if model in models else wanted_effort
        self._choice = (provider, model, effort)
        self._show()
        self.changed.emit()

    def _provider_chosen(self) -> None:
        provider: str = self.provider.currentText()
        if provider != self._choice[0]:
            names = list((self._models or {}).get(provider, {}))
            model: str = self._choice[1]
            if names and model not in names:
                model = ai_access.first_choice(provider, names)
            self._choose(provider, model, self._wanted_effort)

    def _model_chosen(self) -> None:
        self._choose(self._choice[0], self.model.currentText(), self._wanted_effort)

    def _effort_chosen(self) -> None:
        self._wanted_effort = self.effort.currentText()
        self._choose(self._choice[0], self._choice[1], self._wanted_effort)


# --- the providers ----------------------------------------------------------------------------------------------------

def variable_state(written: str) -> str:
    """ where the value of a $NAME comes from, "" for a value written as it is. Never the value """
    result: str = ""
    if written.startswith("$") and not written.startswith("$$") and len(written) > 1:
        result = app_home.env_state(written[1:])
    return result


def wrapped(text: str) -> QLabel:
    result = QLabel(text)
    result.setWordWrap(True)
    return result


def fixed_item(text: str) -> QTableWidgetItem:
    """ a cell that cannot be edited """
    result = QTableWidgetItem(text)
    result.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
    return result


class NewModelDialog(QDialog):
    """ a new model of a provider: its name, the name the service gives it, a model whose settings are copied """

    def __init__(self, parent: QWidget, provider: str, taken: list[str], copy_from: str) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Add a model of {provider}")
        self.setMinimumWidth(560)
        self._taken = taken
        self._identity_key: str = aimodel.identity_key(provider)
        self.name = QLineEdit()
        self.identity = QLineEdit()
        self.copy_from = QComboBox()
        self.copy_from.addItem("(none)", "")
        for model in taken:
            self.copy_from.addItem(model, model)
        self.copy_from.setCurrentIndex(max(0, self.copy_from.findData(copy_from)))
        self._problem = wrapped("")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._check)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.addRow("&Name in this program", self.name)
        form.addRow(f"Name for the service (&{self._identity_key})", self.identity)
        form.addRow("&Copy the settings of", self.copy_from)
        form.addRow(wrapped("The other settings (prices, tokens, reasoning efforts) come from the defaults of the provider, "
                            "or from the model copied: check the prices, the cost of a run is computed with them."))
        form.addRow(self._problem)
        form.addRow(buttons)

    def _check(self) -> None:
        name: str = self.name.text().strip().lower()
        if not name:
            problem = "Write the name of the model."
        elif name in self._taken:
            problem = f"There is already a model {name}."
        elif not self.identity.text().strip():
            problem = f"Write its {self._identity_key}."
        else:
            problem = aimodel.model_name_problem(name)
        if problem:
            self._problem.setText(problem)
        else:
            self.accept()

    def answer(self) -> tuple[str, str, str]:
        """ (name, name for the service, model copied or "") """
        result = (self.name.text().strip().lower(), self.identity.text().strip(), self.copy_from.currentData() or "")
        return result


class NewProviderDialog(QDialog):
    """ a new provider: its name, its API, a provider whose defaults and models are copied, its key and its endpoint """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add a provider")
        self.setMinimumWidth(560)
        self.name = QLineEdit()
        self.name.setPlaceholderText("azure-work, lmstudio…")
        self.api = QComboBox()
        self.api.addItems(list(aimodel.API_BASE_CLASSES))
        self.copy_from = QComboBox()
        self.key = QLineEdit()
        self.key.setPlaceholderText("$MY_KEY (empty: none, e.g. a local server)")
        self.endpoint = QLineEdit()
        self.endpoint.setPlaceholderText("$MY_ENDPOINT (openai: empty = api.openai.com)")
        self.api.currentTextChanged.connect(self._fill_copy_from)
        self.copy_from.currentIndexChanged.connect(self._fill_connection)
        self._problem = wrapped("")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._check)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.addRow("&Name", self.name)
        form.addRow("&API", self.api)
        form.addRow("&Copy the models of", self.copy_from)
        form.addRow("&Key (variable)", self.key)
        form.addRow("&Endpoint (variable)", self.endpoint)
        form.addRow(wrapped("openai is also the API of LM Studio, vLLM and other servers. The key and the endpoint are names "
                            f"of variables: their values go in {app_home.ENV_FILE_NAME} of the home folder, or in the system."))
        form.addRow(self._problem)
        form.addRow(buttons)
        self._fill_copy_from(self.api.currentText())

    def _fill_copy_from(self, api: str) -> None:
        self.copy_from.blockSignals(True)
        self.copy_from.clear()
        self.copy_from.addItem("(none)", "")
        for provider in aimodel.file_providers():
            if aimodel.api_of(provider) == api:
                self.copy_from.addItem(provider, provider)
        self.copy_from.blockSignals(False)
        self._fill_connection()

    def _fill_connection(self) -> None:
        source: str = self.copy_from.currentData() or ""
        written: dict[str, str] = dict(aimodel.defaults_of(source)) if source else {}
        self.key.setText(written.get("api_key", ""))
        self.endpoint.setText(written.get("endpoint", ""))

    def _check(self) -> None:
        name: str = self.name.text().strip().lower()
        problem: str = aimodel.provider_name_problem(name) if name else "Write the name of the provider."
        for field, what in ((self.key, "key"), (self.endpoint, "endpoint")):
            written: str = field.text().strip()
            if not problem and written and (not written.startswith("$") or len(written) < 2):
                problem = f"Write the {what} as $NAME, the name of a variable: its value does not go in the models file."
        if problem:
            self._problem.setText(problem)
        else:
            self.accept()

    def add(self) -> str:
        """ writes the provider; its name. ValueError / OSError when it cannot be written """
        name: str = self.name.text().strip().lower()
        aimodel.add_provider(name, self.api.currentText(), self.copy_from.currentData() or "")
        written: dict[str, str] = dict(aimodel.defaults_of(name))
        for setting, field in (("api_key", self.key), ("endpoint", self.endpoint)):
            if field.text().strip() != written.get(setting, ""):
                aimodel.set_default(name, setting, field.text().strip())
        return name


class ProvidersDialog(QDialog):
    """ the providers and their models files, one shown at a time """

    def __init__(self, parent: QWidget, provider: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Providers and models")
        self.resize(760, 760)
        self._is_filling: bool = False      # the program writes in the tables, not the user
        self.busy: bool = False             # a provider is read or a model is tested
        self._message: str = ""             # shown once the provider has been read again
        self.provider = QComboBox()
        self.provider.setAccessibleName("Provider")
        self.provider.currentTextChanged.connect(self._read)
        self.is_on = QCheckBox("&Use this provider")
        self.is_on.setToolTip("Off: none of its models can be chosen. Ollama off: its server is never asked")
        self.is_on.clicked.connect(self._switch_provider)
        self._file = wrapped("")
        self._file.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.models = self._table(["Model (on)", "State"], "Models of the provider")
        self.models.itemChanged.connect(self._model_switched)
        self.defaults = self._table(["Setting", "Value (as written)", "Variable"], "Defaults of the models of the provider")
        self.defaults.itemChanged.connect(self._default_changed)
        self._state = wrapped("")
        self._state.setTextFormat(Qt.TextFormat.PlainText)
        self._content = QWidget()
        layout = QVBoxLayout(self._content)
        layout.setContentsMargins(0, 0, 0, 0)
        provider_row = QHBoxLayout()
        provider_row.addWidget(self.provider, 1)
        self._add_buttons(provider_row, (("Add provider…", "Another Azure resource, an OpenAI-compatible server (LM Studio, "
                                          "vLLM…), another Ollama server", self._add_provider),
                                         ("Remove provider", "Its models file is renamed to .removed: rename it back to "
                                          "restore it", self._remove_provider)))
        layout.addLayout(provider_row)
        layout.addWidget(self.is_on)
        layout.addWidget(self._file)
        layout.addWidget(wrapped("<b>Models</b>: the box turns a model on or off. Only the models that are on and can be used "
                                 "are listed in the window."))
        layout.addWidget(self.models, 3)
        model_row = QHBoxLayout()
        self._add_buttons(model_row, (("Add model…", "A model not listed here", self._add_model),
                                      ("Remove model", "Removes it from the models file", self._remove_model),
                                      ("Test", "Sends one short request to the model selected (a paid service bills a few "
                                       "tokens)", self._test_model)))
        model_row.addStretch(1)
        layout.addLayout(model_row)
        layout.addWidget(wrapped("<b>Defaults of its models</b>: every model takes them, unless its own section says "
                                 "otherwise. $NAME is the value of a variable, written in "
                                 f"{app_home.ENV_FILE_NAME} of the home folder or in the system: restart the program after "
                                 "a change there."))
        layout.addWidget(self.defaults, 2)
        default_row = QHBoxLayout()
        self._add_buttons(default_row, (("Add setting…", "NAME = VALUE", self._add_default),
                                        ("Remove setting", "Its normal value is used", self._remove_default)))
        default_row.addStretch(1)
        layout.addLayout(default_row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        outer = QVBoxLayout(self)
        outer.addWidget(self._content, 1)
        outer.addWidget(self._state)
        outer.addWidget(buttons)
        self._fill_providers(provider)

    @staticmethod
    def _table(headers: list[str], name: str) -> QTableWidget:
        result = QTableWidget(0, len(headers))
        result.setHorizontalHeaderLabels(headers)
        result.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        result.horizontalHeader().setStretchLastSection(True)
        result.verticalHeader().setVisible(False)
        result.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        result.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        result.setAccessibleName(name)
        return result

    @staticmethod
    def _add_buttons(row: QHBoxLayout, buttons: tuple) -> None:
        for text, tip, function in buttons:
            button = QPushButton(text)
            button.setToolTip(tip)
            button.setAutoDefault(False)        # Enter in a table is not a click
            button.clicked.connect(lambda _checked=False, called=function: called())
            row.addWidget(button)

    # --- what is shown ------------------------------------------------------------------------------------------------

    def _fill_providers(self, current: str) -> None:
        """ the list of the providers, then the current one (else the first) is read """
        self.provider.blockSignals(True)
        self.provider.clear()
        self.provider.addItems(aimodel.file_providers())
        self.provider.setCurrentIndex(max(0, self.provider.findText(current)))
        self.provider.blockSignals(False)
        self._read()

    def _work(self, text: str, slot: Callable[[Any, str], None], function: Callable[..., Any], *arguments: Any) -> None:
        """ runs a function behind the window; nothing can be changed until slot gets its answer """
        self.busy = True
        self._content.setEnabled(False)
        self._state.setText(text)
        work = Behind(self, function, *arguments)
        work.done.connect(slot)
        work.start()

    def _read(self) -> None:
        if self.provider.currentText():
            self._work("Reading…", self._show_provider, ai_access.read_provider, self.provider.currentText())

    def _show_provider(self, state: "ai_access.ProviderState | None", problem: str) -> None:
        provider: str = self.provider.currentText()
        self._is_filling = True
        selected: str = self._selected(self.models)
        position: int = self.models.verticalScrollBar().value()
        self.models.setRowCount(0)
        self.defaults.setRowCount(0)
        self._file.setText(f"File: {aimodel.models_path(provider)}")
        if state is not None:
            self.is_on.setChecked(state.is_on)
            for row, model in enumerate(state.models):
                self.models.insertRow(row)
                item = fixed_item(model.name)
                if model.in_file and not model.state.startswith("error"):
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Checked if model.is_on else Qt.CheckState.Unchecked)
                self.models.setItem(row, 0, item)
                self.models.setItem(row, 1, fixed_item(model.state))
                if model.name == selected:
                    self.models.selectRow(row)
            for row, (setting, written) in enumerate(state.defaults):
                self.defaults.insertRow(row)
                self.defaults.setItem(row, 0, fixed_item(setting))
                self.defaults.setItem(row, 1, QTableWidgetItem(written))
                self.defaults.setItem(row, 2, fixed_item(variable_state(written)))
            self.models.resizeColumnToContents(0)
            self.defaults.resizeColumnToContents(0)
            self.defaults.resizeColumnToContents(1)
            self.models.verticalScrollBar().setValue(position)
        self._is_filling = False
        self._end_work(problem or self._message)

    def _end_work(self, message: str) -> None:
        self._message = ""
        self._state.setText(message)
        self._content.setEnabled(True)
        self.busy = False

    @staticmethod
    def _selected(table: QTableWidget) -> str:
        """ the name in the first column of the row selected, "" without one """
        items = table.selectedItems()
        result: str = table.item(items[0].row(), 0).text() if items else ""
        return result

    # --- the changes, written at once ---------------------------------------------------------------------------------

    def _change(self, function: Callable[..., Any], *arguments: Any) -> None:
        """ writes a change, then shows the provider as its file says: a change refused goes back """
        try:
            function(*arguments)
        except (OSError, ValueError) as e:
            self._message = f"Not changed: {e}"
        self._read()

    def _switch_provider(self, is_on: bool) -> None:
        self._change(aimodel.set_provider_enabled, self.provider.currentText(), is_on)

    def _model_switched(self, item: QTableWidgetItem) -> None:
        if not self._is_filling and item.column() == 0:
            self._change(aimodel.set_model_enabled, self.provider.currentText(), item.text(),
                         item.checkState() == Qt.CheckState.Checked)

    def _default_changed(self, item: QTableWidgetItem) -> None:
        if not self._is_filling and item.column() == 1:
            self._change(aimodel.set_default, self.provider.currentText(), self.defaults.item(item.row(), 0).text(),
                         item.text().strip())

    def _add_default(self) -> None:
        text, accepted = QInputDialog.getText(self, "Add setting", "NAME = VALUE, for example\nendpoint = $OLLAMA_API_BASE")
        if accepted:
            setting, _separator, written = text.partition("=")
            if setting.strip() and written.strip():
                self._change(aimodel.set_default, self.provider.currentText(), setting.strip(), written.strip())
            else:
                self._state.setText("Not added: write NAME = VALUE.")

    def _remove_default(self) -> None:
        setting: str = self._selected(self.defaults)
        if setting:
            self._change(aimodel.set_default, self.provider.currentText(), setting, "")
        else:
            self._state.setText("Select a setting first.")

    def _add_model(self) -> None:
        provider: str = self.provider.currentText()
        dialog = NewModelDialog(self, provider, aimodel.model_sections(provider), self._selected(self.models))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            name, identity, copy_from = dialog.answer()
            self._change(lambda: aimodel.add_model(provider, name, identity, copy_from=copy_from))

    def _remove_model(self) -> None:
        provider: str = self.provider.currentText()
        name: str = self._selected(self.models)
        if not name:
            self._state.setText("Select a model first.")
        elif name not in aimodel.model_sections(provider):
            self._state.setText(f"{name} was found on the Ollama server: it is not in the models file.")
        elif self._confirmed("Remove model", f"Remove {name} from the models file of {provider}?"):
            self._change(aimodel.remove_model, provider, name)

    def _add_provider(self) -> None:
        dialog = NewProviderDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            name: str = dialog.name.text().strip().lower()
            try:
                dialog.add()
            except (OSError, ValueError) as e:
                self._message = f"{name}: {e}"
            self._fill_providers(name)

    def _remove_provider(self) -> None:
        provider: str = self.provider.currentText()
        if provider and self._confirmed("Remove provider", f"Remove {provider}? {os.path.basename(aimodel.models_path(provider))} "
                                        "is renamed to .removed."):
            try:
                self._message = f"{provider} removed: its models file is now {aimodel.remove_provider(provider)}"
            except (OSError, ValueError) as e:
                self._message = f"Not removed: {e}"
            self._fill_providers("")

    def _confirmed(self, title: str, question: str) -> bool:
        result: bool = QMessageBox.question(self, title, question) == QMessageBox.StandardButton.Yes
        return result

    def _test_model(self) -> None:
        name: str = self._selected(self.models)
        if name:
            self._work(f"Asking {name}…", self._show_test, ai_access.test_model, self.provider.currentText(), name)
        else:
            self._state.setText("Select a model first.")

    def _show_test(self, answer: "str | None", problem: str) -> None:
        self._end_work(problem or answer or "")


if __name__ == "__main__":
    print("ai_models_gui.py - not an executable module.")
