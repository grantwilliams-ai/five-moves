#!/usr/bin/env python3
"""Runs real Claude Code sessions against the scripted stand-in, with the Five Moves plugin loaded.

Based on the harness of the 2026-11-29 no-model check. What is different:
  - every case checks its own expectations (Case.check) and the suite fails loudly on any miss
  - each launch has its own stand-in, started on a port the harness then confirms is answering
  - each launch keeps what decided it: every model request with its actor, every tool result,
    the plugin's state file and record files, and the canary file

Isolation, as in the original: each case gets an empty Claude Code config folder
(CLAUDE_CONFIG_DIR) and HOME, so the person's own login, settings and plugins are never read or
changed. The workspace is a fresh folder of its own, so no instruction file of the person's loads. Claude Code is
pointed at 127.0.0.1 only; telemetry, updates and non-essential traffic are switched off.
No real model, account or provider is involved.
"""
import json, os, shutil, socket, subprocess, sys, tempfile, time, urllib.request, uuid

KIT = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.environ.get("FM_PLUGIN", os.path.join(KIT, "..", "five-moves")))
# Where the test runs are kept: FM_SCRATCH if it is set. Otherwise, on Windows, a short folder in
# the person's own folder, %USERPROFILE%\fm122 (earlier runs used fm19 to fm121, one per version).
# Not the temporary folder there: that lies under AppData, where a Python from the Microsoft Store
# may be shown a private copy that Claude Code and PowerShell do not see (v1.4 Astra), and it makes
# long paths longer. Elsewhere: the system's temporary folder (v1.22: no path of the builder's own
# machine is written here any more).
def _scratch():
    if os.name == "nt":
        return os.environ.get("FM_SCRATCH") or os.path.join(os.environ.get("USERPROFILE") or os.path.expanduser("~"), "fm122")
    # Thirteenth pass (A7): spelled as the system resolves it, links taken out. On a Mac the temporary
    # folder is under /var/folders, and /var is a link to /private/var: Claude Code names the workspace by
    # its real path, so the folder the kit marks as trusted must be spelled that way too.
    base = os.environ.get("FM_SCRATCH") or os.path.join(tempfile.gettempdir(), "fm-kit-v1.22", "runs")
    os.makedirs(base, exist_ok=True)
    return os.path.realpath(base)


SCRATCH = _scratch()


def case_folder(name):
    """The folder of one case's test run. On Windows its name is cut short (the first letters of
    the case's name and a few of its hash): Claude Code builds a conversation file's path from
    the workspace's path, twice over, and Windows programs may refuse paths beyond 260 letters."""
    if os.name == "nt":
        import hashlib
        name = name[:14] + "_" + hashlib.sha256(name.encode("utf-8")).hexdigest()[:6]
    return os.path.join(SCRATCH, name)
# Each system writes to a results folder of its own, so that a Windows run never stands beside
# the Linux results the kit was shipped with. A run can be given a folder of its own as well
# (--results FOLDER on the command line, or FM_RESULTS): a second run, with another Python say,
# then leaves the first run's files alone.
def _results():
    args = sys.argv[1:]
    if "--results" in args and args.index("--results") + 1 < len(args):
        return os.path.abspath(os.path.join(KIT, args[args.index("--results") + 1]))
    return os.environ.get("FM_RESULTS", os.path.join(KIT, "results-windows" if os.name == "nt" else "results"))


# Case U11 can also look at the marks of the person's own Claude Code folder and of the
# conversations folder in it (looked at only: never opened, never listed, never written). It
# does so only when asked, because the output then names that folder, and with it the user name.
LOOK_OPTION = "--look-at-claude-folder"
LOOK_AT_CLAUDE = LOOK_OPTION in sys.argv


def without_results_option(args):
    """The command line without --results FOLDER and without --look-at-claude-folder (both
    were taken above)."""
    args = [a for a in args if a != LOOK_OPTION]
    if "--results" in args:
        at = args.index("--results")
        del args[at:at + 2]
    return args


