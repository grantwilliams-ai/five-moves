#!/usr/bin/env python3
"""Five Moves helper: the one program beside the mod (register.ts). Standard library only.

It is started in two ways, always as  <python> -I fm.py <op>  with no shell in between, where
<python> is the plugin's Python setting (the name or full path of a Python 3 program):
  - by Claude Code, as a command hook:   fm.py hook    (the second gate; hook input on stdin)
  - by the mod, for what a mod cannot do: fm.py launch | check | put | id | copy | peek | kept | sweep
    (one JSON object on stdin, one JSON object on stdout, both UTF-8)

THE SECOND GATE (hook)
The mod is the main gate. This hook is the second one, for the cases the mod cannot cover by
itself: its module failed to load, or one of its guards was skipped. It lets a prompt, a tool
call or the next step through only when BOTH hold:
  1. the mod started in the very Claude Code process that started this hook. The proof:
       a. a token. The mod puts one in its process's environment (FIVE_MOVES_GATE), which this
          hook inherits, and writes <config dir>/five-moves/running/<session id>/<token>.json,
          one file per launch.
       b. the process. That file names the process the mod runs in: its id and its start time.
          hooks.json starts this program directly (exec form, no shell), so this program's
          parent is the Claude Code that runs the hook. The parent's id and start time must be
          the ones in the file. Nothing is walked, no program path is compared and nothing in
          between is stepped over: a second Claude Code started from inside the first is a
          different process, whatever file it runs from, and an update that replaces the
          program file changes nothing here. A wrapper or starter between Claude Code and this
          program (a script that runs Python as its own child, py.exe, a virtual
          environment's python.exe) is a different parent too: then everything is refused,
          and the mod tells the person which Python program to name instead.
     Part b needs a way to read a process's start time: /proc on Linux, the Windows API on
     Windows (run on one Windows laptop, alone and under Claude Code: U1, P1). On Linux and Windows there is no weaker
     fallback: where the start time cannot be read, the hook refuses. Only on a system that
     is neither (macOS) the mod writes no process into the file and the token alone decides:
     there the proof is weaker (README).
     The file and the token are a plain file and a plain environment variable. A program
     that writes its own such file and starts a Claude Code under it passes this check:
     the plugin is not a security tool (README, limits).
  2. <config dir>/five-moves/sessions/<session id>.json, written by the mod, says ACTIVE in
     the current file format.
Everything else is refused: a held session, a missing or damaged file, an old format.
The person's commands (/fm-release, /fm-status, /fm-report, /fm-open, /fm-help) are passed on only when 1 holds, the mod
has said its commands exist, and the prompt is exactly the command: only the mod can answer
them, and anything more than the command would reach the model as plain text.

What 1 does not prove: that the mod's guards are still working now. A mod that loaded and
later stopped working in the same process is not noticed here.

Rules the hook keeps:
  - It prints either nothing or one complete JSON object. Never anything else.
  - Any error ends in exit code 2, which Claude Code treats as a refusal.
  - hooks.json sets onFailure "block", so a crash, a timeout, a missing Python or an unset
    Python setting refuses too.
  - Claude Code's own EndConversation tool is never touched: it is passed before anything is read.

THE OTHER OPERATIONS
  launch  which process the caller's parent is (id, start time), as the hook will check it
  check this Python's names and version, and whether it can do the helper's work
  id      name a file the mod could not read at all (larger than Claude Code lets one read
          be) by its very bytes, so that put can tell it from another such file. At most
          64 MiB are read, and for at most four seconds: more, slower, or not a plain file
          is "unreadable" to this program too
  put     replace one small file, only if it still has the content the caller read (or the
          bytes op id named, or, when the caller found it unreadable, only if this program
          cannot read it either at that moment: a file this program can read is never
          replaced for a caller that could not name it). The compare and the replace
          happen under a lock the operating system holds for this process alone and drops
          when it exits, so there is no stale lock and no takeover. On request the file
          that is replaced is kept, whole, under another name (a damaged state file).
  copy    copy a conversation (its file and the folder of its helpers) into the plugin's
          folder, compare the copy with the original, and say which Archive calls the copy
          holds, each with its own receipt. A folder that cannot be listed, a link or a
          Windows junction (the conversation file itself, the helpers' folder itself, or
          anything in it) makes the copy fail: nothing is left out silently and nothing
          outside is copied in. A copy is built in a folder marked unfinished and gets its
          name only when it has been compared; unfinished folders left by a run that was cut
          off are removed by a later copy of the same session. The folder the copy goes in,
          and the new copy's own folder, are held open while that is done (class Held): what
          is listed, made, written or removed is in the folder that was opened, never where a
          name leads that was changed meanwhile, and a file is only ever made new, never
          written over. What a copy that fails had written, the helper tries to remove
          again through the same openings, wherever its folder was moved meanwhile; when it
          cannot, the answer says that files of the conversation may be left, and where
          (this said "is removed", unconditionally). What this does NOT cover: the
          plugin's own folder (<config dir>/five-moves) is the person's to place, so the way
          to it is followed; and originals and finished copies are read by their paths.
  peek    whether a conversation and its checked copy are still what they were
  kept    whether a checked copy is still whole, and which Archive calls it holds
  sweep   remove the proof files of launches whose process is provably gone
"""
import contextlib
import datetime
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import time

V = 2
SEQ_MAX = 2 ** 53 - 1  # a state's sequence number: a whole number from 0 to this (JavaScript's largest safe integer), as the mod's
MOD_READ_LIMIT = 4 << 20  # the mod cannot read a file larger than this (Claude Code's limit for one read)
PROC = "/proc"
TOKEN_NAME = "FIVE_MOVES_GATE"
RELEASE = "/fm-release"
STATUS = "/fm-status"
REPORT = "/fm-report"  # The bug-report block; the mod answers it, nothing reaches the model
OPEN = "/fm-open"  # the list of saved conversations, opened in the browser; the mod answers it, nothing reaches the model
HELP = "/fm-help"  # v1.24: the list of the commands; the mod answers it in every state, nothing reaches the model
# "/fm-status details" is the status command's one word (the mod answers it; nothing reaches
# the model). One grammar in both guards: /fm-release, or /fm-status
# alone or followed by spaces and the word "details" in any case, with spaces before or after (the
# mod trims what follows the command, ignores the word's case, and answers anything else after
# /fm-status with how to type it). Nothing else passes as one of the commands.
# One line only. Spaces and tabs are let through around
# and between the words; a line break anywhere is not (v1.21 took any white space).
OWN_COMMAND = re.compile(r"[ \t]*(?:(/fm-release)|(/fm-status)(?:[ \t]+[Dd][Ee][Tt][Aa][Ii][Ll][Ss])?|(/fm-report)|(/fm-open)|(/fm-help))[ \t]*")


def own_command(prompt):
    """RELEASE, STATUS, REPORT, OPEN or HELP for a prompt that is exactly one of the plugin's commands, else None."""
    m = OWN_COMMAND.fullmatch(prompt)
    return None if m is None else (RELEASE if m.group(1) else STATUS if m.group(2) else REPORT if m.group(3) else OPEN if m.group(4) else HELP)
ARCHIVE_TOOL = "mcp__five-moves__archive"
# The same words as the mod's (GO_ON, GO_ON_ARCHIVED in register.ts). Typed /fm-release is
# the way; no message offers a click on a link any more (the pages keep that as one limit).
GO_ON = "Type " + RELEASE + " to go on."
GO_ON_ARCHIVED = "Type /clear for a new session, or " + RELEASE + " to reopen this one."
LEAVE = "Leave with /exit, then repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai)."
IS_WINDOWS = os.name == "nt"


# ---------------------------------------------------------------- processes

def proof_kind():
    """How a process is named here: 'windows', 'proc' (Linux), or 'none' (any other system:
    the token alone decides there). Decided by the system, never by what happens to be
    readable: on Linux without a readable /proc the proof fails and everything is refused."""
    if IS_WINDOWS:
        return "windows"
    return "proc" if sys.platform.startswith("linux") else "none"


class Gone(Exception):
    """The process does not exist."""


def _windows_process(pid):
    """(start time, still running, program) of a process, from the Windows API.
    Run on one Windows laptop: with the helper alone (step 1, case U1), and under Claude Code
    itself with the stand-in (step 2: v1.15 to v1.17 under 2.1.334, v1.18 under 2.1.335 and v1.22
    under 2.1.336: Claude Code for Windows starts the hook directly, and case P1 passed).
    Not run on Windows with a real model."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    k.GetProcessTimes.restype = wintypes.BOOL
    k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
    k.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = k.OpenProcess(0x1000 | 0x100000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE
    if not handle:
        if ctypes.get_last_error() == 87:  # ERROR_INVALID_PARAMETER: no such process
            raise Gone()
        raise OSError("cannot open process %d" % pid)
    try:
        made, left, kernel, user = (wintypes.FILETIME() for _ in range(4))
        if not k.GetProcessTimes(handle, ctypes.byref(made), ctypes.byref(left), ctypes.byref(kernel), ctypes.byref(user)):
            raise OSError("cannot read process times")
        waited = k.WaitForSingleObject(handle, 0)
        if waited not in (0, 0x102):  # 0: it has ended; 0x102 (WAIT_TIMEOUT): still running
            raise OSError("cannot read process state")
        size = wintypes.DWORD(32768)
        name = ctypes.create_unicode_buffer(size.value)
        exe = name.value if k.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)) else ""
        return str((made.dwHighDateTime << 32) | made.dwLowDateTime), waited == 0x102, exe
    finally:
        k.CloseHandle(handle)


def process(pid):
    """(start time, program) of a live process. Raises Gone when there is no such process,
    another error when it cannot be read. The program is for display only, never compared."""
    if IS_WINDOWS:
        start, running, exe = _windows_process(pid)
        if not running:
            raise Gone()
        return start, exe
    try:
        with open(os.path.join(PROC, str(pid), "stat"), "rb") as f:
            stat = f.read()
    except FileNotFoundError:
        raise Gone()
    start = stat[stat.rindex(b")") + 2:].split()[19].decode()
    try:
        exe = os.readlink(os.path.join(PROC, str(pid), "exe"))
    except OSError:
        exe = ""
    return start, exe


def real_python():
    """The Python program that is really running this file, for the mod to show the person.
    Behind a virtual environment's starter that is the base program, not the starter."""
    return getattr(sys, "_base_executable", None) or sys.executable or ""


# The system's own opener, by a full path no project can change: never a name looked up on the PATH, and never
# anything in the folder a session is open in. Windows has no program here at all: the page is handed to
# Windows' own way of opening a file (os.startfile, the file's associated program), which also leaves a comma
# in its place alone.
MAC_OPENER = "/usr/bin/open"
LINUX_OPENERS = ("/usr/bin/xdg-open", "/usr/local/bin/xdg-open", "/bin/xdg-open", "/run/current-system/sw/bin/xdg-open")
def opener():
    """(how, program, why there is none): how the list page is opened on this computer. how is "windows"
    (Windows' own way of opening a file; no program), "open" (a Mac's /usr/bin/open),
    "xdg-open" (Linux: from the system's own folders, only where there is a desktop to show a browser on), or ""
    with the reason there is none. Started only by /fm-open, which the person types. Nothing a person, a project
    or a setting writes can name another program: the test kit replaces this function in its own throwaway copy
    of the plugin, never through anything this file reads."""
    if os.name == "nt":
        return ("windows", "", "") if hasattr(os, "startfile") else ("", "", "this Python cannot ask Windows to open a file")
    if sys.platform == "darwin":
        return ("open", MAC_OPENER, "") if plain_file(MAC_OPENER) else ("", "", "no " + MAC_OPENER)
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return "", "", "no desktop to show a browser on"
    for p in LINUX_OPENERS:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return "xdg-open", p, ""
    return "", "", "no xdg-open in the system's own folders"


def op_launch(_):
    """For the mod: the process that started this program (its parent, nothing stepped over),
    as the hook will later find it."""
    kind = proof_kind()
    # Both names Python has for itself. They differ behind a virtual environment's starter
    # (base is the real program) and for a Python from the Microsoft Store (base lies in a
    # folder that may not allow a direct start, executable is the name that does start).
    names = {"python": real_python(), "executable": sys.executable or "", "base": getattr(sys, "_base_executable", None) or ""}
    if kind == "none":
        return dict({"proof": "none"}, **names)
    parent = os.getppid()
    start, exe = process(parent)
    return dict({"proof": kind, "pid": parent, "start": start, "exe": exe, "where": here()}, **names)


def op_check(_):
    """For the mod's search for Python (the plugin finds Python by
    itself). This program's own names, its version, and whether it can do the helper's work
    here: Python 3.10 or later (the versions the helper was tried on), and the modules it needs
    load. The mod saves a Python only when this answers ok and names that very program as
    the one that runs (python), and when two launch answers name the same parent (no starter
    or wrapper in between): the same rule the mod already keeps for the setting (whoAmI)."""
    ok = sys.version_info >= (3, 10)
    try:
        if IS_WINDOWS:
            import ctypes, msvcrt  # noqa: F401 (the lock and the process proof need them)
        else:
            import fcntl  # noqa: F401 (the lock needs it)
    except ImportError:
        ok = False
    return {"ok": ok, "version": "%d.%d.%d" % tuple(sys.version_info[:3]), "python": real_python(),
            "executable": sys.executable or "", "base": getattr(sys, "_base_executable", None) or "",
            "venv": sys.prefix != sys.base_prefix}


# ---------------------------------------------------------------- the second gate

# Claude Code puts a dropped message back in the message box, and a
# command typed after it is not by itself. The same words as the mod's.
NOT_KEPT = ("Your message was not sent to the agent and is not queued. If it is back in the message box, clear the "
            "box first (for example with Ctrl+U), then type " + RELEASE + " by itself. Send your message again after "
            "the release if you still want it.")
# Where a release is not the way back to work, "after the release" is not said.
NOT_KEPT_LATER = ("Your message was not sent to the agent and is not queued. If it is back in the message box, clear "
                  "the box before you type anything else. Send it again once this session takes work again, if you "
                  "still want it.")
# The same words as the mod's NO_COMMANDS (one sentence in both guards).
NO_COMMANDS = ("The release command is not available in this launch, because the plugin could not finish starting. "
               "Leave with /exit and start Claude Code again; if this comes back, repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).")


# A saved FAULT whose reason is that this Claude Code fails the plugin's
# check of its named rows. /fm-release changes nothing there, so it is not named as the way on;
# the same words as the mod's (CHECK_FAILS, CHECK_HOW in register.ts).
# The mod also writes, in this launch's mark, what the check found
# in this conversation ("check": "failed" or "passed"), and that decides here too, for a session
# that is PAUSED or ARCHIVED as well. A saved FAULT's text decides only while the mark says
# nothing of the check (as up to v1.20); once the check has passed, the old text no longer does.
CHECK_FAILS = "could not make sure that its named rows are kept"
TESTED_ON = "2.1.341"  # the newest Claude Code the plugin was tested on (2.1.340, 2.1.337, 2.1.336 and 2.1.335 too)
CHECK_HOW = ("While this Claude Code fails the plugin's check of its saved moves, work stays refused in this session, and "
             + RELEASE + " does not bring it back. The way out is /exit. If it keeps coming back, use Claude Code "
             + TESTED_ON + " (the newest version the plugin was tested on), or start Claude Code without the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).")

# What is known of an archived session's copy, in the same few words as the mod's
# (copyKind and copyWords in register.ts), read from the same file (copies/<session id>.json).
NOT_MADE_YET = "the copy for this Archive is not made yet"
NOT_WRITTEN = "Claude Code has not written the conversation file yet"
NO_RECEIPT_YET = "the conversation file does not hold this Archive's call and its receipt yet"
COPY_STATUS_LIMIT = MOD_READ_LIMIT  # the mod reads the same file whole; nothing larger is read here


NO_PY_CHECK = "It can be checked again once the plugin's Python is put right."


def _copy_words(kind, st, can_status, no_python=False, agent=False):
    """The same words as the mod's copyWords. can_status: /fm-status works in this launch.
    no_python: the mod's mark says its Python set-up is not right: a copy that was
    saved and checked is said as that, with when and where."""
    good = st.get("good") if isinstance(st, dict) else None
    if no_python and kind in ("saved", "kept") and isinstance(good, dict):
        return ("Its Archive copy was last saved and checked at " + str(good.get("checkedAt")) + ", in "
                + shown_path(str(good.get("dest"))) + (", and is not known to match the conversation now" if kind == "kept" else "") + ". " + NO_PY_CHECK)
    # v1.24 fifth pass (G6): to the agent, /fm-status is the person's: chosen here, before any path goes in.
    whose = "the person's " if agent else ""
    why = " (" + whose + STATUS + " shows why)" if can_status else ""
    more = " (" + whose + STATUS + " shows more)" if can_status else ""
    if kind == "saved":
        return "Its Archive copy is saved and checked" + (", in " + shown_path(str(good.get("dest"))) if isinstance(good, dict) else "") + "."  # With its folder
    if kind == "kept":
        return "Its Archive copy is kept and was checked, but is not known to match the conversation now" + why + "."
    if kind == "unverified":
        return "Its conversation was copied, but Five Moves could not verify the Archive that holds this session" + more + "."
    if kind == "failed":
        r = _readable_of(st) or {}
        g = st.get("good") if isinstance(st, dict) else None
        return ("The last check of its Archive copy failed (at " + str(r.get("at", "an unknown time")) + "); the copy was "
                "last checked whole at " + str((g or {}).get("checkedAt", "an unknown time")) + why + ".")
    if kind == "pending":
        return "Its Archive copy is being made and checked."
    if kind == "owed":
        return "Its Archive copy is NOT saved and checked yet" + why + "."
    if kind == "none":
        return "No Archive copy of it is on record yet" + more + "."
    return "The status of its Archive copy is unavailable" + more + "."


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _valid_copy_status(st, session_id):
    """The same checks as the mod's parseCopyStatus, part for part.
    A part that is there must be of its kind; a JSON null
    is not "absent". The mod's reader tells undefined from null and refuses a null in an optional
    part (good, stale, copyReadable, elsewhere, dropped, a text field, or copyReadable's why, dest
    and digest); up to v1.21 this reader took a null as absent and passed it."""
    s_ = lambda x: isinstance(x, str)
    def items(x, each):
        return isinstance(x, list) and all(isinstance(i, dict) and each(i) for i in x)
    if not isinstance(st, dict) or st.get("v") != 4 or st.get("session") != session_id or not _num(st.get("tries")) \
            or st.get("status") not in ("saved", "owed"):
        return False
    if not items(st.get("owed"), lambda o: s_(o.get("archive")) and s_(o.get("since")) and s_(o.get("why"))):
        return False
    g = st.get("good")
    if "good" in st and not (isinstance(g, dict) and s_(g.get("dest")) and s_(g.get("digest")) and _num(g.get("bytes"))
                             and isinstance(g.get("holds"), list) and all(s_(h) for h in g["holds"])
                             and s_(g.get("checkedAt")) and _num(g.get("files"))):
        return False
    stale = st.get("stale")
    if "stale" in st and not (isinstance(stale, dict) and s_(stale.get("since")) and s_(stale.get("why"))):
        return False
    for key in ("elsewhere", "dropped"):
        if key in st and not items(st[key], lambda x: s_(x.get("archive")) and s_(x.get("session")) and s_(x.get("dest"))):
            return False
    for key in ("source", "unwritten", "lastTry", "nextTry", "lastTryFailed", "lastLabel"):
        if key in st and not s_(st[key]):
            return False
    r = st.get("copyReadable")
    if "copyReadable" in st and not (isinstance(r, dict) and s_(r.get("at")) and isinstance(r.get("intact"), bool)
                                     and all(k not in r or s_(r[k]) for k in ("why", "dest", "digest"))):
        return False
    return True


def _readable_of(st):
    """The re-read of the checked copy, if it was made for that very copy (dest and digest)."""
    g, r = st.get("good"), st.get("copyReadable")
    if isinstance(g, dict) and isinstance(r, dict) and r.get("dest") == g.get("dest") and r.get("digest") == g.get("digest"):
        return r
    return None


def _read_small(path, limit):
    """A plain file's text, read with no wait on a pipe, at most `limit` bytes; None when anything is
    unsure. A link is followed (v1.23 T2): Claude Code's own file read, by which the mod reads the same files,
    follows it (kit A24), and read_state follows it too; what it leads to must be a plain file."""
    try:
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            return None
        data = b""
        while len(data) <= limit:
            piece = os.read(fd, 65536)
            if not piece:
                break
            data += piece
        return None if len(data) > limit else data.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    finally:
        os.close(fd)


def copy_status(base, session_id):
    """The copy status as the mod would take it: a dict, "none", or "unreadable"."""
    path = os.path.join(base, "copies", session_id + ".json")
    if not os.path.lexists(path):
        return "none"
    text = _read_small(path, COPY_STATUS_LIMIT)
    if text is None:
        return "unreadable"
    try:
        st = json.loads(text, parse_constant=_no_constant)
    except ValueError:
        return "unreadable"
    return st if _valid_copy_status(st, session_id) else "unreadable"


PENDING = (NOT_MADE_YET, NOT_WRITTEN, NO_RECEIPT_YET)


PENDING_FOR_S = 600  # the mod's PENDING_FOR_MS


def _when(text):
    """Seconds since 1970 of the mod's own time stamps (2026-12-04T15:57:18.216Z), or None.
    Read by hand: Python 3.10's fromisoformat does not take three-digit fractions or Z."""
    # Exactly the form the mod writes, ASCII digits only, three after the point, a year
    # from 1970: a damaged stamp is judged alike in both parts.
    m = re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{3})Z", str(text), re.ASCII)
    if not m or int(m.group(1)) < 1970:
        return None
    try:
        d = datetime.datetime(*(int(x) for x in m.groups()[:6]), tzinfo=datetime.timezone.utc)
        return d.timestamp() + int(m.group(7)) / 1000.0
    except ValueError:
        return None


