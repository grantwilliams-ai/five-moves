#!/usr/bin/env python3
"""NOT A TEST OF WINDOWS. A walk through the helper's own Windows code paths, on any system.

The helper's Windows half (hooks/fm.py, from "Windows: everything in a folder is named through
the folder's own handle" down to the class Held) cannot run on Linux. This script runs the code
around those calls, with the Windows calls themselves stood in for by a small made-up file
system in memory. It catches slips in the helper's own steps (a wrong order, a handle without the
right to delete, a missing look). It says NOTHING about what Windows does: only the laptop does.

The made-up Windows is the STRICT reading of Microsoft's pages, and of what step 1 on a real
laptop showed (2026-11-30):
  - asking for a folder (FILE_DIRECTORY_FILE) together with "do not follow a link"
    (FILE_OPEN_REPARSE_POINT) is refused;
  - NtSetInformationFile takes a rename with a root handle and one plain name (as the laptop
    did in the second run of step 1, with v1.10). It is walked the other ways too: Windows
    refuses it, and Windows answers with something that is not plain success;
  - SetFileInformationByHandle (v1.10's second way, by a full path) is still made up here, to
    show that the helper never calls it: any call to it is counted, and the count must be 0;
  - making a folder without "do not follow a link" goes through a link under the name;
  - a file made in a folder that was turned into a junction in place is tried both ways:
    refused, and made inside the junction's own folder.

    python3 -I windows_walk.py            (the plugin beside this kit)
    python3 -I windows_walk.py FM.PY      (another helper)

Exit code 0 only when every walk came out as written. It writes a few small files to a new
folder in the system's temporary folder (or FM_SCRATCH) and removes that folder again.
"""
import sys
sys.dont_write_bytecode = True
import importlib.util, os, io, itertools, shutil, tempfile
HELPER = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "five-moves", "hooks", "fm.py"))
spec = importlib.util.spec_from_file_location("fmw", HELPER); fm = importlib.util.module_from_spec(spec); spec.loader.exec_module(fm)
print("A walk through the helper's Windows code paths on a made-up Windows (NOT a test of Windows). Helper:", HELPER)
MODE = {"junction": "refuse"}  # what making a file in a folder turned junction does: "refuse", or "inside" (made in the junction's own folder)
class Node:
    ids = itertools.count(100)
    def __init__(self, folder): self.folder, self.kids, self.data, self.id, self.reparse, self.mtime, self.name, self.link = folder, {}, b"", next(Node.ids), False, 1e9, "", None
handles, counter, root, cwd, elsewhere = {}, itertools.count(1000), Node(True), Node(True), Node(True)
log = []
def new_handle(node, access): h = next(counter); handles[h] = (node, access); return h
def win_child(parent, name, access, share, disposition, options, as_itself=True):
    if options & 1 and as_itself: raise OSError("STRICT: FILE_DIRECTORY_FILE with FILE_OPEN_REPARSE_POINT")
    log.append(("child", name, disposition, options, as_itself))
    node = handles[parent][0]
    kid = node.kids.get(name.lower())
    if kid is not None and kid.link is not None and not as_itself:  # a link under the name, followed
        where, target = kid.link
        if target.lower() in where.kids:
            kid = where.kids[target.lower()]
            if disposition == 2: raise FileExistsError(name)
        else:
            if disposition == 1: raise FileNotFoundError(name)
            kid = where.kids[target.lower()] = Node(bool(options & 1)); kid.name = target
            return new_handle(kid, access)
    if disposition == 2:
        if kid: raise FileExistsError(name)
        if node.reparse and MODE["junction"] == "refuse": raise fm.NotPlain(name)
    if kid is None:
        if disposition == 1: raise FileNotFoundError(name)
        assert disposition == 2, "only open (1) and make new (2) are used"
        kid = node.kids[name.lower()] = Node(bool(options & 1)); kid.name = name
    if options & 1 and not kid.folder: raise fm.NotPlain(name)
    if options & 0x40 and kid.folder: raise fm.NotPlain(name)
    return new_handle(kid, access)
