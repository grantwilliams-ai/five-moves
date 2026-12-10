#!/usr/bin/env python3
"""Offline checks for the one-file saved-conversation library."""

from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import importlib.util
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
from test_reading import HELPER_SAMPLE, Page, message, reference_fm, write_lines
import reading
from reading import LibraryConversation, LibraryCopy, LibraryTooSmall, PAGE_NAME, render, write_library


AT = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


class Headings(HTMLParser):
    """Every heading's opening tag and the closing tag that ends it (fourth pass F4, a repair to GPT-6.2 Sol's writer):
    (opening level, closing level) pairs, in order."""

    def __init__(self, data):
        super().__init__(convert_charrefs=True)
        self.open, self.pairs = [], []
        self.feed(data.decode("utf-8"))

    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.open.append(tag)

    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.pairs.append((self.open.pop() if self.open else None, tag))


class LibraryTests(unittest.TestCase):
    def setUp(self):
        here = Path(__file__).resolve().parent
        temp = TemporaryDirectory(prefix=".library-tests-", dir=here)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def make_copy(self, name, *, minutes=0, body=None, legacy=False, more=(), renderer=render):
        folder = self.folder / name
        if body is None:
            shutil.copytree(HELPER_SAMPLE, folder)
        else:
            folder.mkdir()
            write_lines(folder / "session.jsonl", message("user", body), *(message("assistant", m) for m in more))
        page, _ = renderer(folder)
        if legacy:
            page = page.replace(
                b'<p class="subhead"><a href="../../../saved-conversations.html">All saved conversations</a></p>\n',
                b"", 1)
        (folder / PAGE_NAME).write_bytes(page)
        return LibraryCopy(AT + timedelta(minutes=minutes), folder, "there", sha256(page).hexdigest())

    def library(self, *groups, max_bytes=1 << 20, max_seconds=10):
        # The caller can use a stream with write() as its only operation.
        parts = []

        class Sink:
            def write(self, part):
                parts.append(bytes(part))
                return len(part)

        result = write_library(Sink(), groups, max_bytes=max_bytes, max_seconds=max_seconds)
        data = b"".join(parts)
        self.assertGreater(len(parts), 1)
        self.assertEqual(result.bytes_written, len(data))
        self.assertLessEqual(len(data), max_bytes)
        return data, result

    def check_document(self, data):
        headings = Headings(data)
        self.assertEqual([p for p in headings.pairs if p[0] != p[1]], [])
        self.assertEqual(headings.open, [])
        page = Page(data)
        ids = [attrs["id"] for _, attrs in page.tags if "id" in attrs]
        self.assertEqual(len(ids), len(set(ids)))
        for tag, attrs in page.tags:
            self.assertNotIn(tag, {"script", "img", "iframe", "base", "svg", "link", "form", "object"})
            self.assertFalse(any(attr.startswith("on") or attr in {"src", "srcset"} for attr in attrs))
            if "href" in attrs:
                self.assertEqual(tag, "a")
                href = attrs["href"]
                self.assertTrue(href.startswith("#"), href)
                self.assertIn(href[1:], ids)
            if "aria-labelledby" in attrs:
                self.assertIn(attrs["aria-labelledby"], ids)
        self.assertEqual(data.count(b"<!doctype html>"), 1)
        self.assertEqual(data.count(b"<style>"), 1)
        self.assertIn(reading.CSP.encode(), data)
        self.assertIn(b"prefers-color-scheme: dark", data)
        self.assertIn(b"@media print", data)
        return page

    def test_two_conversations_with_helpers_have_local_links(self):
        older = self.make_copy("Older helper conversation", legacy=True)
        newest = self.make_copy("Newer helper conversation", minutes=1)
        data, result = self.library(LibraryConversation("a", "Older opening", [older]),
                                    LibraryConversation("b", "Newer opening", [newest]))
        self.assertEqual((result.listed, result.included), (2, 2))
        self.assertLess(data.index(b"Newer opening"), data.index(b"Older opening"))
        page = self.check_document(data)
        ids = {attrs["id"] for _, attrs in page.tags if "id" in attrs}
        links = [attrs["href"] for _, attrs in page.tags if "href" in attrs]
        self.assertEqual(links.count("#saved-conversations"), 2)
        for prefix in ("copy-1-", "copy-2-"):
            for target in ("conversation-2", "helpers", "rendering-notes", "top"):
                self.assertIn(prefix + target, ids)
                self.assertIn("#" + prefix + target, links)
            self.assertTrue(any(href.startswith(f"#{prefix}entry-1-") for href in links))
        self.assertEqual(data.count(b"The main original file is <bdi>"), 2)
        self.assertIn(str(newest.folder).encode(), data)
        self.assertNotIn(b"../../../saved-conversations.html", data)

    def test_changed_page_is_reported_and_falls_back_to_an_earlier_checked_copy(self):
        older = self.make_copy("Earlier copy", body="Earlier checked text", more=("Second", "Third"))
        newest = self.make_copy("Newest copy", minutes=1, body="Original view")
        newest_path = newest.folder / PAGE_NAME
        newest_path.write_bytes(newest_path.read_bytes().replace(b"Original view", b"Untrusted edit"))
        data, result = self.library(LibraryConversation("a", "Opening words", [older, newest]))
        self.check_document(data)
        self.assertEqual(result.included, 1)
        self.assertIn(b"changed or was put there by hand", data)
        self.assertNotIn(b"Untrusted edit", data)
        self.assertIn(b"Earlier checked text", data)
        self.assertIn(b"Read an earlier copy", data)
        self.assertIn(b"<summary>Other copies of this conversation (", data)  # folded (Claude's v1.23 change)
        # K1: the row's date and words are the newest copy's, so no length is taken from the earlier view.
        catalog = data[:data.index(b"</ol>")]
        self.assertNotIn(b'<p class="length">', catalog)
        self.assertIn(b'<span class="length">3 messages</span>', data)  # the earlier view says its own length

    def test_a_good_newest_copy_is_the_only_view_included(self):
        oldest = self.make_copy("Oldest folder", body="Oldest view")
        newest = self.make_copy("Newest folder", minutes=1, body="Newest view")
        path = newest.folder / PAGE_NAME
        sealed = reference_fm()._sealed(path.read_bytes())
        path.write_bytes(sealed)
        newest = replace(newest, state="unchecked", sha256=sha256(sealed).hexdigest())
        data, result = self.library(LibraryConversation("a", "Opening", [oldest, newest]))
        self.check_document(data)
        self.assertEqual(result.included, 1)
        self.assertIn(b"Read this conversation", data)
        self.assertIn(b"Newest view", data)
        self.assertIn(b"Oldest folder", data)
        self.assertNotIn(b"Oldest view", data)
        self.assertNotIn(b"five-moves-page-check", data)

    def test_the_view_heading_is_on_the_view_s_own_clock_and_names_it(self):
        # Fourth pass F5: "Times use UTC." is said under the heading, so the heading is in UTC and says so.
        copy = self.make_copy("One folder", minutes=1, body="A view")
        data, _ = self.library(LibraryConversation("a", "Opening", [copy]))
        self.check_document(data)
        self.assertIn(b"<h2>Copy saved 7 Dec 2026, 12:01:00 UTC</h2>", data)
        self.assertNotIn(b"12:01:00.000", data)

    def test_page_bytes_are_not_reopened_after_the_digest_check(self):
        copy = self.make_copy("Saved copy", body="Verified body")
        path = copy.folder / PAGE_NAME
        checked_page = reading._checked_page

        def change_after_check(*args):
            state, data = checked_page(*args)
            path.write_bytes(path.read_bytes().replace(b"Verified body", b"Unverified body"))
            return state, data

        with patch.object(reading, "_checked_page", side_effect=change_after_check):
            data, result = self.library(LibraryConversation("a", "Opening", [copy]))
        self.assertEqual(result.included, 1)
        self.assertIn(b"Verified body", data)
        self.assertNotIn(b"Unverified body", data)

    def test_missing_pending_and_unrecorded_pages_stay_in_list(self):
        missing = self.make_copy("Removed page")
        missing.folder.joinpath(PAGE_NAME).unlink()
        unknown = replace(self.make_copy("Unrecorded page", body="Only in unrecorded HTML"), sha256="")
        nothing = LibraryCopy(AT, self.folder / "No page yet", "none")
        making = LibraryCopy(AT, self.folder / "Page in progress", "making")
        data, result = self.library(LibraryConversation("four", "Missing previously made page", [missing]),
                                    LibraryConversation("three", "Unrecorded page on disk", [unknown]),
                                    LibraryConversation("two", "Still making a page", [making]),
                                    LibraryConversation("one", "No page made", [nothing]))
        self.check_document(data)
        self.assertEqual((result.listed, result.included), (4, 0))
        for text in (b"no longer there", b"no check recorded", b"still being made",
                     b"no reading page yet", b"No page made", b"Removed page", b"No page yet",
                     b"Page in progress", b"Unrecorded page on disk", b"Unrecorded page"):
            self.assertIn(text, data)
        self.assertNotIn(b"Only in unrecorded HTML", data)

    def test_complete_document_size_bound_favors_newest_and_keeps_older_rows(self):
        newest = LibraryConversation("new", "Newest opening", [self.make_copy("Newest folder", minutes=1)])
        older = LibraryConversation("old", "Older opening", [self.make_copy("Older folder")])
        one, _ = self.library(newest)
        limit = len(one) + 1500
        data, result = self.library(older, newest, max_bytes=limit)
        self.check_document(data)
        self.assertEqual((result.listed, result.included), (2, 1))
        self.assertIn(b'href="#copy-1-top"', data)
        self.assertNotIn(b'href="#copy-2-top"', data)
        for text in (b"Older opening", b"Older folder", b"did not fit within"):
            self.assertIn(text, data)
        # The limit is on the exact complete output, not a character estimate.
        at_cap, _ = self.library(older, newest, max_bytes=len(data))
        self.assertEqual(at_cap, data)

    def test_long_conversation_can_be_skipped_for_a_smaller_older_one(self):
        huge = self.make_copy("Huge copy", minutes=1, body="A" * (128 << 10))
        small = self.make_copy("Small copy", body="Small checked view")
        data, result = self.library(LibraryConversation("large", "Huge opening", [huge]),
                                    LibraryConversation("small", "Small opening", [small]),
                                    max_bytes=20 << 10)  # (v1.24: the one style sheet is larger)
        self.check_document(data)
        self.assertEqual((result.listed, result.included), (2, 1))
        self.assertIn(b"did not fit within", data)
        self.assertIn("To read it by itself, open “Read the conversation.html” in a folder named above.".encode(), data)  # F13
        self.assertIn(b"Small checked view", data)
        self.assertNotIn(b'<section class="library-copy" id="copy-1-top">', data)

    def test_time_bound_stops_between_chunks_and_skips_later_reads(self):
        newest = self.make_copy("First folder", minutes=2, body="First checked view")
        middle = self.make_copy("Second folder", minutes=1, body="B" * (128 << 10))
        oldest = self.make_copy("Third folder", body="Third checked view")
        original_child = reading.Directory.child
        opened, reads = [], []
        clock = [0.0]

        @contextmanager
        def timed_child(directory, name, **kwargs):
            with original_child(directory, name, **kwargs) as source:
                opened.append(directory.path)

                class TimedSource:
                    def fileno(self):
                        return source.fileno()

                    def read(self, n):
                        reads.append((directory.path, n))
                        if directory.path == middle.folder:
                            clock[0] = 1.1
                        return source.read(n)

                yield TimedSource()

        with patch.object(reading.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(reading.Directory, "child", timed_child):
            data, result = self.library(LibraryConversation("third", "Third opening", [oldest]),
                                        LibraryConversation("first", "First opening", [newest]),
                                        LibraryConversation("second", "Second opening", [middle]),
                                        max_seconds=1)
        self.check_document(data)
        self.assertEqual((result.listed, result.included), (3, 1))
        self.assertEqual(opened, [newest.folder, middle.folder])
        self.assertEqual([n for folder, n in reads if folder == middle.folder], [64 << 10])
        self.assertEqual(data.count(b"could not be checked within the time limit"), 2)
        for text in (b"Second opening", b"Third opening", b"Second folder", b"Third folder"):
            self.assertIn(text, data)
        self.assertNotIn(b"Third checked view", data)

    def test_zero_time_still_lists_saved_folders(self):
        copy = self.make_copy("No time", body="Checked view")
        with patch.object(reading, "_checked_page") as checked:
            data, result = self.library(LibraryConversation("a", "Opening text", [copy]), max_seconds=0)
        checked.assert_not_called()
        self.assertEqual((result.listed, result.included), (1, 0))
        self.assertIn(b"within the time limit", data)
        self.assertIn(b"Opening text", data)
        self.assertIn(b"No time", data)

    def test_escaping_the_opening_and_folder_name(self):
        folder = "Sam's & sample" if sys.platform == "win32" else 'Sam\'s <b> & "sample"'
        copy = self.make_copy(folder, body='Literal href="#top" & <a href="outside">')
        first = '<script>alert("hi")</script> & goodbye'
        data, result = self.library(LibraryConversation("a", first, [copy]))
        page = self.check_document(data)
        self.assertEqual(result.included, 1)
        text = "".join(page.text)
        self.assertIn(first, text)
        self.assertIn(folder, text)
        self.assertIn(b"&lt;script&gt;alert(&quot;hi&quot;)&lt;/script&gt; &amp; goodbye", data)
        self.assertIn(reading.html(folder).encode(), data)
        self.assertIn(b'Literal href=&quot;#top&quot;', data)

    def test_rows_state_length_and_views_carry_no_second_mark(self):
        # v1.24: a row says how long the conversation is, from its checked view; a page made before v1.24 (no
        # length, no mark) is still taken in; each view's own Five Moves mark is left out (the list has one).
        newest = self.make_copy("New page", minutes=1, body="New view")
        older = self.make_copy("Older page", body="Older view")
        path = older.folder / PAGE_NAME
        made = path.read_bytes()
        brand = made[made.index(b'<p class="brand">'):]
        old = made.replace(brand[:brand.index(b"\n") + 1], b"", 1).replace(b'<span class="length">', b"<span>", 1)
        path.write_bytes(old)
        older = replace(older, sha256=sha256(old).hexdigest())
        data, result = self.library(LibraryConversation("a", "New opening", [newest]),
                                    LibraryConversation("b", "Older opening", [older]))
        self.check_document(data)
        self.assertEqual(result.included, 2)
        self.assertIn(b'<p class="words" dir="auto">New opening</p><p class="length">1 message</p>', data)
        self.assertIn(b'<p class="words" dir="auto">Older opening</p><p class="copy">', data)
        self.assertEqual(data.count(b'<p class="brand">'), 1)
        self.assertIn(b"Older view", data)

    def test_pages_made_by_older_builds_are_taken_in_and_listed(self):
        # K3: real pages of the v1.22 and v1.23 reading page (the kit's copies of those builds), not edited new ones.
        here = Path(__file__).resolve().parent.parent / "old"
        groups, olds = [], {}
        for number, build in enumerate(("v1.22-0d8ac36", "v1.23-e5448d1")):
            name = f"old_reading_{number}"
            spec = importlib.util.spec_from_file_location(name, here / build / "five-moves" / "hooks" / "reading.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module  # its dataclasses look their module up there
            spec.loader.exec_module(module)
            self.addCleanup(sys.modules.pop, name, None)
            copy = self.make_copy(f"Made by {build}", minutes=number, renderer=module.render)
            olds[build] = (copy.folder / PAGE_NAME).read_bytes()
            groups.append(LibraryConversation(build, f"Opening {build}", [copy]))
        for page in olds.values():
            self.assertNotIn(b'<p class="brand">', page)  # really an older page
            self.assertIn(b"Line 5 of", page)
        data, result = self.library(*groups)
        self.check_document(data)
        self.assertEqual((result.listed, result.included), (2, 2))
        catalog = data[:data.index(b"</ol>")]
        self.assertNotIn(b'<p class="length">', catalog)
        self.assertEqual(catalog.count(b"The reading page matches Five Moves"), 2)
        for prefix in ("copy-1-", "copy-2-"):
            self.assertIn(f'<section class="library-copy" id="{prefix}top">'.encode(), data)
            self.assertIn(f'href="#{prefix}conversation-2"'.encode(), data)
            self.assertIn(f'id="{prefix}move-heading"'.encode(), data)
        self.assertEqual(data.count(b"<h2>Copy saved "), 2)
        self.assertIn(b"Line 5 of", data)  # the old line references, shown as they were
        self.assertIn(b"Read Helper pause task", data)
        self.assertNotIn(b"../../../saved-conversations.html", data)

    def test_empty_library_and_impossibly_small_limit(self):
        data, result = self.library()
        self.check_document(data)
        self.assertEqual((result.listed, result.included), (0, 0))
        self.assertIn(b"No conversation has been saved yet.", data)
        stream = BytesIO()
        with self.assertRaises(LibraryTooSmall):
            write_library(stream, [], max_bytes=len(data) - 1, max_seconds=10)
        self.assertEqual(stream.getvalue(), b"")
        copy = LibraryCopy(AT, self.folder / "Files", "none")
        group = LibraryConversation("a", "Contrasting opening", [copy])
        with self.assertRaises(LibraryTooSmall):
            write_library(stream, [group], max_bytes=len(data), max_seconds=10)
        self.assertEqual(stream.getvalue(), b"")


if __name__ == "__main__":
    unittest.main(verbosity=2)
