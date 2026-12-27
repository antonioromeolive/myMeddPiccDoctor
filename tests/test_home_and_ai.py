# ------------------------------------------------------------------------------
# File:          test_home_and_ai.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""The home folder, its variables file, the settings and the access to the AI. Every test starts a new Python in a temp
home, with an explicit list of made-up variables: the real home and the real keys are never read. No request is sent."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET = "made-up-secret-value"
SYSTEM_VARIABLES = ("SYSTEMROOT", "PATH", "TEMP", "TMP", "COMSPEC", "PATHEXT")     # what Python needs to start


class HomeCase(unittest.TestCase):

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.variables = {"AZURE_FOUNDRY_KEY": SECRET, "AZURE_FOUNDRY_EP": "https://example.invalid/",
                          "MYMEDDPICCDOCTOR_HOME": self.home, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        for name in SYSTEM_VARIABLES:
            if os.getenv(name):
                self.variables[name] = os.getenv(name)

    def python(self, code: str, *arguments: str) -> subprocess.CompletedProcess:
        """ runs a piece of code in a new Python, as a program would start """
        result = subprocess.run([sys.executable, "-c", code, *arguments], cwd=ROOT, capture_output=True, text=True,
                                encoding="utf-8", env=self.variables, check=False)
        self.assertNotIn(SECRET, result.stdout + result.stderr)
        return result

    def start(self, code: str = "", expected: int = 0) -> str:
        """ the output of app_home.start() and of the code after it """
        done = self.python("import app_home; app_home.start()\n" + code)
        self.assertEqual(done.returncode, expected, done.stdout + done.stderr)
        result: str = done.stdout
        return result

    def home_text(self, name: str) -> str:
        result: str = Path(self.home, name).read_text(encoding="utf-8")
        return result


class HomeTest(HomeCase):

    def test_new_home_is_complete_and_second_start_changes_nothing(self):
        self.start()
        for name in ("myMeddPiccDoctor.env", "config.properties", "models/azure.models.ini", "elecar_logo.png",
                     "sources/opportunities/TEST_OPPORTUNITIES.xlsx", "sources/accountplans/TEST_ACTIONS.xlsx",
                     "reports/opportunities", "reports/accountplans", "logs"):
            self.assertTrue(os.path.exists(os.path.join(self.home, name)), name)
        Path(self.home, "config.properties").write_text(self.home_text("config.properties") + "\n# mine\n", encoding="utf-8")
        before = {}
        for path in Path(self.home).rglob("*"):
            if path.is_file() and "logs" not in path.parts:
                before[path] = path.read_bytes()
        self.start()
        for path, content in before.items():
            self.assertEqual(path.read_bytes(), content, path)

    def test_env_file_of_a_new_home(self):
        self.start()
        self.assertNotIn(SECRET, self.home_text("myMeddPiccDoctor.env"))
        self.assertNotIn("Added by", self.home_text("myMeddPiccDoctor.env"))     # the template lists every name in use

    def test_missing_given_home_stops(self):
        self.variables["MYMEDDPICCDOCTOR_HOME"] = os.path.join(self.home, "missing")
        self.start(expected=1)
        self.assertFalse(os.path.exists(os.path.join(self.home, "missing")))

    def test_home_argument_wins_over_the_variable(self):
        other = os.path.join(self.home, "other")
        done = self.python("import app_home; print(app_home.home_directory())", "--home", other)
        self.assertEqual(done.stdout.strip(), other)

    def test_paths_of_the_settings(self):
        absolute = str(ROOT / "data")
        done = self.python("import app_home, sys; print(app_home.resolve_home_path(sys.argv[1])); "
                           "print(app_home.resolve_home_path('a/b'))", absolute)
        self.assertEqual(done.stdout.splitlines(), [absolute, os.path.join(self.home, "a", "b")])


class EnvFileTest(HomeCase):

    SHOW = "import os\nfor x in 'ABCDEFX': print('VALUE', x, os.getenv('T_' + x))\n"

    def write_env(self, text: str) -> None:
        Path(self.home, "myMeddPiccDoctor.env").write_text(text, encoding="utf-8-sig")

    def test_which_value_wins(self):
        self.variables.update({"T_A": "system", "T_B": "system", "T_D": "system"})
        self.write_env("T_A=file\nT_B=\nT_C=$T_A\nT_D=$T_D\nT_E=$$x\nT_F='q'\n")
        found = [line.split()[2] for line in self.start(self.SHOW).splitlines() if line.startswith("VALUE")]
        self.assertEqual(found, ["file", "system", "file", "system", "$x", "q", "None"])

    def test_report_says_where_from_and_no_value(self):
        self.write_env("AZURE_FOUNDRY_EP=https://private.invalid/\nAZURE_FOUNDRY_KEY=\n")
        for program in ("checkOpportunities.py", "checkAccountPlan.py"):
            done = subprocess.run([sys.executable, program, "--env"], cwd=ROOT, capture_output=True, text=True,
                                  encoding="utf-8", env=self.variables, check=False)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertRegex(done.stdout, r"AZURE_FOUNDRY_EP += set \(myMeddPiccDoctor.env\)")
            self.assertRegex(done.stdout, r"AZURE_FOUNDRY_KEY += set \(system\)")
            self.assertRegex(done.stdout, r"OPENAI_API_KEY += N/A")
            self.assertNotIn(SECRET, done.stdout + done.stderr)
            self.assertNotIn("private.invalid", done.stdout + done.stderr)
            self.assertNotIn("Opportunity 1/", done.stdout)

    def test_loop_and_bad_line_show_no_value(self):
        self.write_env(f"T_X=$T_Y\nT_Y=$T_X\n{SECRET}\nMYMEDDPICCDOCTOR_HOME=elsewhere\n")
        out = self.start(self.SHOW + "print('HOME', app_home.home_directory())\n")      # start() checks SECRET is not shown
        self.assertIn("VALUE X None", out)
        self.assertIn("HOME " + self.home, out)
        self.assertIn("CFG-014", out)


class ModelTest(HomeCase):

    CREATE = ("import ai_access\ntry:\n    ai_access.create_model('opportunities', ai_access.MAIN, 100)\n"
              "except ai_access.AIConfigurationError as e:\n    print('REFUSED', e)\n")

    def test_configured_models_with_their_reasoning(self):
        out = self.start("import ai_access\n"
                         "for s in ('opportunities', 'accountplan'):\n"
                         "    for u, n in ((ai_access.MAIN, 64000), (ai_access.METRIC, 8000)):\n"
                         "        m = ai_access.create_model(s, u, n)\n"
                         "        print('MODEL', m.get_model_name(), m.get_reasoning_effort(), m.get_user_defined_response_tokens())\n")
        found = [line for line in out.splitlines() if line.startswith("MODEL")]
        self.assertEqual(found, ["MODEL gpt-6.2-sol high 64000", "MODEL gpt-6-luna low 8000"] * 2)

    def edit_config(self, old: str, new: str) -> None:
        self.start()
        text = self.home_text("config.properties")
        self.assertIn(old, text)
        Path(self.home, "config.properties").write_text(text.replace(old, new), encoding="utf-8")

    def test_old_keys_are_refused(self):
        self.edit_config("AI_MAIN_MODEL = gpt-6.2-sol", "USE_AI_MAIN_VERSION = AIModelAzure54")
        out = self.start(self.CREATE)
        self.assertIn("REFUSED", out)
        self.assertIn("USE_AI_MAIN_VERSION", out)

    def test_model_not_enabled_is_refused(self):
        self.edit_config("AI_MAIN_MODEL = gpt-6.2-sol", "AI_MAIN_MODEL = gpt-4o")
        out = self.start(self.CREATE)
        self.assertIn("REFUSED", out)
        self.assertIn("enabled = true", out)

    def test_reasoning_not_supported_is_told(self):
        self.edit_config("AI_MAIN_MODEL = gpt-6.2-sol", "AI_MAIN_MODEL = gpt-5.5")
        head, tail = self.home_text("models/azure.models.ini").split("[gpt-5.5]", 1)
        Path(self.home, "models", "azure.models.ini").write_text(head + "[gpt-5.5]" + tail.replace("= false", "= true", 1),
                                                                encoding="utf-8")
        self.assertIn("has no reasoning", self.start(self.CREATE))


FAKE_AI = '''
import json, sys, runpy
import app_home
app_home.start()
from romlib import aimodel
FAIL = sys.argv.pop(1)
with open(sys.argv.pop(1), encoding="utf-8") as sample:
    SCORECARD = sample.read()
def answer(self, messages, oai_streaming_mode=False, print_output=True, output_format=None):
    """ no request: a metric answer, or the JSON of the assessment (the main model) """
    is_main = self.get_model_name() == "gpt-6.2-sol"
    self._reset_last_call_state()
    self._last_call_prompt_tokens, self._last_call_response_tokens, self._last_call_total_tokens = 1000, 100, 1100
    self._add_call_to_totals()
    result = SCORECARD if is_main else "1) Is it clear? Yes"
    if is_main and not (output_format or {}).get("json_schema", {}).get("strict"):
        raise AssertionError("the assessment must be asked with a strict JSON schema")
    if FAIL == ("main" if is_main else "metric"):
        self._last_error_message = "made-up failure"
        result = aimodel.NO_ANSWER_STRING
    elif is_main:
        self._last_reasoning_summary = "made-up reasoning"
    return result
aimodel.AIModelAzure.get_answer_from_messages = answer
program = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(program, run_name="__main__")
'''


class ProgramTest(HomeCase):
    """ the two programs, from the Excel files to the PDF, with the AI replaced """

    def run_program(self, program: str, fail: str = "none") -> str:
        sample = "elecar_opportunity.json" if program == "checkOpportunities.py" else "elecar_account_plan.json"
        done = self.python(FAKE_AI, fail, str(ROOT / sample), program)
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-3000:])
        result: str = done.stdout
        return result

    def reports(self, folder: str, pattern: str) -> list[Path]:
        result = sorted(Path(self.home, "reports", folder).rglob(pattern))
        return result

    def test_opportunities_complete(self):
        out = self.run_program("checkOpportunities.py")
        written = self.reports("opportunities", "*TotalJson-gpt-6.2-sol.json")
        self.assertTrue(written, out[-3000:])
        self.assertEqual(len(self.reports("opportunities", "*OpportunityReport-gpt-6.2-sol.pdf")), len(written), out[-3000:])
        self.assertEqual(len(self.reports("opportunities", "*ManualMetric-*.txt")), 10 * len(written))
        kinds = []
        for line in self.reports("opportunities", "*Conversation-gpt-6.2-sol*")[0].read_text(encoding="utf-8").splitlines():
            message = json.loads(line)
            kinds.append((message.get("role"), message.get("msg_type")))
        self.assertIn(("internal", "internal"), kinds)
        self.assertIn(("assistant", "reasoning"), kinds)
        again = self.run_program("checkOpportunities.py")      # reads what the first run saved
        self.assertIn("(all runs - includes estimates from prior runs)", again)

    def test_failed_metric_is_not_saved(self):
        out = self.run_program("checkOpportunities.py", "metric")
        self.assertIn("made-up failure", out)
        self.assertEqual(self.reports("opportunities", "*ManualMetric-*.txt"), [])
        self.assertEqual(self.reports("opportunities", "*TotalJson-gpt*.json"), [])
        self.assertIn("made-up failure", self.home_text("reports/opportunities/OpportunitiesWithAIERRORS.csv"))

    def test_failed_assessment_keeps_the_metrics(self):
        self.run_program("checkOpportunities.py", "main")
        self.assertTrue(self.reports("opportunities", "*ManualMetric-*.txt"))
        self.assertEqual(self.reports("opportunities", "*TotalJson-gpt*.json"), [])

    def test_account_plans_complete(self):
        out = self.run_program("checkAccountPlan.py")
        written = self.reports("accountplans", "*TotalJson-gpt-6.2-sol.json")
        self.assertTrue(written, out[-3000:])
        self.assertEqual(len(self.reports("accountplans", "*AccountPlanReport-gpt-6.2-sol.pdf")), len(written), out[-3000:])
        self.assertTrue(Path(self.home, "reports", "accountplans", "AccountPlanParsedList.csv").is_file())

    def test_failed_account_metric(self):
        self.run_program("checkAccountPlan.py", "metric")
        self.assertEqual(self.reports("accountplans", "*TotalJson-gpt*.json"), [])
        self.assertIn("made-up failure", self.home_text("reports/accountplans/AccountPlanWithAIERRORS.csv"))


if __name__ == "__main__":
    unittest.main()
