# ------------------------------------------------------------------------------
# File:          test_vscode_deploy.py
# Project:       myMeddPiccDoctor
# Author:        Antonio Romeo
# Version:       2.0.17
# Last modified: 2026-12-27
# Copyright (c) 2024-2026 Antonio Romeo
# License:       MIT - see LICENSE in the project root
# SPDX-License-Identifier: MIT
# ------------------------------------------------------------------------------
"""vscode_deploy.py: the install through <name>.previous, the zip of the version replaced, what stays behind. Temp folders
only, the two variables of the deploy always set here by the test."""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import vscode_deploy as vd

NAME = "myProject"
REST = "-label-windows-x64.zip"


class TestDeploy(unittest.TestCase):

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.dist = os.path.join(self.folder, "dist")
        self.zips = os.path.join(self.folder, "zips")
        self.install = os.path.join(self.folder, "install")
        os.makedirs(self.dist)
        self.enterContext(mock.patch.dict(os.environ, {vd.ZIP_DIR_ENV_VAR: self.zips, vd.INSTALL_DIR_ENV_VAR: self.install}))
        self.project_zips = os.path.join(self.zips, NAME)
        self.target = os.path.join(self.install, NAME)
        self.previous = self.target + vd.PREVIOUS_SUFFIX

    def build(self, version: str, *, internal: bool = True) -> str:
        """ a zip like the ones of build_dist: one top folder, the version file in _internal (or at the top) """
        source = os.path.join(self.folder, "build-" + version)
        version_folder = os.path.join(source, NAME, "_internal") if internal else os.path.join(source, NAME)
        os.makedirs(version_folder, exist_ok=True)
        with open(os.path.join(version_folder, vd.VERSION_FILE), "w", encoding="utf-8") as file:
            file.write(f"version={version}\ndate=2026-11-07\n")
        made = shutil.make_archive(os.path.join(self.dist, f"{NAME}-{version}{REST[:-4]}"), "zip", source, NAME)
        return made

    def deploy(self, archive: str) -> str:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            vd.deploy(archive)
        result: str = output.getvalue()
        return result

    def names(self, folder: str) -> list:
        result: list = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        return result

    def zip_of(self, version: str) -> str:
        result: str = f"{NAME}-{version}{REST}"
        return result

    def lose_zip(self, version: str) -> None:
        os.remove(os.path.join(self.project_zips, self.zip_of(version)))

    def test_first_build_has_nothing_to_keep(self):
        self.deploy(self.build("1.0.1"))
        self.assertEqual("1.0.1", vd.installed_version(self.target))
        self.assertEqual([self.zip_of("1.0.1")], self.names(self.project_zips))
        self.assertEqual([NAME], self.names(self.install))

    def test_the_zip_is_there_so_nothing_is_made_and_the_previous_folder_goes(self):
        self.deploy(self.build("1.0.1"))
        before = os.path.getmtime(os.path.join(self.project_zips, self.zip_of("1.0.1")))
        output = self.deploy(self.build("1.0.2"))
        self.assertEqual("1.0.2", vd.installed_version(self.target))
        self.assertEqual([self.zip_of("1.0.1"), self.zip_of("1.0.2")], self.names(self.project_zips))
        self.assertEqual(before, os.path.getmtime(os.path.join(self.project_zips, self.zip_of("1.0.1"))))
        self.assertEqual(1, output.count("Copied to"), "only the new zip")
        self.assertEqual([NAME], self.names(self.install))

    def test_no_zip_of_that_version_makes_one_named_like_the_new_one(self):
        self.deploy(self.build("1.0.1"))
        self.lose_zip("1.0.1")
        self.deploy(self.build("1.0.2"))
        self.assertEqual([self.zip_of("1.0.1"), self.zip_of("1.0.2")], self.names(self.project_zips))
        with zipfile.ZipFile(os.path.join(self.project_zips, self.zip_of("1.0.1"))) as zipped:
            path = f"{NAME}/_internal/{vd.VERSION_FILE}"
            self.assertIn(path, zipped.namelist(), "top folder = the name of the project, not .previous")
            self.assertIn("version=1.0.1", zipped.read(path).decode("utf-8"))
        self.assertEqual([NAME], self.names(self.install))

    def test_the_zip_made_can_be_installed_again(self):
        self.deploy(self.build("1.0.1"))
        self.lose_zip("1.0.1")
        self.deploy(self.build("1.0.2"))
        self.deploy(os.path.join(self.project_zips, self.zip_of("1.0.1")))
        self.assertEqual("1.0.1", vd.installed_version(self.target))
        self.assertTrue(os.path.isfile(os.path.join(self.project_zips, self.zip_of("1.0.1"))))

    def test_a_version_file_at_the_top_is_read_too(self):
        self.deploy(self.build("1.0.1", internal=False))
        self.lose_zip("1.0.1")
        self.deploy(self.build("1.0.2", internal=False))
        self.assertIn(self.zip_of("1.0.1"), self.names(self.project_zips))

    def test_a_version_that_only_starts_the_same_is_not_mistaken(self):
        self.deploy(self.build("1.0.1"))
        self.lose_zip("1.0.1")
        shutil.copyfile(self.build("1.0.10"), os.path.join(self.project_zips, self.zip_of("1.0.10")))
        self.deploy(self.build("1.0.2"))
        self.assertIn(self.zip_of("1.0.1"), self.names(self.project_zips))

    def test_a_zip_with_only_the_version_counts(self):
        self.deploy(self.build("1.0.1"))
        os.replace(os.path.join(self.project_zips, self.zip_of("1.0.1")), os.path.join(self.project_zips, f"{NAME}-1.0.1.zip"))
        self.deploy(self.build("1.0.2"))
        self.assertEqual([f"{NAME}-1.0.1.zip", self.zip_of("1.0.2")], self.names(self.project_zips))

    def test_a_zip_of_a_dev_build_is_not_the_zip_of_the_version(self):
        """ its name starts like 1.0.1-*.zip: without looking inside, 1.0.1 would be taken as kept, and lost """
        self.deploy(self.build("1.0.1"))
        self.lose_zip("1.0.1")
        shutil.copyfile(self.build("1.0.1-dev"), os.path.join(self.project_zips, self.zip_of("1.0.1-dev")))
        self.deploy(self.build("1.0.2"))
        self.assertIn(self.zip_of("1.0.1"), self.names(self.project_zips))

    def test_a_zip_that_cannot_be_read_is_no_copy_of_the_version(self):
        self.deploy(self.build("1.0.1"))
        with open(os.path.join(self.project_zips, self.zip_of("1.0.1")), "wb") as broken:
            broken.write(b"not a zip")
        self.deploy(self.build("1.0.2"))
        self.assertTrue(zipfile.is_zipfile(os.path.join(self.project_zips, self.zip_of("1.0.1"))))

    def test_a_folder_without_a_version_is_kept_with_a_date(self):
        os.makedirs(self.target)
        with open(os.path.join(self.target, "a.txt"), "w", encoding="utf-8") as file:
            file.write("x")
        self.deploy(self.build("1.0.1"))
        made = [name for name in self.names(self.project_zips) if name != self.zip_of("1.0.1")]
        self.assertEqual(1, len(made))
        self.assertRegex(made[0], NAME + r"-\d{8}-\d{4}" + REST)

    def test_a_leftover_with_no_file_is_only_deleted(self):
        self.deploy(self.build("1.0.1"))
        os.makedirs(os.path.join(self.previous, "_internal"))
        self.deploy(self.build("1.0.2"))
        self.assertEqual([self.zip_of("1.0.1"), self.zip_of("1.0.2")], self.names(self.project_zips))
        self.assertEqual([NAME], self.names(self.install))

    def test_a_build_of_the_same_version_finds_its_own_zip(self):
        archive = self.build("1.0.1")
        self.deploy(archive)
        self.deploy(archive)
        self.assertEqual([self.zip_of("1.0.1")], self.names(self.project_zips))
        self.assertEqual([NAME], self.names(self.install))

    def test_when_the_zip_cannot_be_made_the_new_version_is_in_and_the_previous_folder_stays(self):
        self.deploy(self.build("1.0.1"))
        self.lose_zip("1.0.1")
        archive = self.build("1.0.2")
        with mock.patch("vscode_deploy.zipfile.ZipFile.write", side_effect=OSError("made up")):
            output = self.deploy(archive)
        self.assertIn("NOT made", output)
        self.assertIn("stays", output)
        self.assertEqual("1.0.2", vd.installed_version(self.target))
        self.assertEqual("1.0.1", vd.installed_version(self.previous), "the only copy is not deleted")

    def test_the_next_build_zips_the_version_left_and_goes_on(self):
        self.deploy(self.build("1.0.1"))
        self.lose_zip("1.0.1")
        archive = self.build("1.0.2")
        with mock.patch("vscode_deploy.zipfile.ZipFile.write", side_effect=OSError("made up")):
            self.deploy(archive)
        self.deploy(self.build("1.0.3"))
        self.assertEqual("1.0.3", vd.installed_version(self.target))
        self.assertEqual([self.zip_of("1.0.1"), self.zip_of("1.0.2"), self.zip_of("1.0.3")], self.names(self.project_zips))
        self.assertEqual([NAME], self.names(self.install))

    def test_a_failed_unpacking_puts_the_version_back_and_makes_no_zip(self):
        self.deploy(self.build("1.0.1"))
        self.lose_zip("1.0.1")
        archive = self.build("1.0.2")
        with mock.patch("vscode_deploy.zipfile.ZipFile.extractall", side_effect=OSError("made up")):
            output = self.deploy(archive)
        self.assertIn("NOT installed", output)
        self.assertEqual("1.0.1", vd.installed_version(self.target))
        self.assertEqual([NAME], self.names(self.install))
        self.assertEqual([self.zip_of("1.0.2")], self.names(self.project_zips))

    def test_a_folder_that_cannot_be_deleted_is_renamed_and_never_touched_again(self):
        self.deploy(self.build("1.0.1"))
        archive = self.build("1.0.2")
        with mock.patch("vscode_deploy.shutil.rmtree"):
            output = self.deploy(archive)
        marked = f"{NAME}.previous.1.0.1.TODELETE"
        self.assertIn(marked, output)
        self.assertEqual([NAME, marked], self.names(self.install))
        self.deploy(self.build("1.0.3"))
        self.assertEqual("1.0.3", vd.installed_version(self.target), "the name .previous was free")
        self.assertEqual([NAME, marked], self.names(self.install))

    def test_each_folder_marked_has_a_name_of_its_own(self):
        self.deploy(self.build("1.0.1"))
        archive2 = self.build("1.0.2")
        archive3 = self.build("1.0.3")
        with mock.patch("vscode_deploy.shutil.rmtree"):
            self.deploy(archive2)
            self.deploy(archive3)
        self.assertEqual([NAME, f"{NAME}.previous.1.0.1.TODELETE", f"{NAME}.previous.1.0.2.TODELETE"], self.names(self.install))
        self.assertEqual("1.0.3", vd.installed_version(self.target))

    def test_the_only_copy_of_a_version_is_never_marked(self):
        self.deploy(self.build("1.0.1"))
        self.lose_zip("1.0.1")
        archive = self.build("1.0.2")
        with mock.patch("vscode_deploy.zipfile.ZipFile.write", side_effect=OSError("made up")), mock.patch("vscode_deploy.shutil.rmtree"):
            self.deploy(archive)
        self.assertEqual([NAME, NAME + vd.PREVIOUS_SUFFIX], self.names(self.install))
        self.assertEqual("1.0.1", vd.installed_version(self.previous))

    def test_when_it_can_be_neither_deleted_nor_renamed_it_stays_and_nothing_is_installed(self):
        self.deploy(self.build("1.0.1"))
        os.makedirs(self.previous)
        archive = self.build("1.0.2")
        with mock.patch("vscode_deploy.shutil.rmtree"), mock.patch("vscode_deploy.os.rename", side_effect=OSError("made up")):
            output = self.deploy(archive)
        self.assertIn("stays", output)
        self.assertIn("in the way", output)
        self.assertEqual("1.0.1", vd.installed_version(self.target))
        self.assertEqual([NAME, NAME + vd.PREVIOUS_SUFFIX], self.names(self.install))

    def test_other_folders_of_the_install_folder_are_never_touched(self):
        for name in (f"{NAME}.previous2", f"{NAME}Other.previous", f"{NAME}.notes"):
            os.makedirs(os.path.join(self.install, name))
        self.deploy(self.build("1.0.1"))
        self.deploy(self.build("1.0.2"))
        self.assertEqual([NAME, f"{NAME}.notes", f"{NAME}.previous2", f"{NAME}Other.previous"], self.names(self.install))

    def test_without_the_zip_folder_the_replaced_version_stays_until_the_next_build(self):
        self.deploy(self.build("1.0.1"))
        del os.environ[vd.ZIP_DIR_ENV_VAR]
        output = self.deploy(self.build("1.0.2"))
        self.assertEqual("1.0.2", vd.installed_version(self.target))
        self.assertEqual("1.0.1", vd.installed_version(self.previous))
        self.assertIn(vd.PREVIOUS_SUFFIX, output)
        self.deploy(self.build("1.0.3"))
        self.assertEqual("1.0.2", vd.installed_version(self.previous))

    def test_without_the_install_folder_only_the_zip_is_copied(self):
        self.deploy(self.build("1.0.1"))
        del os.environ[vd.INSTALL_DIR_ENV_VAR]
        self.deploy(self.build("1.0.2"))
        self.assertEqual("1.0.1", vd.installed_version(self.target))
        self.assertEqual([self.zip_of("1.0.1"), self.zip_of("1.0.2")], self.names(self.project_zips))


if __name__ == "__main__":
    unittest.main()
