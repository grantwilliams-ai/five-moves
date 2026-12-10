#!/usr/bin/env python3
"""Run the renderer's offline fixtures and regression tests."""

from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import quote_from_bytes, unquote_to_bytes

sys.dont_write_bytecode = True

HOOKS = Path(__file__).resolve().parent.parent.parent / "five-moves" / "hooks"  # the plugin's own reading.py and fm.py
sys.path.insert(0, str(HOOKS))
from reading import ARCHIVE_TOOL, FORMAT_VERSION, LINE_GROUP_LIMIT, PAGE_NAME, render


HERE = Path(__file__).resolve().parent
FIXTURES = HERE if (HERE / "sample").is_dir() else HERE / "material"
SAMPLES = FIXTURES / "sample"
ARCHIVE_SAMPLE = SAMPLES / "an_archive_copy_folder"
HELPER_SAMPLE = SAMPLES / "a_conversation_with_a_helper_agent"


def message(role, content, **fields):
    return {"type": role, "message": {"role": role, "content": content}, **fields}


def call(tool, tool_id, **arguments):
    return message("assistant", [{"type": "tool_use", "name": tool, "id": tool_id,
                                  "input": arguments}])


def result(tool_id, content, **flags):
    return message("user", [{"type": "tool_result", "tool_use_id": tool_id,
                             "content": content, **flags}])


def write_lines(path, *lines):
    with path.open("wb") as stream:
        for line in lines:
            if not isinstance(line, bytes):
                line = json.dumps(line, ensure_ascii=False).encode("utf-8")
            stream.write(line + b"\n")