def _is_waiting(st, now=None):
    """The mod's isWaiting. Owed only because Claude Code has not finished
    writing the conversation, and for less than PENDING_FOR_S since the move,
    judged at the time of reading (now), never from the stored last try alone. A last try before the
    move, one later than now, or a time that cannot be read is not waiting."""
    owed = st.get("owed") or []
    if st.get("stale") or st.get("unwritten") or not owed or not all(o.get("why") in PENDING for o in owed):
        return False
    now = time.time() if now is None else now
    last = _when(st.get("lastTry"))
    firsts = [_when(o.get("since")) for o in owed]
    if last is None or any(x is None for x in firsts):
        return False
    first = min(firsts)
    if last < first or last > now or any(x > now for x in firsts):  # Every debt
        return False
    return now - first < PENDING_FOR_S


def copy_kind_of(st, in_force=None):
    """saved, kept, unverified, failed, pending, owed, none or unreadable: the same rule as the mod's
    copyKind. in_force: the Archive the session is held by now (its call's id), when known; "" for a
    session held ARCHIVED whose state names no usable Archive call (never "saved")."""
    if st == "none":
        return "none"
    if not isinstance(st, dict):
        return "unreadable"
    r = _readable_of(st)
    if r is not None and r.get("intact") is False:
        return "failed"
    g, owed = st.get("good"), st["owed"]
    if in_force == "":
        return "unverified" if isinstance(g, dict) and not owed else ("pending" if _is_waiting(st) else "owed")
    covers = in_force is None or (isinstance(g, dict) and in_force in g["holds"]) or any(
        x.get("archive") == in_force for x in (st.get("elsewhere") or []))
    if st["status"] == "saved" and not st.get("unwritten") and isinstance(g, dict) and not owed and not st.get("stale") and covers:
        return "saved"
    if _is_waiting(st):
        return "pending"
    if isinstance(g, dict) and not owed and covers:
        return "kept"
    return "owed"


def copy_kind(base, session_id, in_force=None):
    """The kind, from the file (kept for the kit's own calls)."""
    try:
        return copy_kind_of(copy_status(base, session_id), in_force)
    except Exception:
        return "unreadable"


def archive_id_of_state(data):
    """The Archive in force in a validated state, or "" if ARCHIVED without a usable call."""
    if data.get("state") == "ARCHIVED":
        hold = data.get("hold") or {}
        return hold.get("toolUseId", "") if hold.get("move") == "archive" else ""
    return None


def archive_in_force(base, session_id):
    try:
        data = read_state_json(base, session_id)
        if _valid_state(data, session_id):
            return archive_id_of_state(data)
    except Exception:
        pass
    return None


def release_helps(state, has_commands=True, fault="", check=""):
    """Whether /fm-release is the way back to work here (the mod's releaseHelps)."""
    check_bad = check == "failed" or (check != "passed" and CHECK_FAILS in (fault or ""))
    return has_commands and not check_bad and state not in ("NOT-RUNNING", "NOT-READY", "BAD-ID")


def held_setup(state, setup, copy_words=""):
    """The mod's heldSetup, word for word."""
    return ("Five Moves: this session is still " + ("archived" if state == "ARCHIVED" else "paused") + ", so it takes "
            "no prompts or tool calls." + copy_words + "\n" + RELEASE + " cannot end that until the plugin's Python is put "
            "right. " + setup)


NOT_PROVEN = ("Five Moves could not prove that it started in this Claude Code, or cannot write its files, so "
              "Claude Code refuses everything for now, the plugin's own commands too. Leave with /exit and start "
              "Claude Code again in the terminal; if this comes back, repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).")


# A printed command once stood alone on its line here (after_cmd); the helper's only words with
# a command are a dropped prompt's, which now go on one line instead.
# Claude Code 2.1.336 shows a line break in a dropped prompt's words as the mark U+FFFD
# (in the terminal app and in a claude -p answer). There the words have no line break, and a printed
# command is the last thing: as the mod does it (oneLine), word for word.
# The plugin's own two lead-ins, matched whole; the last command line after one of them
# is the plugin's; every line break a one-line place could show as a mark (as the mod's oneLine).
STDIN_STEP = re.compile(r"(?:^|\s)In (a terminal(?: \(Command Prompt or PowerShell\))?), run this command:\Z")
ONCE_STEP = re.compile(r"(?:^|\s)Run this once in a terminal(?: \(Command Prompt or PowerShell\))?, then start Claude Code again:\Z")
BREAKS = re.compile("\r\n|[\r\v\f\u0085\u2028\u2029]")
COMMAND_LINE = re.compile(r'(?:claude plugin (?:install|configure) \S.*|\{"python":.*\}) ?\Z')


def one_line(text, can_status=True, step=""):
    """v1.24 fifth pass (G1), as the mod's oneLine: only the set-up words of this launch (step: the mark's), found whole
    in the text at their last place, are laid out as a step; anything else that quotes a lead-in and a command line
    (a saved fault) is flattened plainly; a step whose closing line is not there is not laid out, so nothing is dropped."""
    flat = BREAKS.sub("\n", text)
    lines = [l.rstrip(" ") for l in flat.split("\n")]
    own = BREAKS.sub("\n", step) if isinstance(step, str) and step else ""
    start = flat.rfind(own) if own else -1
    lo = -1 if start < 0 else flat[:start].count("\n")
    hi = -1 if start < 0 else lo + own.count("\n")
    at = -1
    for i, l in enumerate(lines):
        if lo < i <= hi and COMMAND_LINE.match(l) and (ONCE_STEP.search(lines[i - 1]) or STDIN_STEP.search(lines[i - 1])):
            at = i
    if at > 0 and STDIN_STEP.search(lines[at - 1]) and lines[at].endswith("--values-stdin") \
            and not any(at < i <= hi and l.startswith("Then start Claude Code again.") for i, l in enumerate(lines)):
        at = -1
    if at > 0:
        lead = lines[at - 1]
        stdin = STDIN_STEP.search(lead)
        if stdin and lines[at].endswith("--values-stdin"):
            end = next((i for i, l in enumerate(lines) if at < i <= hi and l.startswith("Then start Claude Code again.")), -1)
            rest = [] if end < 0 else [lines[end][len("Then start Claude Code again."):]] + lines[end + 1:]
            if can_status:
                say = (STATUS + " shows the command to run in " + stdin.group(1) + " and the line to paste into it, "
                       "each on a line of its own; then start Claude Code again.")
                lines = lines[:at - 1] + [lead[:stdin.start()], say] + rest
            else:
                json_line = lines[at + 2] if at + 2 < len(lines) else ""
                eof = re.search(r"\((Ctrl\+[^)]*)\)", lines[at + 3] if at + 3 < len(lines) else "")
                say = ("In " + stdin.group(1) + ", run " + lines[at] + ". Then paste the line that ends this message, press Enter, "
                       "end the input (" + (eof.group(1) if eof else "Ctrl+D") + "), and start Claude Code again. The line:")
                lines = lines[:at - 1] + [lead[:stdin.start()]] + rest + [say, json_line]
        else:
            ask = lead.rfind("Run this once in ")
            body = lead[:ask] if ask > 0 else ("" if ask == 0 else lead)
            lines = lines[:at - 1] + [body] + lines[at + 1:] + [lead[ask:] if ask >= 0 else "", lines[at]]
    return " ".join(l.strip() for l in lines if l.strip())


STOP_NOTE = ("Note for the agent: Claude Code shows you this again with your next request. Five Moves lets a request through only while the session is ACTIVE, so if you are reading this with a new request, that hold has ended and you may answer. A new refusal applies to the action it names.")


def stop_record(text):
    """v1.24 ninth pass (L1; new words, for Grant's OK), as the mod's stopRecord: Claude Code keeps the text that
    stops a turn and sends it with the next request to the model, after the release note. This gate too lets a request
    through only while the session is ACTIVE, so the note is true whenever it is read."""
    return "Five Moves stopped this turn. It said:\n" + text + "\n" + STOP_NOTE


def short_drop(state, copy="none", copy_st=None, can_status=True):
    """The short screen for a message sent while the agent's own Pause or Archive holds the session (the mod's
    shortDrop): it keeps "copy it first" and "clear the box"; the copy sentence, last, only when the copy is not saved and checked."""
    if state == "PAUSED":
        return said("Five Moves: paused, so your message was not sent. Copy it first if you want to keep it, then clear the box (Ctrl+U) and type " + RELEASE + ".")
    words = "" if copy == "saved" else " " + _copy_words(copy, copy_st if isinstance(copy_st, dict) else {}, can_status)
    return said("Five Moves: archived, so your message was not sent. Copy it first if you want to keep it, then clear the box (Ctrl+U) and type "
                + RELEASE + " to reopen this session, or /clear for a new one.") + words


# A3: the agent's own tool call refused while the agent's (or a helper's) Pause or Archive holds the session, where
# the person's release is the way on: said to the agent, in the same words as the mod's agentDenial. It starts with
# the person's first sentence, so whoever reads either sees the same hold.
# The copy sentence of an Archive whose copy is not saved and checked stays, after the first sentence, as in the
# person's refusal.
# Fourth pass F3 and F11, as the mod says them: Claude Code's own EndConversation still works; a hold found as a line
# keeps its doubt about who wrote it; a hold released in another session keeps the mod's note; /fm-status in the copy
# sentence is the person's.
# Sixth pass H3: during the agent's own Pause, an Archive called in the same message as the Pause still takes effect
# (kit A4), and the agent is told so.
def agent_until(paused):
    return ("until then every other tool call is refused the same way"
            + (", except an Archive called in the same message as the Pause" if paused else "")
            + ". Claude Code's own EndConversation still works.")


def elsewhere_note(released_in):
    return (" (This hold was released in another session, " + released_in + ". The plugin could not tell that this session "
            "was copied from that one after the release, so the hold stands here until it is released here.)") if released_in else ""


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def utc_words(at):
    """v1.24 (W5): a hold's time as the stop line says it, in UTC and said so, with its day ("15:42 UTC on 8 Dec"); None
    for anything that is not the mod's own stamp (_when). The same words as the mod's utcWords."""
    secs = _when(at)
    if secs is None:
        return None
    d = datetime.datetime.fromtimestamp(secs, datetime.timezone.utc)
    return "%02d:%02d UTC on %d %s" % (d.hour, d.minute, d.day, MONTHS[d.month - 1])


def stop_line(state, held_at=""):
    """v1.24 (W5): "Five Moves: paused at 15:42 UTC on 8 Dec; this session takes no more work." (or archived), the
    mod's stopLine; without a time where none is known (held_at: hold_time's answer)."""
    when = utc_words(held_at) if held_at else None
    return "Five Moves: " + ("paused" if state == "PAUSED" else "archived") + (" at " + when if when else "") + "; this session takes no more work."


def agent_denied(state, copy_words="", by_line=False, released_in="", held_at=""):
    if by_line:
        first = ("Five Moves: this session is held (" + state + ") because its conversation contains a Five Moves hold line. "
                 "The plugin writes that line when a helper agent chooses Pause or Archive; the same line pasted or printed "
                 "into the conversation has the same effect, and the plugin cannot tell the two apart. It takes no more work."
                 + copy_words)
        how = "end this hold"
    elif state == "PAUSED":
        first, how = stop_line(state, held_at), "end the pause"
    else:
        first, how = stop_line(state, held_at) + copy_words, "reopen this session"
    return (first + " This tool call was refused and did not run. Only the person can " + how + ", by typing " + RELEASE
            + " by itself in the message box; " + agent_until(state == "PAUSED" and not by_line) + elsewhere_note(released_in))


def refuse_text(state, by_line=False, has_commands=True, fault="", check="", copy="none", copy_st=None, can_status=True, setup="", held="", released_in="", held_at="", inferred=False):
    """setup: the words for this launch's Python trouble when the mod's mark says its set-up is not
    right ("" when it does not; the decision is the mark's field, not the words).
    held: for NOT-RUNNING, the state the saved file shows (a session still paused
    or archived is said to be, though the proof of the launch failed).
    has_commands: the release command exists in this launch. check: what the mod's mark says
    its check of the named rows found in this conversation ("failed", "passed", or "").
    copy: the copy's kind, for an archived session (copy_st: its status, for the words that name
    times). can_status: /fm-status works in this launch (it is named only then). released_in: the other session in
    which the held state's hold was released (fifth pass G1: said after the way on, as the mod says it). held_at: the
    time of the hold for the stop line (v1.24, W5; hold_time). inferred: the FAULT is this guard's own reading (an ACTIVE
    file and a failed check of the named rows), not a file that says FAULT (v1.24 fifth pass, G6: a saved FAULT keeps
    its own reason, as the mod says it)."""
    check_bad = check == "failed" or (check != "passed" and CHECK_FAILS in (fault or ""))
    if not has_commands:
        how = said(NO_COMMANDS)
    elif check_bad:
        how = said(CHECK_HOW)
    else:
        how = said(GO_ON_ARCHIVED) if state == "ARCHIVED" else GO_ON
    if state in ("PAUSED", "ARCHIVED"):
        how += elsewhere_note(released_in)
    copy_words = (" " + _copy_words(copy, copy_st if isinstance(copy_st, dict) else {}, can_status, bool(setup))) if state == "ARCHIVED" else ""
    if setup and state in ("PAUSED", "ARCHIVED"):
        return held_setup(state, setup, copy_words)
    if by_line and state in ("ARCHIVED", "PAUSED"):
        return ("Five Moves: this session is held (" + state + ") because its conversation contains a Five "
                "Moves hold line. The plugin writes that line when a helper agent chooses Pause or Archive; "
                "the same line pasted or printed into the conversation has the same effect, and the plugin "
                "cannot tell the two apart. It takes no prompts or tool calls." + copy_words + "\n" + how)
    if state == "ARCHIVED":
        return stop_line(state, held_at) + (copy_words if copy != "saved" else "") + "\n" + how
    if state == "PAUSED":
        return stop_line(state, held_at) + "\n" + how
    if state == "NOT-RUNNING":
        if held in ("PAUSED", "ARCHIVED"):
            held_copy = (" " + _copy_words(copy, copy_st if isinstance(copy_st, dict) else {}, can_status, bool(setup))) if held == "ARCHIVED" else ""
            return ("Five Moves: this session is still " + ("archived" if held == "ARCHIVED" else "paused") + ", so it takes "
                    "no prompts or tool calls." + held_copy + " Its guard cannot end that now: " + (setup or said(NOT_PROVEN)))
        return setup or said(NOT_PROVEN)  # the mod's own words for this launch's Python trouble, with its one step
    # With Python trouble the Python step comes first, also for a missing or
    # damaged state (the mod says only that step there) and for a saved FAULT (its way on).
    if setup and state in ("NOT-READY", "MISSING"):
        return setup
    if setup and state == "FAULT":
        # A file judged damaged here has no reason, and the mod then says the Python step alone; a saved FAULT's
        # reason is said before the step, as the mod says it (fourth pass F18).
        if not fault:
            return setup
        return ("Five Moves: this session needs attention: its state is missing, damaged or uncertain (" + fault
                + "), so it takes no prompts or tool calls.\n" + setup)
    if state == "NOT-READY":
        return said("Five Moves: Pause and Archive are not both available to the agent in this launch (the plugin "
                    "could not finish starting, or this Claude Code's tool settings leave one out), and ordinary "
                    "work is refused until they are. Leave with /exit and start Claude Code again; if this comes "
                    "back, allow both tools, or repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai).")
    if state == "BAD-ID":
        return said("Five Moves: the session id Claude Code handed the plugin is not one it can use (an unusable session id: "
                    "1 to 128 letters, digits, - and _ are one), so it looked at no file and refuses everything. " + LEAVE)
    if state == "MISSING":
        return "Five Moves: this session needs attention: it has no saved state, so it takes no prompts or tool calls.\n" + how
    if has_commands and check_bad and inferred:
        return ("Five Moves: this session needs attention: the plugin " + CHECK_FAILS + " on this Claude Code, "
                "so it takes no prompts or tool calls.\n" + said(CHECK_HOW))
    # FAULT is shown to the person as "needs attention"; the state keeps its name. A saved FAULT's own reason is said,
    # as the mod says it (v1.23 T5); a file judged damaged here has none.
    return ("Five Moves: this session needs attention: its state is missing, damaged or uncertain"
            + (" (" + fault + ")" if fault else "") + ", so it takes no prompts or tool calls.\n" + how)


def _no_constant(name):
    raise ValueError("not JSON: " + name)


def read_json(path):
    """A JSON file, read strictly: NaN and Infinity are not JSON (the mod's reader refuses
    them too). A byte-order mark at the start (an editor on Windows may add one) is not
    skipped: the mod's reader does not skip it either (seen in the real app, Claude Code
    2.1.323), so such a file is damaged to both gates, and one typed release replaces it. Read through _read_small
    (fifth pass G6): no wait on a pipe under the name, a plain file only, at most what the mod can read."""
    text = _read_small(path, MOD_READ_LIMIT)
    if text is None:
        if not os.path.lexists(path):
            raise FileNotFoundError(path)
        raise ValueError("not a small plain file of UTF-8 text")
    return json.loads(text, parse_constant=_no_constant)


def config_dir():
    """The same rule as the mod's: CLAUDE_CONFIG_DIR, else .claude under the home folder: USERPROFILE
    (then HOME) on Windows, HOME elsewhere. A USERPROFILE set on Linux is not the
    home, and with none of them there is no folder (the mod has none either; before this
    part asked the system for one)."""
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg:
        return cfg
    home = (os.environ.get("USERPROFILE") or os.environ.get("HOME")) if IS_WINDOWS else os.environ.get("HOME")
    if not home:
        raise RuntimeError("no config directory")
    return os.path.join(home, ".claude")


def gate_runs_here(base, session_id):
    """The mark the mod left for this launch, or None when the proof does not hold."""
    token = os.environ.get(TOKEN_NAME) or ""
    if not re.fullmatch(r"[A-Za-z0-9-]{12,80}", token):
        return None
    try:
        mark = read_json(os.path.join(base, "running", session_id, token + ".json"))
        if not isinstance(mark, dict) or mark.get("v") != V or mark.get("session") != session_id or mark.get("token") != token:
            return None
        kind = proof_kind()
        if mark.get("pid") is None:
            # The mod could not name its process. The token alone decides, but only where
            # this program cannot name a process either.
            return mark if kind == "none" else None
        pid = mark.get("pid")
        if kind == "none" or isinstance(pid, bool) or not isinstance(pid, int) or not isinstance(mark.get("start"), str):
            return None  # (in Python true is an int, and equals 1: it is no process id)
        parent = os.getppid()
        if parent != mark["pid"]:
            return None
        return mark if process(parent)[0] == mark["start"] else None
    except BaseException:
        return None


def _strs(x):
    return isinstance(x, list) and all(isinstance(i, str) for i in x)


def bad_part(data):
    """Whether one of a state's own parts is of the wrong kind. The same checks, part for
    part, as the mod's (register.ts, badPart): a part that is absent is fine, one that is
    there must be what the plugin writes."""
    hold = data.get("hold")
    if "hold" in data and not (isinstance(hold, dict) and hold.get("move") in ("pause", "archive")
                               and isinstance(hold.get("toolUseId"), str) and isinstance(hold.get("at"), str)
                               and all(k not in hold or isinstance(hold[k], str) for k in ("agentId", "note", "inheritedFrom", "foundAs", "releasedIn", "movedAt"))):
        return True
    if "fault" in data and not isinstance(data["fault"], str):
        return True
    last = data.get("lastRelease")
    if "lastRelease" in data and not (isinstance(last, dict) and isinstance(last.get("id"), str)
                                      and isinstance(last.get("at"), str) and _strs(last.get("covers"))):
        return True
    ended = data.get("ended")
    if "ended" in data and not (isinstance(ended, list) and all(
            isinstance(e, dict) and isinstance(e.get("hold"), str) and isinstance(e.get("by"), str) for e in ended)):
        return True
    born = data.get("born")
    if "born" in data and not (isinstance(born, dict) and isinstance(born.get("at"), str) and _strs(born.get("releases"))):
        return True
    if born and "helperHolds" in born and not (isinstance(born["helperHolds"], list) and all(
            isinstance(h, dict) and h.get("move") in ("pause", "archive") and isinstance(h.get("toolUseId"), str)
            and ("agentId" not in h or (isinstance(h["agentId"], str) and SESSION_ID.fullmatch(h["agentId"]))) for h in born["helperHolds"])):
        return True
    if any(key in data and not _strs(data[key]) for key in ("copyOwed", "inheritedCopyOwed")):
        return True
    return False


def _valid_state(data, session_id):
    """The same checks the mod makes (parseState): one format, this session, a sequence number,
    a time, and every part of the right kind. Anything else is a damaged file to both gates."""
    seq = data.get("seq") if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get("v") != V or data.get("session") != session_id:
        return False
    if isinstance(seq, bool) or not isinstance(seq, (int, float)):
        return False
    if isinstance(seq, float) and not seq.is_integer():  # a fraction, NaN, or a number too large to be finite
        return False
    if not 0 <= seq <= SEQ_MAX:
        return False
    return isinstance(data.get("updated"), str) and not bad_part(data)


def read_state_json(base, session_id):
    """The state file's JSON, read as read_json reads, through _read_small (v1.23 fourth pass, F18): no wait on a pipe
    under the name, a plain file only, at most what the mod can read (a larger file is damaged to it), strict UTF-8.
    Raises ValueError for anything else."""
    text = _read_small(os.path.join(base, "sessions", session_id + ".json"), MOD_READ_LIMIT)
    if text is None:
        raise ValueError("the state file cannot be read as the mod reads it")
    return json.loads(text, parse_constant=_no_constant)


def read_state(base, session_id):
    """(state, whether the hold was found as a line in the conversation)."""
    path = os.path.join(base, "sessions", session_id + ".json")
    if not os.path.exists(path):
        return "MISSING", False
    try:
        data = read_state_json(base, session_id)
        if not _valid_state(data, session_id):
            return "FAULT", False
        if data.get("state") in ("ACTIVE", "PAUSED", "ARCHIVED"):
            hold = data.get("hold")
            return data["state"], isinstance(hold, dict) and hold.get("foundAs") == "line"
    except Exception:
        pass
    return "FAULT", False


def released_elsewhere(base, session_id):
    """The other session in which the hold in the state file was released (a copy's, the mod's hold.releasedIn), or "":
    the agent's refusal says it, as the mod's does (fourth pass F11)."""
    try:
        data = read_state_json(base, session_id)
        hold = data.get("hold") if isinstance(data, dict) else None
        r = hold.get("releasedIn") if isinstance(hold, dict) else None
        return r if isinstance(r, str) and r else ""
    except Exception:
        return ""


