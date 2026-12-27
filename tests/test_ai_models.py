# ------------------------------------------------------------------------------
# File:          test_ai_models.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.1.20
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""The choice of the AI models: the options of the command line, the lists of the window, the dialog of the providers.
Offline: the Ollama server is a made-up one, in this process."""
import json
import threading
import time
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from test_gui import WINDOW
from test_home_and_ai import FAKE_AI, ROOT, HomeCase

CLOUD, LOCAL, PLAIN = "aaa:cloud", "madeup:4b", "zzz:1b"        # in the order of the lists


class FakeOllama(BaseHTTPRequestHandler):
    """ three models; every question is answered OK """

    def _send(self, answer: dict) -> None:
        body = json.dumps(answer).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    delay: float = 0.0

    def do_GET(self) -> None:       # pylint: disable=invalid-name
        time.sleep(self.delay)
        models = []
        for name in (PLAIN, LOCAL, CLOUD):
            models.append({"name": name, "model": name, "size": 300 if name == CLOUD else 3_000_000_000})
        self._send({"models": models})

    def do_POST(self) -> None:      # pylint: disable=invalid-name
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            thinks = asked["model"] != PLAIN
            self._send({"capabilities": ["completion"] + (["thinking"] if thinks else []), "details": {"family": "x"},
                        "model_info": {"x.context_length": 16384}})
        else:
            self._send({"model": asked["model"], "message": {"role": "assistant", "content": "OK"}, "done": True,
                        "prompt_eval_count": 10, "eval_count": 1})

    def log_message(self, *_arguments) -> None:     # pylint: disable=arguments-differ
        """ nothing on the screen of the tests """


class ModelsCase(HomeCase):

    def setUp(self):
        super().setUp()
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.address = f"127.0.0.1:{server.server_port}"
        self.variables["OLLAMA_API_BASE"] = f"http://{self.address}"
        self.variables["OTHER_OLLAMA"] = f"http://{self.address}/"      # for romlib another server: not the one that is off

    def run_program(self, program: str, *options: str):
        sample = "elecar_opportunity.json" if program == "checkOpportunities.py" else "elecar_account_plan.json"
        return self.python(FAKE_AI, "none", str(ROOT / sample), program, *options)

    def window(self, code: str, *options: str, wait_models: bool = True) -> str:
        """ the output of the window and of the code that uses it; no value of a variable is ever in it """
        self.variables.update({"QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(ROOT)})
        start = ("import app_home, sys; app_home.start()\nimport rom_const as rc\nfor o in rc.AI_OPTIONS:\n"
                 "    rc.set_ai_option(o, app_home.argument(o))\n")
        tools = """
import ai_models_gui as gui
from romlib import aimodel
def read():
    return window._models is not None
def choose(use, provider, model="", effort=""):
    lists = window._model_choices[use]
    for combo, value in ((lists.provider, provider), (lists.model, model), (lists.effort, effort)):
        if value:
            combo.setCurrentText(value)
            assert combo.currentText() == value, value
            combo.activated.emit(combo.currentIndex())
    return lists.choice()
def names(combo):
    return [combo.itemText(i) for i in range(combo.count())]
"""
        if wait_models:
            tools += "wait(read)\n"
        end = "\nfor each in app.topLevelWidgets():\n    each.close()\n"
        done = self.python(start + WINDOW + tools + code + end, FAKE_AI, str(ROOT), *options)
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-3000:])
        result: str = done.stdout
        return result

    OLLAMA_ON = "from romlib import aimodel\naimodel.set_provider_enabled('ollama', True)\n"


class OptionsTest(ModelsCase):

    def test_options_win_over_the_properties_file(self):
        """ also when -p comes after them, in both programs """
        self.start()
        config = str(Path(self.home, "config.properties"))
        for program in ("checkOpportunities.py", "checkAccountPlan.py"):
            done = self.run_program(program, "--metric-model", "gpt-6.1-terra", "--metric-reasoning=none", "-p", config)
            self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-3000:])
            self.assertIn("main: gpt-6.2-sol, metric: gpt-6.1-terra", done.stdout)

    def test_wrong_options_stop_the_program(self):
        for options, told in ((("--main-provider", "ollama"), "--list-models"),
                              (("--metric-reasoning", "hihg"), "'hihg' is not a reasoning effort"),
                              (("--main-modle", "x"), "Argument parsing error")):
            done = self.run_program("checkOpportunities.py", *options)
            self.assertNotEqual(done.returncode, 0, options)
            self.assertIn(told, done.stdout)
            self.assertNotIn("Opportunity 1/", done.stdout)

    def test_list_models(self):
        self.start(self.OLLAMA_ON)
        for program in ("checkOpportunities.py", "checkAccountPlan.py"):
            done = self.run_program(program, "--list-models")
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertRegex(done.stdout, r"(?s)\nazure\n.*  gpt-6\.2-sol +reasoning: low .*\nollama\n.*"
                             rf"  {LOCAL} +reasoning: none low medium high\n  {PLAIN} +reasoning: -\n")
            self.assertRegex(done.stdout, r"Other providers: .*openai \(off\)")
            self.assertNotIn(self.address, done.stdout + done.stderr)

    def test_ollama_model_answers_with_all_the_tokens_it_can(self):
        out = self.start(self.OLLAMA_ON + """