def win_info(h):
    n = handles[h][0]; return ((0x10 if n.folder else 0x20) | (0x400 if (n.reparse or n.link) else 0), ("128-bit", 1, n.id), n.mtime)
def find_parent(node):
    for top in (root, cwd, elsewhere):
        stack = [top]
        while stack:
            cur = stack.pop()
            for k, v in cur.kids.items():
                if v is node: return cur, k
                if v.folder: stack.append(v)
def win_delete(h):
    node, access = handles[h]
    assert access & 0x10000, "delete without the right to delete"
    if node.folder and node.kids and not node.link: raise OSError("not empty")
    p, k = find_parent(node); del p.kids[k]
RENAME = {"by handle": "taken", "path calls": 0, "the path leads to": None}
TOP = "\\\\?\\X:\\x"  # the made-up full path of the plugin's own folder
def path_of(h):
    names, node = [], handles[h][0]
    while node is not root:
        node, k = find_parent(node); names.append(node.kids[k].name)
    return "\\".join([TOP] + names[::-1])
def move(node, target, new):
    if new.lower() in target.kids: return False
    p, k = find_parent(node); del p.kids[k]; node.name = new; target.kids[new.lower()] = node
    return True
class Nt:  # the system's own calls
    @staticmethod
    def NtSetInformationFile(h, status, info, size, kind):
        node, access = handles[h]; info = info._obj
        assert kind == 10 and access & 0x10000, "rename without the right to delete, or not a rename"
        if RENAME["by handle"] == "refused": return 0xC000000D  # (as if this Windows did not take the form)
        if RENAME["by handle"] != "taken": return RENAME["by handle"]  # (another answer, with nothing renamed)
        assert info.root and info.replace == 0, "the handle form must name a root and never replace"
        new = bytes(info.name)[:info.length].decode("utf-16-le")
        assert "\\" not in new, "the handle form takes one plain name"
        return 0 if move(node, handles[info.root][0], new) else 0xC0000035
    @staticmethod
    def RtlNtStatusToDosError(code): return {0xC0000035: 183, 0xC000000D: 87}.get(code, 31)
class K:  # the Win32 call, as the laptop answered it in step 1
    @staticmethod
    def SetFileInformationByHandle(h, kind, info, size):
        node, access = handles[h]; info = info._obj
        assert kind == 3 and access & 0x10000
        RENAME["path calls"] += 1
        if info.root: K.error = 87; return 0  # STRICT, and seen: a root handle is refused
        raw = bytes(info.name); end = next(i for i in range(0, len(raw), 2) if raw[i:i + 2] == b"\0\0")  # read as a string that ends with a zero
        new = raw[:end].decode("utf-16-le")
        if not new.startswith(TOP + "\\"): return 1 if move(node, cwd, new.split("\\")[-1]) else 0  # STRICT, and seen: a bare name lands in the working folder
        target = RENAME["the path leads to"] or root  # (or: a folder above the plugin's own was swapped for a link meanwhile)
        for part in new[len(TOP) + 1:].split("\\")[:-1]:  # the path is walked from the top, through any link on it
            kid = target.kids.get(part.lower())
            if kid is None: K.error = 3; return 0
            if kid.link: kid = kid.link[0].kids.get(kid.link[1].lower())
            if kid is None: K.error = 3; return 0
            target = kid
        if move(node, target, new.split("\\")[-1]): return 1
        K.error = 183; return 0
    error = 0
def win_error(call, code=None):
    code = K.error if code is None else code
    return (FileExistsError if code in (183, 80) else PermissionError if code in (5, 32) else OSError)("made-up Windows refused " + call)
class F(io.BytesIO):
    def __init__(self, node, mode): super().__init__(node.data if mode == "rb" else b""); self.node, self.mode = node, mode
    def close(self):
        if self.mode == "wb" and not self.closed: self.node.data = self.getvalue()
        super().close()
    def fileno(self): return -1