def hold_time(base, session_id):
    """v1.24 (W5): the time of the hold in the state file, for the stop line, as the mod's holdTime takes it: the move's
    own time (movedAt), else the hold's time where the hold was not read back from another session's conversation
    (inheritedFrom); "" otherwise."""
    try:
        data = read_state_json(base, session_id)
        hold = data.get("hold") if isinstance(data, dict) else None
        if not isinstance(hold, dict):
            return ""
        at = hold.get("movedAt") if isinstance(hold.get("movedAt"), str) else (None if hold.get("inheritedFrom") else hold.get("at"))
        return at if isinstance(at, str) else ""
    except Exception:
        return ""


def read_fault(base, session_id):
    """The reason a valid saved FAULT gives for itself, or "" (no file, damaged or wrong-session
    file, not a FAULT, not readable). Validates format, session and parts so a
    damaged or wrong-session file containing CHECK_FAILS still gets the damaged-state message."""
    try:
        data = read_state_json(base, session_id)
        if _valid_state(data, session_id) and data.get("state") == "FAULT" and isinstance(data.get("fault"), str):
            return data["fault"]
    except Exception:
        pass
    return ""


SETUP_WORDS_LIMIT = 32768  # longer words are not shown (a path can be long; the mark is the mod's own file)


def setup_bad(mark):
    """Whether the mod's mark says this launch's Python set-up is not right.
    The decision goes by this field alone, never by the words."""
    return isinstance(mark, dict) and mark.get("setupBad") is True


def setup_words(mark, has_status):
    """The mod's words for that, for showing only. When they are missing or unusable, a plain sentence
    of the helper's own."""
    s = mark.get("setup") if isinstance(mark, dict) else None
    # v1.24 fifth pass (G6): a mark with no terminal whose words are not marked as said for it (setupSaid, written
    # since this pass) may be of an earlier build, whose words were the terminal's: the helper's own are said instead.
    old_words = isinstance(mark, dict) and mark.get("terminal") is False and mark.get("setupSaid") is not True
    if isinstance(s, str) and s.strip() and len(s) <= SETUP_WORDS_LIMIT and not old_words:
        return s
    return said("Five Moves: the Python in the plugin's settings cannot be used in this launch, so Claude Code refuses every "
                "prompt for now. " + ("Type " + STATUS + " by itself in the message box to see why and the one step."
                                   if has_status else "Leave with /exit and start Claude Code again; if this comes back, "
                                   "repair or remove the plugin (to turn it off: claude plugin disable five-moves@grantwilliams-ai)."))


def _unproved_mark(session_id):
    """This launch's own mark, read for its words only, when its proof did not hold."""
    token = os.environ.get(TOKEN_NAME) or ""
    if not re.fullmatch(r"[A-Za-z0-9-]{12,80}", token):
        return None
    try:
        mark = read_json(os.path.join(config_dir(), "five-moves", "running", session_id, token + ".json"))
        return mark if isinstance(mark, dict) and mark.get("token") == token and mark.get("session") == session_id else None
    except BaseException:
        return None


# v1.24, second pass (D5): words that are true where they are shown. The mod's mark says, in a field of its own,
# when Claude Code said at the session's start that there is no terminal (a claude -p run, the SDK, the Claude desktop
# app): "terminal": false. Then each phrase below is said in words that are true everywhere, as the mod says it
# (NO_TERMINAL_WORDS in register.ts, the same pairs in the same order; kit/agree.py checks that). With no mark, or a
# mark without that field, the terminal's words stay.
NO_TERMINAL_WORDS = [
    ("clear the box first (for example with Ctrl+U)", "clear the message box first"),
    ("clear the box (for example with Ctrl+U)", "clear the message box"),
    ("clear the box (Ctrl+U)", "clear the message box"),
    ("Leave with /exit and start Claude Code again in the terminal;", "Close this conversation and start a new one;"),
    ("Leave with /exit and start Claude Code again", "Close this conversation and start a new one"),
    ("leave with /exit and start Claude Code again", "close this conversation and start a new one"),
    ("Leave with /exit, then", "Close this conversation, then"),
    ("leave with /exit, and", "close this conversation, and"),
    ("To leave instead: /exit.", "To leave instead: close this conversation."),
    ("To leave: /exit.", "To leave: close this conversation."),
    ("The way out is /exit.", "The way out is to close this conversation."),
    ("and /exit the way out.", "and closing this conversation the way out."),
    ("/exit to leave", "close this conversation to leave"),
    ("Type /clear for a new session, or /fm-release to reopen this one.", "Start a new conversation, or type /fm-release to reopen this one."),
    ("or /clear for a new one.", "or start a new conversation."),
    ("The person can type /clear for a new session, or reopen this one", "The person can start a new conversation, or reopen this one"),
    ("/clear for a new session, or /fm-release to reopen", "Start a new conversation, or type /fm-release to reopen"),
]


# v1.24 fourth pass (F3): the words are chosen where a sentence is made, never in a finished text, as in the main part.
# said() is for the helper's own prose only (a text with nothing put into it): each such piece is said in the words of
# where it is shown, and only then is a value put in (a path, a saved fault, a note, a session id), byte for byte. The
# set-up words in the main part's mark come finished (said by the main part for the same launch) and are put in as
# they are. No text is changed after it is made.
def words_here(text, terminal=True):
    """The helper's own words as they are said where there is (or is not) a terminal. (Not "here": that name is the
    machine's own, below.)"""
    if terminal or not isinstance(text, str):
        return text
    for was, now in NO_TERMINAL_WORDS:
        text = text.replace(was, now)
    return text


_WHERE = {"terminal": True}


def said(text):
    """A piece of the helper's own prose, in the words of where this hook's answer is shown."""
    return words_here(text, _WHERE["terminal"])


def op_hook():
    _WHERE["terminal"] = True
    return _hook()


def _hook():
    event = json.loads(read_stdin())
    name = event.get("hook_event_name")
    if name not in ("PreToolUse", "PostToolBatch", "UserPromptSubmit", "PreSkillShellCommand"):
        raise ValueError("unknown hook event")  # nothing this hook was installed for: refuse
    if name == "PreToolUse" and event.get("tool_name") == "EndConversation":
        return None  # Claude Code's own; never touched by this plugin
    session_id = event.get("session_id")
    mark, by_line, held = None, False, ""
    if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", session_id):
        state = "BAD-ID"  # no file is named after such an id, and none is looked at
    else:
        base = os.path.join(config_dir(), "five-moves")
        mark = gate_runs_here(base, session_id)
        if mark is not None:
            state, by_line = read_state(base, session_id)
        else:
            state = "NOT-RUNNING"
            try:
                held = read_state(base, session_id)[0]  # only for the words: the decision stays a refusal
            except Exception:
                held = ""
    # The mod's mark says, in a field of its own,
    # when this launch's Python set-up is not right; then both guards decide alike (nothing passes but
    # the status command). The decision goes by that field; the mark's words are only shown. Where the
    # proof failed, this launch's own file is still read (the decision stays a refusal).
    def has(command):
        if mark is None:
            return False
        # v1.24 third pass (E2): where the main part's mark says it answers a command typed as text ("typed": where
        # Claude Code did not say the session draws in a terminal), the command can be answered here whether or not
        # Claude Code made it. The proof of the launch (mark) and the set-up check (bad) stay as they are, and this
        # helper still never releases or opens anything itself: it only lets the text through to the main part.
        if mark.get("typed") is True:
            return True
        if command == REPORT:
            return mark.get("report") is True  # Only a main part that made it says so
        if command == OPEN:
            return mark.get("open") is True  # only a main part that made /fm-open says so
        if command == HELP:
            return mark.get("help") is True  # only a main part that made /fm-help says so (v1.24)
        own = mark.get("release" if command == RELEASE else "status")
        return own is True if own is not None else mark.get("commands") is True
    seen = mark if mark is not None else (_unproved_mark(session_id) if state == "NOT-RUNNING" else None)
    _WHERE["terminal"] = not (isinstance(seen, dict) and seen.get("terminal") is False)
    bad = setup_bad(seen)
    setup = setup_words(seen, has(STATUS)) if bad else ""
    has_release = has(RELEASE) and not bad
    prompt = str(event.get("prompt") or "")  # Not stripped of line breaks (see OWN_COMMAND)
    command = own_command(prompt) if name == "UserPromptSubmit" else None
    # v1.24 fourth pass (F2): where a proved mark says the session draws in a terminal, a command Claude Code runs
    # there never comes to this hook as a prompt (run on 2.1.337 and 2.1.335: no prompt event for "/fm-status",
    # " /fm-status" or "/fm-help"). So a prompt here that reads as a command is text Claude Code did not run as one,
    # and it takes the ordinary state check below, as in the main part. A mark of an older build, which says
    # nothing of the terminal, keeps the earlier rule (the command's text is passed on).
    at_terminal = mark is not None and mark.get("terminal") is True
    if command is not None and not at_terminal and has(command) and not (bad and command == RELEASE):
        return None  # exactly one of the mod's own commands: the mod answers it, and it starts no model turn
    if state == "ACTIVE" and (mark.get("moves") is not True or bad):
        state = "NOT-READY"  # a session that can work must be able to pause, and have a usable Python
    check = mark.get("check") if mark is not None and mark.get("check") in ("failed", "passed") else ""
    fault = ""
    inferred = False
    if state == "ACTIVE" and check == "failed":
        # The mod failed its check of this conversation, and its comparison then makes a saved
        # ACTIVE a FAULT; where that could not be saved, the FAULT is in the mod's memory only and
        # the file still says ACTIVE. This guard decides as the mod does, in the words it uses for a
        # saved FAULT of that check (the mod's own commands were answered above, as there).
        state, fault, inferred = "FAULT", "the plugin " + CHECK_FAILS, True
    if state == "ACTIVE":
        return None
    if state == "FAULT" and not fault:
        fault = read_fault(base, session_id)
    copy_st, kind = None, "none"
    if state == "ARCHIVED" or (state == "NOT-RUNNING" and held == "ARCHIVED"):  # The copy sentence there too
        try:
            copy_st = copy_status(base, session_id)
            kind = copy_kind_of(copy_st, archive_in_force(base, session_id))
        except Exception:
            kind = "unreadable"
    released_in = released_elsewhere(base, session_id) if state in ("PAUSED", "ARCHIVED") else ""
    held_at = hold_time(base, session_id) if state in ("PAUSED", "ARCHIVED") else ""
    text = refuse_text(state, by_line, has_release, fault, check, kind, copy_st, has(STATUS), setup, held, released_in, held_at, inferred)
    helps = release_helps(state, has_release, fault, check)
    if name == "PreToolUse":
        if helps and not setup and state in ("PAUSED", "ARCHIVED"):
            words = (" " + _copy_words(kind, copy_st if isinstance(copy_st, dict) else {}, has(STATUS), agent=True)) if state == "ARCHIVED" and (by_line or kind != "saved") else ""
            text = agent_denied(state, words, by_line, released_in, held_at)
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                       "permissionDecision": "deny",
                                       "permissionDecisionReason": text}}
    if name == "PreSkillShellCommand":
        # v1.15. Claude Code 2.1.332 and later: the step at which a shell command written into a
        # skill or command file is run. Neither the mod's tool guard nor PreToolUse is asked
        # about such a command; since v1.22 the mod stands here too (classic.PreSkillShellCommand),
        # and this is the second gate at that step. Refused in both forms
        # Claude Code's documents give for it (tried on 2.1.334, each by itself: the command
        # does not run). The skill's text still loads, with a "not run" line in the command's
        # place; whether it then reaches the model is the prompt guards' matter, not this one's.
        return {"decision": "block", "reason": text,
                "hookSpecificOutput": {"hookEventName": "PreSkillShellCommand",
                                       "permissionDecision": "deny",
                                       "permissionDecisionReason": text}}
    if name == "PostToolBatch":
        # M1 (ninth pass): where the main part runs (a proved mark), it leaves this stop out of the model's requests, so
        # the stop says only the refusal; where it does not, the stop is read with the next request, and carries L1's note.
        return {"continue": False, "stopReason": text if mark is not None else stop_record(text)}
    # A prompt turned away is dropped, not kept. Said in the same words
    # as the mod says it: the short screen for the agent's own Pause or Archive where the release is the way on.
    if helps and not setup and not by_line and state in ("PAUSED", "ARCHIVED") and not released_in:
        return {"decision": "block", "reason": short_drop(state, kind, copy_st, has(STATUS))}
    return {"decision": "block", "reason": one_line(text + "\n" + said(NOT_KEPT if helps else NOT_KEPT_LATER), has(STATUS), setup)}


# ---------------------------------------------------------------- put: one writer at a time

class Busy(Exception):
    """Another writer held the lock for the whole wait."""


class Locked:
    """A lock the operating system holds for this process and drops when it exits."""

    def __init__(self, path, wait):
        self.path, self.wait, self.fd = path, wait, None

    def __enter__(self):
        make_private(os.path.dirname(self.path))
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600)
        deadline = time.monotonic() + self.wait
        try:
            while True:
                try:
                    if IS_WINDOWS:
                        import msvcrt
                        if os.fstat(self.fd).st_size == 0:
                            os.lseek(self.fd, 0, os.SEEK_SET)
                            os.write(self.fd, b"L")
                        os.lseek(self.fd, 0, os.SEEK_SET)
                        msvcrt.locking(self.fd, msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return self
                except OSError as err:
                    if IS_WINDOWS:
                        # The CRT reports a byte-range conflict as EACCES. It can occur
                        # on the first write too, once another writer has set and locked the byte.
                        winerror = getattr(err, "winerror", None)
                        busy = winerror == 33 or (winerror is None and err.errno == errno.EACCES and os.fstat(self.fd).st_size > 0)
                    else:
                        busy = err.errno in (errno.EAGAIN, errno.EWOULDBLOCK)
                    if not busy:
                        raise
                    if time.monotonic() >= deadline:
                        raise Busy() from err
                    time.sleep(0.03)
        except BaseException:
            os.close(self.fd)
            self.fd = None
            raise

    def __exit__(self, *_):
        try:
            if IS_WINDOWS:
                import msvcrt
                os.lseek(self.fd, 0, os.SEEK_SET)
                msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
            os.close(self.fd)
            self.fd = None
        return False


def content_id(path):
    """'absent', 'unreadable', or the SHA-256 of a file's text, read the way the mod reads it:
    as UTF-8, a byte-order mark at the start kept as the character it is. Both sides must
    name the same content the same way, or the file could never be replaced. (Up to v1.5
    this side dropped the mark and the mod did not: a state file that began with one was
    damaged to both gates and could not be released.)"""
    try:
        with open(path, "rb") as f:
            # The mod cannot read a file larger than Claude Code lets one read be. Such a file
            # is unreadable to this side too, or the two would never agree and the file could
            # never be replaced (a damaged state could then never be released).
            if os.fstat(f.fileno()).st_size > MOD_READ_LIMIT:
                return "unreadable"
            data = f.read(MOD_READ_LIMIT + 1)  # (never more than that, however the file grows meanwhile)
            if len(data) > MOD_READ_LIMIT:
                return "unreadable"
            text = data.decode("utf-8", "replace")
    except FileNotFoundError:
        return "absent"
    except OSError:
        return "unreadable"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


RAW_ID = re.compile(r"bytes:[0-9a-f]{64}")
RAW_ID_LIMIT = 64 << 20  # a file larger than this is not read to name it
RAW_ID_SECONDS = 4.0  # nor one whose reading is still going on after this long, looked at between pieces (the mod waits nine seconds for an answer)


def raw_id(path):
    """'absent', 'unreadable', or 'bytes:' and the SHA-256 of a file's very bytes, whatever
    they are and however many (up to 64 MiB). This is how a file is named that the mod could
    not read at all (Claude Code lets one read be 4 MiB at most): the mod has nothing of such
    a file, but two of them are still two files. 'unreadable' is left for a file
    that this program cannot read either: no right to, an error of the disk, over 64 MiB,
    not a plain file (a pipe, a device, a folder), or not read to its end in four seconds.
    The size limit holds while the file is read, not only before (a file that
    grew after the look at its size was read past the limit): never more than 64 MiB and one
    byte are read (v1.9 read up to 1 MiB past it). The four seconds are looked
    at between pieces of at most 1 MiB, so they end a reading that is slow, not one read that
    the system keeps waiting (in v1.9 a single read that blocked for 4.3 seconds was
    not cut short). For that the hard limit is the mod's own wait: it gets no answer, and a
    release then stops and says so. On Windows a pipe under the name is not kept from making
    this program wait either (there is no way to open without waiting there; not
    tried on Windows)."""
    try:
        h, size, until = hashlib.sha256(), 0, time.monotonic() + RAW_ID_SECONDS
        # (Opened so that a pipe under the name cannot make this program wait for a writer.)
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_BINARY", 0))
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_size > RAW_ID_LIMIT:
                return "unreadable"
            f, fd = os.fdopen(fd, "rb"), None
        finally:
            if fd is not None:
                os.close(fd)
        with f:
            while True:
                chunk = f.read(min(1 << 20, RAW_ID_LIMIT + 1 - size))
                if not chunk:
                    break
                size += len(chunk)
                if size > RAW_ID_LIMIT or time.monotonic() > until:
                    return "unreadable"
                h.update(chunk)
    except FileNotFoundError:
        return "absent"
    except OSError:
        return "unreadable"
    return "bytes:" + h.hexdigest()


def is_utf8(path):
    """Whether a file's bytes, as many as the mod can read, are valid UTF-8 text (v1.23 fourth pass, F2). The mod reads
    the character U+FFFD both where a file holds it as text and where its bytes are not UTF-8; it asks this to tell
    the two apart. False for anything that cannot be read here, is larger than the mod can read, or is no plain file
    (read with no wait on a pipe)."""
    return _read_small(path, MOD_READ_LIMIT) is not None


def op_id(a):
    """How a file the mod could not read is named (raw_id); with utf8, also whether its bytes are valid UTF-8 text.
    in: target, utf8 (optional)   out: ok, id, utf8 (when asked)"""
    if not isinstance(a.get("target"), str):
        raise ValueError("id: bad arguments")
    out = {"ok": True, "id": raw_id(a["target"])}
    if a.get("utf8") is True:
        out["utf8"] = is_utf8(a["target"])
    return out


def replace(tmp, target):
    """os.replace. On Windows it fails while another program has the target open, so there it
    is tried again for a little over half a second. Anywhere else a refusal is final at once."""
    tries = 12 if IS_WINDOWS else 1
    for attempt in range(tries):
        try:
            os.replace(tmp, target)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(0.05)


PUBLISH_BY_RENAME = IS_WINDOWS  # (Windows makes no hard links in every folder; a test can act the rename out elsewhere)


def publish_new(tmp, target):
    """Put a whole new file under its name, never over a file that is there by now. On Windows a rename (which never
    replaces) is tried again for a little over half a second while another program has the new file open (a virus
    scan, the search indexer), as replace() is (fifth pass G3); a name that is taken fails at once. Elsewhere a hard
    link, then the part file removed."""
    if PUBLISH_BY_RENAME:
        for attempt in range(12):
            try:
                os.rename(tmp, target)
                return
            except FileExistsError:
                raise
            except PermissionError:
                if attempt == 11 or os.path.lexists(target):
                    raise
                time.sleep(0.05)
        return
    os.link(tmp, target)
    os.remove(tmp)


def sync_folder(path):
    """Ask the system to put a folder's own entry (the new name of a replaced file) on disk.
    Possible on Linux and macOS; Windows gives no way to do it, and there it is skipped."""
    if IS_WINDOWS:
        return
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def make_private(path):
    """A folder the plugin makes for its own files (sessions, damaged, the lock's) is
    for the owner only. Each missing level is made 0700; one that is already there keeps the
    rights it has. On Windows the mode means nothing: a new folder takes the rights of the
    folder it is made in."""
    missing = []
    at = os.path.abspath(path)
    while at and not os.path.isdir(at) and os.path.dirname(at) != at:
        missing.append(at)
        at = os.path.dirname(at)
    for one in reversed(missing):
        try:
            os.mkdir(one, 0o700)
        except FileExistsError:
            pass


def keep_private(own):
    """The plugin's own folder holds state files (they can carry the agent's note),
    the record and the releases. Some of those the mod writes through Claude Code, which makes
    them with the system's usual rights. So the folder itself is closed to everyone but its
    owner: if it is a real folder of this user's and others can get into it, their rights are
    taken off it.
    The folder is opened once, without following a link
    under its own name, and everything is done to what was opened: its owner is read from the
    opening and its rights are changed through the opening. v1.18 looked at the name and then
    changed by the name, so a folder swapped for a link in between had the folder the link
    leads to changed. (The way TO the folder is followed, as everywhere: it is the person's
    to place. Only the last name is not.)
    Not on Windows (no such rights there). Never a folder of another user's. A failure is not
    a fault of the write; it is answered, so that the mod can record it and /fm-status show it.
    Answers None when the folder is closed to others (or there is nothing to do), else why not."""
    if IS_WINDOWS or not isinstance(own, str) or not own:
        return None
    fd = None
    try:
        fd = os.open(own, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0))
        st = os.fstat(fd)
        if not stat.S_ISDIR(st.st_mode):
            return "it is not a folder"
        if st.st_uid != os.getuid():
            return "it belongs to another user"
        if stat.S_IMODE(st.st_mode) & 0o077:
            os.fchmod(fd, stat.S_IMODE(st.st_mode) & 0o700)
        return None
    except OSError as err:
        return ("it is a link, or not a folder" if err.errno in (errno.ELOOP, errno.ENOTDIR) else str(err))[:200]
    finally:
        if fd is not None:
            os.close(fd)


def keep_aside(target, aside):
    """Keep the file that is about to be replaced, whole, under another name: a second name
    for the same file where the system allows it (nothing is copied, nothing can be cut
    short), else a copy. Never over a file that is already there. Answers whether it is kept."""
    try:
        make_private(os.path.dirname(aside))
        if os.path.lexists(aside) or not os.path.isfile(target) or is_link(target):
            return False
        try:
            os.link(target, aside)
        except OSError:
            shutil.copyfile(target, aside)
        if not IS_WINDOWS:
            # The kept file is for the owner only, like the state file itself. (As a
            # second name it is the same file as the one about to be replaced.)
            try:
                os.chmod(aside, 0o600)
            except OSError:
                pass
        return True
    except OSError:
        return False