import ai_access, rom_const as rc
from romlib.aiconversation import AIConversation
rc.set_ai_option("--main-provider", "ollama")
rc.set_ai_option("--main-model", "madeup")
m = ai_access.create_model("opportunities", ai_access.MAIN, 32000)
print("MODEL", m.get_model_name(), m.get_user_defined_response_tokens() == m.get_max_response_tokens() > m.get_default_response_tokens())
short, long = AIConversation("s"), AIConversation("s")
short.add_message(rc.ROLE_USER, "word")
long.add_message(rc.ROLE_USER, "word " * 20000)
print("SHORT", ai_access.ask(m, short))
print("LONG", ai_access.ask(m, long))
""")
        self.assertIn(f"MODEL {LOCAL} True", out)
        self.assertNotIn("more than its context", out.split("SHORT")[0])
        self.assertIn("more than its context", out.split("SHORT")[1])


class ChoiceTest(ModelsCase):

    def test_models_are_remembered_and_used(self):
        self.start(self.OLLAMA_ON)
        config = self.home_text("config.properties")
        out = self.window("""
print("PROVIDERS", names(window._model_choices["AI_MAIN"].provider))
print("START", window._models_state.text())
print("LOCAL FIRST", choose("AI_METRIC", "ollama"))
print("PLAIN", choose("AI_METRIC", "ollama", "zzz:1b"), window._model_choices["AI_METRIC"].effort.isEnabled())
print("EFFORT KEPT", choose("AI_METRIC", "ollama", "madeup:4b"))
choose("AI_METRIC", "azure", "gpt-6.1-terra", "medium")
run()
window._choose_analysis(window._sources.ACCOUNT_PLANS)
print("OTHER ANALYSIS", window._model_choices["AI_METRIC"].choice())
window._choose_analysis(window._sources.OPPORTUNITIES)
again = doctor.DoctorWindow()
print("REMEMBERED", again._model_choices["AI_METRIC"].choice(), again._model_choices["AI_MAIN"].choice())
window._restore_defaults()
again = doctor.DoctorWindow()
print("DEFAULT", window._model_choices["AI_METRIC"].choice(), again._model_choices["AI_METRIC"].choice())
""")
        self.assertIn("PROVIDERS ['azure', 'ollama']", out)
        self.assertIn("START ✓ Both models can be used", out)
        self.assertIn(f"LOCAL FIRST ('ollama', '{LOCAL}', 'low')", out)
        self.assertIn(f"PLAIN ('ollama', '{PLAIN}', 'none') False", out)
        self.assertIn(f"EFFORT KEPT ('ollama', '{LOCAL}', 'low')", out)
        self.assertRegex(out, r"STATE Finished: [1-9]")
        self.assertIn("AI_METRIC_MODEL = gpt-6.1-terra", self.home_text("last_run.properties"))
        self.assertIn("AI_METRIC_REASONING = medium", self.home_text("last_run.properties"))
        self.assertIn("OTHER ANALYSIS ('azure', 'gpt-6-luna', 'low')", out)
        self.assertIn("REMEMBERED ('azure', 'gpt-6.1-terra', 'medium') ('azure', 'gpt-6.2-sol', 'high')", out)
        self.assertIn("DEFAULT ('azure', 'gpt-6-luna', 'low') ('azure', 'gpt-6-luna', 'low')", out)
        self.assertEqual(self.home_text("config.properties"), config)

    def test_options_are_for_one_start(self):
        out = self.window("""
print("OPTION", window._model_choices["AI_MAIN"].choice())
print("CHANGED", choose("AI_MAIN", "azure", "gpt-6.1-terra"), choose("AI_METRIC", "azure", "gpt-6.1-terra"))
window._choose_analysis(window._sources.ACCOUNT_PLANS)
window._choose_analysis(window._sources.OPPORTUNITIES)
print("STILL", window._model_choices["AI_MAIN"].choice())
""", "--main-model", "gpt-6.1-sol", "--main-reasoning=max")
        self.assertIn("OPTION ('azure', 'gpt-6.1-sol', 'max')", out)
        self.assertIn("STILL ('azure', 'gpt-6.1-terra', 'max')", out)
        self.assertNotIn("AI_MAIN", self.home_text("window.ini"))
        self.assertIn("AI_METRIC_MODEL=gpt-6.1-terra", self.home_text("window.ini"))

    def test_model_that_cannot_be_used_is_told_and_kept(self):
        self.start()
        config = Path(self.home, "config.properties")
        config.write_text(config.read_text(encoding="utf-8").replace("= gpt-6.2-sol", "= gpt-4o"), encoding="utf-8")
        out = self.window("""