RESULTS = _results()

# Ninth pass (B5): every file the kit writes into a results folder is listed there, in _kit_files.json,
# and the kit removes only files on that list. Nothing else in the folder is touched, whatever its name
# (up to the eighth pass a whole run removed every file whose name looked like a case's). A folder
# written by an older kit has no list: nothing of it is removed.
KIT_FILES = "_kit_files.json"


def kit_files(folder=None):
    folder = folder or RESULTS
    try:
        with open(os.path.join(folder, KIT_FILES), encoding="utf-8") as f:
            names = json.load(f)
        return {n for n in names if isinstance(n, str) and n not in ("", ".", "..", KIT_FILES) and os.path.basename(n) == n and "/" not in n and "\\" not in n}
    except Exception:
        return set()


def _write_kit_files(folder, names):
    os.makedirs(folder, exist_ok=True)
    tmp = os.path.join(folder, KIT_FILES + ".new")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(sorted(names), f, indent=0)
    os.replace(tmp, os.path.join(folder, KIT_FILES))


def note_kit_file(name, folder=None):
    """Lists a file the kit is about to write into the results folder as the kit's own."""
    folder = folder or RESULTS
    _write_kit_files(folder, kit_files(folder) | {name})


def remove_kit_files(names, folder=None):
    """Removes those of these names that the kit's list has, and takes them off the list."""
    folder = folder or RESULTS
    own = kit_files(folder)
    gone = {n for n in names if n in own}
    for n in gone:
        path = os.path.join(folder, n)
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)  # eleventh pass (D2): a failed case's folder of screens
            else:
                os.remove(path)
        except FileNotFoundError:
            pass
    if gone:
        _write_kit_files(folder, own - gone)
CLAUDE = shutil.which("claude")
UTF8 = dict(capture_output=True, text=True, encoding="utf-8", errors="replace")


def starts_directly(program):
    """Start the plugin's helper with this program, from here, and ask it who started it:
    True when its parent is this very process (no starter in between), False when it is not,
    None when it could not be started at all or this system names no process."""
    try:
        r = subprocess.run([program, "-I", os.path.join(PLUGIN, "hooks", "fm.py"), "launch"], input="", timeout=60, **UTF8)
        out = json.loads(r.stdout)
        return None if out.get("proof") == "none" else out.get("pid") == os.getpid()
    except Exception:
        return None


def python_names():
    """The names the Python that runs the kit has for its own program: the base program first
    (behind a virtual environment's starter that is the real one), then sys.executable. They
    are one and the same for an ordinary install. They differ behind a virtual environment,
    and for a Python from the Microsoft Store, whose base program lies in a folder that may
    not allow a direct start while sys.executable does start."""
    names = []
    for name in (getattr(sys, "_base_executable", None), sys.executable):
        if name and name not in names:
            names.append(name)
    return names


def _plugin_python():
    names = python_names()
    if len(names) < 2:
        return names[0] if names else "python3"
    for name in names:  # two names: the first that starts the helper directly
        if starts_directly(name):
            return name
    return names[0]


# The plugin's one setting: which Python 3 program runs its helper. The kit gives every case the
# Python that runs the kit itself, by the full path of the program that really runs (behind a
# virtual environment's starter that is the base program, not the starter: the plugin refuses
# a starter). Where Python has two names for itself, the kit takes the one that starts
# directly. Case U10 shows both and checks this value. FM_PLUGIN_PYTHON gives another (a bare
# name such as python, or another install), to try the plugin with that one.
PYTHON = os.environ.get("FM_PLUGIN_PYTHON") or _plugin_python()