def op_put(a):
    """Replace a["target"] with a["text"], only if its content is still a["expect"]: 'absent',
    a SHA-256 (of its text, as the mod read it), 'bytes:' and a SHA-256 (of its very bytes:
    a file the mod could not read, named by op id), or 'unreadable' (there, and neither the
    mod nor this program could read it: this program looks again, under the lock, whether it
    can, and a file it CAN read is not replaced for a caller that could not name it. Up to
    v1.8 every file over 4 MiB passed as 'unreadable' here, so a caller whose op id had
    failed or run out of time took two different large files for one). There is
    no way to ask for a replacement whatever the file holds. With a["aside"], the file that is replaced is
    first kept under that name (the answer says whether it was). Answers ok, or why not:
    'changed' (somebody else wrote first; read again and decide again), 'busy', or the error."""
    target, lock, expect, text = a["target"], a["lock"], a["expect"], a["text"]
    aside = a.get("aside")
    if not all(isinstance(x, str) for x in (target, lock, expect, text)) or not (aside is None or isinstance(aside, str)):
        raise ValueError("put: bad arguments")
    if expect not in ("absent", "unreadable") and not re.fullmatch(r"[0-9a-f]{64}", expect) and not RAW_ID.fullmatch(expect):
        raise ValueError("put: bad arguments")
    try:
        with Locked(lock, float(a.get("wait", 6))):
            # A text is compared as the mod read it; bytes, and "nobody can read it", as this program reads.
            by_text = expect == "absent" or len(expect) == 64
            if (content_id(target) if by_text else raw_id(target)) != expect:
                return {"ok": False, "why": "changed"}
            make_private(os.path.dirname(target))
            not_closed = keep_private(a.get("own"))
            kept = keep_aside(target, aside) if aside else None
            tmp = "%s.%d.%s.tmp" % (target, os.getpid(), os.urandom(4).hex())
            try:
                # For the owner only (0600), whatever the umask; the rename keeps
                # that. v1.17 made it with the system's usual rights (0644 on a default Linux),
                # and a state file can carry the agent's note.
                with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
                    f.write(text.encode("utf-8"))
                    f.flush()
                    os.fsync(f.fileno())
                replace(tmp, target)
                sync_folder(os.path.dirname(target))
            except BaseException:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                raise
            out = {"ok": True} if kept is None else {"ok": True, "aside": kept}
            if not_closed:
                out["ownNotClosed"] = not_closed
            return out
    except Busy:
        return {"ok": False, "why": "busy"}
    except OSError as err:
        return {"ok": False, "why": "io", "detail": str(err)[:200]}


def op_read(a):
    """v1.24 fifth pass (G2): a state file read under the writer's lock, after a write whose answer was lost.
    in: target, lock, wait   out: ok, and absent (not there) or text; or ok false and why"""
    target, lock = a.get("target"), a.get("lock")
    if not isinstance(target, str) or not isinstance(lock, str):
        raise ValueError("read: bad arguments")
    try:
        with Locked(lock, float(a.get("wait", 6))):
            # Seventh pass (J3): read as _read_small reads (no wait on a pipe, a plain file only), so nothing in the
            # state's place can hold the lock; a file that is not there keeps its own answer.
            if not os.path.lexists(target):
                return {"ok": True, "absent": True}
            text = _read_small(target, 4 << 20)
            if text is None:
                return {"ok": False, "why": "not a plain readable UTF-8 file of at most 4 MiB"}
            return {"ok": True, "text": text}
    except Busy:
        return {"ok": False, "why": "busy"}
    except (OSError, UnicodeDecodeError) as err:
        return {"ok": False, "why": str(err)[:200]}


# ---------------------------------------------------------------- copy: the Archive copy

PEEK_FULL_BYTES = 64 << 20  # up to this much, peek compares the content itself
PARTIAL = ".partial"  # the end of the name of a copy folder that is not finished
PARTIAL_NAME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-\d{3}Z_[A-Za-z0-9-]*_[0-9a-f]{6}\.partial")
PARTIAL_OLD = 600  # seconds after which an unfinished copy folder is taken to be abandoned
SESSION_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


class Untrusted(Exception):
    """Something in a conversation's folder that the plugin does not copy."""


def is_link(path):
    """Whether a name is a link of any kind and not the file or folder itself: a symbolic
    link, or on Windows any reparse point, which is what a junction is (os.path.islink does
    not see junctions). The reparse part has run on one Windows laptop, with real junctions
    (cases U6, U7, U12 and U18)."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if os.path.islink(path):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT


def plain_file(path):
    """A file that is really there under this very name: not a link, not a junction, not a
    pipe or a device."""
    return not is_link(path) and os.path.isfile(path)


def inside(path, folder):
    path, folder = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(folder))
    try:
        return os.path.commonpath([path, folder]) == folder
    except ValueError:  # different drives
        return False


def conversation_files(src):
    """The conversation file and every file in the folder beside it (its helpers'
    conversations), as (name inside a copy, path), in a fixed order.
    Nothing is left out silently and nothing from outside comes in: a folder that cannot be
    listed raises OSError; a link, a Windows junction, anything that is not a plain file or
    folder, or anything that leads outside raises Untrusted. That goes for the conversation
    file itself, for the helpers' folder itself, and for every folder and file in it. The
    same rules read a copy back, so a copy with a link in it is no copy."""
    name = os.path.basename(src)
    if not plain_file(src):
        raise Untrusted(name)
    files = [(name, src)]
    beside = src[:-len(".jsonl")]
    top = os.path.basename(beside)
    if os.path.lexists(beside):
        # The helpers' folder: a real folder, right beside the conversation file.
        if is_link(beside) or not os.path.isdir(beside) or not inside(beside, os.path.dirname(src)):
            raise Untrusted(top)

        def fail(err):
            raise err

        for folder, dirs, names in os.walk(beside, onerror=fail):
            dirs.sort()
            for n in dirs:
                full = os.path.join(folder, n)
                if is_link(full) or not inside(full, beside):
                    raise Untrusted(top + "/" + os.path.relpath(full, beside).replace(os.sep, "/"))
            for n in sorted(names):
                full = os.path.join(folder, n)
                rel = top + "/" + os.path.relpath(full, beside).replace(os.sep, "/")
                if not plain_file(full) or not inside(full, beside):
                    raise Untrusted(rel)
                files.append((rel, full))
    return files


def signature(files):
    """Cheap to take: each file's name, size and time of last change. The time is carried as
    text: as a number it would lose its last digits on the way through the mod (JavaScript)."""
    out = []
    for rel, full in files:
        st = os.stat(full)
        out.append([rel, st.st_size, str(st.st_mtime_ns)])
    return out


def opened(full):
    """A file to read: by its path, or, for a file in a folder that is held open, by the
    function that opens it there."""
    return full() if callable(full) else open(full, "rb")


def digest(files):
    """One SHA-256 over every file's name, size and bytes."""
    h = hashlib.sha256()
    for rel, full in files:
        one, size = hashlib.sha256(), 0
        with opened(full) as f:
            while True:
                chunk = f.read(1 << 20)
                if not chunk:
                    break
                one.update(chunk)
                size += len(chunk)
        h.update(rel.encode("utf-8") + b"\0" + str(size).encode() + b"\0" + one.digest())
    return h.hexdigest()


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def archives_held(files, wanted):
    """Which of the wanted Archive calls these conversation files hold WITH their receipt: a
    tool_use block with that id that calls the Archive tool, and a tool_result block for that
    id whose text is the plugin's receipt. Read as JSON rows; a mere mention does not count."""
    calls, receipts = set(), set()
    needles = [w.encode("utf-8") for w in wanted]
    for rel, full in files:
        if not rel.endswith(".jsonl"):
            continue
        with opened(full) as f:
            for line in f:
                # A row whose text spells a character in JSON's \u form is parsed too
                # (an id written so is the same id once read; only the parsed row decides).
                if not any(n in line for n in needles) and b"\\u" not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                message = row.get("message") if isinstance(row, dict) else None
                blocks = message.get("content") if isinstance(message, dict) else None
                if not isinstance(blocks, list):
                    continue
                for b in blocks:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "tool_use" and b.get("name") == ARCHIVE_TOOL and b.get("id") in wanted and message.get("role") == "assistant":
                        calls.add(b["id"])
                    elif (b.get("type") == "tool_result" and b.get("tool_use_id") in wanted and message.get("role") == "user"
                          and b.get("is_error") is not True and text_of(b.get("content")).startswith("Archived.")):
                        receipts.add(b["tool_use_id"])
    return [w for w in wanted if w in calls and w in receipts]


class NotPlain(Exception):
    """A name in one of the plugin's own folders that should be a real folder or a plain file
    made by this very call, and is a link, a Windows junction, something that was already
    there, or something else."""


class Taken(NotPlain):
    """A name that this call was about to give to a new folder or file, and that is in use."""


_DIR = getattr(os, "O_DIRECTORY", 0)
_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_CLOEXEC = getattr(os, "O_CLOEXEC", 0)
_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
# Linux and macOS: a folder can be opened, and everything in it named through that opening.
BY_OPENING = (not IS_WINDOWS and bool(_DIR and _NOFOLLOW)
              and all(f in os.supports_dir_fd for f in (os.open, os.mkdir, os.stat, os.unlink, os.rmdir, os.rename))
              and os.listdir in os.supports_fd)
NOT_A_FOLDER = (errno.ELOOP, errno.ENOTDIR, getattr(errno, "EMLINK", errno.ELOOP))


# ---- Windows: everything in a folder is named through the folder's own handle.
# RUN ON ONE WINDOWS LAPTOP (Windows 11 on NTFS, Python 3.13 and 3.10): with the helper alone
# (step 1, three times, 2026-11-30 and 12-01) and under Claude Code itself with the stand-in
# (step 2, to v1.18 under 2.1.323, 2.1.334 and 2.1.335; v1.22 under 2.1.336). As v1.9 everything here
# worked but the rename. From v1.10 the rename worked too, through the handles, and Archive copies
# were made; a folder turned into a junction in place was not written through (the kit's case U18
# passed, with each junction first seen to lead outside). From v1.12 on no case failed there (as
# 142 passed, 15 showed known limits, 3 were not run). v1.22 ran there too (2026-12-05,
# before and after one of its fix rounds; after it no case failed, on both Pythons). v1.19 to v1.21 did
# not run there on their own. NOT RUN ON WINDOWS: the naming of a folder that could not be removed (_win_path_of: no case makes a
# removal fail there), other file systems than NTFS, and anything with a real model.
#
# Python's own file functions take a path, and a path is followed: through a junction that a
# folder was turned into, or replaced by, a moment ago. So on Windows the helper does not use
# them inside its archive folders. It opens a folder once, and from then on names what is in
# it through that handle (NtCreateFile with the folder's handle as the root): the name is
# looked up in that very folder. A file is made, read and removed that way, a folder made,
# opened, listed and removed that way, and a folder is renamed and removed through its own
# handle, so it is that very folder and never whatever was put under its name.
# A folder the helper holds is opened without sharing the right to delete, which also keeps
# other programs from renaming or removing it while it is held.
#
# In v1.9, three calls changed to what Microsoft's pages say in so many words:
#   - A folder is renamed with its parent's handle as the root of the new name. (v1.8 gave no
#     root and a bare name. The Win32 page reads that as "relative to the process's current
#     directory", the driver page as "in the same folder".)
#   - FILE_DIRECTORY_FILE is no longer combined with FILE_OPEN_REPARSE_POINT, which is not in
#     the page's list of options that go with it. A folder that is there is opened as
#     whatever it is (FILE_OPEN_REPARSE_POINT alone) and then asked what it is; a new folder
#     is made with FILE_DIRECTORY_FILE alone, after a look that the name is free and with a
#     look afterwards that it is the new folder that has the name (Held._win_make).
#   - Which folder a handle has open is told by the 128-bit file number where the system
#     gives it (the form that also tells files apart on ReFS), else by the 64-bit one.
# Every refusal by Windows names the call that was refused, so that a first run shows which.
#
# v1.10, after that first run (step 1, the project manager's record and diag_rename.py):
#   - The rename. SetFileInformationByHandle answered v1.9's request (the parent's handle as
#     root, a bare name) with error 87, every time; with no root it takes a bare name as
#     relative to the working folder, and a full path as it is. So that call resolves the name
#     itself, as a path. The helper now asks first with the system's own call underneath it
#     (NtSetInformationFile, FileRenameInformation), which is the one the driver page
#     describes: the parent's handle as root and one plain name, and no path at all. If
#     Windows refused that, v1.10 asked a second way: SetFileInformationByHandle with no
#     root and the full path of the new name. (v1.10 called that "the way the laptop took".
#     That was wrong as said: only the project manager's own test script had renamed that
#     way there, a folder whose parent nobody held. In the second run the helper renamed the
#     first way, and the second never ran. It is gone in v1.11, below.) How the copy was
#     renamed is in the copy's answer, so a run shows it.
#   - A file made in a folder that had been turned into a junction in place was refused by
#     Windows with 0xC0000280 (STATUS_REPARSE_POINT_NOT_RESOLVED), not with the 0xC0000281
#     this was written for. Both now mean "not the plain folder that was asked for".
#   - The form of the file number (128-bit or 64-bit) is in the copy's answer too.
#
# v1.11, after the second run (the rename through the handles worked on the laptop):
#   - The second way of renaming, by full path, is gone. It never ran on any Windows: the
#     laptop took the first way. Its request was not the one the laptop's own test had shown to
#     work (it sent a path with \\?\ in front, with the parent held). It
#     was the one place where the helper had Windows walk a path, and so the one way a
#     finished copy could get its name somewhere else. A Windows that
#     refuses the first way now makes no Archive copy, and the error names the call.
#   - NtSetInformationFile counts as done only when it answers 0, plain success.
#   - The answer says how many handles were told apart by which form of file number (before,
#     one handle that fell back made the whole run say "64-bit").
#   - An unfinished folder that could not be emptied or removed is named by where it is, on
#     Windows too (asked of its handle: _win_path_of, NOT YET RUN ON WINDOWS; if the asking
#     fails the answer is given without the place). And a copy that fails
#     on an error of the system, whose unfinished folder then cannot be removed, no longer
#     answers with the system's error alone: it says the folder is still there.

_W = {}
_W_FOLDER = 0x0001 | 0x0020 | 0x0080 | 0x100000  # list the folder, pass through it, read its attributes; wait for each call
_W_SHARE_HELD = 0x1 | 0x2  # others may read and write in it, not delete or rename it
_W_SHARE_ALL = 0x1 | 0x2 | 0x4
_W_DELETE = 0x10000
_W_REPARSE, _W_IS_FOLDER = 0x400, 0x10  # FILE_ATTRIBUTE_REPARSE_POINT (a junction, a link, a cloud file's mark); FILE_ATTRIBUTE_DIRECTORY
# NtCreateFile's answers that mean "not the plain folder or file that was asked for":
# STATUS_NOT_A_DIRECTORY, STATUS_FILE_IS_A_DIRECTORY, STATUS_DIRECTORY_IS_A_REPARSE_POINT and
# STATUS_REPARSE_POINT_NOT_RESOLVED (the last two: something was to be made in a folder that
# has been turned into a junction; the last is what the laptop answered in step 1, case U18).
_W_NOT_PLAIN = (0xC0000103, 0xC00000BA, 0xC0000281, 0xC0000280)
# Which forms this run used on Windows, for the copy's answer: "rename", and how many handles
# were told apart by which form of file number.
_W_USED = {}
_W_NUMBERS = {"128-bit": 0, "64-bit": 0}


def _win():
    """The Windows calls used below, set up once."""
    if _W:
        return _W
    import ctypes
    u32, ptr = ctypes.c_uint32, ctypes.c_void_p

    class Name(ctypes.Structure):  # UNICODE_STRING
        _fields_ = [("length", ctypes.c_uint16), ("room", ctypes.c_uint16), ("text", ptr)]

    class Attrs(ctypes.Structure):  # OBJECT_ATTRIBUTES
        _fields_ = [("length", u32), ("root", ptr), ("name", ctypes.POINTER(Name)), ("attributes", u32), ("security", ptr), ("quality", ptr)]

    class Status(ctypes.Structure):  # IO_STATUS_BLOCK
        _fields_ = [("status", ptr), ("information", ptr)]

    class Info(ctypes.Structure):  # BY_HANDLE_FILE_INFORMATION
        _fields_ = [(n, u32) for n in ("attributes", "made_low", "made_high", "read_low", "read_high", "written_low", "written_high",
                                       "volume", "size_high", "size_low", "links", "index_high", "index_low")]

    class FileId(ctypes.Structure):  # FILE_ID_INFO: the volume's serial number, then the file's 128-bit number on it
        _fields_ = [("volume", ctypes.c_uint64), ("number", ctypes.c_ubyte * 16)]

    _W.update(ctypes=ctypes, Name=Name, Attrs=Attrs, Status=Status, Info=Info, FileId=FileId)
    if not IS_WINDOWS:
        return _W  # (the shapes alone, for the kit's check of their sizes)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    nt = ctypes.WinDLL("ntdll")
    k.CreateFileW.restype = ptr
    k.CreateFileW.argtypes = (ctypes.c_wchar_p, u32, u32, ptr, u32, u32, ptr)
    k.GetFileInformationByHandle.restype = ctypes.c_int
    k.GetFileInformationByHandle.argtypes = (ptr, ctypes.POINTER(Info))
    k.GetFileInformationByHandleEx.restype = ctypes.c_int
    k.GetFileInformationByHandleEx.argtypes = (ptr, ctypes.c_int, ptr, u32)
    k.SetFileInformationByHandle.restype = ctypes.c_int
    k.SetFileInformationByHandle.argtypes = (ptr, ctypes.c_int, ptr, u32)
    k.CloseHandle.restype = ctypes.c_int
    k.CloseHandle.argtypes = (ptr,)
    nt.NtCreateFile.restype = u32
    nt.NtCreateFile.argtypes = (ctypes.POINTER(ptr), u32, ctypes.POINTER(Attrs), ctypes.POINTER(Status), ptr, u32, u32, u32, u32, ptr, u32)
    nt.RtlNtStatusToDosError.restype = u32
    nt.RtlNtStatusToDosError.argtypes = (u32,)
    nt.NtSetInformationFile.restype = u32
    nt.NtSetInformationFile.argtypes = (ptr, ctypes.POINTER(Status), ptr, u32, ctypes.c_int)
    k.GetFinalPathNameByHandleW.restype = u32
    k.GetFinalPathNameByHandleW.argtypes = (ptr, ptr, u32, u32)
    _W.update(k=k, nt=nt)
    return _W


def _win_error(call, code=None):
    """The error for a Windows call that was refused. It names the call, so that a first run on
    a Windows this was never run on shows which of the helper's calls Windows did not take."""
    ctypes = _win()["ctypes"]
    code = ctypes.get_last_error() if code is None else code
    return ctypes.WinError(code, "Five Moves helper: Windows refused %s: %s" % (call, ctypes.FormatError(code).strip()))


def _win_close(handle):
    if handle:
        _win()["k"].CloseHandle(handle)


def _win_path(path, follow=False, hold=True):
    """Open a folder by its path (only the plugin's own folder is opened this way, and a path
    that is merely compared). hold: so that it cannot be renamed or removed while it is open.
    Without follow, a junction or link under the last name is opened as the link it is."""
    w = _win()
    # FILE_FLAG_BACKUP_SEMANTICS (needed to open a folder), FILE_FLAG_OPEN_REPARSE_POINT; OPEN_EXISTING (3).
    flags = 0x02000000 | (0 if follow else 0x00200000)
    handle = w["k"].CreateFileW(path, (_W_FOLDER & 0xFFFF) if hold else 0x0080, _W_SHARE_HELD if hold else _W_SHARE_ALL, None, 3, flags, None)
    if handle is None or handle == w["ctypes"].c_void_p(-1).value:
        raise _win_error("CreateFileW (open a folder by its path)")
    return handle


def _win_child(parent, name, access, share, disposition, options, as_itself=True):
    """Open or make `name` directly in the folder the handle `parent` has open. disposition:
    1 open what is there, 2 make it new (a name that is taken is refused). options: 0x1 it is
    a folder (FILE_DIRECTORY_FILE), 0x40 it must not be one, 0 whatever it is. as_itself: a
    link or a junction under the name is opened as the link it is, never followed
    (FILE_OPEN_REPARSE_POINT). Microsoft's page for this call does not list that option among
    those that go with FILE_DIRECTORY_FILE, so the two are never asked for together: the one
    caller that makes a folder (Held._win_make) asks without it, and looks before and after.
    Every call waits for its answer."""
    if options & 0x1 and as_itself:
        raise ValueError("FILE_DIRECTORY_FILE is not asked for together with FILE_OPEN_REPARSE_POINT")
    w = _win()
    ctypes = w["ctypes"]
    text = ctypes.create_unicode_buffer(name)
    size = len(name.encode("utf-16-le"))
    uname = w["Name"](size, size + 2, ctypes.addressof(text))
    attrs = w["Attrs"](ctypes.sizeof(w["Attrs"]), parent, ctypes.pointer(uname), 0x40, None, None)  # OBJ_CASE_INSENSITIVE
    handle, status = ctypes.c_void_p(), w["Status"]()
    # FILE_ATTRIBUTE_NORMAL (0x80); FILE_SYNCHRONOUS_IO_NONALERT (0x20) | FILE_OPEN_REPARSE_POINT (0x200000)
    code = w["nt"].NtCreateFile(ctypes.byref(handle), access | 0x100000, ctypes.byref(attrs), ctypes.byref(status), None, 0x80, share, disposition,
                                options | 0x20 | (0x200000 if as_itself else 0), None, 0) & 0xFFFFFFFF
    if code >= 0x80000000:
        if code in _W_NOT_PLAIN:
            raise NotPlain(name)
        raise _win_error("NtCreateFile (%s a name in a folder it holds, options 0x%X, answer 0x%08X)" % ("make" if disposition == 2 else "open", options, code),
                         w["nt"].RtlNtStatusToDosError(code))
    return handle.value