print("TOLD", window._models_state.text(), window._model_choices["AI_MAIN"].model.currentText())
""")
        self.assertRegex(out, r"TOLD ✗ azure/gpt-4o cannot be used now: .* gpt-4o\n")


    def test_slow_server_does_not_keep_the_window_open(self):
        self.start(self.OLLAMA_ON)
        with mock.patch.object(FakeOllama, "delay", 12.0):
            out = self.window("""
print("READING", window._models is None, window._start_button.isEnabled())
started = time.monotonic()
app.processEvents()
window.close()
print("CLOSED", window.isVisible(), time.monotonic() - started < 5)
""", wait_models=False)
        self.assertIn("READING True True", out)
        self.assertIn("CLOSED False True", out)


class ProvidersTest(ModelsCase):

    DIALOG = """
dialog = gui.ProvidersDialog(window, "ollama")
def settle():
    wait(lambda: not dialog.busy)
    return dialog._state.text()
def row(table, name):
    result = -1
    for i in range(table.rowCount()):
        if table.item(i, 0).text() == name:
            result = i
    return result
def state(name):
    i = row(dialog.models, name)
    return dialog.models.item(i, 1).text() if i >= 0 else "not listed"
settle()
"""

    def test_turn_on_and_test_ollama(self):
        out = self.window(self.DIALOG + """
print("OFF", dialog.is_on.isChecked(), state("madeup:4b"))
dialog.is_on.click(); settle()
print("ON", dialog.is_on.isChecked(), state("madeup:4b"))
dialog._test_model(); print("NONE", settle())
dialog.models.selectRow(row(dialog.models, "madeup:4b"))
dialog._test_model(); print("TEST", settle())
dialog.reject()
window._read_models(False); wait(read)
print("LISTED", names(window._model_choices["AI_MAIN"].provider))
shown = [dialog.defaults.item(i, j).text() for i in range(dialog.defaults.rowCount()) for j in range(3)]
print("VARIABLE", dialog.defaults.item(row(dialog.defaults, "endpoint"), 2).text(), os.environ["OLLAMA_API_BASE"] in shown)
""")
        self.assertIn("OFF False not listed", out)
        self.assertIn("ON True can be used (found on the server)", out)
        self.assertIn("NONE Select a model first.", out)
        self.assertRegex(out, rf"TEST ollama/{LOCAL} answered in [\d.]+ s: OK")
        self.assertIn("LISTED ['azure', 'ollama']", out)
        self.assertIn("VARIABLE set (system) False", out)

    def test_models_and_defaults_are_written_at_once(self):
        out = self.window(self.DIALOG + """
from PySide6.QtCore import Qt
dialog.provider.setCurrentText("azure"); settle()
print("BEFORE", state("gpt-4o"))
dialog.models.item(row(dialog.models, "gpt-4o"), 0).setCheckState(Qt.CheckState.Checked); settle()
print("AFTER", state("gpt-4o"))
dialog.defaults.item(row(dialog.defaults, "api_key"), 1).setText("a-key-typed-here"); print("REFUSED", settle()[:12])
print("BACK", dialog.defaults.item(row(dialog.defaults, "api_key"), 1).text())
gui.NewModelDialog.exec = lambda self: gui.QDialog.DialogCode.Accepted
gui.NewModelDialog.answer = lambda self: ("mine", "my-deployment", "gpt-4o")
dialog._add_model(); settle()
print("ADDED", state("mine"), dict(aimodel.model_settings("azure", "mine"))["deployment"])
dialog._confirmed = lambda title, question: True
dialog.models.selectRow(row(dialog.models, "mine")); dialog._remove_model(); settle()
print("REMOVED", state("mine"))
""")
        self.assertIn("BEFORE off", out)
        self.assertIn("AFTER can be used", out)
        self.assertIn("REFUSED Not changed:", out)
        self.assertIn("BACK $AZURE_FOUNDRY_KEY", out)
        self.assertIn("ADDED can be used my-deployment", out)
        self.assertIn("REMOVED not listed", out)
        self.assertNotIn("a-key-typed-here", self.home_text("models/azure.models.ini"))

    def test_add_and_remove_a_provider(self):
        out = self.window(self.DIALOG + """
form = gui.NewProviderDialog(dialog)
form.name.setText("other-ollama"); form.api.setCurrentText("ollama")
form.endpoint.setText("http://written.invalid"); form._check()
print("REFUSED", form._problem.text(), form.result())
form.endpoint.setText("$OTHER_OLLAMA"); form._check()
print("ACCEPTED", form.result(), form.add())
dialog._fill_providers("other-ollama"); settle()
print("NEW", dialog.provider.currentText(), dialog.is_on.isChecked(), state("madeup:4b"))
dialog._confirmed = lambda title, question: True
dialog._remove_provider(); print("GONE", settle(), names(dialog.provider))
""")
        self.assertRegex(out, r"REFUSED Write the endpoint as \$NAME.* 0\n")
        self.assertIn("ACCEPTED 1 other-ollama", out)
        self.assertIn("NEW other-ollama True can be used (found on the server)", out)
        self.assertRegex(out, r"GONE other-ollama removed: .*\.removed \[(?!.*other-ollama).*\]")


if __name__ == "__main__":
    unittest.main()
