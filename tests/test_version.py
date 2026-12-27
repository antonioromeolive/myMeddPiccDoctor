# ------------------------------------------------------------------------------
# File:          test_version.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""The version: version.txt, written by .githooks/pre-commit, is its only source."""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app_home
import build_dist


class VersionTest(unittest.TestCase):

    def dist_version(self, label: str) -> str:
        """ the version in the name of the zip, with this label (git tag) in version.txt """
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "version.txt")
            Path(path).write_text(f"version=2.0.46\ndate=2026-12-27 10:00:00\nlabel={label}\n", encoding="utf-8")
            with mock.patch.object(build_dist, "VERSION_FILE", path):
                result: str = build_dist.dist_version()
        return result

    def test_name_of_the_zip(self):
        for label, expected in (("", "2.0.46"), ("v2.0.31", "2.0.46"), ("v2.0.31_using_ini", "2.0.46-using_ini"),
                                ("stable-pre-jsonschema", "2.0.46"), ("version-two", "2.0.46")):
            self.assertEqual(self.dist_version(label), expected, label)

    def test_programs_read_version_txt(self):
        written = re.search(r"(?m)^version=(\d+\.\d+\.\d+)$", (ROOT / "version.txt").read_text(encoding="utf-8"))
        self.assertEqual(app_home.program_version(), written.group(1))
        for name in ("checkOpportunities.py", "checkAccountPlan.py"):
            self.assertIn("PROGRAM_VERSION = app_home.program_version()", (ROOT / name).read_text(encoding="utf-8"), name)

    def test_every_file_has_the_header_the_hook_writes(self):
        for path in list(ROOT.glob("*.py")) + list((ROOT / "tests").glob("*.py")):
            header = path.read_text(encoding="utf-8")[:900].split("# SPDX-License-Identifier:")
            self.assertEqual(len(header), 2, path.name)
            for field in (rf"# File: +{re.escape(path.name)}", r"# Version: +\d+\.\d+\.\d+", r"# Last modified: +\d{4}-\d\d-\d\d"):
                self.assertRegex(header[0], field, path.name)


if __name__ == "__main__":
    unittest.main()