fm._win()  # the shapes, set up while this is still Linux
real_child = fm._win_child
fm.IS_WINDOWS = True
fm._win_path = lambda path, follow=False, hold=True: new_handle(root, 0)
fm._win_child, fm._win_info, fm._win_delete, fm._win_close = win_child, win_info, win_delete, lambda h: None
fm._W.update(nt=Nt, k=K)  # the helper's own _win_rename runs, on these two made-up calls
fm._win_path_of, fm._win_error = path_of, win_error
fm._win_names = lambda h: sorted(k.name for k in handles[h][0].kids.values())
fm._win_file = lambda h, mode: F(handles[h][0], mode)
real_fstat = os.fstat
os.fsync = lambda fd: None
class St: st_size = 0; st_mtime_ns = 0; st_nlink = 1
os.fstat = lambda fd: St() if fd == -1 else real_fstat(fd)
def show(n=None, pre=""):
    n = n or root; out = []
    for k in sorted(n.kids):
        kid = n.kids[k]
        out.append(pre + kid.name + ("/" if kid.folder else "") + ("@" if kid.reparse or kid.link else ""))
        if kid.folder and not kid.link: out += show(kid, pre + kid.name + "/")
    return [x.replace("11111111-2222-3333-4444-555555555555", "S") for x in out]
if os.environ.get("FM_SCRATCH"):
    os.makedirs(os.environ["FM_SCRATCH"], exist_ok=True)
src_dir = tempfile.mkdtemp(prefix="fm-windows-walk-", dir=os.environ.get("FM_SCRATCH") or None)
S = "11111111-2222-3333-4444-555555555555"
src = os.path.join(src_dir, S + ".jsonl"); open(src, "w").write("line\n"); os.makedirs(os.path.join(src_dir, S, "subagents")); open(os.path.join(src_dir, S, "subagents", "a.jsonl"), "w").write("h\n")
files = fm.conversation_files(src); want = fm.digest(files)
def session_root():
    return fm.Held.top("/x").sub("archives", make=True).sub(S, make=True)
fm.dest_trouble = lambda root, d, s: None
D = "/x/archives/" + S
ok = []
def say(n, good, *more): ok.append(bool(good)); print(("ok   " if good else "WRONG"), n, *more)
made = fm.build(session_root(), D, S, "copy1", files, want, src, [])
say("1 a plain copy is made, under its finished name, in the session's folder (the folders made on the way: make, then open)", made and show() == ["archives/", "archives/S/", "archives/S/copy1/", "archives/S/copy1/S/", "archives/S/copy1/S/subagents/", "archives/S/copy1/S/subagents/a.jsonl", "archives/S/copy1/S.jsonl"], show())
say("1b nothing in the working folder or elsewhere; the rename went through the handles alone (no path call was made); no call asked for the undocumented pair",
    show(cwd) == [] and show(elsewhere) == [] and all(not (c[3] & 1 and c[4]) for c in log) and RENAME["path calls"] == 0 and fm._W_USED.get("rename") == fm.RENAME_BY_HANDLE and not hasattr(fm, "RENAME_BY_PATH"), fm._W_USED.get("rename"))
before = show()
real_copy = fm.copy_once
def junction_then(files, dest): handles[dest.pin][0].reparse = True; return real_copy(files, dest)
for mode in ("refuse", "inside"):
    MODE["junction"] = mode
    fm.copy_once = junction_then
    try: fm.build(session_root(), D, S, "copy2", files, want, src, []); say("2 (%s) junction in place before the first file" % mode, False, "NOT refused")
    except fm.Refused as e: say("2 (Windows would %s) the fresh folder turned junction before its first file: refused, nothing left" % ("refuse the making" if mode == "refuse" else "make the file in the junction's own folder"), show() == before and "junction" in str(e), str(e)[:150])
    fm.copy_once = real_copy
    real_sub = fm.Held.sub
    def sub_then(self, name, make=False, fresh=False, mine=False):
        h = real_sub(self, name, make=make, fresh=fresh, mine=mine)
        if fresh and name == S: handles[h.pin][0].reparse = True
        return h
    fm.Held.sub = sub_then
    try: fm.build(session_root(), D, S, "copy3", files, want, src, []); say("3 (%s)" % mode, False, "NOT refused")
    except fm.Refused as e:
        if mode == "refuse":
            say("3 (Windows would refuse the making) a fresh subfolder turned junction: refused, nothing left", show() == before, str(e)[:120])
        else:
            left = [x for x in show() if x not in before]
            say("3 (Windows would make the file in the junction's own folder) a fresh subfolder turned junction: refused; the unfinished folder could not be removed (a junction with files of its own in it), is still in the session's folder under its unfinished name, and the answer says so",
                left and all(x.startswith("archives/S/copy3.partial/") for x in left) and "could NOT be removed and is still in that folder, as copy3.partial" in str(e), left, str(e)[-110:])
            # (put right by hand for the walks that follow)
            del handles[session_root().pin][0].kids["copy3.partial"]
    fm.Held.sub = real_sub
