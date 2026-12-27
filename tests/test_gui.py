# ------------------------------------------------------------------------------
# File:          test_gui.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""The window and the check of the Excel files, in a temp home, without a screen and with the AI replaced (see
test_home_and_ai.py)."""
import re
import unittest
from pathlib import Path

from test_home_and_ai import FAKE_AI, ROOT, HomeCase

DIST_FILES = ROOT / "dist_files"

# setting of the file -> the function that reads it
READERS = {"OPPORTUNITIES_EXCEL_FILE": "parse_opportunities", "OPPORTUNITIES_CLOSE_PLANS": "parse_close_plans",
           "SOURCE_OPPORTUNITY_ACCOUNTS": "parse_opportunity_to_account",
           "SOURCE_STRATEGIC_PRIORITIES": "parse_strategic_priorities", "SOURCE_ACTIONS": "parse_actions",
           "SOURCE_INITIATIVES": "parse_initiatives", "SOURCE_PARTNERS": "parse_partners",
           "SOURCE_RELATIONSHIP_MAP": "parse_relationship_map", "SOURCE_USE_CASES": "parse_use_cases"}


class FilesTest(HomeCase):

    def test_columns_are_the_ones_the_programs_read(self):
        out = self.start("""
import source_files
for analysis in source_files.ANALYSES:
    for source in analysis.files:
        print("COLUMNS", analysis.program, source.setting, "|".join(sorted(source.columns)), sep=";")