def _win_info(handle):
    """(attributes, identity, time of last change) of what a handle has open, asked of the
    handle: the identity is the volume and the file's number on it, whatever its name is.
    The number is the 128-bit one (FILE_ID_INFO, class 18) where the system gives it: on ReFS
    the older 64-bit number is not promised to tell two files apart. Where it is
    not given (a file system without it), the 64-bit number is used and marked as such, so
    that an identity of one form never equals one of the other."""
    w = _win()
    ctypes = w["ctypes"]
    info = w["Info"]()
    if not w["k"].GetFileInformationByHandle(handle, ctypes.byref(info)):
        raise _win_error("GetFileInformationByHandle (ask a handle what it has open)")
    written = ((info.written_high << 32) | info.written_low) / 1e7 - 11644473600.0
    wide = w["FileId"]()
    if w["k"].GetFileInformationByHandleEx(handle, 18, ctypes.byref(wide), ctypes.sizeof(wide)):
        _W_NUMBERS["128-bit"] += 1
        return info.attributes, ("128-bit", wide.volume, bytes(wide.number)), written
    _W_NUMBERS["64-bit"] += 1
    return info.attributes, ("64-bit", info.volume, info.index_high, info.index_low), written


def _win_entries(data):
    """The names in one answer of a folder listing (FILE_ID_BOTH_DIR_INFO records: the next
    record's offset at 0, the name's length in bytes at 60, the name itself from 104)."""
    names, at = [], 0
    while True:
        following, = struct.unpack_from("<I", data, at)
        length, = struct.unpack_from("<I", data, at + 60)
        names.append(bytes(data[at + 104:at + 104 + length]).decode("utf-16-le"))
        if not following:
            return names
        at += following


def _win_names(handle):
    """The names in the folder a handle has open, listed through the handle."""
    w = _win()
    ctypes = w["ctypes"]
    buf = ctypes.create_string_buffer(1 << 16)
    names, first = [], True
    while True:
        # FileIdBothDirectoryRestartInfo (11) starts the listing from the top, FileIdBothDirectoryInfo (10) goes on.
        if not w["k"].GetFileInformationByHandleEx(handle, 11 if first else 10, buf, len(buf)):
            code = ctypes.get_last_error()
            if code in (18, 2):  # ERROR_NO_MORE_FILES (ERROR_FILE_NOT_FOUND: there was nothing to list)
                return sorted(n for n in names if n not in (".", ".."))
            raise _win_error("GetFileInformationByHandleEx (list a folder it holds)", code)
        first = False
        names += _win_entries(buf.raw)


def _win_delete(handle):
    """Remove the very file or folder a handle has open (it must have been opened with the
    right to delete; a folder must be empty). A link or a junction that was opened as itself
    is removed as itself."""
    w = _win()
    ctypes = w["ctypes"]
    # FileDispositionInfoEx (21): delete, with the name gone at once, a read-only mark ignored.
    flags = ctypes.c_uint32(0x1 | 0x2 | 0x10)
    if w["k"].SetFileInformationByHandle(handle, 21, ctypes.byref(flags), 4):
        return
    yes = ctypes.c_ubyte(1)  # FileDispositionInfo (4): an older Windows, or a file system without the newer form
    if not w["k"].SetFileInformationByHandle(handle, 4, ctypes.byref(yes), 1):
        raise _win_error("SetFileInformationByHandle (remove what a handle has open)")


RENAME_BY_HANDLE = "through the parent folder's handle (NtSetInformationFile)"


def _win_rename_info(new, root):
    """A rename request (FILE_RENAME_INFORMATION), never over something that is there. It has
    one form and no other: a root handle and ONE PLAIN NAME. The name is looked up in the
    folder that handle has open. This is the form of the system's own call,
    NtSetInformationFile (the driver page: "a handle to the target directory for the rename
    operation. The file name itself must be a simple file name"), and the one the helper
    renamed its copies by on the laptop, in the second run of step 1 (2026-11-30).
    A request with no root cannot be built: with a bare name it lands in the working folder
    (seen in step 1), and a full path is walked by Windows (v1.10's second
    way, never run, dropped in v1.11). Neither can a root with a path.
    The request is as long as the driver page asks (the whole structure, and the name after
    it), and the name is followed by zeros."""
    if not root:
        raise ValueError("a rename always names the folder the new name is in, by that folder's handle")
    ctypes = _win()["ctypes"]
    units = one_name(new).encode("utf-16-le")

    class Fixed(ctypes.Structure):  # the structure with its one-letter name: its documented size
        _fields_ = [("replace", ctypes.c_uint32), ("root", ctypes.c_void_p), ("length", ctypes.c_uint32), ("name", ctypes.c_uint16 * 1)]

    class Rename(ctypes.Structure):
        _fields_ = [("replace", ctypes.c_uint32), ("root", ctypes.c_void_p), ("length", ctypes.c_uint32),
                    ("name", ctypes.c_ubyte * (len(units) + ctypes.sizeof(Fixed) - Fixed.name.offset))]

    info = Rename(0, root, len(units))
    ctypes.memmove(ctypes.addressof(info) + Rename.name.offset, units, len(units))
    return info


def _win_path_of(handle):
    """The full path of the folder a handle has open, asked of the handle (as Windows gives
    it, with \\\\?\\ in front). Used only to TELL the person where a folder is (Held.where):
    nothing is opened, made, renamed or removed by it. NOT YET RUN ON WINDOWS."""
    w = _win()
    ctypes = w["ctypes"]
    size = 1024
    for _ in range(3):
        buf = ctypes.create_unicode_buffer(size)
        got = w["k"].GetFinalPathNameByHandleW(handle, buf, size, 0)  # 0: the path as it really is, with its drive letter
        if not got:
            raise _win_error("GetFinalPathNameByHandleW (ask a folder it holds for its full path)")
        if got < size:
            return buf.value
        size = got + 2  # (too short: the answer was the length it needs)
    raise OSError("Five Moves helper: Windows gave no full path for a folder it holds")


def _win_rename(handle, new, root):
    """Give the very folder a handle has open (opened with the right to delete) the name `new`
    in the folder the handle `root` has open, which is the folder it lies in. A name that is
    taken is FileExistsError.

    Through the handles alone: NtSetInformationFile with the root handle and the plain name.
    No path is resolved, so nothing on a path can be swapped, and the folder cannot get its
    name anywhere but in the folder that is held. Run on Windows in step 1 (v1.10, one
    laptop). Done means the answer 0 and nothing else (a status that is
    neither plain success nor an error counted as done). Any other answer is a refusal that
    names the call and the answer; there is no second way (see the note for v1.11 above)."""
    w = _win()
    ctypes = w["ctypes"]
    info, status = _win_rename_info(new, root), w["Status"]()
    code = w["nt"].NtSetInformationFile(handle, ctypes.byref(status), ctypes.byref(info), ctypes.sizeof(info), 10) & 0xFFFFFFFF  # FileRenameInformation
    if code == 0:
        _W_USED["rename"] = RENAME_BY_HANDLE
        return RENAME_BY_HANDLE
    error = w["nt"].RtlNtStatusToDosError(code)
    if error in (183, 80):  # ERROR_ALREADY_EXISTS, ERROR_FILE_EXISTS
        raise _win_error("NtSetInformationFile (rename a folder it holds: the new name is taken)", error)
    raise _win_error("NtSetInformationFile (rename a folder it holds, within the folder it lies in, through that folder's handle; answer 0x%08X)" % code, error)


def _win_file(handle, mode):
    """A Python file over a handle. Closing the file closes the handle."""
    import msvcrt
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY if mode == "rb" else 0)
    except BaseException:
        _win_close(handle)
        raise
    return os.fdopen(fd, mode)


def one_name(name):
    if not isinstance(name, str) or name in ("", ".", "..") or "/" in name or "\\" in name or "\0" in name:
        raise NotPlain(str(name)[:80])
    return name


class Moved(Exception):
    """A folder this program holds open is no longer under the name it had in the folder it
    was made in: it was moved away, or something else was put under that name."""


class Held:
    """A folder the helper holds open, and through which it does everything in that folder.

    The folder is opened without following a link (a link or a junction in its place is
    refused), and every file and folder in it is then named through that opening. Whatever
    is done to the folder's name afterwards (it is renamed, moved, a link is put in its
    place), what this program lists, makes, writes, reads or removes is in the folder it
    opened. Linux and macOS: an open folder and the system's own calls for a name in it.
    Windows (run on one laptop; see above for what has not run): the folder's
    handle; there a held folder can also not be renamed, moved or removed by another program.

    A new file is always made new (never one that is already there, never through a link),
    and a file is read only when it is a plain file under that very name."""

    def __init__(self, path, fd=None, pin=None):
        self.path, self.fd, self.pin = path, fd, pin

    @staticmethod
    def top(path, make=False):
        """The plugin's own folder. It is the person's to place (it may be on a linked
        drive), so the way to it is followed; from here on nothing is."""
        if make:
            os.makedirs(path, exist_ok=True)
        if IS_WINDOWS:
            real = os.path.realpath(path)
            pin = _win_path(real, follow=True)
            try:
                if not _win_info(pin)[0] & _W_IS_FOLDER:
                    raise NotPlain(os.path.basename(real))
            except BaseException:
                _win_close(pin)
                raise
            return Held(real, pin=pin)
        if not BY_OPENING:
            raise OSError("this system gives Python no way to hold a folder open, so the plugin makes no Archive copy here")
        return Held(path, fd=os.open(path, os.O_RDONLY | _DIR | _CLOEXEC))

    def sub(self, name, make=False, fresh=False, mine=False):
        """A folder in this one, opened without following a link. make: made first when it
        is not there. fresh: it must be made by this very call (anything already under that
        name, a link included, is refused). mine: opened so that this program can rename and
        remove it through the opening (Windows asks for that at the opening; a fresh folder
        is always opened so)."""
        full = os.path.join(self.path, one_name(name))
        if IS_WINDOWS:
            access, pin = _W_FOLDER | (_W_DELETE if fresh or mine else 0), None
            for last in (False, True):
                if not fresh:
                    try:
                        # What is under the name, as whatever it is (a link or a junction is not
                        # followed); below it is asked whether it is a plain folder.
                        pin = _win_child(self.pin, name, access, _W_SHARE_HELD, 1, 0)
                        break
                    except FileNotFoundError:
                        if not make:
                            raise
                try:
                    pin = self._win_make(name, access)
                    break
                except Taken:
                    if fresh or last:
                        raise  # (not fresh: somebody made it in between; it is opened on the second round)
            try:
                attributes = _win_info(pin)[0]
            except BaseException:
                _win_close(pin)
                raise
            if not attributes & _W_IS_FOLDER or attributes & _W_REPARSE:
                _win_close(pin)
                raise NotPlain(name)
            return Held(full, pin=pin)
        if make or fresh:
            try:
                # A folder the helper makes for copies (the archives folder, a
                # session's folder in it, an unfinished copy, a helper agent's folder in a
                # copy) is for the owner only. One that is already there keeps what it has.
                os.mkdir(name, 0o700, dir_fd=self.fd)
            except FileExistsError:
                if fresh:
                    raise Taken(name)
        try:
            held = Held(full, fd=os.open(name, os.O_RDONLY | _DIR | _NOFOLLOW | _CLOEXEC, dir_fd=self.fd))
        except OSError as err:
            if err.errno in NOT_A_FOLDER:
                raise NotPlain(name)
            raise
        if fresh and held.names():
            # Made a moment ago and already not empty: another folder was put under the name
            # between the making and the opening. It is not this call's folder.
            held.close()
            raise Taken(name)
        return held

    def _win_make(self, name, access):
        """Windows: make a new folder in this one, and answer its handle, held. Taken when the
        name is in use, by anything.
        Made and opened in one call, so there is no moment at which the new folder is there
        and not yet held. That call asks for a folder (FILE_DIRECTORY_FILE) and so, by
        Microsoft's page, not for "do not follow a link": a link under the name would be
        followed. So the name is looked at first, as itself (anything there, a link included,
        is Taken), and looked at again afterwards: it must be the folder this call made that
        has the name. What is left is a link put under the name between the first look and
        the making, which leads to a place where a folder can be made: an empty folder is then
        made there, found not to be under the name, and refused. Where this call may remove
        (a fresh folder: an unfinished copy folder and the folders in it) that empty folder is
        removed again. For the two folders that are made once and kept, `archives` and the
        session's folder in it, the handle has no right to remove, and the empty folder STAYS
        where the link led. Nothing is ever written into it."""
        try:
            self.what(name)
        except FileNotFoundError:
            pass
        else:
            raise Taken(name)
        try:
            pin = _win_child(self.pin, name, access, _W_SHARE_HELD, 2, 0x1, as_itself=False)
        except FileExistsError:
            raise Taken(name)
        try:
            own = self.what(name)[1] == _win_info(pin)[1]
        except (OSError, NotPlain):
            own = False
        if not own:
            if access & _W_DELETE:
                try:
                    _win_delete(pin)
                except OSError:
                    pass
            _win_close(pin)
            raise Taken(name)
        return pin

    def create(self, name):
        """A new file in this folder, to write. Never a file that is already there, and never
        through a link: a name that is taken, by anything, is refused."""
        one_name(name)
        try:
            if IS_WINDOWS:
                return _win_file(_win_child(self.pin, name, 0x120116, 0x1, 2, 0x40), "wb")  # FILE_GENERIC_WRITE; others may read it
            # For the owner only. v1.16 made it 0o666 less the umask, so a
            # conversation kept private (0600) had a copy others could read (0644).
            return os.fdopen(os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _NOFOLLOW | _CLOEXEC, 0o600, dir_fd=self.fd), "wb")
        except FileExistsError:
            raise Taken(name)

    def read(self, name):
        """A plain file in this folder, to read. A link, a folder, a pipe or a device under
        that name is refused, not opened."""
        one_name(name)
        if IS_WINDOWS:
            handle = _win_child(self.pin, name, 0x120089, _W_SHARE_ALL, 1, 0x40)  # FILE_GENERIC_READ
            try:
                attributes = _win_info(handle)[0]
            except BaseException:
                _win_close(handle)
                raise
            if attributes & (_W_IS_FOLDER | _W_REPARSE):
                _win_close(handle)
                raise NotPlain(name)
            return _win_file(handle, "rb")
        try:
            fd = os.open(name, os.O_RDONLY | _NOFOLLOW | _NONBLOCK | _CLOEXEC, dir_fd=self.fd)
        except OSError as err:
            if err.errno in NOT_A_FOLDER:
                raise NotPlain(name)
            raise
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            os.close(fd)
            raise NotPlain(name)
        return os.fdopen(fd, "rb")

    def names(self):
        return _win_names(self.pin) if IS_WINDOWS else sorted(os.listdir(self.fd))

    def what(self, name):
        """What is under a name in this folder, the name itself and not where a link leads:
        (kind, identity, time of last change). kind is 'folder', 'file' or 'other' (a link, a
        junction or any other reparse point, a pipe, a device). FileNotFoundError when
        nothing is under the name."""
        one_name(name)
        if IS_WINDOWS:
            handle = _win_child(self.pin, name, 0x0080, _W_SHARE_ALL, 1, 0)  # its attributes only
            try:
                attributes, ident, written = _win_info(handle)
            finally:
                _win_close(handle)
            return "other" if attributes & _W_REPARSE else "folder" if attributes & _W_IS_FOLDER else "file", ident, written
        st = os.stat(name, dir_fd=self.fd, follow_symlinks=False)
        return "folder" if stat.S_ISDIR(st.st_mode) else "file" if stat.S_ISREG(st.st_mode) else "other", (st.st_dev, st.st_ino), st.st_mtime

    def holds(self, name, other):
        """Whether what is under a name in this folder is the very folder `other` holds open
        (and not another one, or a link, that has that name now)."""
        try:
            return self.what(name)[1] == other.ident()
        except (OSError, NotPlain):
            return False

    def unlink(self, name):
        """Remove a file, or a link or a junction as the link it is (never what it leads to).
        Never a real folder."""
        one_name(name)
        if IS_WINDOWS:
            handle = _win_child(self.pin, name, _W_DELETE | 0x0080, _W_SHARE_ALL, 1, 0)
            try:
                attributes = _win_info(handle)[0]
                if attributes & _W_IS_FOLDER and not attributes & _W_REPARSE:
                    raise IsADirectoryError(name)
                _win_delete(handle)
            finally:
                _win_close(handle)
        else:
            os.unlink(name, dir_fd=self.fd)

    def rename_self(self, parent, old, new):
        """Give this folder, which lies in the held folder `parent` under the name `old`,
        the name `new` there; never over something that is already there. Windows: the very
        folder that is held is renamed, through its own handle, and the new name is looked up
        in the parent through the parent's handle (no path); afterwards it is looked at
        whether it is this folder that has the new name in the parent that is held (Moved
        when not). Linux and macOS: a folder
        can only be renamed by its name, so it is first looked at whether it is this folder
        that has the name (Moved when not). That look and the rename are two steps: another
        folder put under the name between them is the one that is renamed (the
        callers look again afterwards and count nothing that is not this folder). On Windows a
        folder cannot be renamed while another program (a scanner) has a file in it open, so
        there it is tried for a little while."""
        one_name(old), one_name(new)
        tries = 12 if IS_WINDOWS else 1
        for attempt in range(tries):
            try:
                if IS_WINDOWS:
                    _win_rename(self.pin, new, parent.pin)
                    if not parent.holds(new, self):
                        raise Moved(new)
                else:
                    if not parent.holds(old, self):
                        raise Moved(old)
                    try:
                        parent.what(new)
                    except FileNotFoundError:
                        pass
                    else:
                        raise NotPlain(new)
                    os.rename(old, new, src_dir_fd=parent.fd, dst_dir_fd=parent.fd)
                self.path = os.path.join(parent.path, new)
                return
            except FileExistsError:
                raise NotPlain(new)
            except PermissionError:
                if attempt == tries - 1:
                    raise
                time.sleep(0.05)

    def remove_self(self, parent, name):
        """Remove this folder, which must be empty, from the held folder `parent`, where it
        lies under `name`. Answers whether it went. Windows: the very folder that is held,
        through its own handle (if it was turned into a junction in place, the junction goes,
        not what it leads to). Linux and macOS: by its name, after a look that it is this
        folder that has the name. The look and the removal are two steps, and only an empty
        folder can be removed so: another folder put under the name between them goes in this
        one's place if it is empty, and stays if it is not."""
        try:
            if IS_WINDOWS:
                _win_delete(self.pin)
                self.close()
                return True
            if not parent.holds(name, self):
                return False
            os.rmdir(name, dir_fd=parent.fd)
            return True
        except OSError:
            return False

    def ident(self):
        """Which folder this is, whatever it is called now and wherever it is."""
        if IS_WINDOWS:
            return _win_info(self.pin)[1]
        st = os.fstat(self.fd)
        return (st.st_dev, st.st_ino)

    def mtime(self):
        """When something was last made or removed in this folder."""
        return _win_info(self.pin)[2] if IS_WINDOWS else os.fstat(self.fd).st_mtime

    def plain(self):
        """Whether this folder is still a plain folder. (Windows: an empty folder can be
        turned into a junction in place while it is held. This program then names what it
        makes through the folder's handle and not by a path, which is written so that nothing
        goes where the junction leads. Microsoft's pages do not promise what Windows then
        does. On the one laptop of step 1 it refused the making (0xC0000280), and nothing was
        written where either junction led; whether those junctions really led outside is
        what the kit's case U18 asks first from v1.10 on.)"""
        return not (IS_WINDOWS and _win_info(self.pin)[0] & _W_REPARSE)

    def is_at(self, path):
        """Whether a path still names this very folder (and not a link to it, or another
        folder): the same volume or device, and the same file on it."""
        try:
            if IS_WINDOWS:
                handle = _win_path(path, hold=False)
                try:
                    attributes, ident, _ = _win_info(handle)
                finally:
                    _win_close(handle)
                return bool(attributes & _W_IS_FOLDER) and not attributes & _W_REPARSE and ident == self.ident()
            st = os.lstat(path)
            return stat.S_ISDIR(st.st_mode) and (st.st_dev, st.st_ino) == self.ident()
        except OSError:
            return False

    def gone(self):
        """Whether this folder was removed while it was held open (not moved: removed, so
        that it is under no name any more). Linux and macOS can say; on Windows a folder that
        is held cannot be removed by another program."""
        try:
            return self.fd is not None and os.fstat(self.fd).st_nlink == 0
        except OSError:
            return False

    def where(self):
        """Where this folder is by now, for telling the person: ' (it is now ...)', or
        nothing where the system does not say. Linux says. Windows is asked through the
        folder's handle (v1.11; a folder that could not be emptied was not
        named on Windows; NOT YET RUN ON WINDOWS). macOS does not say. This only tells: whatever
        goes wrong in the asking, the answer is nothing, and the refusal is given without it."""
        try:
            if self.fd is not None and sys.platform.startswith("linux"):
                return " (it is now %s)" % os.readlink("/proc/self/fd/%d" % self.fd)
            if self.pin is not None and IS_WINDOWS:
                path = _win_path_of(self.pin)
                plain = path.startswith("\\\\?\\") and not path.startswith("\\\\?\\UNC\\")
                return " (it is now %s)" % (path[4:] if plain else path)
        except Exception:
            pass
        return ""

    def close(self):
        try:
            if self.fd is not None:
                os.close(self.fd)
            if self.pin is not None:
                _win_close(self.pin)
        except OSError:
            pass
        self.fd = self.pin = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
        return False


@contextlib.contextmanager
def dest_folder(dest_root, make=False):
    """Hold open the folder a session's Archive copies are kept in: the plugin's own folder
    (followed), then `archives` in it and the session's folder in that, each opened without
    following a link, and made first when asked. Raises NotPlain when one of the two is a
    link, a junction or not a folder, and OSError when one is not there."""
    root = os.path.abspath(dest_root)
    archives = os.path.dirname(root)
    held = []
    try:
        held.append(Held.top(os.path.dirname(archives), make))
        for name in (os.path.basename(archives), os.path.basename(root)):
            held.append(held[-1].sub(name, make=make))
        yield held[-1]
    finally:
        for h in reversed(held):
            h.close()


