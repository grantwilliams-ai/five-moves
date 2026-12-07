#!/usr/bin/env python3
"""Turn a finished Five Moves copy into a self-contained reading page."""

import argparse
from collections import Counter, defaultdict, deque
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import escape
from itertools import chain
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import quote_from_bytes


PAGE_NAME = "Read the conversation.html"
FORMAT_VERSION = 1
ARCHIVE_TOOL = "mcp__five-moves__archive"
PAUSE_TOOL = "mcp__five-moves__pause"
MOVES = {ARCHIVE_TOOL: "Archive", PAUSE_TOOL: "Pause"}
RECEIPTS = {"Archive": "Archived.", "Pause": "Paused."}
DETAIL_LIMIT = 8_000
DETAIL_HEAD = 4_000
DETAIL_TAIL = 1_000
META_LIMIT = 64 * 1024
LINE_GROUP_LIMIT = 24
LINE_RANGE_HEAD = 5
LINE_RANGE_TAIL = 3
BOOKKEEPING = {
    "api-request", "api-request-blob", "api-request-shape",
    "atis-latch", "attachment", "cost-state", "file-history-delta",
    "file-history-snapshot", "last-prompt", "mode", "permission-mode",
    "queue-operation", "tools-used",
}
ASSETS = {"image", "document", "audio", "video", "attachment"}
THINKING = {"thinking", "redacted_thinking"}
ACTION_LABELS = {"omitted": "Left out", "shortened": "Cut short",
                 "unreadable": "Could not read", "unrecognized": "Format not understood"}
TOOL_TITLES = {
    "Write": ("Write a file", "Wrote"),
    "Edit": ("Edit a file", "Edited"),
    "Read": ("Read a file", "Read"),
    "Bash": ("Run a command", "Ran a command"),
    "Agent": ("Start a helper", "Started a helper"),
    "Task": ("Start a helper", "Started a helper"),
    "Glob": ("Look for files", "Looked for files"),
    "Grep": ("Search file contents", "Searched file contents"),
}
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\ud800-\udfff"
                     r"\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