""")
        found = re.findall(r"(?m)^COLUMNS;(.*?);(.*?);(.*)$", out)
        self.assertEqual({setting for _, setting, _ in found}, set(READERS))
        for program, setting, columns in found:
            code = (ROOT / f"{program}.py").read_text(encoding="utf-8")
            body = re.search(rf"(?ms)^def {READERS[setting]}\(.*?(?=^def |^####)", code).group(0)
            read = set()
            for line in body.splitlines():
                if not line.strip().startswith("#"):
                    read.update(re.findall(r"""header_map\[["\']([^"\']+)""", line))
            self.assertEqual(set(columns.split("|")), read, setting)

    def test_check_file(self):
        out = self.start("""
import os, pandas as pd, source_files as s
opportunities, close_plans = s.OPPORTUNITIES.files[0], s.OPPORTUNITIES.files[1]
folder = os.path.join(app_home.home_directory(), "sources", "opportunities")
good = os.path.join(folder, "TEST_OPPORTUNITIES.xlsx")
table = pd.read_excel(good)
def saved(name, data):
    path = os.path.join(folder, name)
    data.to_excel(path, index=False)
    return path
renamed = saved("renamed.xlsx", table.rename(columns={"Code": "My code", "StageName": " StageName "}))
empty = saved("empty.xlsx", table.iloc[0:0])
damaged = os.path.join(folder, "damaged.xlsx")
with open(damaged, "w") as f: f.write("not Excel")
print("GOOD", s.check_file(good, opportunities, True, {}))
print("MISSING", s.check_file(renamed, opportunities, True, {}))
print("MAPPED", s.check_file(renamed, opportunities, True, {"Code": "My code"}))
print("SPACES", s.check_file(renamed, opportunities, False, {"Code": "My code"}))
print("EMPTY", s.check_file(empty, opportunities, True, {}))
print("OTHER", s.check_file(good, close_plans, True, {}))
print("DAMAGED", s.check_file(damaged, opportunities, True, {}))
print("NONE", s.check_file(os.path.join(folder, "none.xlsx"), opportunities, True, {}), s.check_file("", opportunities, True, {}))
""")
        self.assertIn("GOOD ('', 10)", out)
        self.assertIn("MISSING ('Missing columns: Code', 10)", out)
        self.assertIn("MAPPED ('', 10)", out)
        self.assertIn("SPACES ('Missing columns: StageName', 10)", out)
        self.assertIn("EMPTY ('The file has no rows', 0)", out)
        self.assertIn("OTHER ('Missing columns: ID - 18 Digit", out)
        self.assertIn("DAMAGED ('Not readable as Excel", out)
        self.assertIn("NONE ('File not found', 0) ('Choose a file', 0)", out)

    def test_run_settings(self):
        self.start()
        config = Path(self.home, "config.properties")
        text = config.read_text(encoding="utf-8") + "\nWhy_Us_c__c = Perché_Noi\n"      # the last section: [header_mapping]
        config.write_text(text, encoding="utf-8")
        out = self.start("""
import os, source_files as s
import rom_const as rc
run = os.path.join(app_home.home_directory(), "run.properties")
chosen = os.path.join(app_home.home_directory(), "50% è", "a b.xlsx")
s.write_run_settings(app_home.config_file(), run, s.OPPORTUNITIES, {"OPPORTUNITIES_EXCEL_FILE": chosen})
rc.reload_config(run)
print("SAME", rc.OPPORTUNITIES_EXCEL_FILE == chosen, rc.OPPORTUNITIES_CLOSE_PLANS, rc.HEADER_MAPPING, rc.ai_settings("opportunities", "AI_MAIN"))
""")
        self.assertIn("SAME True TEST_CLOSE_PLANS.xlsx {'Why_Us_c__c': 'Perché_Noi'} ('azure', 'gpt-6.2-sol', 'high')", out)
        self.assertEqual(config.read_text(encoding="utf-8"), text)


# the window, driven by a script: wait(condition) lets it work until the condition is true
WINDOW = """
import os, sys, time
from PySide6.QtWidgets import QApplication
import myMeddPiccDoctor as doctor
FAKE_AI, ROOT = sys.argv[1], sys.argv[2]
def fake_command(program):
    sample = "elecar_opportunity.json" if program == "checkOpportunities" else "elecar_account_plan.json"
    return sys.executable, ["-c", FAKE_AI, "none", os.path.join(ROOT, sample), os.path.join(ROOT, program + ".py")]
doctor.program_command = fake_command
app = QApplication([])
window = doctor.DoctorWindow()
def wait(condition, seconds=90):
    end = time.monotonic() + seconds
    while not condition():
        app.processEvents()
        time.sleep(0.005)
        if time.monotonic() > end:
            raise TimeoutError(window._state.text() + window._log.toPlainText()[-3000:])
def ready():
    return window._state.text() != "Checking the files…"
def ended():
    return window._start_button.isEnabled() and ready()
def run():
    window._start()
    wait(ended)
    print("STATE", window._state.text())
wait(ready)
print("STATE", window._state.text())
"""


class WindowTest(HomeCase):

    def window(self, code: str) -> str:
        """ the output of the window and of the code that uses it """
        self.variables.update({"QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(ROOT)})
        done = self.python("import app_home; app_home.start()\n" + WINDOW + code, FAKE_AI, str(ROOT))
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-3000:])
        result: str = done.stdout
        return result

    def test_about_shows_no_value(self):
        out = self.window("""
text = doctor.about_text()
print("ABOUT", "AZURE_FOUNDRY_KEY" in text, "set (system)" in text)
print("VALUES", os.environ["AZURE_FOUNDRY_KEY"] in text or os.environ["AZURE_FOUNDRY_EP"] in text)
window.close()
""")
        self.assertIn("ABOUT True True", out)
        self.assertIn("VALUES False", out)

    def test_log_shows_its_last_lines(self):
        """ lines longer than the window too: the length of the log changes after they are written """
        out = self.window("""
bar = window._log.verticalScrollBar()
window.show()
def settle():
    end = time.monotonic() + 0.03
    while time.monotonic() < end:
        app.processEvents()
steps = []
for i in range(40):
    window._add_output("word " * (200 if i % 4 == 0 else 5) + "\\n" + "short\\n" * (i % 9))
    settle()
    steps.append(bar.value() == bar.maximum())
print("END", all(steps), bar.maximum() > 50)
bar.setValue(bar.maximum() // 2)        # as Qt does while it counts the rows
window._add_output("more\\n" * 5)
settle()
print("MOVED BY QT", bar.value() == bar.maximum())
bar.triggerAction(bar.SliderAction.SliderToMinimum)
window._add_output("more\\n" * 5)
settle()
print("ABOVE", bar.value())
bar.triggerAction(bar.SliderAction.SliderToMaximum)
window._add_output("more\\n" * 5)
settle()
print("BACK", bar.value() == bar.maximum())
window.close()
""")
        self.assertIn("END True True", out)
        self.assertIn("MOVED BY QT True", out)
        self.assertIn("ABOVE 0", out)
        self.assertIn("BACK True", out)

    def test_opportunities_with_other_files(self):
        out = self.window("""
import shutil
before = open(app_home.config_file(), encoding="utf-8").read()
home = app_home.home_directory()
other = os.path.join(home, "my export.xlsx")
shutil.move(window._path_fields["OPPORTUNITIES_EXCEL_FILE"].text(), other)
run()
window._path_fields["OPPORTUNITIES_EXCEL_FILE"].setText('"' + other + '"')
window._path_edited("OPPORTUNITIES_EXCEL_FILE")
window._report_field.setText(os.path.join(home, "my reports"))
run()
run()
print("LOG", "That's all folks!" in window._log.toPlainText(), "\x1b" in window._log.toPlainText())
print("CONFIG", open(app_home.config_file(), encoding="utf-8").read() == before, os.path.exists(window._stop_file))
again = doctor.DoctorWindow()
print("REMEMBERED", again._path_fields["OPPORTUNITIES_EXCEL_FILE"].text() == other, again._report_field.text() == os.path.join(home, "my reports"))
again.close()
window._restore_defaults()
print("DEFAULT", window._path_fields["OPPORTUNITIES_EXCEL_FILE"].text() != other)
window.close()
""")
        self.assertIn("STATE The files are ready.", out)
        self.assertIn("STATE 1 of 3 files cannot be used", out)
        done = re.search(r"STATE Finished: (\d+) analysed, 0 already done, (\d+) with no data\. Cost: about USD [\d.]+\.\n", out)
        self.assertIsNotNone(done, out[-3000:])
        self.assertEqual(int(done.group(1)) + int(done.group(2)), 10)
        self.assertIn("STATE Finished: 0 analysed, 10 already done", out)
        self.assertEqual(len(list(Path(self.home, "my reports").rglob("*.pdf"))), int(done.group(1)))
        self.assertIn("LOG True False", out)
        self.assertIn("CONFIG True False", out)
        self.assertIn("REMEMBERED True True", out)
        self.assertIn("DEFAULT True", out)

    def test_account_plans(self):
        out = self.window("""
window._choose_analysis(window._sources.ACCOUNT_PLANS)
wait(ready)
print("FILES", len(window._path_fields))
run()
window.close()
""")
        self.assertIn("FILES 6", out)
        self.assertRegex(out, r"STATE Finished: [1-9]\d* analysed, 0 already done")

    def test_stop_then_stop_now(self):
        out = self.window("""
window._start()
wait(lambda: window._state.text().startswith("1 of 10"))
window._stop()
print("BUTTON", window._stop_button.text())
wait(ended)
print("STATE", window._state.text())
window._start()
wait(lambda: " of 10: " in window._state.text())
window._stop()
window._stop()
wait(ended)
print("STATE", window._state.text(), os.path.exists(window._stop_file))
window.close()
""")
        self.assertIn("BUTTON S&top now", out)
        self.assertRegex(out, r"STATE Stopped: [1-3] analysed")
        self.assertRegex(out, r"STATE Stopped at once: .* False")

    def test_program_that_fails(self):
        self.start()
        config = Path(self.home, "config.properties")
        config.write_text(config.read_text(encoding="utf-8").replace("AI_MAIN_MODEL = gpt-6.2-sol", "AI_MAIN_MODEL = none"),
                          encoding="utf-8")
        out = self.window("""
run()
doctor.program_command = lambda program: (os.path.join(ROOT, "missing.exe"), [])
run()
window.close()
""")
        self.assertIn("STATE The program ended with an error (code 1)", out)
        self.assertIn("STATE The program did not start", out)


class DistributionTest(unittest.TestCase):
    """ the files shipped beside the programs (dist_files) """

    def test_files_open_in_notepad_and_windows_powershell(self):
        """ ASCII: Windows PowerShell 5.1 reads a script without a BOM in the ANSI code page """
        for path in DIST_FILES.iterdir():
            self.assertTrue(path.read_bytes().isascii(), path.name)

    def test_shortcut_scripts_run_the_one_in_internal(self):
        self.assertIn('("dist_files/shortcuts.ps1", ".")', (ROOT / "myMeddPiccDoctor.spec").read_text(encoding="utf-8"))
        for name, action in (("Create shortcuts.cmd", "Create"), ("Remove shortcuts.cmd", "Remove")):
            script = (DIST_FILES / name).read_text(encoding="ascii")
            self.assertIn('"%~dp0_internal\\shortcuts.ps1" -Action ' + action, script, name)


if __name__ == "__main__":
    unittest.main()