def empty_held(folder):
    """Remove everything in a folder that is held open, through that opening: it is this
    folder that is emptied, wherever it is by now and whatever its old name leads to by now.
    A link or a junction in it is removed as the link it is and never followed; a folder in
    it is opened without following a link and emptied the same way. Nothing outside the held
    folder is touched, whatever is swapped in while this runs. Answers whether it is empty."""
    try:
        names = folder.names()
    except OSError:
        return False
    done = True
    for n in names:
        try:
            if folder.what(n)[0] == "folder":
                with folder.sub(n, mine=True) as below:
                    if not (empty_held(below) and below.remove_self(folder, n)):
                        done = False
            else:
                folder.unlink(n)
        except NotPlain:  # a link put under the name between the look and the opening: it goes as the link it is
            try:
                folder.unlink(n)
            except OSError:
                done = False
        except OSError:
            done = False
    return done


def read_in(held, rel):
    """Open, to read, a file some folders down in a held folder, no link followed on the way."""
    parts = rel.split("/")
    opened_here, cur = [], held
    try:
        for p in parts[:-1]:
            cur = cur.sub(p)
            opened_here.append(cur)
        return cur.read(parts[-1])
    finally:
        for h in opened_here:
            h.close()


def listing(held, prefix=""):
    """Every folder and file in a held folder, all the way down, as (folders, files). Raises
    NotPlain for anything that is neither a real folder nor a plain file."""
    folders, files = [], []
    if not held.plain():
        raise NotPlain(prefix.rstrip("/") or "the folder itself")
    for n in held.names():
        kind = held.what(n)[0]
        if kind == "file":
            files.append(prefix + n)
        elif kind == "folder":
            folders.append(prefix + n)
            with held.sub(n) as below:
                more = listing(below, prefix + n + "/")
            folders += more[0]
            files += more[1]
        else:
            raise NotPlain(prefix + n)
    return sorted(folders), sorted(files)


def only_these(held, rels):
    """Raise NotPlain unless a held folder holds exactly these files, in exactly the folders
    they need, all of them real: nothing more, no link, nothing else."""
    want_folders = sorted({"/".join(r.split("/")[:i]) for r in rels for i in range(1, len(r.split("/")))})
    folders, files = listing(held)
    if files != sorted(rels) or folders != want_folders:
        extra = [x for x in folders + files if x not in want_folders and x not in rels] or ["a file is missing"]
        raise NotPlain(extra[0][:120])


def signature_in(held, rels):
    """signature(), for files in a held folder."""
    out = []
    for rel in rels:
        with read_in(held, rel) as f:
            st = os.fstat(f.fileno())
        out.append([rel, st.st_size, str(st.st_mtime_ns)])
    return out


def copy_once(files, dest):
    """Write the files into a held folder that this call has just made. Every folder below
    it is made by this call and held open while its files are written; every file is made
    new. Something already under one of those names (a link put there meanwhile) raises
    NotPlain, and nothing is written through it. Returns the names written."""
    folders = {(): dest}
    try:
        for rel, full in files:
            parts = tuple(rel.split("/"))
            for i in range(1, len(parts)):
                if parts[:i] not in folders:
                    folders[parts[:i]] = folders[parts[:i - 1]].sub(parts[i - 1], fresh=True)
            with open(full, "rb") as src, folders[parts[:-1]].create(parts[-1]) as dst:
                while True:
                    chunk = src.read(1 << 20)
                    if not chunk:
                        break
                    dst.write(chunk)
                dst.flush()
                os.fsync(dst.fileno())
    finally:
        for key, held in folders.items():
            if key:
                held.close()
    return [rel for rel, _ in files]


DEST_REFUSED = "the plugin's folder for this session's Archive copies is not a plain folder of its own (%s); nothing was listed, made or removed there, so no copy was made"
# Found only after this call had begun to make a copy. Each says what became of what was made.
DEST_CHANGED = ("the plugin's folder for this session's Archive copies stopped being a plain folder of its own while the copy "
                "was being made (%s). What had been written was written in the folder the plugin had opened, not where the "
                "changed name leads; that unfinished copy %s. No copy was counted")
INSIDE_CHANGED = ("something was put into the plugin's unfinished copy folder while the copy was being made (%s: a link, a "
                  "Windows junction, or something that was already there). Nothing was written through it; the unfinished "
                  "copy %s. No copy was counted")
TURNED_JUNCTION = ("the plugin's unfinished copy folder (%s) was turned into a junction where it stood while the copy was being made. "
                   "Nothing was written where the junction leads; the unfinished copy %s. No copy was counted")
FOLDER_MOVED = ("the plugin's unfinished copy folder (%s) was moved away, or another folder was put under its name, while the "
                "copy was being made. The unfinished copy %s. No copy was counted")
DEST_AT_OPEN = ("the plugin's folder for this session's Archive copies is not a plain folder of its own (%s was a link, a "
                "Windows junction or not a folder when the plugin opened it); the plugin did not go through it: nothing was "
                "written or removed, and no copy was made")
NAME_TAKEN = "the name the plugin chose for its unfinished copy folder was already in use (%s); it was left alone, nothing was written, and no copy was made"
# What became of this call's own unfinished copy folder (each one ends the sentence "the unfinished copy ...").
TAKEN_AWAY = "was removed again"
LEFT_THERE = "could NOT be removed and is still in that folder, as %s"
# "taken back" can fail. When the folder could not be emptied the
# answer says that files of the conversation may be in it, and where the folder is.
FILES_MAY_REMAIN = ", and NOT everything in it could be removed, so files of this conversation may still be in it"
COPY_FAILED_LEFT = "%s. The plugin's unfinished copy folder %s. No copy was counted"
MOVED_EMPTIED = ("was written into the folder the plugin had made and still held open, which another program had moved; everything in "
                 "that folder was removed again through the opening, and the emptied folder itself was left where it was moved to%s")
MOVED_NOT_EMPTIED = ("was written into the folder the plugin had made and still held open, which another program had moved; NOT "
                     "everything in that folder could be removed again, so files of this conversation may still be in it, where it was moved to%s")
MOVED_ENDINGS = (MOVED_EMPTIED.split("%s")[0], MOVED_NOT_EMPTIED.split("%s")[0])
# The folder was not moved but removed, with what was in it (the answer said
# "moved away ... (it is now ... (deleted))").
REMOVED_MEANWHILE = "was removed with it"
FOLDER_REMOVED = ("the plugin's unfinished copy folder (%s) was removed while the copy was being made, with what had been written into "
                  "it: by another program, or by a clean-up of this plugin that took the folder for one left behind (it looked "
                  "untouched for ten minutes). Nothing of that unfinished copy is left. No copy was counted")


def not_under_its_name(tmp_name, what):
    """The refusal for an unfinished copy folder that withdraw() found under neither of its
    names (moved away, or removed), or None when it was found."""
    if what == REMOVED_MEANWHILE:
        return Refused(FOLDER_REMOVED % tmp_name)
    if what.startswith(MOVED_ENDINGS):
        return Refused(FOLDER_MOVED % (tmp_name, what))
    return None


def dest_problem(dest_root, session=None):
    """Why a folder is not one the plugin keeps a session's Archive copies in, or None.
    It must be <the plugin's own folder>/archives/<session>: both of those a real folder (or
    not there yet), neither a symbolic link nor, on Windows, a junction or any other reparse
    point, and the path must lead where it says once every link on the way is followed.
    Asked before anything is listed, made, renamed or removed there, and when a copy is read
    back. This is a look at names, and a name can be changed right after it: what is then
    made, written or removed goes through a folder that is held open (dest_folder). The
    plugin's own folder itself, and what lies above it, is the person's to place (it may be
    on a linked drive): it is where the state files are too, and is not judged here.
    Run on one Windows laptop with real junctions (cases U7, U12, U14, U15)."""
    if not isinstance(dest_root, str) or not dest_root:
        return "no folder was named"
    root = os.path.abspath(dest_root)
    archives = os.path.dirname(root)
    base = os.path.dirname(archives)
    name = os.path.basename(root)
    if os.path.basename(archives) != "archives" or not SESSION_ID.fullmatch(name):
        return "it is not a session's folder in the plugin's archives folder"
    if session is not None and (not isinstance(session, str) or os.path.normcase(name) != os.path.normcase(session)):
        return "it is not this session's folder"
    for folder, what in ((archives, "the archives folder"), (root, "this session's folder in it")):
        if is_link(folder):
            return what + " is a link or a Windows junction"
        if os.path.lexists(folder) and not os.path.isdir(folder):
            return what + " is not a folder"
    if not same_path(root, os.path.join(os.path.realpath(base), "archives", name)):
        return "it leads somewhere else"
    return None


def clear_in(root):
    """Remove, from a held session folder, the unfinished copy folders an earlier run left
    behind: only real folders with the plugin's own unfinished name, untouched for ten
    minutes (a copy that is still being made is far younger). Each one is opened first; its
    age is asked of the folder that was opened, and it is that folder which is emptied.
    Whatever is put under its name meanwhile (a copy that is being made, given the
    old name) is not emptied. The emptied folder is then removed by its name after one more
    look (remove_self: on Linux and macOS two steps, so an EMPTY folder put under the name
    between them goes in its place). The ten minutes are the only thing that keeps this from
    a folder a copy is being made in: a folder whose time was set back looks abandoned, and
    the copy being made in it then fails and is not counted. Returns how
    many went."""
    gone, now = 0, time.time()
    for n in root.names():
        if not PARTIAL_NAME.fullmatch(n):
            continue
        try:
            with root.sub(n, mine=True) as folder:  # (a link under such a name is not opened, and stays)
                if now - folder.mtime() >= PARTIAL_OLD and empty_held(folder) and folder.remove_self(root, n):
                    gone += 1
        except (OSError, NotPlain):
            continue
    return gone


def clear_abandoned(dest_root):
    """Remove unfinished copy folders that an earlier run left behind when it was cut off (a
    time limit, a kill). Nothing is listed or removed when the archive folder is a link or
    leads elsewhere; and what is removed is removed from the folder that was opened then,
    so a link swapped in afterwards is not followed. A finished, checked copy is never
    removed by the plugin. Returns how many went."""
    if dest_problem(dest_root):
        return 0
    try:
        with dest_folder(dest_root) as root:
            return clear_in(root)
    except (NotPlain, OSError):
        return 0