def reference_fm():
    path = HOOKS / "fm.py"  # the shipped helper (its rules are what the page must agree with)
    spec = importlib.util.spec_from_file_location("reference_fm", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# A copy's folder is <the plugin's folder>/archives/<session>/<copy>/: the list lies three folders up.
LIST_LINK = "../../../saved-conversations.html"


def sample_preview(page, sample):
    """Point the handback preview at its fixture. A shipped page sits beside its original."""
    original = next(sample.glob("*.jsonl"))
    filename = quote_from_bytes(original.name.encode(), safe="")
    url = quote_from_bytes(original.relative_to(HERE).as_posix().encode(), safe="/")
    return (page.replace(f'href="./{filename}"'.encode(), f'href="./{url}"'.encode(), 1)
            .replace(b"This folder is the saved copy. The main original file is",
                     b"This sample shows a saved copy. The main original file is", 1)
            .replace(b'</bdi></a>, beside this page.</p>', b'</bdi></a>, in the sample folder.</p>', 1)
            # A sample is not in a plugin's folder: there is no list of saved conversations to go back to.
            .replace(b'<p class="subhead"><a href="../../../saved-conversations.html">All saved conversations</a></p>\n', b"", 1))


def comparable_preview(page):
    # A review pack may put sample/ directly beside the tests.
    return page.replace(b'href="./material/sample/', b'href="./sample/', 1)


class Page(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.tags = []
        self.text = []
        self.feed(data.decode("utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


class ReadingTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix=".reading-tests-", dir=HERE)
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name) / "checked copy"
        self.folder.mkdir()
        self.main = self.folder / "session.jsonl"

    def check_page(self, data, main_file=b"session.jsonl"):
        page = Page(data)
        ids = [attrs["id"] for _, attrs in page.tags if "id" in attrs]
        self.assertEqual(len(ids), len(set(ids)))
        originals, lists = [], []
        for tag, attrs in page.tags:
            self.assertNotIn(tag, {"script", "img", "iframe", "base", "svg", "link", "form", "object"})
            self.assertFalse(any(key.startswith("on") or key in {"src", "srcset"} for key in attrs))
            if "href" in attrs:
                self.assertEqual(tag, "a")
                href = attrs["href"]
                if href.startswith("#"):
                    self.assertIn(href[1:], ids)
                elif href == LIST_LINK:
                    lists.append(href)  # the one link back to the list of saved conversations, in the plugin's folder
                else:
                    self.assertTrue(href.startswith("./"), href)
                    originals.append(unquote_to_bytes(href[2:]))
                    self.assertEqual(href, "./" + quote_from_bytes(main_file, safe=""))
            if attrs.get("class") == "source-ref":
                self.assertEqual(tag, "span")
                self.assertNotIn("href", attrs)
        self.assertEqual(originals, [main_file])
        self.assertEqual(lists, [LIST_LINK])
        self.assertIn(b"default-src 'none'", data)
        return page

    def check_coverage(self, account):
        for source in account["files"]:
            name, lines = source["file"], source["lines"]
            covered = {entry["line"] for entry in account["entries"] if entry["file"] == name}
            self.assertEqual(covered, set(range(1, lines + 1)), name)
            self.assertEqual(sum(source["line_counts"].values()), lines)
        total_entries = sum(sum(actions.values()) for actions in account["counts"].values())
        self.assertEqual(total_entries, len(account["entries"]))
        self.assertEqual(json.loads(json.dumps(account)), account)

    def test_archive_sample(self):
        original = next(ARCHIVE_SAMPLE.glob("*.jsonl"))
        raw = original.read_bytes()
        page, account = render(ARCHIVE_SAMPLE)
        self.assertEqual(comparable_preview(sample_preview(page, ARCHIVE_SAMPLE)),
                         comparable_preview((HERE / "Archive sample.html").read_bytes()))
        self.assertEqual(render(ARCHIVE_SAMPLE), (page, account))
        self.assertEqual(account["format_version"], FORMAT_VERSION)
        move, = account["moves"]
        self.assertEqual(move["move"], "Archive")
        self.assertTrue(move["has_receipt"])
        self.assertEqual([move["calls"][0]["line"], move["receipts"][0]["line"]], [37, 40])
        self.assertEqual(account["files"][0]["lines"], 46)
        self.assertEqual(account["counts"]["thinking"], {"omitted": 1})
        self.assertIn(b"0 contained readable text", page)
        self.assertIn(b"Archived at user&#x27;s request after writing last-note.txt.", page)
        self.assertIn(b"The original files are the record.", page)
        self.assertIn(b"private conversation", page)
        self.assertNotIn(b"Original files checked at", page)
        self.assertEqual(raw, original.read_bytes())
        self.check_page(page, original.name.encode())
        self.check_coverage(account)

    def test_helper_sample(self):
        page, account = render(HELPER_SAMPLE)
        self.assertEqual(comparable_preview(sample_preview(page, HELPER_SAMPLE)),
                         comparable_preview((HERE / "Helper sample.html").read_bytes()))
        self.assertEqual([file["lines"] for file in account["files"]], [47, 17])
        self.assertEqual(account["files"][1]["launch"]["line"], 26)
        self.assertEqual(account["files"][1]["launch"]["block"], 1)
        self.assertEqual(account["selected_move"]["move"], "Pause")
        self.assertIn(b"chose Pause to stop here and keep the session as it was", page)
        self.assertIn(b"Read Helper pause task", page)
        self.assertIn(b"Task for the helper", page)
        self.assertIn(b"Claude Code notification", page)
        self.assertEqual(page.count(b"Message not kept"), 2)
        self.assertNotIn(b"Prompt held", page)
        self.check_page(page, next(HELPER_SAMPLE.glob("*.jsonl")).name.encode())
        self.check_coverage(account)

    def test_the_two_plain_lines_of_v124_rc2(self):
        # Under the heading, what the page is; after the main conversation's last entry, before its "Back to top",
        # where the saved conversation ends. Plain text, once each, and not in a helper's section.
        what = '<h1>Read the conversation</h1>\n<p class="subhead what">A Claude Code conversation saved by Five Moves.</p>\n'.encode()
        end = b'<p class="end">End of the saved conversation.</p><p class="back"><a href="#top">Back to top</a></p></section>'
        for sample in (ARCHIVE_SAMPLE, HELPER_SAMPLE):
            page, _ = render(sample)
            self.assertEqual(page.count(what), 1)
            self.assertEqual(page.count(b"A Claude Code conversation saved by Five Moves."), 1)
            self.assertEqual(page.count(end), 1)
            self.assertEqual(page.count(b"End of the saved conversation."), 1)
            main = page[page.index(b'<section class="thread" id="conversation-1">'):]
            main = main[:main.index(b"</section>") + len(b"</section>")]
            self.assertTrue(main.endswith(end))
            self.assertLess(main.rindex(b"</article>"), main.index(b"End of the saved conversation."))
        page, _ = render(HELPER_SAMPLE)
        helper = page[page.index(b'<section class="thread" id="conversation-2">'):]
        self.assertNotIn(b"End of the saved conversation.", helper[:helper.index(b"</section>")])

    def test_cli_reproduces_page(self):
        invocation = subprocess.run([sys.executable, str(HOOKS / "reading.py"), str(ARCHIVE_SAMPLE)],
                                    cwd=self.folder, capture_output=True, check=True)
        self.assertEqual(invocation.stderr, b"")
        self.assertEqual(invocation.stdout, render(ARCHIVE_SAMPLE)[0])
        self.assertEqual(PAGE_NAME, "Read the conversation.html")

    def test_cover_identifies_this_copy_before_historical_notices(self):
        checked = "2026-12-05T14:15:16Z"
        digest = "a" * 64
        page, _ = render(ARCHIVE_SAMPLE, checked_at=checked, raw_digest=digest)
        cover, rest = page.split(b'<section class="thread"', 1)
        timeline, notes = rest.split(b'<section id="rendering-notes"', 1)
        original = next(ARCHIVE_SAMPLE.glob("*.jsonl"))
        # v1.24: the cover says what this copy is and what it proves, before the conversation and its
        # historical notices; the file facts (the original file, the raw time and the checksum) are in About this copy.
        for words in ("The agent chose Archive to end this session and keep its record.",
                      "Agent’s note", "Original files checked at <bdi>5 Dec 2026, 14:15:16 UTC</bdi>.",
                      "This page is for reading and contains private conversation.",
                      "The original files are the record.",
                      "Any private notes the agent recorded stay in those files.",
                      "The notices below quote what Claude Code said during the session.",
                      "They may describe earlier copies.",
                      "3 Dec 2026, 10:15", "1 message · 2 tool steps", "Times use UTC."):
            self.assertIn(words.encode("utf-8"), cover)
        for words in ("This folder is the saved copy.", original.name, "Original files checked at",
                      checked, "Checksum of the original files", f"<bdi>{digest}</bdi>"):
            self.assertIn(words.encode("utf-8"), notes)
        self.assertNotIn(digest.encode(), cover)
        for words in (b"NOT saved yet", b"187047 bytes"):
            self.assertNotIn(words, cover)
            self.assertIn(words, timeline)
        self.assertNotIn(checked.encode(), timeline)
        self.assertNotIn(digest.encode(), timeline)
        self.assertIn(b"Notice from the session", timeline)
        self.assertIn(b'<title>Read the conversation \xc2\xb7 Archive \xc2\xb7 2026-12-03</title>', page)
        self.assertIn(b"Open any folded sections you want to include before printing.", page)
        self.assertIn(b'<a href="#top">Back to top</a>', page)
        # The agent's note is shown once, at the top; the request in the conversation links to it.
        self.assertEqual(page.count(b"Archived at user&#x27;s request after writing last-note.txt."), 1)
        self.assertIn(b'<a href="#move-heading">Agent\xe2\x80\x99s note</a>', timeline)
        # A notice sentence only where there are notices.
        write_lines(self.main, message("user", "Hello", origin={"kind": "human"}))
        quiet, _ = render(self.folder)
        self.assertNotIn(b"The notices below quote", quiet)

    def test_source_line_references_and_encoded_sibling_link(self):
        filename = "archive #100% é.jsonl"
        write_lines(self.folder / filename, message("assistant", "Open file comment"))
        page, _ = render(self.folder)
        self.assertIn(f'<span class="source-ref" title="Line 1 of {filename}">Line 1</span>'.encode(), page)
        self.assertIn(f'<bdi>{filename}</bdi>'.encode(), page)
        self.assertNotIn(b"Raw line", page)
        self.assertNotIn(b'href="#source-', page)
        self.check_page(page, filename.encode())

    def test_plain_text_unicode_and_hostile_markup(self):
        dangerous = '<script>alert(1)</script> <a href="https://invalid.test/">link</a> & résumé 日本語 😀'
        write_lines(self.main,
                    message("user", dangerous, origin={"kind": "human"}),
                    call('x"><img src=x>', "tool-x", description=dangerous),
                    result("tool-x", dangerous),
                    call(ARCHIVE_TOOL, "tool-z", note=dangerous),
                    result("tool-z", "Archived. " + dangerous),
                    b'{"type":"assistant","message":{"role":"assistant","content":"salvage \\ud800 \\u202e"}}')
        page, count = render(self.folder, raw_digest="<style>bad</style>", checked_at="supply & escape",
                             plugin_version='"><img src=x>')
        visible_text = "".join(self.check_page(page).text)
        self.assertIn(dangerous, visible_text)
        self.assertIn("<style>bad</style>", visible_text)
        self.assertIn("supply & escape", visible_text)
        self.assertIn("⟦U+D800⟧ ⟦U+202E⟧", visible_text)
        self.assertNotIn(b"<script>", page)
        self.check_coverage(count)

    def test_long_tool_output_keeps_ends_and_counts_characters(self):
        output = "START" + "é" * 60_000 + "ONLY IN RAW" + "字" * 70_000 + "FINISH"
        prose = "Personal note " + "á" * 9_000
        write_lines(self.main, call("Bash", "run", command="echo"), result("run", output),
                    message("user", prose, promptSource="typed"))
        page, account = render(self.folder)
        count = len(output) - 5_000
        entry, = [entry for entry in account["entries"] if entry["action"] == "shortened"]
        self.assertEqual(entry, {"file": "session.jsonl", "line": 2, "block": 1,
                                 "kind": "tool result", "action": "shortened",
                                 "omitted_characters": count})
        self.assertIn(f"{count:,} characters left out here".encode(), page)
        self.assertIn(prose.encode(), page)
        self.assertIn("STARTéé".encode(), page)
        self.assertIn("字字FINISH".encode(), page)
        self.assertNotIn(b"ONLY IN RAW", page)
        self.assertIn(b"<details><summary><bdi>Ran a command (Bash)", page)
        self.check_coverage(account)

    def test_malformed_and_future_records_do_not_stop_the_reader(self):
        write_lines(self.main, b"not JSON", b"\xff", b"", b"[" * 1200 + b"]" * 1199,
                    {"type": "new-kind", "content": "secret future data"}, ["not", "a row"],
                    message("assistant", [{"type": "future-block", "text": "future block data"},
                                          {"type": "text", "text": "Readable after errors"}]))
        page, account = render(self.folder)
        self.assertIn(b"Readable after errors", page)
        self.assertIn(b"See what could not be read or understood (6 parts)", page)
        self.assertIn(b"block/future-block", page)
        self.assertNotIn(b"secret future data", page)
        self.assertNotIn(b"future block data", page)
        self.assertEqual(account["counts"]["JSON line"], {"unreadable": 3})
        self.assertEqual(account["counts"]["blank line"], {"omitted": 1})  # a blank line is not damage (v1.24, B12)
        self.assertEqual(account["counts"]["new-kind"], {"unrecognized": 1})
        self.check_coverage(account)

    def test_thinking_and_attachments_stay_in_raw(self):
        write_lines(self.main, message("assistant", [
            {"type": "thinking", "thinking": "private scratchpad", "signature": "opaque mark"},
            {"type": "redacted_thinking", "data": "opaque reasoning"},
            {"type": "text", "text": "Visible answer"},
            {"type": "image", "source": {"data": "encoded image"}},
        ]), result("image-tool", [{"type": "text", "text": "Image returned"},
                                  {"type": "image", "source": {"data": "encoded result"}}]))
        page, account = render(self.folder)
        for hidden in (b"private scratchpad", b"opaque mark", b"opaque reasoning", b"encoded image", b"encoded result"):
            self.assertNotIn(hidden, page)
        self.assertIn(b"Visible answer", page)
        self.assertIn(b"Image not shown here", page)
        self.assertIn(b"Private notes left out: 2 parts. 1 contained readable text.", page)
        self.assertEqual(account["counts"]["result/image"], {"omitted": 1})
        self.check_coverage(account)

    def test_archive_request_with_no_matching_receipt(self):
        write_lines(self.main, message("user", "Archived. only a mention"),
                    call(ARCHIVE_TOOL, "archive-a", note="Preserve this note"),
                    result("different-id", "Archived. wrong ID"),
                    result("archive-a", "Archived. error", is_error=True),
                    result("archive-a", " Archived. wrong prefix"))
        page, account = render(self.folder, archive_tool_id="archive-a")
        self.assertIn(b"<h2 id=\"move-heading\">Archive</h2>", page)
        self.assertIn(b"These files contain no confirmation that Archive took effect.", page)
        self.assertIn(b"Preserve this note", page)
        self.assertNotIn(b"The agent chose Archive", page)
        self.assertFalse(account["moves"][0]["has_receipt"])
        self.check_coverage(account)

    def test_archive_evidence_agrees_with_fm(self):
        fm = reference_fm()
        companion = self.folder / "session" / "subagents"
        companion.mkdir(parents=True)
        helper = companion / "agent-a.jsonl"
        future_call = call(ARCHIVE_TOOL, "valid-cross-file", note="Note from exact call")
        future_call["type"] = "future-envelope"
        unescaped_receipt = result("esca-ped", "Archived.")
        raw_escaped = json.dumps(call(ARCHIVE_TOOL, "esca-ped")).replace(
            "esca-ped", "esca-\\u0070ed").encode()
        assistant_receipt = result("wrong-role", "Archived.")
        assistant_receipt["message"]["role"] = "assistant"
        write_lines(self.main,
                    future_call, raw_escaped, unescaped_receipt, call(ARCHIVE_TOOL, "hard-error"),
                    result("hard-error", "Archived.", is_error=True),
                    call(ARCHIVE_TOOL, "wrong-role"), assistant_receipt,
                    call(ARCHIVE_TOOL, "leading-space"), result("leading-space", " Archived."),
                    call("SomeOtherTool", "wrong-tool"), result("wrong-tool", "Archived."),
                    call(ARCHIVE_TOOL, "different-prefix"), result("different-prefix", "Archive done"),
                    result("valid-reverse", "Archived."), call(ARCHIVE_TOOL, "valid-reverse"))
        # The helper joins any string-valued text on a dict and tests 'is not True'.
        write_lines(helper, result("valid-cross-file", [{"type": "future-text", "text": "Archived."},
                                                       {"text": " extra"}], is_error=1))
        wanted = ["hard-error", "valid-cross-file", "wrong-role", "leading-space",
                  "valid-reverse", "wrong-tool", "different-prefix", "esca-ped"]
        paths = fm.conversation_files(str(self.main))
        expected = set(fm.archives_held(paths, wanted))
        page, account = render(self.folder, archive_tool_id="valid-cross-file")
        actual = {move["tool_id"] for move in account["moves"] if move["has_receipt"]}
        self.assertEqual(expected, {"valid-cross-file", "valid-reverse", "esca-ped"})  # the fitted helper reads an id written with \u escapes
        self.assertEqual(actual, expected)
        self.assertEqual(account["counts"]["future-envelope"], {"unrecognized": 1})
        self.assertIn(b"The agent chose Archive", page)
        self.assertIn(b"Note from exact call", page)
        open_page, _ = render(self.folder)
        self.assertIn(b"Several moves were recorded", open_page)
        missing_page, _ = render(self.folder, archive_tool_id="missing")
        self.assertIn(b"The Archive request could not be found", missing_page)
        self.check_page(page)
        self.check_coverage(account)

    def test_user_role_results_notifications_and_text_are_distinct(self):
        write_lines(self.main, call("Write", "writer", file_path="A.txt"),
                    message("user", [
                        {"type": "tool_result", "tool_use_id": "writer", "content": "Tool output"},
                        {"type": "text", "text": "Person follow-up"},
                    ], origin={"kind": "human"}),
                    message("user", "System generated", origin={"kind": "task-notification"}),
                    message("user", "Sender unknown", userType="external"))
        page, account = render(self.folder)
        self.assertIn(b"Wrote A.txt (Write)", page)
        self.assertIn(b"Claude Code notification", page)
        self.assertIn(b"Message with an unclear sender", page)
        entries = [(entry["line"], entry["kind"]) for entry in account["entries"]]
        self.assertEqual(entries, [(1, "tool call"), (2, "tool result"), (2, "human text"),
                                   (3, "notification"), (4, "user-role text")])
        self.check_page(page)

    def test_same_evidence_order_for_main_and_helper_user_rows(self):
        companion = self.folder / "session"
        companion.mkdir()
        helper = companion / "helper.jsonl"
        cases = [
            ({"isMeta": True}, "context"),
            ({"isSynthetic": True}, "context"),
            ({"promptSource": "system"}, "context"),
            ({"sourceToolAssistantUUID": "parent-tool"}, "context"),
            ({"queueTranscriptOnly": True}, "context"),
            ({"promptSource": "typed"}, "human text"),
            ({"turnOrigin": "human"}, "human text"),
            ({"origin": {"kind": "human"}}, "human text"),
            ({"origin": {"kind": "human"}, "isMeta": True}, "human text"),
            ({"origin": {"kind": "human"}, "isSynthetic": True}, "human text"),
            ({"origin": {"kind": "human"}, "queueTranscriptOnly": True}, "human text"),
            ({"origin": {"kind": "human"}, "sourceToolAssistantUUID": "parent-tool"}, "human text"),
            ({"promptSource": "typed", "isMeta": True}, "human text"),
            ({"turnOrigin": "human", "promptSource": "system"}, "human text"),
            ({"origin": {"kind": "task-notification"}, "promptSource": "typed"}, "notification"),
            ({"parentUuid": "a previous row"}, "user-role text"),
            ({}, "user-role text"),
        ]
        rows = [message("user", f"Sentence {index}", **(
            {"isSidechain": True, "parentUuid": None} | fields))
            for index, (fields, _) in enumerate(cases)]
        notification = "<task-notification>Quoted text</task-notification>"
        rows.extend((message("user", notification, turnOrigin="human"), message("user", notification)))
        write_lines(self.main, *rows)
        write_lines(helper, *rows)
        page, account = render(self.folder)
        expected = [kind for _, kind in cases] + ["human text", "notification"]
        for file, kinds in (("session.jsonl", expected),
                            ("session/helper.jsonl", expected[:-3] + ["helper task"] + expected[-2:])):
            self.assertEqual([entry["kind"] for entry in account["entries"] if entry["file"] == file], kinds)
        for label, count in ((b"Person", 20), (b"Claude Code context", 10),
                             (b"Message with an unclear sender", 3), (b"Task for the helper", 1)):
            self.assertEqual(page.count(b"<bdi>" + label + b"</bdi>"), count)

    def test_sidecar_inventory_agrees_with_fm_for_files_and_directories(self):
        fm = reference_fm()
        for transcript_is_file in (False, True):
            for sidecar_is_file in (False, True):
                with self.subTest(transcript=transcript_is_file, sidecar=sidecar_is_file):
                    folder = self.folder / f"{transcript_is_file}-{sidecar_is_file}"
                    # The companion itself can have a .jsonl suffix.
                    beside = folder / "session.jsonl"
                    beside.mkdir(parents=True)
                    main = folder / "session.jsonl.jsonl"
                    main.touch()
                    transcript = beside / "agent.jsonl"
                    sidecar = beside / "agent.meta.json"
                    for path, is_file in ((transcript, transcript_is_file), (sidecar, sidecar_is_file)):
                        if is_file:
                            path.write_text('{"description":"Name from sidecar"}\n', encoding="utf-8")
                        else:
                            path.mkdir()
                            write_lines(path / "nested.jsonl", message("assistant", "Still here"))
                    (beside / "other.txt").write_bytes(b"companion")
                    page, account = render(folder)
                    items = account["files"] + account["other_files"]
                    expected = {name: Path(path).stat().st_size
                                for name, path in fm.conversation_files(str(main))}
                    self.assertEqual({item["file"]: item["bytes"] for item in items}, expected)
                    self.assertEqual(len(items), len(expected))
                    if sidecar_is_file:
                        metadata, = [item for item in account["other_files"]
                                     if item["file"].endswith(".meta.json")]
                        kind = "helper metadata" if transcript_is_file else "companion file"
                        self.assertEqual(metadata["kind"], kind)
                    self.assertEqual(b"Name from sidecar" in page, transcript_is_file and sidecar_is_file)
                    self.check_page(page, main.name.encode())
                    self.check_coverage(account)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Uses a deep Linux fixture path")
    def test_deep_companion_tree_does_not_need_python_recursion(self):
        self.main.touch()
        companion = self.folder / "session"
        companion.mkdir()
        deepest = companion
        for _ in range(100):
            deepest /= "d"
            deepest.mkdir()
        nested = deepest / "helper.jsonl"
        write_lines(nested, message("assistant", "From a deep folder"))
        expected = [name for name, _ in reference_fm().conversation_files(str(self.main))]
        recursion = sys.getrecursionlimit()
        try:
            sys.setrecursionlimit(80)
            page, account = render(self.folder)
        finally:
            sys.setrecursionlimit(recursion)
        self.assertEqual([file["file"] for file in account["files"]], expected)
        self.assertIn(b"From a deep folder", page)
        self.check_coverage(account)

    def test_tool_result_names_hidden_content_and_keeps_visible_text(self):
        image = {"type": "image", "source": "image payload"}
        write_lines(self.main, result("image", [image]), result("unknown", {"value": "hidden dict data"}),
                    result("mixed", [{"type": "text", "text": "Visible result text"}, image,
                                     {"type": "future-part", "data": "hidden part data"}]),
                    result("empty", ""))
        page, account = render(self.folder)
        for words in (b"Image not shown here.", b"Result not shown here.",
                      b"Part of the result is not shown here.", b"Visible result text"):
            self.assertIn(words, page)
        self.assertEqual(page.count(b"No text was recorded here."), 1)
        for words in (b"image payload", b"hidden dict data", b"hidden part data"):
            self.assertNotIn(words, page)
        self.assertEqual(account["counts"]["result/image"], {"omitted": 2})
        self.assertEqual(account["counts"]["tool result content"], {"unrecognized": 1})
        self.assertEqual(account["counts"]["result/future-part"], {"unrecognized": 1})
        self.check_coverage(account)

    def test_helper_links_and_unmatched_helper(self):
        companion = self.folder / "session" / "subagents"
        companion.mkdir(parents=True)
        write_lines(self.main, call("Agent", "launch", description="Task & more"),
                    result("launch", "Helper started"))
        write_lines(companion / "agent-1.jsonl", message("assistant", "I completed the task."))
        (companion / "agent-1.meta.json").write_text(
            json.dumps({"description": "<Helper>", "toolUseId": "launch"}), encoding="utf-8")
        write_lines(companion / "agent-2.jsonl", message("assistant", "I am also here."))
        (companion / "agent-2.meta.json").write_text("{broken", encoding="utf-8")
        page, account = render(self.folder)
        self.assertIn(b'Read &lt;Helper&gt;</a>', page)
        self.assertIn(b'Back to the launch</a>', page)
        self.assertIn(b"Could not tell what started this helper.", page)
        self.assertIn(b"I am also here.", page)
        self.assertEqual(account["files"][1]["launch"]["line"], 1)
        self.assertIsNone(account["files"][2]["launch"])
        self.assertEqual(account["other_files"][1]["kind"], "unreadable helper metadata")
        self.check_page(page)
        self.check_coverage(account)

    def test_helpers_with_same_launch_are_both_unlinked(self):
        companion = self.folder / "session"
        companion.mkdir()
        write_lines(self.main, call("Agent", "shared"), result("shared", "Started"))
        for name in ("agent-1", "agent-2"):
            write_lines(companion / f"{name}.jsonl", message("assistant", name))
            (companion / f"{name}.meta.json").write_text(
                '{"toolUseId":"shared"}', encoding="utf-8")
        page, account = render(self.folder)
        self.assertEqual([file["launch"] for file in account["files"][1:]], [None, None])
        self.assertEqual(page.count(b"More than one helper claims this launch. No link was made."), 3)
        self.assertNotIn(b"Back to the launch", page)
        self.assertNotIn(b">Read agent-", page)
        self.check_page(page)

    def test_tool_titles_and_grouping_preserve_source_order(self):
        write_lines(self.main, call("Write", "writer", file_path=r"C:\work\note.txt", z=1, a=2),
                    {"type": "mode"}, result("writer", "Wrote note"),
                    call("Bash", "shell"), result("shell", "done"),
                    call("Agent", "launcher"), result("launcher", "launched"),
                    result("reverse", "Result first"), call("PrivateTool", "reverse"),
                    call("Write", "duplicate"), result("duplicate", "one"),
                    result("duplicate", "two"), call("Write", "error"), result("error", "Denied", is_error=True))
        page, account = render(self.folder)
        for title in (b"Wrote note.txt (Write)", b"Ran a command (Bash)", b"Started a helper (Agent)",
                      b"PrivateTool", b"Write a file (Write)", b"Tool reported an error"):
            self.assertIn(b"<bdi>" + title + b"</bdi>" if title != b"Tool reported an error" else title, page)
        self.assertEqual(page.count(b"Tool details are rearranged for reading."), 1)
        first_card = page.split(b'<article id="entry-1-1-1-0"', 1)[1].split(b"</article>", 1)[0]
        self.assertIn(b">Line 1</span>", first_card)
        self.assertIn(b">Line 3</span>", first_card)
        self.assertIn(b'id="entry-1-3-1-0"', first_card)
        self.assertLess(first_card.index(b"&quot;a&quot;"), first_card.index(b"&quot;z&quot;"))
        self.assertEqual(page.count(b'<div class="tool-result"'), 4)
        self.assertLess(page.index(b"Result first"), page.index(b'<article id="entry-1-9-1-0"'))
        self.assertIn(b'See request on line 9', page)
        self.check_coverage(account)
        self.check_page(page)

    def test_page_bounds_line_list_but_account_keeps_every_entry(self):
        rows = [{"type": kind} for _ in range(1_000)
                for kind in ("queue-operation", "mode")]
        rows += [{"type": f"future-{n:02d}"} for n in range(30)]
        write_lines(self.main, *rows)
        page, account = render(self.folder)
        self.assertEqual(page.count(b'<th scope="row">'), LINE_GROUP_LIMIT)
        self.assertEqual(page.count("… 992 more ranges …".encode()), 2)
        self.assertIn(b"1, 3, 5, 7, 9,", page)
        self.assertIn(b", 1995, 1997, 1999", page)
        self.assertIn(b"Line numbers for 8 more groups are left out", page)
        self.assertEqual(len(account["entries"]), len(rows))
        self.check_coverage(account)

    def test_unnamed_helper_print_and_navigation(self):
        companion = self.folder / "session"
        companion.mkdir()
        self.main.touch()
        write_lines(companion / ".jsonl", message("assistant", "Helper message"))
        (companion / ".meta.json").write_text('{"description":"  "}', encoding="utf-8")
        page, account = render(self.folder)
        self.assertEqual(page.count(b"Unnamed helper conversation"), 2)
        self.assertIn(b"Original file <bdi>session/.jsonl</bdi>", page)
        self.assertEqual(page.count(b'<a href="#top">Back to top</a>'), 3)
        self.assertIn(b"@media print", page)
        self.check_page(page)
        self.check_coverage(account)

    def test_reading_aids_and_machine_text(self):
        # v1.24: voices told apart, no heading per message, machine notices folded with their summary, no empty
        # inputs, plurals, a way through a long conversation and a marker where the Pause happened.
        notification = ("\n<task-notification>\n<task-id>t1</task-id>\n<status>stopped</status>\n"
                        "<summary>Helper & co stopped.</summary>\n</task-notification>")
        rows = [message("user", f"Question {n}", origin={"kind": "human"}) for n in range(3)]
        rows += [message("assistant", [{"type": "text", "text": "An answer"}]),
                 call("mcp__five-moves__pause", "pause-1", note="Waiting for you"), result("pause-1", "Paused. ok"),
                 call("Glob", "empty-input"), result("empty-input", "a.txt"),
                 call("Bash", "described", command="ls", description="List the files"), result("described", "a.txt"),
                 message("user", notification),
                 message("user", "<system-reminder>context</system-reminder>", isMeta=True),
                 message("user", "Last question", origin={"kind": "human"})]
        write_lines(self.main, *rows)
        page, account = render(self.folder)
        self.check_page(page)
        self.check_coverage(account)
        # Headings: the page's parts only (B3), not one per message or per tool step.
        self.assertEqual(page.count(b"<h3"), 2)  # About this copy: what was left out, and the one original file
        self.assertNotIn(b"<h4", page)
        self.assertEqual(page.count(b'class="entry dialogue person"'), 4)
        self.assertEqual(page.count(b'class="entry dialogue agent"'), 1)
        self.assertIn(b"<summary><bdi>Claude Code notification \xc2\xb7 Helper &amp; co stopped.</bdi>", page)
        self.assertIn(b"<summary><bdi>Claude Code context</bdi>", page)
        self.assertIn(b"&lt;task-notification&gt;", page)  # still there, folded
        self.assertIn(b"Ran a command (Bash) \xc2\xb7 List the files", page)
        self.assertNotIn(b">{}<", page)
        self.assertIn(b'<article id="entry-1-5-1-0" class="entry move-entry">', page)
        self.assertEqual(page.count(b"Waiting for you"), 1)  # the cover's move: its note at the top only
        self.assertIn(b'<a href="#move-heading">Agent\xe2\x80\x99s note</a>', page)
        self.assertIn(b'<details class="outline"><summary>Outline</summary>', page)
        self.assertIn(b'<li class="mark"><a href="#entry-1-5-1-0">', page)
        self.assertIn(b"5 messages \xc2\xb7 3 tool steps", page)
        short, _ = render(ARCHIVE_SAMPLE)
        self.assertNotIn(b'class="outline"', short)

    def test_note_shown_once_with_other_fields_and_repeated_ids(self):
        # K2: the note is left out of the shown request, the other fields kept; a repeated request of the cover's
        # move links to the note at the top instead of saying it again.
        write_lines(self.main, call(ARCHIVE_TOOL, "move-1", note="Keep this note", extra="Other field"),
                    call(ARCHIVE_TOOL, "move-1", note="Keep this note", extra="Other field"),
                    result("move-1", "Archived. ok"))
        page, account = render(self.folder)
        self.check_page(page)
        self.check_coverage(account)
        self.assertEqual(page.count(b"Keep this note"), 1)
        self.assertEqual(page.count(b"Other field"), 2)  # each request's own fields, folded under Request
        self.assertEqual(page.count(b'<a href="#move-heading">Agent\xe2\x80\x99s note</a>'), 2)
        self.assertNotIn(b"&quot;note&quot;", page)

    def test_note_with_other_fields_in_a_move_the_cover_does_not_show(self):
        write_lines(self.main, call("mcp__five-moves__pause", "pause-a", note="Pause note", extra="Pause field"),
                    result("pause-a", "Paused. ok"),
                    call(ARCHIVE_TOOL, "archive-a", note="Archive note"), result("archive-a", "Archived. ok"))
        page, _ = render(self.folder)
        self.check_page(page)
        self.assertEqual(page.count(b"Pause note"), 1)  # in its own card, not again in its request
        self.assertEqual(page.count(b"Archive note"), 1)
        self.assertIn(b"Pause field", page)

    def test_markup_in_a_notification_summary_and_in_outline_entries_is_escaped(self):
        hostile = 'Tom & "Jerry" > \'x\' &lt;b&gt;'
        tagged = "<task-notification><summary>a <img src=x> b</summary></task-notification>"
        rows = [message("user", f'<script>alert({n})</script> & "q{n}"', origin={"kind": "human"}) for n in range(4)]
        rows += [message("user", f"<task-notification><summary>{hostile}</summary></task-notification>"),
                 message("user", tagged)]
        write_lines(self.main, *rows)
        page, account = render(self.folder)
        parsed = self.check_page(page)  # no img, script or event attribute anywhere
        self.check_coverage(account)
        outline = page.split(b'<details class="outline">', 1)[1].split(b"</details>", 1)[0]
        self.assertEqual(outline.count(b"&lt;script&gt;alert("), 4)
        self.assertIn(b"&amp; &quot;q0&quot;", outline)
        self.assertNotIn(b"<script", page)
        self.assertIn("Claude Code notification · " + hostile, "".join(parsed.text))
        self.assertIn(b"Tom &amp; &quot;Jerry&quot; &gt; &#x27;x&#x27; &amp;lt;b&amp;gt;", page)
        # A summary holding markup gives no label text; the notification itself stays, escaped, in its fold.
        self.assertIn(b"&lt;img src=x&gt;", page)
        self.assertIn(b"<summary><bdi>Claude Code notification</bdi>", page)

    def test_times_across_midnight_out_of_order_and_missing(self):
        write_lines(self.main,
                    message("user", "Second", origin={"kind": "human"}, timestamp="2026-12-31T23:59:30.250Z"),
                    message("user", "First", origin={"kind": "human"}, timestamp="2026-12-31T22:10:00Z"),
                    message("assistant", "No time"),
                    message("assistant", "Next year", timestamp="2027-01-01T00:01:05+00:00"))
        page, _ = render(self.folder)
        self.check_page(page)
        self.assertIn(b"31 Dec 2026, 22:10 to 1 Jan 2027, 00:01", page)  # earliest to latest, not file order
        # The date is shown where it changes in file order; the exact time stays in the attributes.
        self.assertIn(b'<time datetime="2026-12-31T23:59:30.250000Z" title="2026-12-31 \xc2\xb7 23:59:30.25 UTC">'
                      b'31 Dec 2026, 23:59</time>', page)
        self.assertIn(b'title="2026-12-31 \xc2\xb7 22:10:00 UTC">22:10</time>', page)
        self.assertIn(b'>1 Jan 2027, 00:01</time>', page)

    def test_singular_words(self):
        write_lines(self.main, message("assistant", "x"))
        page, _ = render(self.folder)
        self.assertIn(b"1 line \xc2\xb7 ", page)
        self.assertIn(b"1 message", page)
        size = self.main.stat().st_size
        self.assertIn(f"{size:,} bytes".encode(), page)
        from reading import line_ranges, plural
        self.assertEqual(plural(1, "byte"), "1 byte")
        self.assertIn("… 1 more range …", line_ranges(range(1, 19, 2)))
        self.assertIn("… 2 more ranges …", line_ranges(range(1, 21, 2)))

    def test_empty_file(self):
        self.main.touch()
        page, account = render(self.folder)
        self.assertEqual(account["entries"], [])
        self.assertEqual(account["counts"], {})
        self.assertIn(b"There are no messages or tool steps to show here.", page)
        self.assertIn(b"No Archive or Pause was found", page)
        self.check_page(page)
        self.check_coverage(account)

    def test_windows_paths_as_native_input_and_recorded_text(self):
        # On Windows Path supplies a native Windows path. Elsewhere a literal
        # backslash directory also guards against treating input paths as URLs.
        folder = self.folder / ("Windows sample" if sys.platform == "win32" else r"C:\Archive sample")
        folder.mkdir()
        cwd = r"C:\Users\Sam\My work\é"
        write_lines(folder / "session.jsonl", message("user", "Bonjour", cwd=cwd))
        page, account = render(str(folder))
        self.assertIn(cwd.encode("utf-8"), page)
        self.assertEqual(account["files"][0]["file"], "session.jsonl")
        self.check_page(page)

    def test_explicit_main_file_and_relocation(self):
        write_lines(self.main, message("user", "Example"))
        write_lines(self.folder / "other.jsonl", message("user", "Do not include this"))
        with self.assertRaises(ValueError):
            render(self.folder)
        with self.assertRaises(ValueError):
            render(self.folder, main_file="../session.jsonl")
        kwargs = {"main_file": "session.jsonl", "checked_at": "2026-12-05T12:30:00Z",
                  "raw_digest": "example digest", "plugin_version": "example version"}
        expected = render(self.folder, **kwargs)
        moved = self.folder.with_name("relocated copy")
        shutil.copytree(self.folder, moved)
        self.assertEqual(render(moved, **kwargs), expected)
        self.assertNotIn(b"Do not include this", expected[0])

    def test_refuses_links_to_files_outside_copy(self):
        outside = self.folder.with_name("outside.jsonl")
        write_lines(outside, message("user", "outside text"))
        try:
            self.main.symlink_to(outside)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation is unavailable: {exc}")
        with self.assertRaises(OSError):
            render(self.folder)
        self.main.unlink()
        self.main.touch()
        helper_dir = self.folder / "session"
        helper_dir.mkdir()
        (helper_dir / "agent-outside.jsonl").symlink_to(outside)
        with self.assertRaises(OSError):
            render(self.folder)


if __name__ == "__main__":
    unittest.main(verbosity=2)