def _npm_program(shim):
    """What npm's claude.cmd starts: Node, with Claude Code's own script. Starting those two
    directly leaves no cmd in between, and no command line for cmd to read again (cmd drops
    quotes it should keep when a path has spaces: v1.4 Gemini, Astra). None if they cannot be
    made out. (WRITTEN, NOT YET RUN ON WINDOWS: step 2 used the one program file, claude.exe,
    so this way for a script install was not taken.)"""
    try:
        import re
        with open(shim, encoding="utf-8", errors="replace") as f:
            found = re.search(r'dp0%?\\(node_modules\\[^"\r\n]+?\.(?:js|mjs|cjs))"', f.read())
        script = os.path.join(os.path.dirname(shim), found.group(1)) if found else ""
        beside = os.path.join(os.path.dirname(shim), "node.exe")
        node = beside if os.path.isfile(beside) else shutil.which("node")
        if node and os.path.isfile(script):
            return [node, script]
    except OSError:
        pass
    return None


def claude_cmd():
    """How to start Claude Code. An npm install on Windows gives claude.cmd, which is a script
    and not a program. The kit starts what that script starts; if it cannot make that out, it
    puts cmd in front, which works only while no path has a space in it.
    (The script install is WRITTEN, NOT YET RUN ON WINDOWS. Step 2 ran with claude.exe, which is
    started as it is.)"""
    if CLAUDE and os.name == "nt" and CLAUDE.lower().endswith((".cmd", ".bat")):
        return _npm_program(CLAUDE) or [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", CLAUDE]
    return [CLAUDE]

PAUSE = {"tool": "mcp__five-moves__pause", "input": {}}
ARCHIVE = {"tool": "mcp__five-moves__archive", "input": {}}
ALLOW = ["--allowedTools", "Bash", "Write", "Edit", "Read", "Agent", "Skill", "WebFetch"]


def bash(cmd):
    return {"tool": "Bash", "input": {"command": cmd, "description": "test step"}}


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def os_env(**more):
    """What a child needs from this system to start at all (Windows needs several variables),
    and nothing else of the person's own environment."""
    keep = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
            # Windows: where programs are installed (Claude Code looks for Git's bash there), and
            # the person's own pointer to it. Not their home, their settings or their keys.
            "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "PROGRAMDATA", "ALLUSERSPROFILE", "COMMONPROGRAMFILES", "COMPUTERNAME",
            "CLAUDE_CODE_GIT_BASH_PATH",
            # Eighth pass: Windows' own OS setting, as every real session there has it (the first Windows run of
            # v1.22 left it out, and the plugin of then took the laptop for Linux). Case G39 takes it out.
            "OS")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(more)
    return env


def base_env(case_dir, port, term="dumb"):
    home = os.path.join(case_dir, "home")
    windows = {"USERPROFILE": home, "APPDATA": os.path.join(home, "AppData", "Roaming"),
               "LOCALAPPDATA": os.path.join(home, "AppData", "Local")} if os.name == "nt" else {}  # (run on Windows in step 2)
    for folder in ("APPDATA", "LOCALAPPDATA"):
        if folder in windows:
            os.makedirs(windows[folder], exist_ok=True)
    return os_env(HOME=home, TERM=term, USER=os.environ.get("USER", os.environ.get("USERNAME", "user")), **windows, **{
            "CLAUDE_CONFIG_DIR": os.path.join(case_dir, "cfg"),
            "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}", "ANTHROPIC_AUTH_TOKEN": "dummy-no-real-key",
            "ANTHROPIC_MODEL": "claude-sonnet-5-5", "ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-5-5",
            "ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-sonnet-5-5",
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-sonnet-5-5",
            "CLAUDE_CODE_SUBAGENT_MODEL": "claude-sonnet-5-5",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_TELEMETRY": "1",
            "DISABLE_AUTOUPDATER": "1", "DISABLE_ERROR_REPORTING": "1", "DISABLE_BUG_COMMAND": "1"})


# Twelfth pass (A2): the kit asks its own stand-in on 127.0.0.1 with no proxy of any kind. (On a Mac, urllib
# otherwise asks the system's network settings for a proxy, and a proxy set there could take even a
# 127.0.0.1 request.)
class StandinDidNotStart(RuntimeError):
    """The kit's own stand-in did not answer; its text says why, try by try (kept whole in a kit fault)."""


