"""Offline checks of Archive copies and their library."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_reading import reference_fm


def node_takes_typescript():
    """Whether there is a node program here that takes --experimental-transform-types (Node 22.7 and later)."""
    if not shutil.which("node"):
        return False
    try:
        return subprocess.run(["node", "--experimental-transform-types", "-e", ""], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


class ArchiveTests(unittest.TestCase):
    @unittest.skipUnless(node_takes_typescript(), "this test needs a node program that takes --experimental-transform-types (Node 22.7 or later), which was not found on this system")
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
            words = {"owed": "An Archive copy is still owed.", "confirmed": "Archive receipt recorded.",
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

    def test_library_receipt_after_the_conversation_file_is_gone(self):
        """Claude Code removes its own old conversation files (30 days unless changed). The mod then finds the original
        gone, reads the checked copy again by itself, and writes the record as "owed" with a stale note and that
        re-read. A copy found whole there still has its receipt recorded; one that failed the re-read, or one that is
        stale with no such re-read (a try that was cut off), is not confirmed."""
        fm = reference_fm()
        with tempfile.TemporaryDirectory() as root:
            base = Path(root, "five-moves")
            dest = base / "archives" / "one" / "2026-12-05T10-00-00-000Z_at-status_abcdef"
            dest.mkdir(parents=True)
            (dest / "one.jsonl").write_text("{}\n", encoding="utf-8")
            for folder in ("copies", "sessions"):
                (base / folder).mkdir()
            state = {"v": 2, "session": "one", "seq": 3, "updated": "t", "state": "ARCHIVED", "hold": {"move": "archive", "at": "t", "toolUseId": "A"}}
            (base / "sessions" / "one.json").write_text(json.dumps(state), encoding="utf-8")
            good = {"dest": str(dest), "digest": "abc", "bytes": 3, "files": 1, "checkedAt": "t", "holds": ["A"]}
            gone = {"v": 4, "session": "one", "status": "owed", "owed": [], "tries": 2, "good": good,
                    "stale": {"since": "t", "why": "the conversation file is no longer where it was"}}
            reread = {"at": "t", "dest": str(dest), "digest": "abc"}
            words = {"confirmed": "Archive receipt recorded.", "unconfirmed": "Archive receipt not confirmed."}
            for case, status, expected in [
                ("read again and whole", {**gone, "copyReadable": {**reread, "intact": True}}, "confirmed"),
                ("read again and not whole", {**gone, "copyReadable": {**reread, "intact": False, "why": "changed"}}, "unconfirmed"),
                ("a re-read of another copy", {**gone, "copyReadable": {**reread, "intact": True, "digest": "other"}}, "unconfirmed"),
                ("stale with no re-read", gone, "unconfirmed"),
            ]:
                (base / "copies" / "one.json").write_text(json.dumps(status), encoding="utf-8")
                with self.subTest(case=case, view="count"):
                    count = fm.op_index({"root": root})
                    self.assertEqual(count.get(expected), 1, count)
                with self.subTest(case=case, view="HTML"):
                    index = fm.op_index({"root": root, "write": True})
                    self.assertTrue(index["ok"], index)
                    self.assertIn(words[expected], Path(index["path"]).read_text(encoding="utf-8"))

    def test_library_receipt_when_the_config_folder_is_reached_through_a_link(self):
        """The record names the copy by the config folder as it was given at the Archive (a link); /fm-open lists
        by the folder's real place, /fm-status by the given one. Both say the receipt is recorded."""
        import os
        fm = reference_fm()
        with tempfile.TemporaryDirectory() as top:
            real, link = Path(top, "real-config").resolve(), Path(top, "link-config")
            real.mkdir()
            try:
                os.symlink(real, link, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("this system did not let the test make a link to a folder")
            base = link / "five-moves"
            for folder in ("copies", "sessions", "archives/one"):
                (base / folder).mkdir(parents=True)
            src = Path(top, "one.jsonl")
            src.write_text("{}\n", encoding="utf-8")
            made = fm.op_copy_plain({"session": "one", "src": str(src), "root": str(link), "fromStatus": False,
                                     "destRoot": "%s/five-moves/archives/one" % link, "label": "at-status", "wanted": []})
            self.assertEqual(made.get("result"), "copied", made)
            self.assertTrue(made["dest"].startswith(str(link)), made)  # as given, not resolved
            good = {"dest": made["dest"], "digest": made["digest"], "bytes": made["bytes"], "files": made["files"], "checkedAt": "t", "holds": ["A"]}
            status = {"v": 4, "session": "one", "status": "saved", "owed": [], "tries": 1, "good": good}
            (base / "copies" / "one.json").write_text(json.dumps(status), encoding="utf-8")
            state = {"v": 2, "session": "one", "seq": 3, "updated": "t", "state": "ACTIVE", "copyOwed": ["A"]}
            (base / "sessions" / "one.json").write_text(json.dumps(state), encoding="utf-8")
            for view, root in (("as given", str(link)), ("real place", str(real))):
                with self.subTest(view=view, op="count"):
                    count = fm.op_index({"root": root})
                    self.assertEqual(count.get("confirmed"), 1, count)
                with self.subTest(view=view, op="HTML"):
                    index = fm.op_index({"root": root, "write": True})
                    self.assertTrue(index["ok"], index)
                    self.assertIn("Archive receipt recorded.", Path(index["path"]).read_text(encoding="utf-8"))
