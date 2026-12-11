"""Independent kit invocations can use the same case name under one scratch parent."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ScratchTest(unittest.TestCase):
    def test_second_invocation_preserves_first_case(self):
        script = Path(__file__).resolve()
        with tempfile.TemporaryDirectory() as parent:
            env = {**os.environ, "FM_SCRATCH": parent}
            folders = []
            for mark in ("first", "second"):
                output = subprocess.check_output([sys.executable, "-I", "-B", str(script), "--case", mark],
                                                 env=env, text=True, timeout=15)
                folders.append(Path(output.strip()))
            self.assertNotEqual(*folders)
            self.assertEqual([(folder / "mark").read_text() for folder in folders], ["first", "second"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--case"]:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from harness import Case
        folder = Path(Case("same_case").dir)
        (folder / "mark").write_text(sys.argv[2], encoding="utf-8")
        print(folder)
    else:
        unittest.main()