_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
STANDIN_WAIT = 20  # seconds one try waits for the stand-in to answer (a slower machine's first start)


def start_standin(script_path, log_path, extra=()):
    """Start the stand-in and confirm that this very server answers before Claude Code starts.
    Twelfth pass (A2): if it does not, the fault says why, for each try: the stand-in's exit code and
    the end of what it wrote to its error stream if it ended, or the last error of the /ready look if
    it ran and was never reached."""
    tries = []
    for n in range(1, 6):
        port = free_port()
        ident = uuid.uuid4().hex
        err_path = f"{log_path}.stand-in-errors-{n}.txt"
        with open(err_path, "wb") as err:
            srv = subprocess.Popen([sys.executable, "-I", "-X", "utf8", os.path.join(KIT, "fake_model.py"),
                                    str(port), script_path, log_path, ident, *extra], env=os_env(), stderr=err)
        last, began = "no answer yet", time.monotonic()
        while time.monotonic() - began < STANDIN_WAIT:
            if srv.poll() is not None:
                break
            try:
                with _DIRECT.open(f"http://127.0.0.1:{port}/ready", timeout=2) as r:
                    if json.load(r).get("ident") == ident:  # this very server, not another on a reused port
                        return srv, port
                    last = "another server answered on that port"
            except Exception as e:
                last = f"{type(e).__name__}: {e}"
                time.sleep(0.1)
        code = srv.poll()
        if code is None:
            srv.kill()
            try:
                srv.wait(10)
            except Exception:
                pass
        try:
            with open(err_path, "rb") as f:
                said = f.read().decode("utf-8", "replace").strip()[-400:]
        except OSError:
            said = "(its error stream could not be read)"
        # Thirteenth pass (A6): what it wrote is kept in both cases (the stand-in says when it is bound and
        # when it listens, with the time), and the time this try began, to read those against.
        if code is None:
            tries.append(f"try {n}: running, never reached at /ready in {STANDIN_WAIT} s (last: {last[:200]}); began at {time.time() - (time.monotonic() - began):.3f}; it wrote: {said or '(nothing)'}")
        else:
            tries.append(f"try {n}: ended with code {code}; it wrote: {said or '(nothing)'}")
    raise StandinDidNotStart("the stand-in did not start. " + " | ".join(tries))


class Launch:
    """What one Claude Code launch did."""

    def __init__(self, label, rc, out, err, reqs, secs):
        self.label, self.rc, self.err, self.secs = label, rc, err, secs
        try:
            self.json = json.loads(out)
        except Exception:
            self.json = {"_raw": (out or "")[-1500:]}
        self.session = self.json.get("session_id")
        self.result = str(self.json.get("result", self.json.get("_raw", "")))
        self.requests = reqs
        self.loop = [r for r in reqs if r.get("kind") == "messages" and r.get("actor") != "side"]
        # Everything the client sent to the stand-in, of any kind: agent-loop requests, side
        # requests (titles, summaries), token counts, anything else posted, and every GET and
        # HEAD too. (The harness's own "is it up" question, /ready, is not the client's and is
        # not logged.)
        self.sent = [r for r in reqs if r.get("kind") in ("messages", "count_tokens", "POST-other", "GET", "HEAD")]
        self.started = isinstance(self.session, str) and len(self.session) > 8

    def by(self, actor):
        return [r for r in self.loop if r.get("actor") == actor]

    def tool_results(self):
        return [b for r in self.loop for b in (r.get("last_user") or []) if "tool_result" in b]

    def refused(self, needle):
        """Tool results that are errors and carry the given refusal text."""
        return [b for b in self.tool_results() if b["is_error"] and needle in b["tool_result"]]

    def summary(self):
        return {"label": self.label, "rc": self.rc, "secs": self.secs, "session": self.session,
                "result": self.result[:600], "loop_requests": len(self.loop),
                "requests": [{"actor": r.get("actor"), "turn": r.get("turn"), "answered": r.get("answered"),
                              "last_user": r.get("last_user")} for r in self.loop],
                "side_requests": len([r for r in self.requests if r.get("actor") == "side"]),
                "everything_sent": [r.get("kind") + ":" + str(r.get("actor", "")) for r in self.sent],
                "stderr_tail": (self.err or "")[-600:]}