MODE["junction"] = "refuse"
r = session_root(); old = r.sub("2020-01-01T00-00-00-000Z_old_abcdef.partial", make=True, mine=True); f = old.sub("s", make=True).create("x"); f.write(b"1"); f.close(); handles[old.pin][0].mtime = 0
say("4 the clean-up removes an old unfinished folder with what is in it", fm.clear_in(session_root()) == 1 and show() == before)
calls = {"n": 0}
def trouble(root, d, s): calls["n"] += 1; return "changed" if calls["n"] == 2 else None
fm.dest_trouble = trouble
try: fm.build(session_root(), D, S, "copy5", files, want, src, []); say("5", False, "NOT refused")
except fm.Refused as e: say("5 the last look fails after the rename: the copy is removed again, nothing left", show() == before, str(e)[-60:])
fm.dest_trouble = lambda root, d, s: None
# 6: a link already under the fresh name: Taken, nothing made
r = session_root(); link = Node(True); link.name = "copy6.partial"; link.link = (elsewhere, "target6"); handles[r.pin][0].kids["copy6.partial"] = link
try: fm.build(r, D, S, "copy6", files, want, src, []); say("6", False, "NOT refused")
except fm.Refused as e: say("6 a link already under the unfinished name: refused before anything is made, nothing made where it leads", show(elsewhere) == [] and "already in use" in str(e), str(e)[:90])
del handles[r.pin][0].kids["copy6.partial"]
# 7: a dangling link put under the fresh name between the first look and the making
r = session_root(); real_what = fm.Held.what; did = {}
def what_then_link(self, name):
    try: return real_what(self, name)
    finally:
        if name == "copy7.partial" and not did:
            did["x"] = 1; link = Node(True); link.name = name; link.link = (elsewhere, "target7"); handles[self.pin][0].kids[name.lower()] = link
fm.Held.what = what_then_link
try: fm.build(r, D, S, "copy7", files, want, src, []); say("7", False, "NOT refused")
except fm.Refused as e: say("7 a link put under the name between the look and the making: the empty folder made where it leads is removed again, refused, nothing written", show(elsewhere) == [] and "already in use" in str(e), show(elsewhere), str(e)[:60])
fm.Held.what = real_what
del handles[r.pin][0].kids["copy7.partial"]
say("8 after all of it the tree is as after the first copy, and the working folder is empty", show() == before and show(cwd) == [], show(cwd))
# 9: the request itself
try: fm._win_rename_info("x", None); say("9", False)
except ValueError: say("9 a rename request with a bare name and no root folder (the one that lands in the working folder) cannot be built", True)
try: real_child(1, "x", 0, 0, 1, 0x1); say("10", False)
except ValueError: say("10 FILE_DIRECTORY_FILE with FILE_OPEN_REPARSE_POINT cannot be asked for", True)
# 11-16: the rename, the other ways it can go (v1.10), and a copy that cannot be taken back (v1.11)
def gone(name):
    del handles[session_root().pin][0].kids[name]
def refused_build(n, name, text, good, error=OSError):
    try: fm.build(session_root(), D, S, name, files, want, src, []); say(n, False, "NOT refused")
    except error as e: say(text, good(str(e)), str(e)[:330])