BY_DESCRIPTOR = (os.open in os.supports_dir_fd and os.listdir in os.supports_fd
                 and os.stat in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW"))
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
DIRECTORY = getattr(os, "O_DIRECTORY", 0)
NONBLOCK = getattr(os, "O_NONBLOCK", 0)
BINARY = getattr(os, "O_BINARY", 0)


def html(value):
    """Escape data for a text node. Show controls that can hide or reorder text."""
    value = value.replace("\r\n", "\n")
    return escape(CONTROL.sub(lambda m: f"⟦U+{ord(m[0]):04X}⟧", value))


def string(value):
    return value if isinstance(value, str) else ""


def obj(value):
    return value if isinstance(value, dict) else {}


def utc(value):
    """Normalize a recorded timestamp with an explicit offset, independently of the host."""
    try:
        text = string(value)
        parsed = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
        if parsed.tzinfo is not None:
            return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except (ValueError, OverflowError):
        pass
    return ""


def time_html(stamp):
    if not stamp:
        return ""
    clock = stamp[11:-1]
    if "." in clock:
        clock = clock.rstrip("0").rstrip(".")
    return f'<time datetime="{stamp}">{stamp[:10]} · {clock} UTC</time>'


def label_kind(value):
    if not isinstance(value, str) or not value:
        return "(missing or invalid type)"
    return value


def receipt_text(content):
    """The exact join used by fm.py's text_of, including the leading spaces."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b["text"] for b in content
                        if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def plain(info, kind):
    return kind(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400


class Directory:
    """Read a directory relative to its open descriptor where Python supports it."""

    def __init__(self, path, fd):
        self.path = path
        self.fd = fd

    def names(self):
        return sorted(os.listdir(self.fd if self.fd is not None else self.path))

    def stat(self, name):
        if self.fd is not None:
            return os.stat(name, dir_fd=self.fd, follow_symlinks=False)
        return (self.path / name).lstat()

    @contextmanager
    def child(self, name, *, directory=False):
        kind = stat.S_ISDIR if directory else stat.S_ISREG
        path = self.path / name
        if not plain(self.stat(name), kind):
            raise OSError(f"Expected a plain {'folder' if directory else 'file'} at {name!r}")
        if directory and self.fd is None:
            yield Directory(path, None)
            return
        flags = os.O_RDONLY | NOFOLLOW | (DIRECTORY if directory else NONBLOCK | BINARY)
        fd = (os.open(name, flags, dir_fd=self.fd) if self.fd is not None
              else os.open(path, flags))
        try:
            if not plain(os.fstat(fd), kind):
                raise OSError(f"Source changed while opening {name!r}")
            if directory:
                yield Directory(path, fd)
            else:
                with os.fdopen(fd, "rb", closefd=False) as stream:
                    yield stream
        finally:
            os.close(fd)


@contextmanager
def copy_directory(path):
    path = Path(path)
    if not plain(path.lstat(), stat.S_ISDIR):
        raise OSError("Expected a plain finished-copy folder")
    fd = os.open(path, os.O_RDONLY | DIRECTORY | NOFOLLOW) if BY_DESCRIPTOR else None
    try:
        yield Directory(path, fd)
    finally:
        if fd is not None:
            os.close(fd)


@dataclass
class Source:
    number: int
    file: str
    size: int
    lines: int = 0
    line_counts: Counter = field(default_factory=Counter)
    metadata: dict = field(default_factory=dict)
    launch: "Where | None" = None
    launch_note: str = ""
    entries: list = field(default_factory=list)

    @property
    def conversation(self):
        return f"conversation-{self.number}"

    @property
    def helper(self):
        return self.number != 1

    @property
    def title(self):
        if self.helper:
            return (string(self.metadata.get("description")).strip()
                    or self.file.rsplit("/", 1)[-1][:-6].strip()
                    or "Unnamed helper conversation")
        return "Main conversation"


@dataclass(frozen=True)
class Where:
    source: int
    file: str
    line: int
    block: int = 0
    part: int = 0

    @property
    def anchor(self):
        return f"entry-{self.source}-{self.line}-{self.block}-{self.part}"

    def as_dict(self):
        result = {"file": self.file, "line": self.line}
        if self.block:
            result["block"] = self.block
        if self.part:
            result["part"] = self.part
        return result


@dataclass
class Entry:
    where: Where
    kind: str
    action: str
    label: str = ""
    text: str = ""
    stamp: str = ""
    tail: str = ""
    omitted: int = 0
    size: int = 0
    closed: bool = False
    tool_id: str = ""
    tool: str = ""
    note: str = ""
    error: bool = False
    subject: str = ""
    filename: str = ""
    hidden_assets: tuple = ()
    hidden_other: bool = False
    text_present: bool = False

    def as_dict(self):
        result = {**self.where.as_dict(), "kind": self.kind, "action": self.action}
        if self.omitted:
            result["omitted_characters"] = self.omitted
        if self.size:
            result["line_bytes"] = self.size
        if self.kind in THINKING:
            result["readable_thinking_in_raw"] = self.text_present
        return result

    @property
    def visible(self):
        return (bool(self.label) or self.kind == "tool result") and (
            self.action in {"shown", "shortened"} or self.kind in ASSETS)


class Conversation:
    def __init__(self):
        self.sources = []
        self.other_files = []
        self.calls = defaultdict(list)
        self.receipts = defaultdict(list)
        self.claude = []
        self.cwd = ""
        self.first_time = ""

    def add(self, source, where, kind, action="shown", *, limit=False, **fields):
        entry = Entry(where, kind, action, **fields)
        if limit and len(entry.text) > DETAIL_LIMIT:
            entry.action = "shortened"
            entry.omitted = len(entry.text) - DETAIL_HEAD - DETAIL_TAIL
            entry.tail = entry.text[-DETAIL_TAIL:]
            entry.text = entry.text[:DETAIL_HEAD]
        source.entries.append(entry)
        return entry

    def collect_evidence(self, source, line, message, raw, stamp):
        # Keep in step with fm.py archives_held. In particular the outer row type,
        # file, and order are immaterial, and the wanted ID must occur in the raw line.
        blocks = message.get("content")
        if not isinstance(blocks, list):
            return
        role = message.get("role")
        for index, item in enumerate(blocks, 1):
            block = obj(item)
            kind = block.get("type")
            if kind == "tool_use" and role == "assistant":
                move = MOVES.get(string(block.get("name")))
                tool_id = string(block.get("id"))
                if move and raw_has_id(raw, tool_id):
                    where = Where(source.number, source.file, line, index)
                    self.calls[move, tool_id].append(
                        (where, stamp, string(obj(block.get("input")).get("note"))))
            elif kind == "tool_result" and role == "user" and block.get("is_error") is not True:
                tool_id = string(block.get("tool_use_id"))
                if raw_has_id(raw, tool_id):
                    body = receipt_text(block.get("content"))
                    for move, prefix in RECEIPTS.items():
                        if body.startswith(prefix):
                            where = Where(source.number, source.file, line, index)
                            self.receipts[move, tool_id].append(where)

    def read_transcript(self, directory, name, relative, info, metadata):
        source = Source(len(self.sources) + 1, relative, info.st_size,
                        metadata=metadata)
        self.sources.append(source)
        with directory.child(name) as stream:
            for number, raw in enumerate(stream, 1):
                source.lines = number
                where = Where(source.number, source.file, number)
                start = len(source.entries)
                try:
                    row = json.loads(raw)
                except (ValueError, RecursionError):
                    self.add(source, where, "JSON line", "unreadable", size=len(raw))
                else:
                    self.read_row(source, where, row, raw)
                actions = {entry.action for entry in source.entries[start:]}
                # One classification per physical line, even if some of its parts
                # had different outcomes. The entry ledger retains all outcomes.
                for action in ("shortened", "shown", "unreadable", "unrecognized", "omitted"):
                    if action in actions:
                        source.line_counts[action] += 1
                        break

    def read_row(self, source, where, row, raw):
        if not isinstance(row, dict):
            self.add(source, where, "non-object JSON", "unrecognized")
            return
        version = string(row.get("version"))
        if version and version not in self.claude:
            self.claude.append(version)
        if not source.helper and not self.cwd:
            self.cwd = string(row.get("cwd"))
        stamp = utc(row.get("timestamp"))
        if stamp and not self.first_time and not source.helper:
            self.first_time = stamp
        message = obj(row.get("message"))
        self.collect_evidence(source, where.line, message, raw, stamp)
        kind = label_kind(row.get("type"))
        if kind in BOOKKEEPING:
            self.add(source, where, kind, "omitted")
        elif kind == "system":
            self.system_row(source, where, row, stamp)
        elif kind in {"user", "assistant"} and message.get("role") == kind:
            self.message_row(source, where, row, message.get("content"), stamp)
        else:
            self.add(source, where, kind, "unrecognized")

    def system_row(self, source, where, row, stamp):
        plugin = obj(row.get("pluginRow"))
        name = string(plugin.get("name"))
        text = string(row.get("content"))
        subtype = label_kind(row.get("subtype"))
        ending = obj(obj(row.get("promptSubmitEnding")).get("ending"))
        dropped = ending.get("kind") == "dropped_by_hook"
        if text or dropped:
            label = "Message not kept" if dropped else "Notice from the session"
            self.add(source, where, "system notice", label=label, text=text,
                     stamp=stamp, closed=True, limit=True)
        elif plugin.get("plugin") == "five-moves" and name in {
            "five-moves.check", "five-moves.hold", "five-moves.release"
        }:
            self.add(source, where, name, "omitted")
        elif subtype == "turn_duration":
            self.add(source, where, "system/turn_duration", "omitted")
        else:
            self.add(source, where, f"system/{subtype}", "unrecognized")

    def message_row(self, source, where, row, content, stamp):
        label, kind = speaker(source, row, content)
        if isinstance(content, str):
            self.add(source, where, kind, "shown" if content else "omitted",
                     label=label, text=content, stamp=stamp)
        elif isinstance(content, list) and content:
            for index, block in enumerate(content, 1):
                location = Where(source.number, source.file, where.line, index)
                self.message_block(source, location, obj(block), kind, label, stamp)
        else:
            action = "omitted" if content == [] else "unrecognized"
            self.add(source, where, f"{row['type']} content", action)
        if "toolUseResult" in row:
            self.add(source, where, "auxiliary tool result data", "omitted")

    def message_block(self, source, where, block, speaker_kind, label, stamp):
        kind = label_kind(block.get("type"))
        if kind == "text":
            value = block.get("text")
            action = "shown" if isinstance(value, str) and value else "omitted" if value == "" else "unrecognized"
            self.add(source, where, speaker_kind, action, label=label, text=string(value), stamp=stamp)
        elif kind in THINKING:
            self.add(source, where, kind, "omitted", text_present=bool(string(block.get("thinking"))))
        elif kind in ASSETS:
            self.add(source, where, kind, "omitted",
                     label=f"{kind.capitalize()} not shown here", stamp=stamp)
        elif kind == "tool_use" and speaker_kind == "agent text":
            self.tool_use(source, where, block, stamp)
        elif kind == "tool_result" and speaker_kind != "agent text":
            self.tool_result(source, where, block, stamp)
        else:
            self.add(source, where, f"block/{kind}", "unrecognized")

    def tool_use(self, source, where, block, stamp):
        tool = string(block.get("name"))
        move = MOVES.get(tool)
        value = block.get("input")
        fields = obj(value)
        note = string(fields.get("note")) if move else ""
        subject = next((fields[key] for key in ("description", "file_path")
                        if isinstance(fields.get(key), str) and fields[key]), "")
        filename = re.split(r"[/\\]", string(fields.get("file_path")))[-1]
        if len(filename) > 120 or "\n" in filename or "\r" in filename:
            filename = ""
        if len(subject) > 120 or "\n" in subject or "\r" in subject:
            subject = ""
        try:
            text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) if "input" in block else ""
        except RecursionError:
            self.add(source, where, "tool input", "unreadable")
            text = ""
        self.add(source, where, "move call" if move else "tool call",
                 label=move or tool or "Unnamed tool", stamp=stamp, tool=tool,
                 tool_id=string(block.get("id")), text=text, note=note,
                 subject=subject, filename=filename, limit=True, closed=True)

    def tool_result(self, source, where, block, stamp):
        value = block.get("content")
        parts = []
        hidden_assets = set()
        hidden_other = False
        if isinstance(value, list):
            for index, item in enumerate(value, 1):
                kind = label_kind(obj(item).get("type"))
                if kind == "text" and isinstance(item.get("text"), str):
                    parts.append(item["text"])
                    continue
                location = Where(source.number, source.file, where.line, where.block, index)
                action = "omitted" if kind in ASSETS or kind in THINKING else "unrecognized"
                self.add(source, location, f"result/{kind}" if kind not in THINKING else kind,
                         action, text_present=bool(string(obj(item).get("thinking"))))
                if kind in ASSETS:
                    hidden_assets.add(kind)
                else:
                    hidden_other = True
        elif isinstance(value, str):
            parts = [value]
        else:
            self.add(source, where, "tool result content", "unrecognized")
            hidden_other = True
        self.add(source, where, "tool result", text="\n".join(parts),
                 stamp=stamp, tool_id=string(block.get("tool_use_id")),
                 hidden_assets=tuple(sorted(hidden_assets)), hidden_other=hidden_other,
                 error=block.get("is_error") is True, limit=True, closed=True)

    def read_folder(self, directory, main_file):
        names = directory.names()
        candidates = [name for name in names if name.endswith(".jsonl")
                      and not plain(directory.stat(name), stat.S_ISDIR)]
        if main_file is None:
            if len(candidates) != 1:
                raise ValueError("Expected one top-level .jsonl file. Select it with main_file.")
            main_file = candidates[0]
        elif main_file not in candidates:
            raise ValueError("main_file must name a top-level .jsonl file in the copy.")
        self.read_transcript(directory, main_file, main_file, directory.stat(main_file), {})
        stem = main_file[:-6]
        if stem and stem in names:
            with directory.child(stem, directory=True) as helpers:
                self.read_helpers(helpers, stem)

    def read_helpers(self, directory, prefix):
        folders = iter(self.read_helper_level(directory, prefix))
        parents = []
        try:
            while True:
                name = next(folders, None)
                if name is None:
                    if not parents:
                        return
                    scope, directory, prefix, folders = parents.pop()
                    scope.close()
                    continue
                scope = ExitStack()
                parents.append((scope, directory, prefix, folders))
                directory = scope.enter_context(directory.child(name, directory=True))
                prefix = f"{prefix}/{name}"
                folders = iter(self.read_helper_level(directory, prefix))
        finally:
            for scope, *_ in reversed(parents):
                scope.close()

    def read_helper_level(self, directory, prefix):
        files = {}
        folders = []
        for name in directory.names():
            info = directory.stat(name)
            if plain(info, stat.S_ISDIR):
                folders.append(name)
            elif plain(info, stat.S_ISREG):
                files[name] = info
            else:
                raise OSError(f"Expected a plain copy member at {prefix + '/' + name!r}")
        sidecars = set()
        for name, info in files.items():
            if name.endswith(".jsonl"):
                sidecar = name[:-6] + ".meta.json"
                metadata = {}
                if sidecar in files:
                    metadata = self.read_metadata(directory, sidecar, f"{prefix}/{sidecar}")
                    sidecars.add(sidecar)
                self.read_transcript(directory, name, f"{prefix}/{name}", info, metadata)
        for name, info in files.items():
            if not name.endswith(".jsonl") and name not in sidecars:
                self.other_files.append({"file": f"{prefix}/{name}", "bytes": info.st_size,
                                         "kind": "companion file"})
        return folders

    def read_metadata(self, directory, name, relative):
        status = "helper metadata"
        data = {}
        with directory.child(name) as stream:
            raw = stream.read(META_LIMIT + 1)
            if len(raw) > META_LIMIT:
                status = "helper metadata over 64 KiB"
            else:
                try:
                    value = json.loads(raw)
                except (ValueError, RecursionError):
                    status = "unreadable helper metadata"
                else:
                    if isinstance(value, dict):
                        data = value
                    else:
                        status = "unrecognized helper metadata"
            size = os.fstat(stream.fileno()).st_size
        self.other_files.append({"file": relative, "bytes": size, "kind": status})
        return data


def raw_has_id(raw, tool_id):
    try:
        # A quick filter on the raw line only: a line whose JSON spells the id with \u escapes
        # could not be found by its bytes, so any line holding a \u escape is let through, as in fm.py's
        # archives_held. Which call it is comes from the parsed id, not from this.
        return bool(tool_id) and (tool_id.encode("utf-8") in raw or b"\\u" in raw)
    except UnicodeError:
        return False


def speaker(source, row, content):
    if row["type"] == "assistant":
        return ("Helper" if source.helper else "Agent"), "agent text"
    origin = obj(row.get("origin")).get("kind")
    prompt_source = row.get("promptSource")
    if origin == "task-notification":
        return "Claude Code notification", "notification"
    if origin == "human" or prompt_source == "typed" or row.get("turnOrigin") == "human":
        return "Person", "human text"
    if (isinstance(content, str) and content.startswith("<task-notification>")
            and content.rstrip().endswith("</task-notification>")):
        return "Claude Code notification", "notification"
    if (row.get("isMeta") is True or row.get("isSynthetic") is True or prompt_source == "system"
            or row.get("queueTranscriptOnly") is True or row.get("sourceToolAssistantUUID")):
        return "Claude Code context", "context"
    if (source.helper and row.get("isSidechain") is True
            and "parentUuid" in row and row["parentUuid"] is None):
        return "Task for the helper", "helper task"
    return "Message with an unclear sender", "user-role text"


def original_line(where):
    return (f'<span class="source-ref">Line {where.line} of '
            f'<bdi>{html(where.file)}</bdi></span>')


def entry_link(where, label):
    return f'<a href="#{where.anchor}">{html(label)}</a>'


def words(text, css="words"):
    return f'<div class="{css}" dir="auto">{html(text)}</div>'


def result_notice(entry):
    messages = [f"{kind.capitalize()} not shown here." for kind in entry.hidden_assets]
    if entry.hidden_other:
        messages.append("Part of the result is not shown here." if entry.text
                        else "Result not shown here.")
    return " ".join(messages)


def detail_text(entry):
    notice = result_notice(entry)
    body = f'<p class="muted">{notice}</p>' if notice else ""
    if not entry.text:
        return body or '<p class="muted">No text was recorded here.</p>'
    first = words(entry.text, "payload")
    if not entry.omitted:
        return first + body
    return (f'{first}<p class="cut">{entry.omitted:,} characters left out here. '
            f'See line {entry.where.line} of the original file for the full text.</p>'
            f'{words(entry.tail, "payload")}{body}')


def tool_links(conversation):
    calls, results = defaultdict(list), defaultdict(list)
    for source in conversation.sources:
        for entry in source.entries:
            if not entry.tool_id:
                continue
            key = source.number, entry.tool_id
            if entry.kind in {"tool call", "move call"}:
                calls[key].append(entry)
            elif entry.kind == "tool result":
                results[key].append(entry)
    return calls, results


def link_helpers(conversation, calls):
    by_id = defaultdict(list)
    for (_, tool_id), entries in calls.items():
        for entry in entries:
            if entry.tool in {"Agent", "Task"}:
                by_id[tool_id].append(entry.where)
    claims = defaultdict(list)
    for source in conversation.sources[1:]:
        parent = string(source.metadata.get("toolUseId"))
        if parent:
            claims[parent].append(source)
    children = {}
    launch_notes = {}
    for parent, sources in claims.items():
        matches = by_id.get(parent, ())
        if len(sources) > 1:
            note = "More than one helper claims this launch. No link was made."
        elif len(matches) > 1:
            note = "More than one launch matches this helper. No link was made."
        elif matches and matches[0].source != sources[0].number:
            sources[0].launch = matches[0]
            children[matches[0]] = sources[0]
            continue
        else:
            continue
        for source in sources:
            source.launch_note = note
        for where in matches:
            launch_notes[where] = note
    return children, launch_notes


def move_record(conversation, archive_tool_id):
    detected = list(conversation.calls)
    if archive_tool_id is not None:
        key = "Archive", archive_tool_id
    else:
        archives = [key for key in detected if key[0] == "Archive"]
        candidates = archives or [key for key in detected if key[0] == "Pause"]
        if len(candidates) != 1:
            return None, bool(candidates)
        key = candidates[0]
    return key, False


def cover_move(conversation, key, ambiguous):
    if ambiguous:
        return ("Several moves were recorded",
                "<p>See the conversation below for each move.</p>", "")
    if key is None:
        return ("Saved conversation", "<p>No Archive or Pause was found in these files.</p>", "")
    move, _ = key
    calls = conversation.calls.get(key, ())
    if not calls:
        return ("Archive", "<p>The Archive request could not be found in these files.</p>", "")
    where, stamp, note = calls[0]
    if where.source == 1:
        actor = "The agent"
    else:
        helper = conversation.sources[where.source - 1]
        actor = (f'The helper <a href="#{helper.conversation}">“<bdi>{html(helper.title)}</bdi>”</a>')
    if move == "Archive":
        purpose = "end this session and keep its record"
    else:
        purpose = "stop here and keep the session as it was"
    confirmed = bool(conversation.receipts.get(key))
    choice = "chose" if confirmed else "asked for"
    body = f'<p>{actor} {choice} {move} to {purpose}.</p>'
    if any(other_note != note for _, _, other_note in calls):
        body += '<p>Several requests match this move and their notes differ.</p>'
    elif note:
        body += f'<blockquote dir="auto"><strong>Agent’s note</strong> {html(note)}</blockquote>'
    if not confirmed:
        body += f'<p>These files contain no confirmation that {move} took effect.</p>'
    shown = any(entry.where == where and entry.kind == "move call"
                for entry in conversation.sources[where.source - 1].entries)
    refs = time_html(stamp)
    if shown:
        refs += entry_link(where, "See the request")
    if refs:
        body += f'<div class="move-refs">{refs}</div>'
    return move, body, stamp


def tool_title(entry, result):
    labels = TOOL_TITLES.get(entry.tool)
    if labels is None:
        return f"{entry.label} · {entry.subject}" if entry.subject else entry.label
    pending, completed = labels
    label = completed if result and not result.error else pending
    if entry.tool in {"Write", "Read", "Edit"} and result and not result.error:
        label += f" {entry.filename}" if entry.filename else " a file"
    elif entry.tool in {"Agent", "Task"} and entry.subject:
        label += f" · {entry.subject}"
    return f"{label} ({entry.tool})"


def entry_meta(entry):
    return f'<div class="entry-meta">{time_html(entry.stamp)}{original_line(entry.where)}</div>'


def render_entry(entry, calls, results, children, launch_notes, conversation, paired=None):
    where = entry.where
    label = entry.label
    links = []
    statuses = []
    key = where.source, entry.tool_id
    if entry.kind == "tool call":
        peers = results.get(key, ())
        result = peers[0] if len(peers) == 1 and len(calls[key]) == 1 else None
        label = tool_title(entry, result)
        if paired is None:
            links.extend(entry_link(peer.where, f"See result on line {peer.where.line}") for peer in peers)
        else:
            if paired.error:
                statuses.append("Tool reported an error")
            if not paired.text and (notice := result_notice(paired)):
                statuses.append(notice)
        if where in children:
            source = children[where]
            links.append(f'<a href="#{source.conversation}">Read {html(source.title)}</a>')
        if where in launch_notes:
            links.append(f'<span>{launch_notes[where]}</span>')
    elif entry.kind == "move call":
        move_key = entry.label, entry.tool_id
        recorded = any(location == where for location, _, _ in conversation.calls.get(move_key, ()))
        confirmations = conversation.receipts.get(move_key, ()) if recorded else ()
        links.extend(f'<span>Confirmation · {original_line(location)}</span>' for location in confirmations)
    elif entry.kind == "tool result":
        peers = calls.get(key, ())
        label = f"{peers[0].label} result" if len(peers) == 1 else "Tool result"
        if entry.error:
            statuses.append("Tool reported an error")
        if not entry.text and (notice := result_notice(entry)):
            statuses.append(notice)
        links.extend(entry_link(peer.where, f"See request on line {peer.where.line}") for peer in peers)

    escaped_label = f'<bdi>{html(label)}</bdi>'
    meta = entry_meta(entry)
    related = f'<div class="related">{"".join(links)}</div>' if links else ""
    if entry.closed:
        badge = "".join(f'<span class="status">{status}</span>' for status in statuses)
        note = f'<blockquote dir="auto">{html(entry.note)}</blockquote>' if entry.note else ""
        body = note + detail_text(entry)
        if paired:
            body = (f'<h4>Request</h4>{body}'
                    f'<div class="tool-result" id="{paired.where.anchor}"><h4>Result</h4>'
                    f'{entry_meta(paired)}{detail_text(paired)}</div>')
        content = f'<details><summary>{escaped_label}{badge}</summary><div class="detail-body">{body}</div></details>'
    else:
        tag = "p" if entry.action == "omitted" else "h3"
        content = f'<{tag} class="speaker">{escaped_label}</{tag}>'
        if entry.text:
            content += words(entry.text)
    style = "entry technical" if entry.closed else "entry dialogue"
    if entry.kind == "move call":
        style += " move-entry"
    return f'<article id="{where.anchor}" class="{style}">{meta}{content}{related}</article>'


def render_thread(source, calls, results, children, launch_notes, conversation):
    visible = [entry for entry in source.entries if entry.visible]
    cards = []
    skip_next = False
    for index, entry in enumerate(visible):
        if skip_next:
            skip_next = False
            continue
        paired = None
        if entry.kind == "tool call" and entry.tool_id and index + 1 < len(visible):
            key = source.number, entry.tool_id
            peers = results.get(key, ())
            if len(calls[key]) == len(peers) == 1 and peers[0] is visible[index + 1]:
                paired = peers[0]
                skip_next = True
        cards.append(render_entry(entry, calls, results, children, launch_notes, conversation, paired))
    body = "".join(cards) or '<p class="muted">There are no messages or tool steps to show here.</p>'
    if source.helper:
        info = [f'<span>Original file <bdi>{html(source.file)}</bdi></span>']
        for label, key in (("Type", "agentType"), ("Model", "model")):
            value = string(source.metadata.get(key))
            if value:
                info.append(f'<span>{label} <bdi>{html(value)}</bdi></span>')
        if source.launch:
            info.append(entry_link(source.launch, "Back to the launch"))
        else:
            info.append(f"<span>{source.launch_note or 'Could not tell what started this helper.'}</span>")
        metadata = f'<div class="section-meta">{"".join(info)}</div>'
    else:
        metadata = ""
    return (f'<section class="thread" id="{source.conversation}">'
            f'<h2><bdi>{html(source.title)}</bdi></h2>{metadata}'
            f'<div class="entries">{body}</div>'
            '<p class="back"><a href="#top">Back to top</a></p></section>')


def line_ranges(numbers):
    ordered = sorted(set(numbers))
    if not ordered:
        return ""
    start = end = ordered[0]
    first = []
    last = deque(maxlen=LINE_RANGE_TAIL)
    count = 0
    for line in chain(ordered[1:], (None,)):
        if line == end + 1:
            end = line
            continue
        group = str(start) if start == end else f"{start}–{end}"
        (first if count < LINE_RANGE_HEAD else last).append(group)
        count += 1
        start = end = line
    hidden = count - len(first) - len(last)
    if hidden:
        first.append(f"… {hidden:,} more ranges …")
    return ", ".join([*first, *last])


def render_source(source, group_budget):
    out = [f'<div class="original-file"><h3><bdi>{html(source.file)}</bdi></h3>'
           f'<p class="muted">{source.lines:,} lines · {source.size:,} bytes</p>']
    exceptions = defaultdict(list)
    for entry in source.entries:
        if entry.action != "shown":
            exceptions[entry.action, entry.kind].append(entry.where.line)
    shown = sorted(exceptions)[:group_budget]
    if shown:
        out.append('<details><summary>Which lines were affected</summary><div class="detail-body">'
                   '<table><thead><tr><th scope="col">Kind of entry</th><th scope="col">What happened</th>'
                   '<th scope="col">Parts</th><th scope="col">Lines in this file</th></tr></thead><tbody>')
        for action, kind in shown:
            lines = exceptions[action, kind]
            label = kind if len(kind) <= 120 else kind[:119] + "…"
            out.append(f'<tr><th scope="row"><bdi>{html(label)}</bdi></th><td>{ACTION_LABELS[action]}</td>'
                       f'<td>{len(lines):,}</td><td>{line_ranges(lines)}</td></tr>')
        out.append("</tbody></table></div></details>")
    hidden = len(exceptions) - len(shown)
    if hidden:
        out.append(f'<p class="muted">Line numbers for {hidden:,} more '
                   f'{"group are" if hidden == 1 else "groups are"} left out of this list.</p>')
    out.append("</div>")
    return "".join(out), group_budget - len(shown)


def rendering_notes(conversation, counts, plugin_version):
    omitted = sum(c.get("omitted", 0) for c in counts.values())
    unread = sum(c.get("unreadable", 0) for c in counts.values())
    unknown = sum(c.get("unrecognized", 0) for c in counts.values())
    shortened = sum(c.get("shortened", 0) for c in counts.values())
    thinking = [entry for source in conversation.sources for entry in source.entries
                if entry.kind in THINKING]
    out = ['<section id="rendering-notes" class="notes"><h2>About this copy</h2>',
           '<p class="print-tip">Open any folded sections you want to include before printing.</p>',
           '<h3>What this page left out</h3>',
           f'<p>This page left out {omitted:,} parts and cut {shortened:,} short. '
           f'It could not read {unread:,} parts or understand the format of {unknown:,} others.</p>',
           '<p class="muted">One line can hold several parts. Attachments and Claude Code’s extra records '
           'stay in the original files. Long lists of line numbers are shortened here.</p>']
    if thinking:
        count = len(thinking)
        readable = sum(entry.text_present for entry in thinking)
        out.append(f'<p>Private notes left out: {count:,} '
                   f'{"part" if count == 1 else "parts"}. {readable:,} contained readable text.</p>')
    budget = LINE_GROUP_LIMIT
    for source in conversation.sources:
        section, budget = render_source(source, budget)
        out.append(section)
    if conversation.other_files:
        out.append('<details><summary>Other original files</summary><ul class="file-list">')
        for item in conversation.other_files:
            out.append(f'<li><bdi>{html(item["file"])}</bdi> · '
                       f'{item["bytes"]:,} bytes · {item["kind"]}</li>')
        out.append("</ul></details>")
    fields = [
        ("Folder Claude Code was using", conversation.cwd),
        ("Claude Code versions in the original files", ", ".join(conversation.claude)),
        ("Five Moves version", plugin_version),
        ("Reading page format", str(FORMAT_VERSION)),
    ]
    out.append('<details><summary>Folder and software details</summary><dl>')
    for name, value in fields:
        if value:
            out.append(f'<dt>{name}</dt><dd><bdi>{html(value)}</bdi></dd>')
    out.append('</dl></details><p class="back"><a href="#top">Back to top</a></p></section>')
    return "".join(out)


STYLE = """
:root {
  color-scheme: light dark;
  --page: #f4f5f2;
  --surface: #fff;
  --ink: #182825;
  --muted: #505f5b;
  --line: #cbd3cd;
  --accent: #166353;
  --tint: #e7f2ea;
  --cut: #70461d;
  --mono: ui-monospace, "Cascadia Mono", "SFMono-Regular", Consolas, monospace;
  font-family: system-ui, sans-serif;
  font-size: 100%;
}
@media (prefers-color-scheme: dark) {
  :root {
    --page: #151d1b;
    --surface: #1e2926;
    --ink: #e8eee9;
    --muted: #b9c8bf;
    --line: #45584e;
    --accent: #9adcc7;
    --tint: #253b33;
    --cut: #f2ca9b;
  }
}
* { box-sizing: border-box; }
html { scroll-padding-block: 1.5rem; }
body { margin: 0; background: var(--page); color: var(--ink); line-height: 1.6; }
main { max-inline-size: 57rem; margin-inline: auto; padding: clamp(1rem, 4vw, 3rem); }
h1, h2, h3, h4, p, blockquote { margin: 0; }
h1, h2, h3 { line-height: 1.2; overflow-wrap: anywhere; }
h1 { font-size: clamp(1.85rem, 4.5vw, 2.8rem); letter-spacing: -.045em; }
h2 { font-size: clamp(1.45rem, 4vw, 2rem); letter-spacing: -.035em; }
h3 { font-size: 1rem; }
a { color: var(--accent); text-underline-offset: .18em; }
a:focus-visible, summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 4px; }
:target { outline: 2px solid var(--accent); outline-offset: 4px; }
.masthead { padding-block: .15rem .9rem; }
.subhead { color: var(--muted); margin-block-start: .25rem; font-size: .9rem; }
.move {
  padding: .7rem 1rem;
  border: 1px solid var(--line); border-inline-start: .32rem solid var(--accent);
  border-radius: .65rem; background: var(--tint); overflow-wrap: anywhere;
}
.move h2 { font-size: 1.35rem; margin-block-end: .25rem; }
blockquote { white-space: pre-wrap; }
.move blockquote { margin-block-start: .3rem; }
.move blockquote strong { color: var(--accent); margin-inline-end: .35rem; }
.move-refs, nav, .section-meta, .related { display: flex; flex-wrap: wrap; gap: .25rem 1rem; }
.move-refs, .section-meta, .related { color: var(--muted); font-size: .875rem; }
.move-refs { margin-block-start: .25rem; }
.guidance { margin-block: .75rem; color: var(--muted); overflow-wrap: anywhere; }
.guidance p + p { margin-block-start: .35rem; }
.checks { margin: .35rem 0; font-size: .9rem; }
.checks div { display: flex; flex-wrap: wrap; column-gap: .6rem; }
.checks dd { margin: 0; font-family: var(--mono); min-inline-size: 0; }
nav { border-block: 1px solid var(--line); padding-block: .5rem; font-weight: 650; font-size: .925rem; }
.thread, .notes, .helper-index { margin-block-start: 1.35rem; }
.thread h2 { margin-block-end: .55rem; }
.section-meta { margin-block-end: .75rem; overflow-wrap: anywhere; }
.entries { display: grid; gap: .65rem; }
.entry {
  border: 1px solid var(--line); border-radius: .5rem; background: var(--surface);
  padding: .68rem 1rem .8rem; min-inline-size: 0; overflow-wrap: anywhere;
}
.dialogue { padding: .9rem 1rem 1rem; }
.move-entry { border-inline-start: .22rem solid var(--accent); }
.entry-meta {
  display: flex; flex-wrap: wrap; gap: .1rem .65rem; color: var(--muted);
  font-size: .8rem; font-variant-numeric: tabular-nums; margin-block-end: .2rem;
}
.speaker { font-weight: 710; margin-block-end: .3rem; }
.words, .payload { white-space: pre-wrap; overflow-wrap: anywhere; unicode-bidi: plaintext; }
.words { font-size: 1.025rem; }
.payload { font: .9rem/1.6 var(--mono); }
summary { cursor: pointer; font-weight: 680; }
.status { color: var(--muted); font-size: .8rem; font-weight: 550; margin-inline-start: .7rem; }
.detail-body { padding: .6rem 0 .2rem .7rem; border-inline-start: 1px solid var(--line); }
.detail-body blockquote { margin-block-end: .75rem; }
.detail-body h4 { margin-block-end: .25rem; }
.tool-result { border-block-start: 1px solid var(--line); margin-block-start: .7rem; padding-block-start: .65rem; }
.cut { color: var(--cut); margin-block: .55rem; font-weight: 650; }
.related { margin-block-start: .4rem; }
.helper-index ul, .file-list { padding-inline-start: 1.25rem; overflow-wrap: anywhere; }
.notes { border-block-start: 1px solid var(--line); padding-block-start: 1.25rem; }
.notes p { margin-block-start: .45rem; }
.muted { color: var(--muted); }
.notes > details, .original-file { padding-block: .6rem; border-block-end: 1px solid var(--line); }
.original-file { overflow-wrap: anywhere; }
.original-file > h3 { font: 650 .9rem/1.5 var(--mono); }
.original-file > p { font-size: .85rem; }
.original-file > details { margin-block-start: .35rem; }
.print-tip { color: var(--muted); margin-block-end: .65rem; }
.back { margin-block-start: .65rem; font-size: .875rem; }
table { border-collapse: collapse; inline-size: 100%; font-size: .855rem; }
th, td { text-align: start; vertical-align: top; border-block-end: 1px solid var(--line); padding: .2rem .4rem; }
dt { font-weight: 650; }
dd { margin: 0 0 .5rem; overflow-wrap: anywhere; }
@media print {
  :root {
    color-scheme: light;
    --page: #fff; --surface: #fff; --ink: #000; --muted: #333;
    --line: #aaa; --accent: #263a33; --tint: #fff; --cut: #333;
  }
  main { max-inline-size: none; padding: 0; }
  nav, .back, .print-tip { display: none; }
  h1 { font-size: 32pt; }
  h2, h3, h4, summary, .entry-meta { break-after: avoid; }
  .move { break-inside: avoid-page; }
  a { color: inherit; }
}
"""


def render_page(conversation, counts, key, ambiguous, raw_digest, checked_at, plugin_version):
    heading, move, move_stamp = cover_move(conversation, key, ambiguous)
    calls, results = tool_links(conversation)
    children, launch_notes = link_helpers(conversation, calls)
    main_source, *helpers = conversation.sources
    helper_nav = '<a href="#helpers">Helper conversations</a>' if helpers else ""
    trouble = sum(t.get("unreadable", 0) + t.get("unrecognized", 0) for t in counts.values())
    warning = (f'<p><a href="#rendering-notes">See what could not be read or understood '
               f'({trouble:,} {"part" if trouble == 1 else "parts"})</a>.</p>') if trouble else ""
    start_date = f'Started {conversation.first_time[:10]}. ' if conversation.first_time else ""
    date = (move_stamp or conversation.first_time)[:10]
    title = " · ".join(part for part in ("Read the conversation", key[0] if key else "", date) if part)
    original_url = "./" + quote_from_bytes(os.fsencode(main_source.file), safe="")
    facts = []
    if checked_at:
        facts.append(f'<div><dt>Original files checked at</dt><dd><bdi>{html(checked_at)}</bdi></dd></div>')
    if raw_digest:
        facts.append(f'<div><dt>Checksum of the original files</dt><dd><bdi>{html(raw_digest)}</bdi></dd></div>')
    checks = f'<dl class="checks">{"".join(facts)}</dl>' if facts else ""
    has_tools = any(entry.kind in {"tool call", "move call", "tool result"}
                    for source in conversation.sources for entry in source.entries)
    tool_note = ('<p>Tool details are rearranged for reading. The original wording is in the original files.</p>'
                 if has_tools else "")
    out = [f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<meta name="generator" content="Five Moves reading page">
<title>{html(title)}</title>
<style>{STYLE}</style>
</head>
<body>
<main id="top">
<header class="masthead">
<p class="subhead"><a href="../../../saved-conversations.html">All saved conversations</a></p>
<h1>Read the conversation</h1>
<p class="subhead">{start_date}Times use UTC.</p>
</header>
<section class="move" aria-labelledby="move-heading">
<h2 id="move-heading">{heading}</h2>
{move}
</section>
<div class="guidance">
<p>This folder is the saved copy. The main original file is <a href="{original_url}"><bdi>{html(main_source.file)}</bdi></a>, beside this page.</p>
{checks}
<p>This page is for reading and contains private conversation. The original files are the record. Any private notes the agent recorded stay in those files.</p>
<p>The notices below quote what Claude Code said during the session. They may describe earlier copies.</p>
{tool_note}
{warning}
</div>
<nav aria-label="In this copy">
<a href="#conversation-1">Main conversation</a>{helper_nav}
<a href="#rendering-notes">About this copy</a>
</nav>
""", render_thread(main_source, calls, results, children, launch_notes, conversation)]
    if helpers:
        out.append('<section id="helpers" class="helper-index"><h2>Helper conversations</h2><ul>')
        for source in helpers:
            out.append(f'<li><a href="#{source.conversation}"><bdi>{html(source.title)}</bdi></a></li>')
        out.append("</ul></section>")
        out.extend(render_thread(source, calls, results, children, launch_notes, conversation)
                   for source in helpers)
    out.append(rendering_notes(conversation, counts, plugin_version))
    out.append("</main>\n</body>\n</html>\n")
    return "\n".join(out).encode("utf-8")