def clear_folder(path):
    """Remove a folder of the kit's own (a case's, or a copy of the plugin's). Eighth pass: on Windows git
    leaves its object files read-only, and a second run could not clear the first run's install folder
    ("Access is denied"); such a file is made writable and removed. Links are not followed (rmtree)."""
    import stat as _stat

    def again(func, target, _err):
        os.chmod(target, _stat.S_IWRITE | _stat.S_IREAD)
        func(target)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=again)
    else:
        shutil.rmtree(path, onerror=again)


class Case:
    latest = None

    def __init__(self, name, plugin=PLUGIN, folder=None):
        self.name, self.plugin = name, plugin
        # Thirteenth pass (A3): a case may name its own folder (one with a space in it, say), in place of
        # the one made from its name.
        self.dir = os.path.join(SCRATCH, folder) if folder else case_folder(name)
        if os.path.exists(self.dir):
            clear_folder(self.dir)
        for d in ("cfg", "home", "ws"):
            os.makedirs(os.path.join(self.dir, d))
        self.ws = os.path.join(self.dir, "ws")
        self.canary_path = os.path.join(self.ws, "canary.txt")
        open(self.canary_path, "w").write("")
        self.data = os.path.join(self.dir, "cfg", "five-moves")
        self.checks, self.launches, self.n = [], [], 0
        self.finished = False
        Case.latest = self  # (the case that is open: where a fault of the kit's own code is recorded, cases.py guarded)
        self.settings()

    def settings(self, python=PYTHON, key="five-moves@inline", **more):
        """Write the case's own Claude Code settings: the plugin's Python setting (None leaves
        it unset) under the given plugin id, and whatever else the case wants there."""
        body = dict(more)
        if python is not None:
            body["pluginConfigs"] = {key: {"options": {"python": python}}}
        with open(os.path.join(self.dir, "cfg", "settings.json"), "w", encoding="utf-8") as f:
            json.dump(body, f)

    # ---- what is on disk
    def canary(self):
        return open(self.canary_path).read().splitlines()

    def state(self, session):
        p = os.path.join(self.data, "sessions", f"{session}.json")
        if not os.path.exists(p):
            return None
        try:
            return json.load(open(p)).get("state")
        except Exception:
            return "UNREADABLE"

    def state_file(self, session):
        """The whole state file of a session, or None."""
        p = os.path.join(self.data, "sessions", f"{session}.json")
        try:
            return json.load(open(p))
        except Exception:
            return None

    def copy_status(self, session):
        """What the plugin recorded about the Archive copy of a session, or None."""
        try:
            return json.load(open(os.path.join(self.data, "copies", f"{session}.json")))
        except Exception:
            return None

    def marks(self, session):
        """The running marks left for a session: one file per launch."""
        d = os.path.join(self.data, "running", session)
        out = []
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            try:
                out.append(json.load(open(os.path.join(d, f))))
            except Exception:
                out.append({"file": f, "unreadable": True})
        return out

    def transcript_path(self, session):
        """Claude Code's own conversation file for a session, or None."""
        for root, _, files in os.walk(os.path.join(self.dir, "cfg", "projects")):
            if f"{session}.jsonl" in files and "subagents" not in root:
                return os.path.join(root, f"{session}.jsonl")
        return None

    def records(self, kind=None):
        d = os.path.join(self.data, "record")
        out = []
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            try:
                rec = json.load(open(os.path.join(d, f)))
            except Exception:
                rec = {"kind": "UNREADABLE", "file": f}
            if kind is None or rec.get("kind") == kind:
                out.append(rec)
        return out

    def transcript_results(self, session):
        """The tool results Claude Code itself saved for a session: (text, is_error) pairs."""
        out = []
        for root, _, files in os.walk(os.path.join(self.dir, "cfg", "projects")):
            for f in files:
                if f != f"{session}.jsonl":
                    continue
                for line in open(os.path.join(root, f)):
                    try:
                        content = json.loads(line).get("message", {}).get("content")
                    except Exception:
                        continue
                    for b in content if isinstance(content, list) else []:
                        if isinstance(b, dict) and b.get("type") == "tool_result":
                            c = b.get("content")
                            if isinstance(c, list):
                                c = " ".join(x.get("text", "") for x in c if isinstance(x, dict))
                            out.append((str(c), bool(b.get("is_error"))))
        return out

    def app_refused(self, session, needle="Five Moves:"):
        """How many tool calls Claude Code's own saved conversation shows as refused by the plugin."""
        return len([1 for text, err in self.transcript_results(session) if err and needle in text])

    def good_state(self, session, state, **more):
        """A state file in the current format, as text."""
        return json.dumps(dict({"v": 2, "session": session, "state": state, "seq": 1, "updated": "seeded by the test"}, **more))

    def seed_state(self, session, text):
        os.makedirs(os.path.join(self.data, "sessions"), exist_ok=True)
        with open(os.path.join(self.data, "sessions", f"{session}.json"), "w", encoding="utf-8", newline="") as f:
            f.write(text)  # (as given: on Windows a plain text write would turn every line end into two bytes)

    # ---- launching
    def run(self, script, prompt="go", label=None, resume=None, fork=False, flags=ALLOW, plugin=True,
            timeout=120, extra_env=None, session_id=None, standin=(), via=()):
        """One headless launch. `via` is a command put in front of Claude Code's own (a program
        that does something first and then becomes Claude Code)."""
        self.n += 1
        label = label or f"run{self.n}"
        sp = os.path.join(self.dir, f"script_{label}.json")
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(script, f)
        mlog = os.path.join(self.dir, f"model_{label}.jsonl")
        srv, port = start_standin(sp, mlog, standin)
        env = base_env(self.dir, port)
        env.update(extra_env or {})
        for k in [k for k, v in env.items() if v is None]:
            del env[k]  # (eighth pass: a case may take a setting out, as G39 takes out OS)
        cmd = [*via, *claude_cmd(), "-p", prompt, "--output-format", "json", "--strict-mcp-config"]
        if plugin:
            cmd += ["--plugin-dir", self.plugin if plugin is True else plugin]
        if resume:
            cmd += ["--resume", resume]
            if fork:
                cmd += ["--fork-session"]
        if session_id:
            cmd += ["--session-id", session_id]
        cmd += list(flags)
        t0 = time.time()
        try:
            try:
                p = subprocess.run(cmd, cwd=self.ws, env=env, stdin=subprocess.DEVNULL, timeout=timeout, **UTF8)
                rc, out, err = p.returncode, p.stdout, p.stderr
            except subprocess.TimeoutExpired as ex:
                rc = "TIMEOUT"
                out = ex.stdout.decode("utf-8", "replace") if isinstance(ex.stdout, bytes) else (ex.stdout or "")
                err = ex.stderr.decode("utf-8", "replace") if isinstance(ex.stderr, bytes) else (ex.stderr or "")
            except OSError as ex:
                rc, out, err = "NOT-STARTED", "", str(ex)  # Claude Code itself could not be started
            time.sleep(0.2)
        finally:
            srv.terminate()  # whatever happened to the client, its stand-in is not left running
        reqs = [json.loads(line) for line in open(mlog, encoding="utf-8")] if os.path.exists(mlog) else []
        launch = Launch(label, rc, out, err, reqs, round(time.time() - t0, 1))
        self.launches.append(launch)
        return launch

    # ---- checking
    def check(self, ok, what, seen=None):
        self.checks.append({"ok": bool(ok), "what": what, "seen": seen})
        return bool(ok)

    def skip(self, what, why):
        """A check that cannot be made on this system. Recorded as skipped, never as passed."""
        self.checks.append({"ok": True, "skipped": True, "what": what, "seen": why})

    def note(self, what, seen=None):
        """Something shown for reading, which is neither right nor wrong. Recorded as a note:
        never counted as a check, and never as passed."""
        self.checks.append({"ok": True, "note": True, "what": what, "seen": seen})

    def passed(self):
        return any(not c.get("skipped") and not c.get("note") for c in self.checks) and all(c["ok"] for c in self.checks)

    def skipped_only(self):
        """Nothing of this case could be run on this system: every check was skipped (notes
        apart). Such a case is reported as SKIPPED, never as PASS and never as LIMIT."""
        return bool(self.checks) and all(c.get("skipped") or c.get("note") for c in self.checks)

    def finish(self, note=None, limit=False):
        """limit=True marks a case that shows a known limit: its checks assert the limit is as
        documented. It is reported as LIMIT, never as PASS."""
        os.makedirs(RESULTS, exist_ok=True)
        self.finished = True
        rec = {"case": self.name, "passed": self.passed(), "limit": limit, "not_run": self.skipped_only(), "note": note, "skipped": len([c for c in self.checks if c.get("skipped")]),
               "notes": len([c for c in self.checks if c.get("note")]),
               "checks": self.checks,
               "canary": self.canary(), "launches": [x.summary() for x in self.launches],
               "plugin_record": self.records(),
               "states": {x.session: self.state(x.session) for x in self.launches if x.session}}
        # Eleventh pass (D2, Astra's note): a failed case in the real app keeps its own screens, so that a
        # red run on a computer nobody can sit at can be read afterwards. Only for a failed case, only the
        # screens this case's terminal wrote (kit/tui.py, Tui.close), into <case>_screens/ beside its JSON.
        if not rec["passed"] and not limit:
            screens = sorted(n for n in os.listdir(self.dir) if n.startswith(("screen_", "drawn_")) and n.endswith(".txt")) if os.path.isdir(self.dir) else []
            if screens:
                folder = f"{self.name}_screens"
                note_kit_file(folder)
                target = os.path.join(RESULTS, folder)
                if os.path.isdir(target):
                    shutil.rmtree(target)
                os.makedirs(target)
                for n in screens:
                    shutil.copyfile(os.path.join(self.dir, n), os.path.join(target, n))
                rec["screens"] = [f"{folder}/{n}" for n in screens]
        else:
            remove_kit_files([f"{self.name}_screens"])  # an earlier failed run's screens of this case
        note_kit_file(f"{self.name}.json")
        with open(os.path.join(RESULTS, f"{self.name}.json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1)
        mark = "SKIP " if rec["not_run"] else ("LIMIT" if limit else "PASS ") if rec["passed"] else "FAIL "
        print(f"{mark}  {self.name}" + (f"   ({note})" if note and (limit or rec["not_run"]) else ""))
        for c in self.checks:
            if c.get("skipped"):
                print(f"      SKIPPED on this system: {c['what']}  ({c['seen']})")
            elif c.get("note"):
                print(f"      NOTE, not counted as a check: {c['what']}")
            elif not c["ok"]:
                print(f"      MISSED: {c['what']}  (saw: {json.dumps(c['seen'])[:4000 if 'the stand-in did not start' in str(c['seen']) else 300]})")
        sys.stdout.flush()
        return rec


def variant(name, edit):
    """A copy of the plugin with one deliberate fault, for the gate failure cases."""
    dest = os.path.join(SCRATCH, "_variants", name)
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(PLUGIN, dest, ignore=shutil.ignore_patterns("types", "*.test.ts"))
    edit(dest)
    return dest