RENAME["by handle"] = "refused"
refused_build("11", "copy11", "11 (Windows would refuse the rename through the handles) no copy, nothing left, the error names the call and the answer Windows gave, and NO other way of renaming is tried (v1.10 went on to a full path)",
              lambda e: show() == before and show(cwd) == [] and show(elsewhere) == [] and RENAME["path calls"] == 0 and "NtSetInformationFile" in e and "0xC000000D" in e)
for answer in (0x40000000, 0x80000005):  # an "informational" and a "warning" answer: neither is plain success
    RENAME["by handle"] = answer
    refused_build("12", "copy12", "12 (Windows would answer 0x%08X, which is not plain success, and rename nothing) the helper does not take that for a rename: no copy, nothing left, the error shows the answer" % answer,
                  lambda e: show() == before and RENAME["path calls"] == 0 and ("0x%08X" % answer) in e)
RENAME["by handle"] = "taken"
r = session_root(); r.sub("copy13", make=True).close()
refused_build("13", "copy13", "13 the finished name is already taken: refused, the folder that has the name is left as it is, nothing else left",
              lambda e: RENAME["path calls"] == 0 and "archives/S/copy13/" in show() and not any("partial" in x for x in show()), fm.Refused)
gone("copy13")
# v1.11 (v1.10 Kimi, run; Grok): "the copy is taken back" can fail. Here nothing in the unfinished
# folder can be removed (as when another program holds its files).
real_empty = fm.empty_held
fm.empty_held = lambda folder: False
calls = {"n": 0}
fm.dest_trouble = trouble
refused_build("14", "copy14", "14 (the last look fails after the rename, and the folder cannot be emptied) the answer says the unfinished copy could NOT be removed, that files of the conversation may still be in it, and WHERE it is; and it has its unfinished name again, not a finished copy's",
              lambda e: "could NOT be removed and is still in that folder, as copy14.partial" in e and "files of this conversation may still be in it" in e and "(it is now X:\\x\\archives\\" + S + "\\copy14.partial)" in e
              and "archives/S/copy14.partial/" in show() and "archives/S/copy14/" not in show(), fm.Refused)
fm.dest_trouble = lambda root, d, s: None
fm.empty_held = real_empty
gone("copy14.partial")
RENAME["by handle"] = "refused"; fm.empty_held = lambda folder: False
refused_build("15", "copy15", "15 (Windows would refuse the rename, and the folder cannot be emptied) the answer is not the system's error alone: it names the call, says the unfinished folder could NOT be removed and that files of the conversation may still be in it, and where it is",
              lambda e: "NtSetInformationFile" in e and "could NOT be removed and is still in that folder, as copy15.partial" in e and "files of this conversation may still be in it" in e and "(it is now X:\\x\\archives\\" + S + "\\copy15.partial)" in e and "No copy was counted" in e)
fm.empty_held = real_empty; RENAME["by handle"] = "taken"
gone("copy15.partial")
fm._win_path_of = lambda h: (_ for _ in ()).throw(RuntimeError("made-up Windows gives no path"))
fm.empty_held = lambda folder: False; calls = {"n": 0}; fm.dest_trouble = trouble
refused_build("16", "copy16", "16 (the same as 14, and Windows gives no path for the folder) the answer is given all the same, without the place",
              lambda e: "could NOT be removed and is still in that folder, as copy16.partial" in e and "files of this conversation may still be in it" in e and "it is now" not in e, fm.Refused)
fm.dest_trouble = lambda root, d, s: None; fm.empty_held = real_empty; fm._win_path_of = path_of
gone("copy16.partial")
say("17 after all of it the tree is as after the first copy again, and no rename by a path was ever asked for", RENAME["path calls"] == 0 and show() == before and show(cwd) == [] and show(elsewhere) == [], show(elsewhere))
os.fstat = real_fstat
shutil.rmtree(src_dir, ignore_errors=True)  # the folder this script made
print(("ALL %d WALKS CAME OUT AS WRITTEN" % len(ok)) if all(ok) else "SOMETHING CAME OUT WRONG", "(on a made-up Windows: this is not a run on Windows)")
sys.exit(0 if all(ok) else 1)
