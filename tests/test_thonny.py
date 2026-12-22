"""Thonny and workspace tests never launch an external program."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from laptop import xrp_thonny as tools


class ProgrammingTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.examples = self.home / "examples"
        self.examples.mkdir()
        self.workspace = self.home / "Student Programs"
        self.program = self.home / "a program.py"
        self.program.write_text("raise Exception('must never run')")
        self.exe = self.home / "Programs" / "Thonny" / "thonny.exe"
        self.bundle = self.home / "My Apps" / "Thonny.app"
        self.mac = self.bundle / "Contents" / "MacOS" / "thonny"
        for path in (self.mac, self.exe):
            path.parent.mkdir(parents=True)
            path.touch(mode=0o755)

    def test_windows_discovery(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": str(self.home)}):
            self.assertEqual(tools.discover(self.home / "missing", "win32"), self.exe)

    def test_mac_and_configured_location(self):
        self.assertEqual(tools.discover(self.bundle, "darwin"), self.mac)
        self.assertEqual(tools.discover(self.exe, "win32"), self.exe)

    def test_path_lookup(self):
        with patch.dict(os.environ, {"PATH": str(self.exe.parent)}, clear=True):
            self.assertEqual(tools.discover(platform="win32"), self.exe)
        with patch.dict(os.environ, {"PATH": ""}, clear=True):
            self.assertIsNone(tools.discover(platform="win32"))

    @patch("subprocess.Popen")
    def test_paths_and_arguments(self, spawn):
        before = self.program.read_bytes()
        for system, location, command in [("win32", self.exe, self.exe),
                                          ("darwin", self.bundle, self.mac)]:
            tools.launch(location, platform=system)
            spawn.assert_called_with([str(command)])
            tools.launch(location, self.program, system)
            spawn.assert_called_with([str(command), str(self.program.resolve())])
        self.assertEqual(self.program.read_bytes(), before)

    @patch("subprocess.Popen")
    def test_invalid_locations(self, spawn):
        for path in [self.program, self.home / "thonny.exe", self.examples]:
            with self.assertRaises(ValueError):
                tools.launch(path, platform="win32")
        for path in [self.home / "missing.py", self.exe, tools.EXAMPLES / "one_meter.py"]:
            with self.assertRaises(ValueError):
                tools.launch(self.exe, path, "win32")
        spawn.assert_not_called()

    @patch("subprocess.Popen", side_effect=OSError("launch failed"))
    def test_os_launch_error(self, spawn):
        with self.assertRaisesRegex(OSError, "launch failed"):
            tools.launch(self.exe, platform="win32")

    def test_settings(self):
        path = self.home / "config" / "settings.json"
        self.assertEqual(tools.load_settings(path), {})
        prefs = dict(folder=self.workspace, thonny=self.bundle)
        tools.save_settings(prefs, path)
        self.assertEqual(tools.load_settings(path), prefs)
        for bad in ["not json", "[]", '{"folder": 23}']:
            path.write_text(bad)
            self.assertEqual(tools.load_settings(path), {})

    def test_discovery(self):
        self.assertEqual(tools.discover_examples(self.home / "absent"), [])
        (self.examples / "a_demo.py").write_text(
            '"""Test program\nCategory: Sensors"""\nraise RuntimeError()')
        (self.examples / "b.py").write_text("pass")
        (self.examples / "c.py").write_text("invalid syntax !")
        (self.examples / "ignored.txt").touch()
        a, b, c = tools.discover_examples(self.examples)
        self.assertEqual((a.title, a.description, a.category), ("A Demo", "Test program", "Sensors"))
        self.assertEqual((b.description, c.category), ("", ""))

    def test_real_examples_and_support(self):
        trials = [item for item in tools.discover_examples()
                  if item.path.name.startswith(("06_", "07_", "08_"))]
        self.assertEqual(len(trials), 3)
        for item in trials:
            self.assertEqual(item.helpers, (tools.EXAMPLES / "one_meter.py",))
            saved = tools.create_copy(item, self.workspace, item.path.name)
            self.assertEqual(saved.read_bytes(), item.path.read_bytes())
        helper = self.workspace / "one_meter.py"
        self.assertEqual(helper.read_bytes(), trials[0].helpers[0].read_bytes())
        helper.write_text("my version")
        with self.assertRaises(FileExistsError):
            tools.create_copy(trials[0], self.workspace, "new")
        self.assertEqual(helper.read_text(), "my version")
        self.assertFalse((self.workspace / "new.py").exists())

    def test_copy_protection(self):
        original = self.examples / "original.py"
        original.write_text("pass")
        item, = tools.discover_examples(self.examples)
        for name in ["../unsafe.py", "a.txt", "", "a/b.py", "C:bad.py"]:
            with self.assertRaises(ValueError):
                tools.create_copy(item, self.workspace, name)
        for folder in [self.examples, self.examples / "inside"]:
            with self.assertRaises(ValueError):
                tools.create_copy(item, folder, "mine", self.examples)
        saved = tools.create_copy(item, self.workspace, "my example")
        self.assertEqual(saved.name, "my example.py")
        saved.write_text("personal edits")
        with self.assertRaises(FileExistsError):
            tools.create_copy(item, self.workspace, saved.name)
        self.assertEqual(saved.read_text(), "personal edits")
        self.assertEqual(original.read_text(), "pass")

    def test_incomplete_example_folder(self):
        (self.examples / "trial.py").write_text("from one_meter import run_experiment")
        item, = tools.discover_examples(self.examples)
        with self.assertRaisesRegex(ValueError, "one_meter.py"):
            tools.create_copy(item, self.workspace, "trial")
        self.assertFalse((self.workspace / "trial.py").exists())

    def test_focus_cleared_before_launch_failure(self):
        from unittest.mock import Mock
        with patch.dict("sys.modules", xrp_thonny=tools):
            from laptop.xrp_programming import ProgrammingTools
        with patch.object(tools, "load_settings", return_value={}):
            clear = Mock()
            ui = ProgrammingTools.__new__(ProgrammingTools)
            ui.clear_keys = clear
            ui.settings = {}
            ui.root = Mock()

        def fail(path, program):
            clear.assert_called_once()
            raise OSError("access denied")

        with patch.object(tools, "discover", return_value=self.exe), patch.object(tools, "launch", fail):
            with self.assertRaisesRegex(ValueError, "Configure Thonny"):
                ui.open_thonny()