def same_path(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def copy_intact(prev, session):
    """Whether an earlier copy is still there with the content it was checked to have."""
    try:
        dest, want = prev["dest"], prev["digest"]
        main = os.path.join(dest, session + ".jsonl")
        return (isinstance(dest, str) and isinstance(want, str) and not dest.endswith(PARTIAL) and not is_link(dest)
                and plain_file(main) and digest(conversation_files(main)) == want)
    except Exception:
        return False


def source_problem(a, session, src, from_status):
    """Why a conversation path is not one this plugin reads, or None."""
    if not isinstance(session, str) or not SESSION_ID.fullmatch(session) or not isinstance(src, str) or os.path.normcase(os.path.basename(src)) != os.path.normcase(session + ".jsonl"):
        return "the path on file is not this session's conversation file"
    if from_status and not inside(src, os.path.join(a["root"], "projects")):
        return "the path on file is outside this Claude Code's own folder"
    return None


LINK_FOUND = ("the conversation file or its folder is, or holds, a link or a Windows junction, or something that is not a plain "
              "file or leads outside it (%s); the plugin copies only the files that are really there, so it made no copy"
              + (". On Windows this is also what a file kept in OneDrive or another cloud folder can look like to the plugin; "
                 "if Claude Code's folder is in such a folder, a local folder for it may let the copy be made" if IS_WINDOWS else ""))


def total(sig):
    return sum(size for _, size, _ in sig)


class Refused(Exception):
    """A copy that was begun and is not counted; the text says why, and what became of it."""


def shown_path(path):
    """A path as this system writes it. The mod builds
    the session's archive folder with "/", the helper adds the copy's name with the system's
    own separator, and on Windows the answer named the copy as cfg/five-moves/archives\\name.
    Windows takes both, so nothing failed by it but a kit that compared texts. On Windows every
    "/" becomes a backslash; elsewhere the path is given as it is. Nothing is resolved."""
    return path.replace("/", "\\") if IS_WINDOWS else path


class SourceChanged(Exception):
    """Retry once the changing snapshot has been removed."""


class LeftBehind(OSError):
    """A copy that failed on an error of the system, and whose unfinished folder could not be
    removed again. The text says both (it used to be the system's error alone)."""


def build(root, dest_root, session, name, files, want, src, wanted):
    """One try at a checked copy, in the session's archive folder held open as `root`.
    Returns (copySig, holds) when a copy named `name` now stands there, compared and read;
    None when the original changed meanwhile (make another); raises Refused when the folder,
    or the copy, was tampered with while it was made.

    Everything is done through folders that are held open. The unfinished folder is made by
    this call (a name that is taken is refused) and held from then to the end; every file in
    it is made new; the copy is read back through the same openings, and it must hold exactly
    the files that were written. It gets its finished name only when all of that held, when
    the session's folder is still the one the path names, and when it is this call's own
    folder that has the unfinished name; and it is counted only when it is this call's own
    folder that then has the finished name.

    Whatever fails, this call tries to take back what it wrote, through the opening it was
    written through (withdraw): if the unfinished folder was moved somewhere else while it was
    being written, what was written into it is removed there. That can fail (a
    file another program holds, a right taken away): then files of the conversation stay in
    that folder, and the answer says so and names where the folder is, where the system
    tells. Nothing is removed by a name that was not first seen to be
    this call's own folder."""
    tmp_name = name + PARTIAL
    try:
        tmp = root.sub(tmp_name, fresh=True)  # a new folder every time: an older copy is never written over
    except Taken:
        raise Refused(NAME_TAKEN % tmp_name)  # not this call's folder: left alone
    now_name, trouble = tmp_name, None
    try:
        rels = copy_once(files, tmp)
        copied = [(rel, (lambda r=rel: read_in(tmp, r))) for rel in rels]
        if digest(copied) != want or digest(conversation_files(src)) != want:
            raise SourceChanged("the conversation changed while it was being copied")
        holds = archives_held(copied, wanted)
        only_these(tmp, rels)
        trouble = dest_trouble(root, dest_root, session)
        if trouble:
            raise NotPlain(tmp_name)
        tmp.rename_self(root, tmp_name, name)  # compared and read: only now does it get a finished copy's name
        now_name = name
        if not root.holds(name, tmp):
            raise Moved(name)
        only_these(tmp, rels)
        copy_sig = signature_in(tmp, rels)
        trouble = dest_trouble(root, dest_root, session)
        if trouble:
            raise NotPlain(name)
        return copy_sig, holds
    except (NotPlain, Moved) as err:
        try:
            turned = not tmp.plain()  # (asked before it is removed)
        except OSError:
            turned = False
        what = withdraw(root, tmp, tmp_name, now_name)
        if turned:
            raise Refused(TURNED_JUNCTION % (tmp_name, what))
        if trouble:
            raise Refused(DEST_CHANGED % (trouble, what))
        if not_under_its_name(tmp_name, what):
            raise not_under_its_name(tmp_name, what)
        if isinstance(err, Moved):
            raise Refused(FOLDER_MOVED % (tmp_name, what))
        raise Refused(INSIDE_CHANGED % (str(err)[:120], what))
    except Exception as err:
        what = withdraw(root, tmp, tmp_name, now_name)
        moved = not_under_its_name(tmp_name, what)
        reason = LINK_FOUND % str(err)[:120] if isinstance(err, Untrusted) else str(err)[:200]
        if moved:
            raise Refused(f"{reason}. {moved}") from err
        if what != TAKEN_AWAY:
            raise LeftBehind(COPY_FAILED_LEFT % (reason, what)) from err
        if isinstance(err, SourceChanged):
            return None
        raise
    except BaseException:
        try:
            withdraw(root, tmp, tmp_name, now_name)
        except Exception:
            pass
        raise
    finally:
        tmp.close()


def dest_trouble(root, dest_root, session):
    """Why the path of a session's archive folder no longer names the folder that is held
    open as `root`, or None."""
    return dest_problem(dest_root, session) or (None if root.is_at(dest_root) else "this session's folder in it was moved or replaced")


def withdraw(root, tmp, tmp_name, now_name):
    """Take back the copy folder this call made and still holds open as `tmp`. Answers what
    to tell the person became of it.

    First everything in it is removed through the opening: that is this call's own folder,
    wherever it is by now, so that a folder that was moved away while it was being written
    does not keep the conversation. If not everything could be removed, the answer says that
    files of the conversation may still be there, and where the folder is. Then the
    emptied folder itself is removed from the session's folder, but only under a name that
    was just seen to be this very folder's (the look comes first, so a folder somebody else
    put under one of the names before the look is neither renamed nor removed). On Linux and macOS the look and the rename or
    removal are two steps, and a folder can only be renamed or removed there by its name:
    another folder put under the name between the two is renamed, or, if it is empty,
    removed in this one's place. Nothing is written into it, nothing in it
    is removed, and nothing outside the session's archive folder is touched. On Windows the
    very folder that is held is renamed and removed, through its handle. A folder that is no
    longer under either name was moved, or removed: a moved one is left, empty, where it was
    moved to."""
    emptied = empty_held(tmp)
    at = next((n for n in dict.fromkeys((now_name, tmp_name)) if root.holds(n, tmp)), None)
    if at is None:
        if tmp.gone():
            return REMOVED_MEANWHILE
        if IS_WINDOWS and emptied and tmp.remove_self(root, tmp_name):
            return TAKEN_AWAY  # (Windows removes the very folder that is held, whatever name it has and wherever it is)
        return (MOVED_EMPTIED if emptied else MOVED_NOT_EMPTIED) % tmp.where()
    if emptied and tmp.remove_self(root, at):
        return TAKEN_AWAY
    if at != tmp_name:
        try:
            tmp.rename_self(root, at, tmp_name)  # what could not be removed does not keep a finished copy's name
            at = tmp_name
        except (OSError, NotPlain, Moved):
            pass
    return LEFT_THERE % at + ("" if emptied else FILES_MAY_REMAIN) + tmp.where()


def op_copy(a):
    """op_copy_plain, and on Windows its answer also says which forms this run used
    ("windows": how a folder was renamed, and by which form of file number folders were told
    apart, 128-bit or 64-bit), so that a run on a Windows this was never run on shows them.
    Nothing reads that but a person."""
    out = op_copy_plain(a)
    if IS_WINDOWS and isinstance(out, dict) and (_W_USED or any(_W_NUMBERS.values())):
        out["windows"] = dict(sorted(_W_USED.items()), **({"file number": file_number_said()} if any(_W_NUMBERS.values()) else {}))
    return out


def file_number_said():
    """Which form of file number this run told folders apart by. "128-bit" or "64-bit" when
    every asking was answered in that form; both counts when not (they count askings, and one
    handle can be asked more than once; before, one handle that fell back to the 64-bit form
    made the whole run say "64-bit")."""
    wide, narrow = _W_NUMBERS["128-bit"], _W_NUMBERS["64-bit"]
    if wide and narrow:
        return "128-bit %d times, 64-bit %d times (MIXED: the system did not give the 128-bit number every time it was asked)" % (wide, narrow)
    return "128-bit" if wide else "64-bit" if narrow else "not asked"


def op_copy_plain(a):
    """Make sure a checked copy of a conversation exists as it is now.
    in:  session, src, root (the Claude Code config folder), fromStatus (the path was taken
         from a status file, not from the app in this launch), destRoot, label, wanted
         (Archive call ids to look for), prev ({dest, digest} of the last checked copy)
    out: ok + result 'unchanged' (the last checked copy still matches the original) or
         'copied' (a new one was made and compared), dest, bytes (of all its files), files,
         digest, sig (the original's files: name, size, time), copySig (the copy's), holds;
         or not ok + kind ('no-source', 'untrusted', 'changing', 'io') + why.
    A copy is built in a folder whose name ends in .partial and is renamed only after it
    was compared and read. When it fails, this call tries to remove its own unfinished
    folder; if it cannot, the answer says so and names the folder (withdraw). It also
    removes the abandoned ones of earlier runs that were cut off, once they are ten minutes
    old."""
    session, src = a["session"], a["src"]
    wanted = [w for w in a.get("wanted", []) if isinstance(w, str) and w]
    prev = a.get("prev") if isinstance(a.get("prev"), dict) else None
    try:
        problem = source_problem(a, session, src, a.get("fromStatus"))
        if problem:
            return {"ok": False, "kind": "untrusted", "why": problem}
        if not os.path.lexists(src):
            return {"ok": False, "kind": "no-source", "why": "the conversation file is not there"}
        if not plain_file(src):
            raise Untrusted(os.path.basename(src))  # a link in the conversation file's own place is not followed
        # The folder the copy goes in: judged before anything is listed, made or removed there.
        bad_dest = dest_problem(a["destRoot"], session)
        if bad_dest:
            return {"ok": False, "kind": "untrusted", "why": DEST_REFUSED % bad_dest}
        if prev and isinstance(prev.get("dest"), str) and not inside(prev["dest"], a["destRoot"]):
            prev = None  # an earlier copy named somewhere else: not looked at
        clear_abandoned(a["destRoot"])
        for _ in range(3):
            files = conversation_files(src)
            sig = signature(files)
            now = digest(files)
            if signature(conversation_files(src)) != sig:
                continue  # it changed while it was being read
            if prev and prev.get("digest") == now and copy_intact(prev, session):
                kept = conversation_files(os.path.join(prev["dest"], session + ".jsonl"))
                return {"ok": True, "result": "unchanged", "dest": prev["dest"], "bytes": total(sig), "files": len(files),
                        "digest": now, "sig": sig, "copySig": signature(kept), "holds": archives_held(kept, wanted)}
            clock = time.time()  # read once: the seconds and the milliseconds of one moment
            stamp = time.strftime("%Y-%m-%dT%H-%M-%S", time.gmtime(clock)) + "-%03dZ" % (int(clock * 1000) % 1000)
            label = re.sub(r"[^A-Za-z0-9-]", "", str(a.get("label", "")))[:24]
            name = "%s_%s_%s" % (stamp, label, os.urandom(3).hex())
            # From here on the folder is held open, and everything is done through it: a link
            # put in its place, or into the new copy, after the look above is not followed.
            try:
                with dest_folder(a["destRoot"], make=True) as root:
                    made = build(root, a["destRoot"], session, name, files, now, src, wanted)
            except NotPlain as err:  # archives, or the session's folder in it, at the moment it was opened
                return {"ok": False, "kind": "untrusted", "why": DEST_AT_OPEN % str(err)[:120]}
            except Refused as err:
                return {"ok": False, "kind": "untrusted", "why": str(err)}
            if made is None:
                continue  # not what the original is now: make another
            return {"ok": True, "result": "copied", "dest": shown_path(os.path.join(a["destRoot"], name)), "bytes": total(sig), "files": len(files),
                    "digest": now, "sig": sig, "copySig": made[0], "holds": made[1]}
        return {"ok": False, "kind": "changing", "why": "the conversation kept changing while it was being copied"}
    except Untrusted as err:
        return {"ok": False, "kind": "untrusted", "why": LINK_FOUND % str(err)[:120]}
    except LeftBehind as err:
        return {"ok": False, "kind": "io", "why": str(err)}
    except OSError as err:
        return {"ok": False, "kind": "io", "why": str(err)[:200]}


def op_peek(a):
    """Whether a conversation, and the checked copy of it, are still what they were at the
    last check. The path comes from a status file, so it is checked like copy checks one.
    in:  session, src, root, sig and digest (of the last check), copySig (the copy's files
         then: name, size, time), dest, destRoot
    out: ok, same (the conversation), copy (the copy is still there and unchanged), full.
    full says how it was compared. Up to PEEK_FULL_BYTES the content of both is read and
    compared. Above that, for both, only each file's name, size and time of last change: a
    change that puts all three back is not seen (the mod asks for a whole comparison when
    the last one is more than a day old). A copy that is, or holds, a link is no copy."""
    try:
        session, src = a.get("session"), a.get("src")
        problem = source_problem(a, session, src, True)
        if problem:
            return {"ok": False, "why": problem}
        if not os.path.lexists(src):
            return {"ok": False, "why": "the conversation file is not there"}
        files = conversation_files(src)
        sig = signature(files)
        if sig != a.get("sig"):
            return {"ok": True, "same": False, "copy": False, "full": False}
        dest = a.get("dest")
        main = os.path.join(dest, session + ".jsonl") if isinstance(dest, str) else ""
        if not main or dest_problem(a["destRoot"], session) or dest.endswith(PARTIAL) or not inside(dest, a["destRoot"]) or is_link(dest) or not plain_file(main):
            return {"ok": True, "same": True, "copy": False, "full": False}  # (a copy behind a linked archive folder is no copy)
        try:
            kept = conversation_files(main)
        except Untrusted:
            return {"ok": True, "same": True, "copy": False, "full": False}
        full = total(sig) <= PEEK_FULL_BYTES
        if full:
            return {"ok": True, "same": digest(files) == a.get("digest"), "copy": digest(kept) == a.get("digest"), "full": True}
        was = a.get("copySig")
        now = signature(kept)
        # Without the copy's own times on file (a status written before they were kept), its
        # names and sizes are compared with the original's.
        unchanged = now == was if isinstance(was, list) else [[rel, size] for rel, size, _ in now] == [[rel, size] for rel, size, _ in sig]
        return {"ok": True, "same": True, "copy": unchanged, "full": False}
    except Untrusted as err:
        return {"ok": False, "why": LINK_FOUND % str(err)[:120]}
    except OSError as err:
        return {"ok": False, "why": str(err)[:200]}


def op_kept(a):
    """Whether a checked copy is still whole (there, no link in it, the content it was
    checked to have), and which of the wanted Archive calls it holds with their receipts.
    in:  session, dest, destRoot, digest, wanted      out: ok, intact, holds"""
    try:
        session, dest = a.get("session"), a.get("dest")
        wanted = [w for w in a.get("wanted", []) if isinstance(w, str) and w]
        if not isinstance(session, str) or not SESSION_ID.fullmatch(session) or not isinstance(dest, str) or dest_problem(a["destRoot"], session) or not inside(dest, a["destRoot"]):
            return {"ok": True, "intact": False, "holds": []}
        if not copy_intact({"dest": dest, "digest": a.get("digest")}, session):
            return {"ok": True, "intact": False, "holds": []}
        return {"ok": True, "intact": True, "holds": archives_held(conversation_files(os.path.join(dest, session + ".jsonl")), wanted)}
    except (Untrusted, OSError) as err:
        return {"ok": False, "why": str(err)[:200]}


# ---------------------------------------------------------------- sweep: proof files of dead launches

def here():
    """Which machine, and on Linux which set of process ids, this program runs in. A proof
    file made somewhere else names a process this program cannot look up."""
    where = os.environ.get("COMPUTERNAME", "") if IS_WINDOWS else os.uname().nodename
    if not IS_WINDOWS:
        try:
            where += "|" + os.readlink(os.path.join(PROC, "self", "ns", "pid"))
        except OSError:
            pass
    return where


PART_NAME = re.compile(r"^[A-Za-z0-9-]{12,80}\.json\.[0-9a-z]{1,8}\.new$")


def op_sweep(a):
    """Remove running marks whose process is provably gone: no process has that id, or the
    one that has it started at another time. Only a file that is a running mark is looked at
    (in a session's own folder, named after its token, in the current format, made on this
    machine); a link is never followed. A mark is kept when it names no process, cannot be
    read, was made somewhere else, is the caller's own, or when anything about the check is
    in doubt."""
    kind = proof_kind()
    removed = kept = 0
    if is_link(a["running"]):
        # The folder of running marks is itself a link or a junction: nothing behind it is
        # looked at, and nothing is removed.
        return {"ok": True, "removed": 0, "kept": 0, "why": "the folder of running marks is a link"}
    root = os.path.realpath(a["running"])
    drop = a.get("drop") or ""
    if drop and inside(drop, root) and plain_file(drop) and not is_link(os.path.dirname(drop)):
        try:
            os.remove(drop)  # the caller's own file, at its close
            removed += 1
        except OSError:
            pass
    blind = kind == "none"  # no way to tell which process is alive: only old part files go
    keep = os.path.normcase(os.path.realpath(a["keep"])) if a.get("keep") else ""
    where = here()
    deadline = time.monotonic() + 1.5
    for session in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        folder = os.path.join(root, session)
        if is_link(folder) or not os.path.isdir(folder) or not inside(folder, root):
            continue  # a link or a junction in a session's place is never walked into
        for name in sorted(os.listdir(folder)):
            if time.monotonic() > deadline:
                return {"ok": True, "removed": removed, "kept": kept, "why": "stopped early"}
            path = os.path.join(folder, name)
            dead = False
            if PART_NAME.match(name):
                # A mark's part file, left by a start that ended between writing it and
                # moving it into place. A live start moves or removes its own within a second, so
                # one older than a minute is no one's; it goes, whatever the proof of processes.
                try:
                    if plain_file(path) and inside(path, folder) and time.time() - os.lstat(path).st_mtime > 60:
                        os.remove(path)
                        removed += 1
                        continue
                except OSError:
                    pass
                kept += 1
                continue
            if blind:
                kept += 1
                continue
            try:
                if not name.endswith(".json") or not plain_file(path) or not inside(path, folder):
                    raise ValueError("not a running mark")
                mark = read_json(path)
                if not isinstance(mark, dict) or mark.get("v") != V or mark.get("session") != session or mark.get("token") != name[:-5]:
                    raise ValueError("not a running mark")
                pid, start = mark.get("pid"), mark.get("start")
                if (os.path.normcase(os.path.realpath(path)) != keep and mark.get("where") == where
                        and isinstance(pid, int) and not isinstance(pid, bool) and isinstance(start, str)):
                    try:
                        dead = process(pid)[0] != start
                    except Gone:
                        dead = True
            except Exception:
                dead = False
            if dead:
                try:
                    os.remove(path)
                    removed += 1
                    continue
                except OSError:
                    pass
            kept += 1
        try:
            os.rmdir(folder)  # only an empty folder goes
        except OSError:
            pass
    if blind:
        return {"ok": True, "removed": removed, "kept": kept, "why": "no way to tell which process is alive here"}
    return {"ok": True, "removed": removed, "kept": kept}


# The page a person can read, "Read the conversation.html", made by reading.py (beside
# this file) from a finished, checked copy, in an operation of its own. The raw files stay the record:
# the page is no part of the copy's digest, file count or later checks, and a page that is missing, late
# or failed changes neither the copy's kind nor the hold. What is known of each copy's page is kept in
# five-moves/pages/<session>.json: its state, and the page's own SHA-256, so that a page the person
# changed is told apart from the one the plugin made, and left alone.
PAGE_FILE = "Read the conversation.html"
PAGE_PART = ".Read the conversation.html.part-"
PAGE_MAX_BYTES = 64 << 20  # a copy larger than this gets no page: "not made", and why
PAGE_MAX_MEMORY = 2 << 30  # where the system can cap it (not Windows), the page maker's memory
PAGE_MAKING_OLD = 120  # seconds after which a page "being made" is taken to have failed
PAGE_WHY = {
    "big": "the copy is larger than the page's limit of 64 MiB",
    "memory": "it needed more memory than the page's limit",
    "read": "a file of the copy could not be read",
    "shape": "the copy could not be read as a conversation",
    "maker": "the page maker failed",
    "write": "the page, or the plugin's own note of it, could not be written",
    "time": "it did not finish within its time",
    "place": "the copy's folder is not one of this plugin's finished copies",
    "check": "the saved copy no longer matches its check, so no page is made from it",
    "record-large": "Five Moves' note of this conversation's reading pages is larger than its limit of 1 MiB; it is left as it is",
    "record-bad": "Five Moves' note of this conversation's reading pages could not be read as one; it is left as it is",
    "record-read": "Five Moves' note of this conversation's reading pages could not be read; it is left as it is",
    "record-full": "Five Moves' note of this conversation's reading pages would grow past its limit of 1 MiB; it is left as it is",
}
# The page record's one limit, the same for reading it and for writing it, here and in the mod (register.ts,
# PAGES_RECORD_MAX): a record this large or larger is never written, and one found larger is never read, nor
# written over. (Up to v1.22 the reader took the first 1 MiB and called what it could not parse an empty record,
# and the writer had no limit: one update could replace a large record with a single entry.)
PAGES_RECORD_MAX = 1 << 20


class PagesUnread(Exception):
    """The session's page record is there and cannot be used: kind "large", "bad" (no record of this plugin's
    shape) or "read" (the system would not read it). Nothing is written over it."""

    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


def _pages_path(root, session_id):
    return os.path.join(root, "five-moves", "pages", session_id + ".json")


def _pages_read(root, session_id):
    """The session's page record; an empty one where there is none. A record that is there and cannot be used
    (larger than PAGES_RECORD_MAX, not of this plugin's shape, or not readable) raises PagesUnread: it is told
    apart from a missing one before anything is changed."""
    path = _pages_path(root, session_id)
    try:
        st = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):  # no record (also where pages/ is not a folder: then writing it fails, said as "write")
        return {"v": 1, "session": session_id, "pages": {}}
    except OSError:
        raise PagesUnread("read")
    if st.st_size > PAGES_RECORD_MAX:
        raise PagesUnread("large")
    try:
        # (Opened with no wait on a pipe under the name, and only a plain file read: fifth pass G6.)
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise PagesUnread("read")
            raw = b""
            while len(raw) <= PAGES_RECORD_MAX:
                piece = os.read(fd, 65536)
                if not piece:
                    break
                raw += piece
        finally:
            os.close(fd)
    except (FileNotFoundError, NotADirectoryError):
        return {"v": 1, "session": session_id, "pages": {}}
    except OSError:
        raise PagesUnread("read")
    if len(raw) > PAGES_RECORD_MAX:
        raise PagesUnread("large")  # it grew after the look at its size
    # Read as strictly as the mod reads it (fourth pass F15): JSON only (no NaN or Infinity), the version the number 1
    # (not true), and no character U+FFFD (the plugin writes the record in ASCII; the mod's read gives that
    # character for bytes that are not UTF-8, which this side cannot decode either).
    try:
        text = raw.decode("utf-8")
        j = json.loads(text, parse_constant=_no_constant)
    except ValueError:
        raise PagesUnread("bad")
    if "\ufffd" in text:
        raise PagesUnread("bad")
    v = j.get("v") if isinstance(j, dict) else None
    # Sixth pass H8 (Astra): the number one in any spelling JSON allows (1, 1.0, 1e0), as the mod's j.v !== 1 takes it;
    # never true.
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v == 1 and j.get("session") == session_id and isinstance(j.get("pages"), dict):
        return j
    raise PagesUnread("bad")


def _page_key(dest):
    """A copy's key in its session's page record: the copy folder's own name, which is the same however the
    config folder was written (mixed slashes on Windows, a link to it, a relative start). Records written
    before kept the full path; those are still found (_page_entry) and moved to the name when next written."""
    return os.path.basename(str(dest).replace("\\", "/").rstrip("/"))


def _page_entry(pages, dest):
    """The record's entry for one copy, under its name or under any older full-path key that ends in it."""
    key = _page_key(dest)
    e = pages.get(key)
    if isinstance(e, dict):
        return e
    for k, v in pages.items():
        if isinstance(v, dict) and _page_key(k) == key:
            return v
    return None


class PagesFull(Exception):
    """The record with this change would be larger than PAGES_RECORD_MAX: not written."""


def _pages_write(root, session_id, record):
    path = _pages_path(root, session_id)
    data = (json.dumps(record, indent=1) + "\n").encode("utf-8")
    if len(data) > PAGES_RECORD_MAX:
        raise PagesFull()
    make_private(os.path.dirname(path))
    tmp = path + ".%d.%s.new" % (os.getpid(), os.urandom(3).hex())
    try:
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | _NOFOLLOW, 0o600), "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        replace(tmp, path)  # tried again for a while on Windows, where another program may hold the file a moment
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _pages_update(root, session_id, dest, entry):
    """Writes one copy's entry into the session's page record, under the record's own lock, read again inside it,
    so that two windows working on different copies of one session keep each other's entries. Returns "" when
    the record was written, else why not: "record-large", "record-bad", "record-read" (the record there cannot be
    used, and keeps its bytes), "record-full" (the change would take it past its limit), "write"."""
    path = _pages_path(root, session_id)
    try:
        make_private(os.path.dirname(path))
        with Locked(path + ".lock", 5):
            record = _pages_read(root, session_id)
            key = _page_key(dest)
            for k in [k for k in record["pages"] if k != key and _page_key(k) == key]:
                del record["pages"][k]  # an older full-path key for the same copy
            record["pages"][key] = entry
            _pages_write(root, session_id, record)
        return ""
    except PagesUnread as e:
        return "record-" + e.kind
    except PagesFull:
        return "record-full"
    except (OSError, Busy):
        return "write"


def _page_print(page):
    """What the list compares instead of a page's bytes (v1.23): its size, time of last change, file number and,
    on Linux and macOS, the time its entry last changed (which no program can set back). Recorded with each
    settled state; a page whose print differs is read again whole (within the list's allowance) or labelled."""
    st = os.lstat(page)
    return [st.st_size, st.st_mtime_ns, st.st_ino, 0 if IS_WINDOWS else st.st_ctime_ns]


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _stamp_seconds(at):
    """Seconds since the epoch of a stamp _now() wrote, or None."""
    try:
        return datetime.datetime.strptime(str(at), "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.timezone.utc).timestamp()
    except ValueError:
        return None


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


PAGE_MARK = b'<meta name="generator" content="Five Moves reading page">'
# The page's own check: the SHA-256 of the page as made, with this value written as 64 zeros. A page whose record
# entry was lost is taken back as the plugin's own only when its bytes still give this value, so a page changed
# afterwards (by hand or otherwise) is never taken for the plugin's.
PAGE_SEAL = re.compile(rb'<meta name="five-moves-page-check" content="([0-9a-f]{64})">')
PAGE_SEAL_BLANK = b'<meta name="five-moves-page-check" content="' + b"0" * 64 + b'">'
PAGE_READ_MAX = PAGE_MAX_BYTES * 8  # a page larger than this is never read whole, and never taken back


def _sealed(html):
    """The page with its own check written in, after the plugin's mark."""
    body = html.replace(PAGE_MARK, PAGE_MARK + b"\n" + PAGE_SEAL_BLANK, 1)
    if PAGE_SEAL_BLANK not in body:
        return html
    seal = hashlib.sha256(body).hexdigest().encode("ascii")
    return body.replace(PAGE_SEAL_BLANK, PAGE_SEAL_BLANK.replace(b"0" * 64, seal), 1)


def _own_page(page, digest):
    """Whether a page is, byte for byte, one the plugin made from this copy: its mark, the copy's checksum, and its
    own check, which holds only while nothing in the page has changed since it was made."""
    if not isinstance(digest, str) or not digest:
        return False
    try:
        if os.path.getsize(page) > PAGE_READ_MAX:
            return False
        with open(page, "rb") as f:
            data = f.read(PAGE_READ_MAX + 1)
    except OSError:
        return False
    seals = PAGE_SEAL.findall(data)
    if len(seals) != 1 or PAGE_MARK not in data or ("<bdi>" + digest + "</bdi>").encode("utf-8") not in data:
        return False
    blank = PAGE_SEAL.sub(lambda m: PAGE_SEAL_BLANK, data, count=1)
    return hashlib.sha256(blank).hexdigest().encode("ascii") == seals[0]


def op_page(a):
    """Make, or look at, the reading page of one finished copy.
    in:  root, session, dest (the finished copy's folder), archive, digest, checkedAt, version, when
         ("status": a page that is missing, or one that failed, is made again; anything else: only a
         copy that never had a page gets one)
    out: ok, state ("there" | "changed" | "failed" | "missing" | "making"), why (a kind from PAGE_WHY),
         page (its path)"""
    root, session_id, dest = a.get("root"), a.get("session"), a.get("dest")
    if not all(isinstance(x, str) and x for x in (root, session_id, dest)) or not SESSION_ID.fullmatch(session_id):
        raise ValueError("bad input")
    page = os.path.join(dest, PAGE_FILE)
    try:
        record = _pages_read(root, session_id)
    except PagesUnread as e:
        # A record that is there and cannot be used is left as it is, and nothing is made that it would have to
        # hold: said, with why.
        return {"ok": True, "state": "failed", "why": "record-" + e.kind, "page": page}
    pages = record["pages"]
    entry = _page_entry(pages, dest)
    unwritten = []

    def settle(state, why="", sha=None, must=False):
        e = {"state": state, "at": _now()}
        if why:
            e["why"] = why
        if sha:
            e["sha"] = sha
        elif entry and entry.get("sha"):
            e["sha"] = entry["sha"]
        if state in ("there", "changed"):
            try:
                e["print"] = _page_print(page)
            except OSError:
                pass
        pages[_page_key(dest)] = e
        failed = _pages_update(root, session_id, dest, e)
        if failed:
            unwritten.append(failed)
            if must:
                return None
        out = {"ok": True, "state": state, "page": page}
        if why:
            out["why"] = why
        if failed and state == "changed":
            out["unrecorded"] = failed  # fourth pass F8: what this check found stands, and the mod says it was not recorded
        return out

    def not_noted():
        why = unwritten[-1] if unwritten and unwritten[-1].startswith("record-") else "write"
        return {"ok": True, "state": "failed", "why": why, "page": page}

    home = os.path.join(root, "five-moves", "archives", session_id)
    main = os.path.join(dest, session_id + ".jsonl")
    if dest_problem(home, session_id) or dest.endswith(PARTIAL) or is_link(dest) or not os.path.isdir(dest) or not inside(dest, home) \
            or os.path.normcase(os.path.realpath(os.path.dirname(dest))) != os.path.normcase(os.path.realpath(home)) or not plain_file(main):
        return settle("failed", "place")
    # Left-over parts of a page maker that was stopped: removed once they are old.
    try:
        for name in os.listdir(dest):
            if re.fullmatch(re.escape(PAGE_PART) + r"[0-9a-f]{8}", name):
                p = os.path.join(dest, name)
                if plain_file(p) and time.time() - os.lstat(p).st_mtime > PAGE_MAKING_OLD:
                    os.remove(p)
    except OSError:
        pass
    if os.path.lexists(page):
        if not plain_file(page):
            return settle("changed")
        try:
            sha = _sha_file(page)
        except OSError:
            return settle("changed")
        if entry and entry.get("sha") == sha:
            return settle("there")
        if not (entry and entry.get("sha")) and _own_page(page, a.get("digest")):
            # A page whose record entry was lost (another window's write, a failed write, a record deleted) is
            # still the plugin's own when it carries the plugin's mark, this copy's checksum and a page check that
            # matches its own bytes: taken back. A page made before pages had that check is "changed" then.
            return settle("there", sha=sha)
        return settle("changed")
    again = a.get("when") == "status"
    if entry and entry.get("state") == "making":
        # A page "being made" by a program that closed is, once old, one that did not
        # finish in its time; any page operation then makes it again (a young one is left to its maker).
        t = _stamp_seconds(entry.get("at"))
        if t is not None and time.time() - t <= PAGE_MAKING_OLD:
            return {"ok": True, "state": "making", "page": page}
        again = True
    if entry and not again:
        return settle("missing" if entry.get("state") in ("there", "changed") else entry.get("state", "failed"), entry.get("why", ""))
    try:
        size = sum(os.path.getsize(p) for _, p in conversation_files(main))
    except (OSError, Untrusted):
        return settle("failed", "read")
    if size > PAGE_MAX_BYTES:
        return settle("failed", "big")
    # The page is made only from files that still match the check the copy passed; its cover gives that
    # check's checksum and time. Copy files changed since (by hand, or a disk fault) make no page.
    if not copy_intact({"dest": dest, "digest": a.get("digest")}, session_id):
        return settle("failed", "check")
    if settle("making", must=True) is None:
        # With no record of it, a page would later be called "changed by hand". So
        # where the record cannot be written, no page is made, and nothing is left behind.
        return not_noted()
    try:
        if not IS_WINDOWS:
            try:
                import resource
                soft, hard = resource.getrlimit(resource.RLIMIT_AS)
                cap = PAGE_MAX_MEMORY
                for was in (soft, hard):  # Never raised above a limit already there
                    if was != resource.RLIM_INFINITY:
                        cap = min(cap, was)
                resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
            except (ImportError, ValueError, OSError):
                pass
        import importlib.util
        sys.dont_write_bytecode = True  # no __pycache__ in the plugin's own folder
        spec = importlib.util.spec_from_file_location("five_moves_reading", os.path.join(os.path.dirname(os.path.abspath(__file__)), "reading.py"))
        reading = importlib.util.module_from_spec(spec)
        sys.modules["five_moves_reading"] = reading  # its dataclasses look their module up there
        spec.loader.exec_module(reading)
        archive = a.get("archive") if isinstance(a.get("archive"), str) and a.get("archive") else None
        html, _ = reading.render(dest, main_file=session_id + ".jsonl", archive_tool_id=archive,
                                 raw_digest=str(a.get("digest") or ""), checked_at=str(a.get("checkedAt") or ""),
                                 plugin_version=str(a.get("version") or ""))
        html = _sealed(html)
    except MemoryError:
        return settle("failed", "memory")
    except ValueError:
        return settle("failed", "shape")
    except OSError:
        return settle("failed", "read")
    except Exception:
        return settle("failed", "maker")
    tmp = os.path.join(dest, PAGE_PART + os.urandom(4).hex())
    try:
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | _NOFOLLOW, 0o600), "wb") as f:
            f.write(html)
            f.flush()
            os.fsync(f.fileno())
        # Published under its name only whole, and never over a file that is there by now.
        publish_new(tmp, page)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        if os.path.lexists(page):
            # Another maker published first. Its page holds the same bytes as this one's
            # (made from the same checked copy): it is the plugin's own page, with its hash.
            try:
                sha = _sha_file(page) if plain_file(page) else ""
            except OSError:
                sha = ""
            mine = hashlib.sha256(html).hexdigest()
            return settle("there", sha=mine) if sha == mine else settle("changed")
        return settle("failed", "write")
    out = settle("there", sha=hashlib.sha256(html).hexdigest(), must=True)
    if out is None:
        # The record of the page could not be written: the page would later be called "changed by hand". It is
        # taken away again, and the page counts as not made (made again at the next page operation). Sixth pass H7
        # (Astra 10): only while the file under its name is still the one just published; a file another program
        # put there meanwhile (an edit, a replacement) is left as it is.
        try:
            if plain_file(page) and _sha_file(page) == hashlib.sha256(html).hexdigest():
                os.remove(page)
        except OSError:
            pass
        # Its "being made" is turned into "failed" where the record can be written by now, so that the next
        # /fm-status makes the page again at once rather than waiting for the "being made" to grow old.
        why = not_noted()
        settle("failed", why["why"])
        return why
    # (Up to v1.23's second pass the list was made again here. It now holds whole conversations and is made only
    # when the person asks to read them: /fm-open.)
    return out


