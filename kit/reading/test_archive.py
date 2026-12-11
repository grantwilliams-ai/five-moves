"""Offline checks of Archive copies and their library."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_reading import reference_fm


class ArchiveTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "this test needs the node program, which was not found on this system")
    def test_receipt_arrives_after_first_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            subprocess.run(["node", "--experimental-transform-types", str(Path(__file__).with_name("archive_status.mjs")),
                            sys.executable, root], check=True, timeout=45)

    def test_library_receipt_against_session_state(self):
        fm = reference_fm()
        with tempfile.TemporaryDirectory() as root:
            base = Path(root, "five-moves")
            dest = base / "archives" / "one" / "2026-12-05T10-00-00-000Z_at-status_abcdef"
            dest.mkdir(parents=True)
            (dest / "one.jsonl").write_text("{}\n", encoding="utf-8")
            for folder in ("copies", "sessions"):
                (base / folder).mkdir()
            good = {"dest": str(dest), "digest": "abc", "bytes": 3, "files": 1, "checkedAt": "t", "holds": ["A"]}
            status = {"v": 4, "session": "one", "status": "saved", "owed": [], "tries": 1, "good": good,
                      "elsewhere": [{"archive": "C", "session": "parent", "dest": "other"}]}
            (base / "copies" / "one.json").write_text(json.dumps(status), encoding="utf-8")
            state_path = base / "sessions" / "one.json"
            active = {"v": 2, "session": "one", "seq": 3, "updated": "t", "state": "ACTIVE"}
            archived = {**active, "state": "ARCHIVED", "hold": {"move": "archive", "at": "t", "toolUseId": "B"}}
            words = {"owed": "An Archive copy is still owed.", "confirmed": "Archive receipt confirmed.",
                     "unconfirmed": "Archive receipt not confirmed."}
            for case, state, expected in [
                ("missing", None, "unconfirmed"), ("unreadable", "{", "unconfirmed"),
                ("released owing B", {**active, "copyOwed": ["A", "B", "C"]}, "owed"),
                ("currently held by B", archived, "owed"),
                ("both receipts present", {**active, "copyOwed": ["A", "C"]}, "confirmed"),
            ]:
                if state is not None:
                    state_path.write_text(state if isinstance(state, str) else json.dumps(state), encoding="utf-8")
                with self.subTest(case=case, view="count"):
                    count = fm.op_index({"root": root})
                    self.assertEqual(count.get(expected), 1, count)
                with self.subTest(case=case, view="HTML"):
                    index = fm.op_index({"root": root, "write": True})
                    self.assertTrue(index["ok"], index)
                    self.assertIn(words[expected], Path(index["path"]).read_text(encoding="utf-8"))
