"""Offline checks of the published Python programs and the install kit's failure paths."""
import contextlib
import json
import ntpath
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import posixpath
import shlex
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cases  # definitions only; no kit case is started


class InstallLine(unittest.TestCase):
    def test_page_programs(self):
        readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
        for windows in (False, True):
            prefix = 'py -3 -I -c "' if windows else "python3 -I -c '"
            line, = [s for s in readme.splitlines() if s.startswith(prefix)]
            self.assertEqual(line[-1], prefix[-1])
            program = line[len(prefix):-1]
            full = r"C:\My Python\python.exe" if windows else "/opt/My Python/python3"
            values = [(full, True), (None, False), ("", False), ("bin/python", False)]
            if windows:
                values.extend([(r"\tools\python.exe", False), ("C:python.exe", False)])
            for value, valid in values:
                with self.subTest(windows=windows, value=value), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    marker = root / "starts.txt"
                    if os.name == "nt":
                        recorder = root / "claude.cmd"
                        recorder.write_text('@echo off\n>>"%~dp0starts.txt" echo start\n', encoding="ascii")
                    else:
                        recorder = root / "claude"
                        recorder.write_text("#!/bin/sh\necho start >> " + shlex.quote(str(marker)) + "\n", encoding="utf-8")
                        recorder.chmod(0o755)
                    with contextlib.ExitStack() as stack:
                        stack.enter_context(patch.dict(os.environ, PATH=str(root)))
                        stack.enter_context(patch.object(sys, "executable", value))
                        stack.enter_context(patch.object(sys, "_base_executable", None, create=True))
                        stack.enter_context(patch("pathlib.Path", PureWindowsPath if windows else PurePosixPath))
                        # Exercise the old page predicate with the selected platform's semantics too.
                        stack.enter_context(patch.object(os.path, "isabs", (ntpath if windows else posixpath).isabs))
                        with self.assertRaises(SystemExit) as stopped:
                            exec(program, {})
                    self.assertEqual(marker.read_text().splitlines() if marker.exists() else [], ["start"] if valid else [])
                    self.assertEqual(stopped.exception.code, 0 if valid else "Five Moves could not find where this Python is, so nothing was installed.")

    def test_missed_reload_never_releases_background(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Mock(dir=tmp)
            case.records.return_value = []
            case.canary.return_value = []
            case.check.side_effect = lambda ok, *args: ok
            app = Mock()
            app.wait_for.return_value = False
            with patch.object(cases.time, "sleep"):
                loaded = cases._load_in_open_sessions(case, {"free": (app, "one"), "held": (app, "two")})
            self.assertEqual(list(Path(tmp).glob("go-*")), [])
            self.assertFalse(loaded)
            case.check.assert_called_once()

    def test_unset_requires_readable_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = Mock(dir=tmp)
            settings = Path(tmp) / "cfg" / "settings.json"
            settings.parent.mkdir()
            for content in (None, "{", json.dumps({})):
                with self.subTest(content=content):
                    if content is not None:
                        settings.write_text(content, encoding="utf-8")
                    self.assertEqual(cases.python_saved(case, unreadable="unreadable"), None if content == "{}" else "unreadable")

    @unittest.skipIf(os.name == "nt", "I12 uses the Linux shell")
    def test_recorder_counts_a_start_with_no_arguments(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(cases, "claude_cmd", return_value=["/bin/true"]):
            calls = cases._claude_recorder(Mock(), tmp)
            cases.subprocess.run([str(Path(tmp) / "claude")], check=True)
            self.assertEqual(cases._recorded(calls), ["start"])


if __name__ == "__main__":
    unittest.main()