# One page in the plugin's own folder that lists every saved conversation, newest first, with the reading view of
# each inside it (see write_index), so that a person needs only one short line to open them all. Made again from
# what is on disk each time (a copy the person deleted is not in it), written whole, then put in place.
INDEX_FILE = "saved-conversations.html"
COPY_NAME = re.compile(r"(\d{4})-(\d{2})-(\d{2})T(\d{2})-(\d{2})-(\d{2})-(\d{3})Z_[A-Za-z0-9-]*_[0-9a-f]{6}")
FIRST_WORDS_MAX = 90
FIRST_WORDS_READ = 256 << 10  # bytes of a conversation file read, at most, to find its first words (only the newest copy's)
# Claude Code's own wrappers around what the person did not type (a command's echo, its output, a reminder):
# a message that begins with one is not the person's first words. Any other text, "<" or not, is.
NOT_TYPED = ("<command-", "<local-command", "<system-reminder", "<bash-", "<user-prompt-submit-hook", "<task-notification",
             "Caveat:", "[Request interrupted")
# Letters that change the direction of the text around them, or hide: never shown in the list.
HIDDEN_MARKS = re.compile("[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
# Half of a pair written alone (JSON allows it; UTF-8 has no form for it): shown as a replacement mark, so that
# one such message cannot stop the list from being written.
LONE_HALVES = re.compile("[\ud800-\udfff]")


def first_words(path):
    """The opening words of the person's first message in a saved conversation file, or "". Any shape of row
    is passed over, never raised: one odd row must not keep the other conversations off the list."""
    try:
        with open(path, "rb") as f:
            data = f.read(FIRST_WORDS_READ)
    except OSError:
        return ""
    for raw in data.split(b"\n"):
        try:
            row = json.loads(raw.decode("utf-8"))
            if not isinstance(row, dict) or row.get("type") != "user" or row.get("isMeta") or row.get("isCompactSummary") or row.get("isSidechain") \
                    or row.get("isSynthetic") or row.get("promptSource") == "system" or row.get("queueTranscriptOnly") or row.get("sourceToolAssistantUUID") \
                    or (isinstance(row.get("origin"), dict) and row["origin"].get("kind") == "task-notification"):
                continue
            msg = row.get("message")
            content = msg.get("content") if isinstance(msg, dict) else None
            if isinstance(content, list):
                content = " ".join(b["text"] for b in content if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str))
            if not isinstance(content, str):
                continue
            text = " ".join(LONE_HALVES.sub("\ufffd", HIDDEN_MARKS.sub("", content)).split())
            if not text or text.startswith(NOT_TYPED):
                continue
            return text if len(text) <= FIRST_WORDS_MAX else text[:FIRST_WORDS_MAX - 1].rstrip() + "…"
        except Exception:
            continue
    return ""


class ListRefused(Exception):
    """The list is not made, for the reason given (said to the person as it is)."""


# The list of saved conversations is, since v1.23's third pass, one self-contained page (reading.write_library, by
# GPT-6.2 Sol): the list, and under it the reading view of each conversation, with links inside the page only. A
# browser that is handed this one file and can see nothing beside it (Ubuntu's Firefox, a Snap, through the
# desktop's document portal) can still read it all. It holds whole conversations, so it is made only when the
# person asks to read (/fm-open), within these bounds: a list too large for them still opens, with the newest
# conversations in and the rest listed with their folders. (Sol's measurements: 150 conversations made a page of
# 2 MB in 34 ms; 24 conversations with 1 MiB messages, 25 MB in 285 ms.)
LIBRARY_MAX_BYTES = 64 << 20
LIBRARY_MAX_SECONDS = 4.0


def library_page_state(dest, entry, record_problem=""):
    """What is known of one copy's reading page from the page record and the page's print alone, for the writer:
    (state, reason). "there" or "changed" where the print is the one noted with that state; "unchecked" where it is
    not (the writer then reads the page whole and compares it with the recorded digest); "unknown" (a page with no
    note of Five Moves making it), "missing", "none", "making" (a maker at work, younger than PAGE_MAKING_OLD),
    "failed:<why>" or "record:<kind>" (the session's page record cannot be used), with its plain reason."""
    if record_problem:
        # (Said after the list's own sentence that the record could not be read: only what that sentence does not say.)
        return "record:" + record_problem, LIST_RECORD_WHY.get(record_problem, "")
    page = os.path.join(dest, PAGE_FILE)
    if not isinstance(entry, dict):
        entry = None
    state = entry.get("state") if entry else None
    if not os.path.lexists(page):
        if state in ("there", "changed", "missing"):  # (fourth pass F13: a page already noted as gone, too)
            return "missing", ""
        if state == "failed":
            why = entry.get("why")
            why = why if isinstance(why, str) and why in PAGE_WHY else "maker"
            return "failed:" + why, PAGE_WHY[why]
        if state == "making":
            t = _stamp_seconds(entry.get("at"))
            if t is not None and time.time() - t <= PAGE_MAKING_OLD:
                return "making", ""
            return "failed:time", PAGE_WHY["time"]  # a maker that stopped: it did not finish in its time (F13)
        return "none", ""
    if not plain_file(page):
        return "changed", ""
    sha = entry.get("sha") if entry else None
    if not isinstance(sha, str) or not sha:
        return ("changed" if state == "changed" else "unknown"), ""
    try:
        now = _page_print(page)
    except OSError:
        return "unchecked", ""
    if state in ("there", "changed") and entry.get("print") == now:
        return state, ""
    return "unchecked", ""


LIST_RECORD_WHY = {"large": "it is larger than its limit of 1 MiB", "bad": "it is not in its form"}


def _copy_time(name):
    """A finished copy folder's time from its name, or None where the name is not one or its date is impossible. The
    list and the count go by this one rule (fourth pass F13)."""
    m = COPY_NAME.fullmatch(name)
    if not m:
        return None
    y, mo, d, h, mi, se, ms = (int(x) for x in m.groups())
    try:
        return datetime.datetime(y, mo, d, h, mi, se, ms * 1000, tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def archive_receipt(root, session_id, folders):
    """What the copy record establishes for this conversation, across its listed snapshots."""
    base = os.path.join(root, "five-moves")
    try:
        state = read_state_json(base, session_id)
    except (OSError, ValueError, RecursionError):
        return "unconfirmed"
    if not _valid_state(state, session_id) or state.get("state") not in ("ACTIVE", "PAUSED", "ARCHIVED", "FAULT"):
        return "unconfirmed"
    st = copy_status(base, session_id)
    if not isinstance(st, dict):
        return "owed" if state.get("copyOwed") else "unconfirmed"
    kind = copy_kind_of(st, archive_id_of_state(state))
    if kind in ("owed", "pending") or st["owed"]:
        return "owed"
    good = st.get("good")
    receipts = {x["archive"] for x in st.get("elsewhere", [])}
    if good:
        receipts.update(good["holds"])
    if any(owed not in receipts for owed in state.get("copyOwed", [])):
        return "owed"
    try:
        # The record names its copy as the mod wrote it, the list by the folder as it was given now: the same
        # folder by another spelling (through a link, or in other letter case on Windows) is the same folder.
        # A checked copy whose original has since gone (Claude Code removes its own old conversation files) and which
        # was then read again by itself and found whole is "kept", not "saved": it still holds its receipt.
        again = _readable_of(st)
        whole = kind == "saved" or (kind == "kept" and again is not None and again.get("intact") is True)
        listed = whole and good and receipts and any(same_path(good["dest"], f) for f in folders)
    except (OSError, ValueError):
        listed = False
    if listed:
        return "confirmed"
    return "unconfirmed"


def index_entries(root, unread=None):
    """Every finished copy under the plugin's archives folder, grouped by session: [(newest time, session,
    [(time, copy folder name, folder, page state, recorded digest, reason), ...newest first], first words, receipt),
    ...newest first]. Only the newest copy of each conversation is read for its first words, and no page is read
    here (library_page_state). A folder the copier would not use (a link, a session folder that leads elsewhere)
    is passed over. A session folder that could not be listed is no empty one (sixth pass H5): its name is added to
    unread, when given, and the caller says so."""
    home = os.path.join(root, "five-moves", "archives")
    groups = []
    if is_link(home) or (os.path.lexists(home) and not os.path.isdir(home)):
        raise ListRefused("the archives folder is a link or not a folder, so nothing in it is listed")
    if not os.path.isdir(home):
        return []
    for session_id in os.listdir(home):
        folder = os.path.join(home, session_id)
        if not SESSION_ID.fullmatch(session_id) or dest_problem(folder, session_id) or not os.path.isdir(folder):
            continue
        copies = []
        try:
            names = os.listdir(folder)
        except OSError:
            if unread is not None:
                unread.append(session_id)
            continue
        for name in names:
            at = _copy_time(name)
            dest = os.path.join(folder, name)
            if at is None or is_link(dest) or not os.path.isdir(dest) or not plain_file(os.path.join(dest, session_id + ".jsonl")):
                continue
            copies.append((at, name, dest))
        if copies:
            copies.sort(reverse=True)
            words = first_words(os.path.join(folder, copies[0][1], session_id + ".jsonl"))
            # Each copy's page, earlier copies included, by the session's page record. Any shape of entry is taken.
            try:
                pages, problem = _pages_read(root, session_id)["pages"], ""
            except PagesUnread as e:
                pages, problem = {}, e.kind
            listed = []
            for at, name, dest in copies:
                entry = _page_entry(pages, name)
                state, reason = library_page_state(dest, entry, problem)
                sha = entry.get("sha") if isinstance(entry, dict) and isinstance(entry.get("sha"), str) else ""
                listed.append((at, name, dest, state, sha, reason))
            receipt = archive_receipt(root, session_id, {os.path.normpath(dest) for _, _, dest in copies})
            groups.append((copies[0][0], session_id, listed, words, receipt))
    groups.sort(key=lambda g: (g[0], g[1]), reverse=True)
    return groups


def count_saved(root, unread=None, by_receipt=None):
    """How many conversations have a finished copy (what /fm-status says), without reading any of them. A session
    folder that could not be listed is not counted as empty: its name is added to unread, when given (sixth pass H5)."""
    home = os.path.join(root, "five-moves", "archives")
    if is_link(home) or (os.path.lexists(home) and not os.path.isdir(home)):
        raise ListRefused("the archives folder is a link or not a folder, so nothing in it is listed")
    if not os.path.isdir(home):
        return 0
    n = 0
    for session_id in os.listdir(home):
        folder = os.path.join(home, session_id)
        if not SESSION_ID.fullmatch(session_id) or dest_problem(folder, session_id) or not os.path.isdir(folder):
            continue
        try:
            names = os.listdir(folder)
        except OSError:
            if unread is not None:
                unread.append(session_id)
            continue
        folders = {os.path.normpath(os.path.join(folder, x)) for x in names if _copy_time(x) is not None
                   and not is_link(os.path.join(folder, x)) and os.path.isdir(os.path.join(folder, x))
                   and plain_file(os.path.join(folder, x, session_id + ".jsonl"))}
        if folders:
            n += 1
            if by_receipt is not None:
                receipt = archive_receipt(root, session_id, folders)
                by_receipt[receipt] = by_receipt.get(receipt, 0) + 1
    return n


def _reading_module():
    import importlib.util
    sys.dont_write_bytecode = True  # no __pycache__ in the plugin's own folder
    if "five_moves_reading" in sys.modules:
        return sys.modules["five_moves_reading"]
    spec = importlib.util.spec_from_file_location("five_moves_reading", os.path.join(os.path.dirname(os.path.abspath(__file__)), "reading.py"))
    reading = importlib.util.module_from_spec(spec)
    sys.modules["five_moves_reading"] = reading  # its dataclasses look their module up there
    spec.loader.exec_module(reading)
    return reading


INDEX_LOCK_WAIT = 2  # seconds; with the scan, well inside /fm-status's and /fm-open's own limits


def write_index(root, unread=None):
    """Makes the page of saved conversations again from what is on disk (reading.write_library). Returns (path,
    number of conversations listed, number with their reading view in, why it failed or ""). A failure leaves the
    file that was there as it was."""
    root = os.path.abspath(root)  # (fourth pass F13: one spelling of the folders inside the page, also on Windows)
    path = os.path.join(root, "five-moves", INDEX_FILE)
    locks = os.path.join(root, "five-moves", "locks")
    try:
        # One maker at a time, scanning and writing under the list's own lock: two windows cannot put back an
        # older page over a newer one.
        make_private(locks)
        with Locked(os.path.join(locks, "saved-conversations.lock"), INDEX_LOCK_WAIT):
            return _write_index_locked(root, path, unread)
    except Busy:
        return path, 0, 0, "another window was making it at the same moment; try again in a moment"
    except OSError:
        return path, 0, 0, "it could not be written in the plugin's folder"


def _write_index_locked(root, path, unread=None):
    try:
        reading = _reading_module()
        groups = index_entries(root, unread)
        conversations = [reading.LibraryConversation(session_id, words, [reading.LibraryCopy(at, dest, state, sha, reason)
                                                                          for at, _, dest, state, sha, reason in copies], receipt)
                         for _, session_id, copies, words, receipt in groups]
    except ListRefused as e:
        return path, 0, 0, str(e)
    except Exception:  # any odd thing on disk leaves the old page in place, never stops the command
        return path, 0, 0, "the saved copies could not be read"
    if is_link(path) or (os.path.lexists(path) and not plain_file(path)):
        return path, 0, 0, "something that is not a plain file is there under its name"
    # The part file of a write that was cut off (the program stopped at its time limit) is removed once it is old; this
    # write holds the list's lock, so no other writer is using one (fourth pass F13).
    try:
        part = re.compile(re.escape(INDEX_FILE) + r"\.\d+\.[0-9a-f]{6}\.new")
        own = os.path.dirname(path)
        for name in os.listdir(own):
            p = os.path.join(own, name)
            if part.fullmatch(name) and plain_file(p) and time.time() - os.lstat(p).st_mtime > PAGE_MAKING_OLD:
                os.remove(p)
    except OSError:
        pass
    tmp = path + ".%d.%s.new" % (os.getpid(), os.urandom(3).hex())
    try:
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | _NOFOLLOW, 0o600), "wb") as f:
            result = reading.write_library(f, conversations, max_bytes=LIBRARY_MAX_BYTES, max_seconds=LIBRARY_MAX_SECONDS)
            f.flush()
            os.fsync(f.fileno())
        replace(tmp, path)
    except Exception as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        if type(e).__name__ == "LibraryTooSmall":
            return path, 0, 0, "the list alone, without the conversations, would be larger than its limit of 64 MiB; the page that was there is left as it is"
        if isinstance(e, OSError):
            return path, 0, 0, "it could not be written in the plugin's folder"
        return path, 0, 0, "the saved copies could not be read"
    return path, result.listed, result.included, ""


def op_index(a):
    """in: root, write (true: make the page of saved conversations again, as /fm-open does, without opening it)
    out: ok, path, count (conversations), included (with their reading view, when written), unread (session folders
    that could not be listed, sixth pass H5), why (when it failed)
    /fm-status asks for the count alone: the page holds whole conversations and is made only when the person asks
    to read them (/fm-open)."""
    root = a.get("root")
    if not isinstance(root, str) or not root:
        raise ValueError("bad input")
    path = os.path.join(root, "five-moves", INDEX_FILE)
    unread = []
    if a.get("write") is not True:
        try:
            by_receipt = {}
            count = count_saved(os.path.abspath(root), unread, by_receipt)
            return {"ok": True, "path": path, "count": count, "unread": len(unread), **by_receipt}
        except ListRefused as e:
            return {"ok": False, "path": path, "count": 0, "why": str(e)}
        except OSError:
            return {"ok": False, "path": path, "count": 0, "why": "the saved copies could not be read"}
    path, count, included, why = write_index(root, unread)
    return {"ok": not why, "path": path, "count": count, "included": included, "unread": len(unread), **({"why": why} if why else {})}


OPEN_WAIT = 2  # seconds the opener is given to say it failed; one still running then has the page


def shell_path(path):
    """The path as Windows' own opener takes it (fifth pass G7): a path in the long form (it begins with two
    backslashes, a question mark and a backslash) is handed over in its ordinary form, a drive path or a share,
    where that form is short enough to name the file; anything else as it is."""
    if not IS_WINDOWS or not path.startswith("\\\\?\\"):
        return path
    rest = path[4:]
    plain = "\\\\" + rest[4:] if rest[:4].upper() == "UNC\\" else rest
    # Measured as Windows measures it (sixth pass H8, Astra): in UTF-16 units, with room for the terminator.
    units = len(plain.encode("utf-16-le")) // 2
    return plain if units < 260 and (plain.startswith("\\\\") or re.match(r"[A-Za-z]:\\", plain)) else path


def op_open(a):
    """/fm-open, typed by the person: the list of saved conversations, made again, opened in the browser.
    in: root (a full path)   out: ok, state ("opening" | "nothing" | "none" | "failed"), count, included, unread
    (session folders that could not be listed: they are not in the list), path, opener, why
    Only the list page is ever handed over, by its full path, as one argument, never through a shell, and only to
    the system's own opener (see opener). A program is started apart from this one (its own session or process
    group, nothing of it on this program's output), so that this program answers at once and the browser
    outlives the command. The plugin's own folder may be a link, as for the copies; the list in it must be a
    plain file there."""
    root = a.get("root")
    if not isinstance(root, str) or not root:
        raise ValueError("bad input")
    if not os.path.isabs(root):
        return {"ok": False, "state": "failed", "count": 0, "path": "", "why": "list: the plugin's folder is not known by its full path"}
    unread = []
    path, count, included, why = write_index(root, unread)
    path = os.path.abspath(path)
    out = {"ok": True, "path": path, "count": count, "included": included, "unread": len(unread)}
    if why:
        return dict(out, ok=False, state="failed", why="list: " + why)
    folder = os.path.join(root, "five-moves")
    if not os.path.isdir(folder) or not plain_file(path) or not same_path(os.path.dirname(os.path.realpath(path)), os.path.realpath(folder)):
        return dict(out, ok=False, state="failed", why="list: it is not the plugin's own plain file in its own folder")
    if not count:
        return dict(out, state="nothing")
    how, program, none = opener()
    if not how:
        return dict(out, state="none", opener="", why=none)
    out["opener"] = how
    try:
        if how == "windows":
            os.startfile(shell_path(path))  # Windows' own way: the program the person's Windows opens .html files with
            return dict(out, state="opening")
        child = subprocess.Popen([program, path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True)
    except OSError as e:
        return dict(out, ok=False, state="failed", why="could not be started (%s)" % (e.strerror or type(e).__name__))
    try:
        code = child.wait(OPEN_WAIT)
    except subprocess.TimeoutExpired:
        return dict(out, state="opening")  # still at work: it has the page, and is left to it
    if code != 0:
        return dict(out, ok=False, state="failed", why="stopped with exit %d" % code)
    return dict(out, state="opening")


def read_stdin():
    """Standard input as UTF-8, whatever this system's own default for a pipe is."""
    return sys.stdin.buffer.read().decode("utf-8")


OPS = {"launch": op_launch, "check": op_check, "put": op_put, "read": op_read, "id": op_id, "copy": op_copy, "peek": op_peek, "kept": op_kept, "sweep": op_sweep, "page": op_page, "index": op_index, "open": op_open}

if __name__ == "__main__":
    try:
        op = sys.argv[1] if len(sys.argv) == 2 else ""
        if op == "hook":
            out = op_hook()
        elif op in OPS:
            raw = read_stdin() if op not in ("launch", "check") else ""
            out = OPS[op](json.loads(raw) if raw.strip() else {})
        else:
            raise ValueError("unknown operation")
        text = json.dumps(out) if out is not None else ""
    except BaseException:
        sys.stderr.write("Five Moves helper failed; refusing.\n")
        sys.exit(2)
    if text:
        sys.stdout.write(text + "\n")
    sys.exit(0)
