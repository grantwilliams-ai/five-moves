"""Offline checks for the files named by the copy helper and removal guide."""
import errno
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_reading import reference_fm


class CopyFilesTests(unittest.TestCase):
    def test_only_old_page_parts_with_the_generated_name_are_removed(self):
        fm = reference_fm()
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root, "five-moves", "archives", "one", "2026-12-05T10-00-00-000Z_at-status_abcdef")
            folder.mkdir(parents=True)
            (folder / "one.jsonl").write_text("{}\n", encoding="utf-8")
            names = ["0decaf01", "abcdef12", "11223344.bak", "ABCDEF90", "abc1234", "abcdef123"]
            for name in names:
                path = folder / (fm.PAGE_PART + name)
                path.write_bytes(b"part")
                if name != "abcdef12":
                    os.utime(path, (1, 1))
            fm.op_page({"root": root, "session": "one", "dest": str(folder), "when": "status"})
            self.assertEqual([n for n in names if (folder / (fm.PAGE_PART + n)).exists()], names[1:])

    def test_incomplete_withdrawal_keeps_the_reason_and_folder(self):
        for failure in ("source changed", "source unreadable"):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as root:
                fm = reference_fm()
                src = Path(root, "one.jsonl")
                src.write_bytes(b"original")
                dest = Path(root, "five-moves", "archives", "one")
                args = {"root": root, "src": str(src), "session": "one", "destRoot": str(dest)}
                copy = fm.copy_once

                def change_once(files, folder):
                    rels = copy(files, folder)
                    if src.read_bytes() == b"original":
                        src.write_bytes(b"updated")
                    return rels

                enumerate_files = fm.conversation_files

                def enumerate_again(path):
                    if failure == "source unreadable" and path == str(src) and src.read_bytes() == b"updated":
                        raise fm.Untrusted("source-example")
                    return enumerate_files(path)

                with patch.object(fm, "copy_once", change_once), patch.object(fm, "empty_held", return_value=False), \
                        patch.object(fm, "conversation_files", enumerate_again):
                    tried = fm.op_copy(args)
                self.assertFalse(tried["ok"], tried)
                left, = dest.iterdir()
                self.assertTrue(left.name.endswith(".partial"))
                self.assertEqual((left / src.name).read_bytes(), b"original")
                self.assertIn("changed" if failure == "source changed" else "source-example", tried["why"])
                self.assertIn("files of this conversation may still be", tried["why"])
                self.assertIn(left.name, tried["why"])
                later = fm.op_copy(args)
                self.assertTrue(later["ok"], later)
                self.assertEqual((Path(later["dest"]) / src.name).read_bytes(), b"updated")
                self.assertTrue(left.exists())

    def test_interrupted_copy_attempts_withdrawal_and_reraises(self):
        fm = reference_fm()
        for interrupt in (KeyboardInterrupt(), SystemExit(23)):
            with self.subTest(interrupt=type(interrupt).__name__), tempfile.TemporaryDirectory() as root:
                src = Path(root, "one.jsonl")
                src.write_bytes(b"original")
                dest = Path(root, "five-moves", "archives", "one")
                with patch.object(fm, "copy_once", side_effect=interrupt), \
                        patch.object(fm, "withdraw", return_value=fm.LEFT_THERE % "one.partial") as withdraw:
                    with self.assertRaises(type(interrupt)) as raised:
                        fm.op_copy({"root": root, "src": str(src), "session": "one", "destRoot": str(dest)})
                self.assertIs(raised.exception, interrupt)
                withdraw.assert_called_once()

    def test_lock_preserves_io_errors_and_still_reports_contention(self):
        fm = reference_fm()
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root, "copy.lock"))
            lock = fm.Locked(path, 0)
            # On Windows fail while making the first lock byte. On POSIX fail the lock itself.
            operation = "os.write" if os.name == "nt" else "fcntl.flock"
            with patch(operation, side_effect=OSError(errno.ENOSPC, "disk full")):
                with self.assertRaises(OSError) as raised:
                    with lock:
                        self.fail("lock unexpectedly acquired")
            self.assertEqual(raised.exception.errno, errno.ENOSPC)
            self.assertIsNone(lock.fd)
            with fm.Locked(path, 0), self.assertRaises(fm.Busy), fm.Locked(path, 0):
                self.fail("conflicting lock unexpectedly acquired")
            with fm.Locked(path, 0):
                pass

    def test_powershell_paths_in_the_guide(self):
        guide = Path(__file__).resolve().parents[2] / "docs" / "REMOVING_SAVED_COPIES.md"
        move, remove = re.findall(r"```powershell\n(.*?)\n```", guide.read_text(encoding="utf-8"), re.S)
        self.assertIn('Push-Location -LiteralPath (Split-Path -LiteralPath $dest) -ErrorAction Stop', move)
        self.assertIn('New-Item -ItemType Directory -Path . -Name (Split-Path -Leaf $dest) -ErrorAction Stop', move)
        for name in ["archives", "saved-conversations.html"]:
            self.assertIn(f'Move-Item -LiteralPath "$src\\{name}" -Destination "$dest\\{name}"', move)
        self.assertIn('Test-Path -LiteralPath "$src\\saved-conversations.html"', move)
        self.assertIn('Remove-Item -LiteralPath $src', remove)
        shell = shutil.which("powershell") or shutil.which("pwsh")
        if shell:
            with tempfile.TemporaryDirectory() as root:
                profile = Path(root, "user[1]")
                src = profile / ".claude" / "copy[1]"
                neighbour = src.with_name("copy1")
                for place in (src, neighbour):
                    (place / "archives").mkdir(parents=True)
                    (place / "saved-conversations.html").write_text(place.name, encoding="utf-8")
                for block in (move, remove):
                    script = block.replace(r"\.claude\five-moves", r"\.claude\copy[1]")
                    subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", script],
                                   env={**os.environ, "USERPROFILE": str(profile)}, check=True, timeout=30)
                self.assertFalse(src.exists())
                self.assertTrue((neighbour / "archives").is_dir())
                self.assertEqual((neighbour / "saved-conversations.html").read_text(), neighbour.name)
                self.assertTrue((profile / "five-moves-kept" / "archives").is_dir())
                self.assertEqual((profile / "five-moves-kept" / "saved-conversations.html").read_text(), src.name)