def render(folder, *, main_file=None, archive_tool_id=None, raw_digest="",
           checked_at="", plugin_version=""):
    """Return (HTML bytes, JSON-serializable accounting) for a finished raw copy.

    Use archive_tool_id from the hold being archived when available. Verification
    facts are supplied by the caller and never inferred from historical notices.
    """
    if archive_tool_id is not None and (not isinstance(archive_tool_id, str) or not archive_tool_id):
        raise ValueError("archive_tool_id must be a nonempty string or None.")
    conversation = Conversation()
    with copy_directory(folder) as directory:
        conversation.read_folder(directory, main_file)
    key, ambiguous = move_record(conversation, archive_tool_id)
    entries = [entry for source in conversation.sources for entry in source.entries]
    counts = defaultdict(Counter)
    for entry in entries:
        counts[entry.kind][entry.action] += 1
    page = render_page(conversation, counts, key, ambiguous,
                       string(raw_digest), string(checked_at), string(plugin_version))
    moves = []
    for (move, tool_id), calls in conversation.calls.items():
        receipts = conversation.receipts.get((move, tool_id), ())
        moves.append({"move": move, "tool_id": tool_id, "has_receipt": bool(receipts),
                      "calls": [where.as_dict() for where, _, _ in calls],
                      "receipts": [where.as_dict() for where in receipts]})
    account = {
        "format_version": FORMAT_VERSION,
        "selected_move": {"move": key[0], "tool_id": key[1]} if key else None,
        "moves": moves,
        "counts": {kind: dict(tally) for kind, tally in sorted(counts.items())},
        "entries": [entry.as_dict() for entry in entries],
        "files": [
            {"file": source.file, "bytes": source.size, "lines": source.lines,
             "line_counts": dict(source.line_counts),
             "launch": source.launch.as_dict() if source.launch else None}
            for source in conversation.sources
        ],
        "other_files": conversation.other_files,
    }
    return page, account


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", help="folder containing the finished raw copy")
    parser.add_argument("--main-file", help="top-level .jsonl filename, if there is more than one")
    parser.add_argument("--archive-tool-id", help="the Archive call ID from the hold")
    parser.add_argument("--raw-digest", default="")
    parser.add_argument("--checked-at", default="")
    parser.add_argument("--plugin-version", default="")
    args = parser.parse_args(argv)
    try:
        page, _ = render(args.folder, main_file=args.main_file, archive_tool_id=args.archive_tool_id,
                         raw_digest=args.raw_digest, checked_at=args.checked_at,
                         plugin_version=args.plugin_version)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"reading.py: {exc}\n")
    sys.stdout.buffer.write(page)


if __name__ == "__main__":
    main()
