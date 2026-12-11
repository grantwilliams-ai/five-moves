#!/usr/bin/env python3
"""Group D of the kit (v1.24, second pass): Five Moves in the mode the Claude desktop app runs Claude Code in.

The desktop app starts Claude Code with no terminal: its messages go in, and everything Claude Code says comes out, as
lines of JSON (stream-json in and out), with these flags (as seen in the app's own launch, 2026-12-08):
  --output-format stream-json --input-format stream-json --verbose --permission-prompt-tool=stdio
  --setting-sources=user,project,local --permission-mode=default --include-partial-messages
  --replay-user-messages --await-initialize
and writes first the initialize request, then one {"type": "user", ...} line per message. A message the person typed
in the app carries the app's stamp ("origin": {"kind": "human"}, "client_platform": "desktop_app"), which Claude Code
hands the plugin as the origin "composer"; a line without it is "sdk". This file plays the app's part: the
kit's stand-in is the model, every launch has its own empty home and config folder (as every case of the kit), and the
runner answers Claude Code's own permission questions with "allow", as a person clicking Allow would.

Built from the spike's runner (apprun.py, 2026-12-08). cases.py runs this group as "D" (python3 -I cases.py D).

What a case here can see: every line Claude Code wrote (the plugin's own lines, "ui_log"; Claude Code's box for a
dropped prompt, "informational"; a command's answer, a "<synthetic>" assistant message; each "result"), the plugin's
state and record files, and every request the stand-in received, with how often chosen words were in it (its
"_needles"). It cannot see how the desktop app draws any of it.
"""
import json, os, re, shlex, subprocess, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shutil
from harness import ARCHIVE, PAUSE, PLUGIN, SCRATCH, UTF8, Case, base_env, claude_cmd, os_env, start_standin

APP_FLAGS = ["--output-format", "stream-json", "--input-format", "stream-json", "--verbose", "--permission-prompt-tool=stdio",
             "--setting-sources=user,project,local", "--permission-mode=default", "--include-partial-messages",
             "--replay-user-messages", "--await-initialize"]
VERSION = json.load(open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8"))["version"]
# What the plugin's words must not hold where there is no terminal (D5).
TERMINAL_WORDS = re.compile(r"Ctrl\+U|/exit|/clear|at the terminal|in the terminal")
ANSWERED = "Five Moves answered /%s. Nothing was sent to the agent."
DROPPED = "Prompt dropped by a hook: "
# Words of the plugin's answers that must never reach the model (counted by the stand-in in every request).
NEEDLES = ["Record folder:", "Session id:", "Five Moves report", "Five Moves answered", "release refused", "this session is PAUSED",
           "this session is ACTIVE", "this session is ARCHIVED", "nothing to release", "The agent in this session can pause or archive it",
           "paused, so your message was not sent", "Asked your computer to open", "You ended the Pause", "You reopened this session"]


def message(text, stamped=True):
    """One message as the app writes it. stamped: with the app's stamp, as the person's message in the app."""
    m = {"type": "user", "message": {"role": "user", "content": text}, "parent_tool_use_id": None, "session_id": ""}
    if stamped:
        m.update({"origin": {"kind": "human"}, "client_platform": "desktop_app"})
    return m


LIVE = []  # every App a case started and has not closed (E11: closed and waited for after the case, whatever happened)


class App:
    """One Claude Code in the app's mode, with the kit's stand-in as the model."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def __init__(self, case, script, label, resume=None, env=None, plugin=None, needles=NEEDLES):
        self.case, self.label, self.closed = case, label, False
        LIVE.append(self)
        script = dict(script)
        script["_needles"] = list(needles)
        sp = os.path.join(case.dir, f"script_{label}.json")
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(script, f)
        self.mlog = os.path.join(case.dir, f"model_{label}.jsonl")
        self.srv, port = start_standin(sp, self.mlog)
        env_ = base_env(case.dir, port)
        env_["CLAUDE_CODE_ENTRYPOINT"] = "claude-desktop"  # as the app's own launch (its rows then say so)
        env_.update(env or {})
        cmd = [*claude_cmd(), *APP_FLAGS, "--plugin-dir", plugin or case.plugin]
        if resume:
            cmd += ["--resume", resume]
        self.out = open(os.path.join(case.dir, f"stdout_{label}.jsonl"), "w", encoding="utf-8")
        self.err = open(os.path.join(case.dir, f"stderr_{label}.txt"), "w", encoding="utf-8")
        self.proc = subprocess.Popen(cmd, cwd=case.ws, env=env_, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err,
                                     text=True, encoding="utf-8", errors="replace", bufsize=1)
        self.lines, self.results, self.lock = [], 0, threading.Lock()
        self.init_commands = None  # the commands Claude Code names in its answer to the initialize request (F6)
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        self._send({"type": "control_request", "request_id": "init-1", "request": {"subtype": "initialize"}})

    def _send(self, obj):
        try:
            self.proc.stdin.write(json.dumps(obj) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError, ValueError):
            pass

    def _read(self):
        for line in self.proc.stdout:
            self.out.write(line)
            self.out.flush()
            try:
                o = json.loads(line)
            except Exception:
                continue
            with self.lock:
                self.lines.append(o)
                if o.get("type") == "result":
                    self.results += 1
                r = o.get("response") if o.get("type") == "control_response" else None
                if isinstance(r, dict) and r.get("request_id") == "init-1" and isinstance(r.get("response"), dict):
                    self.init_commands = [x.get("name") for x in r["response"].get("commands") or [] if isinstance(x, dict)]
            # Claude Code's own question before a tool runs: allowed, as a person clicking Allow in the app.
            if o.get("type") == "control_request" and (o.get("request") or {}).get("subtype") == "can_use_tool":
                r = o["request"]
                self._send({"type": "control_response", "response": {"subtype": "success", "request_id": o.get("request_id"),
                                                                     "response": {"behavior": "allow", "updatedInput": r.get("input", {})}}})

    def send(self, text, stamped=True, wait=25):
        """Writes one message and waits for Claude Code's result for it. Returns the lines written meanwhile."""
        with self.lock:
            start, n = len(self.lines), self.results
        self._send(message(text, stamped) if isinstance(text, str) else text)
        until = time.monotonic() + wait
        while time.monotonic() < until and self.proc.poll() is None:
            with self.lock:
                if self.results > n:
                    break
            time.sleep(0.1)
        time.sleep(0.8)  # what Claude Code writes just after its result (a line of the plugin's, a status)
        with self.lock:
            return list(self.lines[start:])

    def wait_for(self, test, secs):
        until = time.monotonic() + secs
        while time.monotonic() < until:
            if test():
                return True
            time.sleep(0.2)
        return test()

    def commands_ready(self, names=("fm-release", "fm-status", "fm-report", "fm-open", "fm-help")):
        """Whether Claude Code has said, in its answer to the initialize request, that it has each of the plugin's
        commands (then a bare command is run as the command; F6)."""
        with self.lock:
            return self.init_commands is not None and all(n in self.init_commands for n in names)

    def since(self, at):
        with self.lock:
            return list(self.lines[at:])

    def mark(self):
        with self.lock:
            return len(self.lines)

    def session(self):
        with self.lock:
            for o in self.lines:
                if isinstance(o.get("session_id"), str) and len(o["session_id"]) > 8:
                    return o["session_id"]
        return None

    def requests(self):
        """The stand-in's agent-loop requests (title and summary requests left out), each with its needle counts."""
        try:
            reqs = [json.loads(l) for l in open(self.mlog, encoding="utf-8")]
        except OSError:
            return []
        return [r for r in reqs if r.get("kind") == "messages" and r.get("actor") != "side"]

    def everything_sent(self):
        try:
            return [json.loads(l) for l in open(self.mlog, encoding="utf-8")]
        except OSError:
            return []

    @staticmethod
    def _end(p, ask_first=None):
        """Ends one process this App started and waits for it: asked first (its input closed), then stopped."""
        if p is None:
            return
        if ask_first is not None:
            try:
                ask_first()
            except Exception:
                pass
            try:
                p.wait(30)
                return
            except subprocess.TimeoutExpired:
                pass
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(10)

    def close(self):
        """Closes and waits for every process this App started (Claude Code, then the stand-in), by their own objects;
        also for an App whose start failed half way (E11). F6: the two are closed independently: a failure closing
        Claude Code still closes the stand-in, and the App leaves the list of open ones only after both."""
        if self.closed:
            return
        self.closed = True
        proc, srv = getattr(self, "proc", None), getattr(self, "srv", None)
        try:
            self._end(proc, (lambda: proc.stdin.close()) if proc is not None else None)
        finally:
            try:
                self._end(srv)
            finally:
                try:
                    if getattr(self, "reader", None) is not None:
                        self.reader.join(5)
                    for f in (getattr(self, "out", None), getattr(self, "err", None)):
                        if f is not None:
                            f.close()
                finally:
                    if self in LIVE:
                        LIVE.remove(self)


def close_all():
    """After each case, whatever happened in it: every App it left open is closed and waited for (E11); a failure
    closing one does not leave the others (F6). The first such failure is raised after all were tried."""
    first = None
    for app in list(reversed(LIVE)):
        try:
            app.close()
        except Exception as err:
            first = first or err
    if first is not None:
        raise first


# What a case reads in the lines.
def logs(lines):
    return [o.get("text", "") for o in lines if o.get("type") == "system" and o.get("subtype") == "ui_log" and o.get("plugin") == "five-moves"]


def boxes(lines):
    return [o.get("content", "") for o in lines if o.get("type") == "system" and o.get("subtype") == "informational"]


def answers(lines):
    """A command's answer as Claude Code shows it (a "<synthetic>" assistant message)."""
    out = []
    for o in lines:
        m = o.get("message") if o.get("type") == "assistant" else None
        if isinstance(m, dict) and m.get("model") == "<synthetic>":
            out.append(" ".join(b.get("text", "") for b in m.get("content") or [] if isinstance(b, dict)))
    return out


def shown_text(lines):
    """Every word the plugin and Claude Code put before the person in these lines."""
    return "\n".join(logs(lines) + boxes(lines) + answers(lines) + [str(o.get("text")) for o in lines if o.get("type") == "system" and o.get("subtype") == "ui_status" and o.get("text")])


def needles_in(reqs):
    out = {}
    for r in reqs:
        for k, v in (r.get("has") or {}).items():
            out[k] = out.get(k, 0) + v
    return {k: v for k, v in out.items() if v}


def as_text(name):
    """A command typed so that Claude Code does not run it as a command (a space before it): the plugin's own grammar
    takes it whole, as it takes the app's first message."""
    return " /" + name


EXPECT = {
    "fm-status": "this session is ACTIVE.",
    "fm-status details": "Details. Five Moves %s" % VERSION,
    "fm-help": "Five Moves %s. The agent in this session can pause or archive it." % VERSION,
    "fm-report": "Five Moves report (format 1)",
    "fm-release": "nothing to release. This session is ACTIVE.",
    "fm-open": "No conversation is saved yet, so nothing was opened.",
}
# The plugin's terminal phrases (fm.py's NO_TERMINAL_WORDS, the same as register.ts's): where there is no terminal, none
# of them may be in anything the plugin says, the tool descriptions and receipts the model reads included (E10).
_FM = open(os.path.join(PLUGIN, "hooks", "fm.py"), encoding="utf-8").read()
PHRASES = [a for a, _ in re.findall(r'^    \("((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)"\),$', _FM.split("\nNO_TERMINAL_WORDS = [", 1)[1].split("\n]\n", 1)[0], re.M)]
FIRST_START = "Five Moves needs one start in a terminal first: there it finds Python 3 and saves it as its setting, which it cannot do here. Until then Claude Code refuses every prompt. Open a terminal, type claude, then type /fm-status. When it says ACTIVE, type /exit in that terminal. Then send your message here again."


# F6: a distinctive piece of each text the model reads that the phrase scan is about: shown to be in the requests first,
# so that a scan that finds no phrase is a scan of something that is there.
DESCRIPTIONS = ["Five Moves: Pause. Stop for now and keep the state.", "Five Moves: Archive. End this running instance and keep its whole record."]
PAUSE_RECEIPT = "Paused. Claude Code now holds this session"
ARCHIVE_RECEIPT = "Archived. Claude Code now holds this session"


def count_in(texts, words):
    """How often words is in the texts, counted in the text (two in one line are two; E10)."""
    return sum(t.count(words) for t in texts)


def plugin_copy(name, base, edits):
    """A throwaway copy of the plugin (of base) with deliberate edits to register.ts, each found exactly once; a kit
    fixture, never a switch in the shipped plugin."""
    dest = os.path.join(SCRATCH, "_variants", name)
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(base, dest, ignore=shutil.ignore_patterns("types", "*.test.ts"))
    f = os.path.join(dest, "hooks", "register.ts")
    src = open(f, encoding="utf-8").read()
    for old, new in edits:
        assert src.count(old) == 1, (name, old[:60], src.count(old))
        src = src.replace(old, new)
    open(f, "w", encoding="utf-8").write(src)
    return dest


REGISTER_HEAD = "async function registerCommands($: Engine): Promise<void> {\n  commandsTried = await $.clock.now().catch(() => 0)\n"
NO_COMMANDS = (REGISTER_HEAD, REGISTER_HEAD + "  if (commandsTried >= 0) return // kit fixture: Claude Code makes none of the commands\n")
NO_RELEASE = ("      await $.command.register({ name: CMD_RELEASE,", "      if (commandsTried >= 0) throw new Error('kit fixture: the release command is not made')\n      await $.command.register({ name: CMD_RELEASE,")
NO_LINE = ("    else $.ui.log(a.text)\n  } catch {", "    else throw new Error('kit fixture: the line cannot be shown')\n  } catch {")


def group_D(done, opener_plugin, guarded, helper_alone=None):
    """Runs every case of group D, each guarded by itself (a fault of the kit's own code in one case leaves the others
    to run), and after each, closes and waits for every process it left (E11). done, guarded: the kit's own
    (cases.py); opener_plugin: cases.py's _opener_plugin; helper_alone: the set of cases that start no Claude Code."""
    if helper_alone is not None:
        helper_alone.add("D9_the_helper_takes_the_same_typed_commands_as_the_main_part")
    plugin, _ = opener_plugin("d_stand_in_opener")  # proved in place, or None: then no /fm-open is sent in this group
    cases = (case_each_command, case_answers_stay_out, case_held, lambda d: case_archive_and_open(d, plugin), case_notice, case_resume,
             lambda d: case_first_start(d, plugin), case_second_process, case_helper_grammar, case_bare_first, lambda d: case_not_made(d, plugin),
             case_release_not_made, case_line_not_shown, case_after_release, case_after_reopen, case_drop_line, case_set_meanwhile, case_fault_stop_clears)

    def one(case):
        try:
            case(done)
        finally:
            close_all()
    for case in cases:
        guarded(lambda case=case: one(case))


def case_each_command(done):
    # D7: each command as a command and as typed text, as the first message and later (D1, D2, D3, D8). F6: a bare command
    # as the first message is required to be run as the command only once Claude Code has said it has the plugin's
    # commands (its answer to the initialize request); where it has not said so, either route is right there (as D10),
    # and the case says which it saw. Later, the commands are always made by then, and the command route is required.
    # G7 (fifth pass): the route an answer came by is told by the answer itself (where its words are: Claude Code's
    # command answer, or the plugin's own line) and by the text-route record, never by any log line; where the first
    # report came by text, a bare report is sent once the commands are there, so the command route is really taken
    # before a report is required to name both.
    c = Case("D1_app_mode_each_command_as_a_command_and_as_typed_text_first_and_later")
    for name in ("fm-status", "fm-status details", "fm-help", "fm-report", "fm-release", "fm-open"):
        cmd = name.split()[0]
        for first in ("command", "text"):
            label = re.sub(r"[^a-z]+", "_", f"{name}_{first}_first")
            three = None
            third_ready = None
            with App(c, {"main": []}, label) as app:
                ready = app.wait_for(app.commands_ready, 15) if first == "command" else None
                one = app.send("/" + name if first == "command" else as_text(name))
                # H6 (sixth pass): before a bare command that must come as a command, the commands are waited for
                later_ready = app.wait_for(app.commands_ready, 15) if first == "text" else None
                two = app.send(as_text(name) if first == "command" else "/" + name)
                by_text = lambda lines: count_in(logs(lines), EXPECT[name]) == 1 and not count_in(answers(lines), EXPECT[name])
                by_command = lambda lines: count_in(answers(lines), EXPECT[name]) == 1 and not count_in(logs(lines), EXPECT[name])
                route_one = "text" if first == "text" else "command" if by_command(one) else "text" if by_text(one) else "none"
                if name == "fm-report" and route_one != "command" and first == "command":
                    third_ready = app.wait_for(app.commands_ready, 15)  # J8 (seventh pass): captured and checked
                    three = app.send("/" + name)
            if three is not None:
                c.check(bool(third_ready), f"/{name}, {first} first: Claude Code said it has the plugin's commands before the third, bare send", app.init_commands)
            if first == "text":
                c.check(bool(later_ready), f"/{name}, text first: Claude Code said it has the plugin's commands before the bare send", app.init_commands)
            if first == "command" and not ready:
                c.note(f"/{name} as the first message: Claude Code had not said it has the plugin's commands before it (initialize answer: {app.init_commands}), so either route is right there", None)
            text_routes = 0
            for how, lines in ((first, one), ("text" if first == "command" else "command", two)) + ((("command", three),) if three is not None else ()):
                when = "as the first message" if lines is one else "later"
                every = answers(lines) + logs(lines) + boxes(lines)
                if how == "command" and lines is one and not ready:
                    got = {"text": "typed text", "command": "a command"}.get(route_one, "none")
                    text_routes += route_one == "text"
                    c.check(route_one != "none" and count_in(every, EXPECT[name]) == 1 and (boxes(lines) == [DROPPED + ANSWERED % cmd] if route_one == "text" else not boxes(lines)),
                            f"/{name} {when}, bare, before Claude Code said it has the commands: one answer, by either route (here {got}), its box included in the count", [every[-2:], boxes(lines)])
                elif how == "command":
                    c.check(by_command(lines) and not boxes(lines) and count_in(every, EXPECT[name]) == 1,
                            f"/{name} {when}, as a command{' (Claude Code had said it has the commands)' if lines is one else ''}: answered once, as a command, and no hook box", [answers(lines)[-1:], boxes(lines), logs(lines)[-1:]])
                else:
                    text_routes += 1
                    c.check(by_text(lines) and boxes(lines) == [DROPPED + ANSWERED % cmd] and not answers(lines) and count_in(every, EXPECT[name]) == 1,
                            f"/{name} {when}, as typed text: the plugin's own line holds the answer, once, and Claude Code's box says only \"{ANSWERED % cmd}\"",
                            [logs(lines)[-2:], boxes(lines), answers(lines)])
            texts = [r for r in c.records("command-as-text") if r.get("session") == app.session()]
            want = 0 if cmd == "fm-help" else text_routes  # tenth pass T3: /fm-help answered as text records nothing
            c.check(len(texts) == want and all(t.get("command") == cmd for t in texts), f"/{name}, {first} first: the record names each one answered as text ({want})", texts)
            c.check(len(app.requests()) == 0, f"/{name}, {first} first: no request reached the model", len(app.requests()))
            if name == "fm-report":
                # E10: the reports, one after the other: the first names the route it came by, a later one both, once
                # both were really taken (G7: the routes from the answers and the record above).
                report_in = lambda lines: [t for t in (logs(lines) + answers(lines)) if "Five Moves report" in t]
                ONLY = {"text": "Commands answered since Five Moves last loaded: as typed text (", "command": "Commands answered since Five Moves last loaded: as commands."}
                BOTH = "Commands answered since Five Moves last loaded: as commands, and as typed text."
                firsts, seconds = report_in(one), report_in(two)
                c.check(len(firsts) == 1 and "Where it runs: no terminal" in firsts[0] and route_one in ONLY and ONLY[route_one] in firsts[0],
                        f"D8, {first} first: the first /fm-report names no terminal and only the route it came by ({route_one})", firsts)
                if three is None:
                    c.check(len(seconds) == 1 and BOTH in seconds[0], f"D8, {first} first: the second /fm-report, by the other route, names both routes", seconds)
                else:
                    thirds = report_in(three)
                    c.check(len(seconds) == 1 and ONLY["text"] in seconds[0], f"D8, {first} first: the second /fm-report, by text again, names typed text only", seconds)
                    c.check(len(thirds) == 1 and by_command(three) and BOTH in thirds[0],
                            f"D8, {first} first: a bare /fm-report once the commands were there came as a command and names both routes", thirds)
    done(c)


def case_answers_stay_out(done):
    # D3, E8: no answer, report or private value reaches the model, in that request or a later one, after a close and a
    # resume, and for a command sent while a turn runs. Each answer was really shown; each request is matched to its
    # ordinary prompt; the stand-in searches the decoded strings of every request, token counts included.
    c = Case("D2_app_mode_no_answer_report_or_path_reaches_the_model")
    private = os.path.join(c.dir, "cfg", "five-moves")  # the plugin's own folder: named by /fm-status details, never sent
    needles = NEEDLES + [private, "Where it runs:", "Commands answered since"]
    prompts = ["ordinary-one-q7", "ordinary-two-q7", "ordinary-three-q7", "ordinary-four-q7"]
    slow = {"tool": "Bash", "input": {"command": "sleep 5; echo slow-done >> canary.txt", "description": "slow step"}}
    script = {"main": [[{"text": "reply one"}], [{"text": "reply two"}], [slow], [{"text": "reply four"}]]}
    shown = []
    with App(c, script, "out", needles=needles + prompts) as app:
        want = [(as_text("fm-status details"), "logs", "Record folder: " + private), ("/fm-status details", "answers", "Record folder: " + private),
                (as_text("fm-report"), "logs", "Five Moves report (format 1)"), ("/fm-report", "answers", "Five Moves report (format 1)"),
                (as_text("fm-help"), "logs", EXPECT["fm-help"])]
        for text, where, expect in want:
            lines = app.send(text)
            shown += lines
            got = logs(lines) if where == "logs" else answers(lines)
            c.check(count_in(got, expect) == 1, f"{text.strip()} ({'typed text' if where == 'logs' else 'a command'}): its answer was shown, once", got[-1:])
        shown += app.send(prompts[0])
        lines = app.send("/fm-help")
        shown += lines
        c.check(count_in(answers(lines), EXPECT["fm-help"]) == 1, "/fm-help as a command: its answer was shown, once", answers(lines)[-1:])
        shown += app.send(prompts[1])
        # a command sent while a turn runs (the turn's tool takes 5 seconds). F6: it is sent only once the turn is shown
        # to have started (the stand-in has the turn's request, which newly brings the third prompt, and has
        # answered it with the slow step) and while the step has not finished (its line is not in the canary yet).
        at = app.mark()
        app._send(message(prompts[2]))
        started = app.wait_for(lambda: any((r.get("new_user_has") or {}).get(prompts[2]) and r.get("answered_ids") for r in app.requests()), 20)
        unfinished = "slow-done" not in c.canary()
        app._send(message(as_text("fm-status details")))
        c.check(started and unfinished, "the slow turn had started (its request was at the stand-in and its step given) and not finished when the command was sent", [started, unfinished])
        app.wait_for(lambda: "slow-done" in c.canary() and sum(1 for o in app.since(at) if o.get("type") == "result") >= 2, 40)
        time.sleep(1.0)
        during = app.since(at)
        shown += during
        c.check(count_in(logs(during), "Record folder: " + private) == 1, "/fm-status details typed while a turn ran: its answer was shown, once", logs(during)[-2:])
        sid = app.session()
    with App(c, {"main": [[{"text": "reply four"}]]}, "resumed", resume=sid, needles=needles + prompts) as again:
        shown += again.send(prompts[3])
        resumed = again.session()
    c.check(bool(sid) and resumed == sid, "the second process resumed the same session (its id)", [sid, resumed])
    reqs = app.requests() + again.requests()
    users = [r.get("last_user") for r in reqs]
    c.check(len(reqs) == 5, "the four ordinary messages reached the model (the third twice: its turn and the tool's result), and nothing else", users)
    # F6: each request is matched by what it newly brings, as the stand-in received it (the user messages after the
    # model's last answer; not the shortened copy, nor
    # by history): the one ordinary prompt in it, or, for the third prompt's second request, the result of the very tool
    # call the stand-in gave that turn (by its tool-use id).
    slow_ids = [i for r in reqs for i in (r.get("answered_ids") or []) if (r.get("new_user_has") or {}).get(prompts[2])]
    matched = []
    for r in reqs:
        own = [p for p in prompts if (r.get("new_user_has") or {}).get(p)]
        ids = r.get("last_result_ids") or []
        matched.append(own[0] if len(own) == 1 and not ids else ("result of " + prompts[2]) if ids and not own and set(ids) <= set(slow_ids) else None)
    c.check(matched == [prompts[0], prompts[1], prompts[2], "result of " + prompts[2], prompts[3]], "each request is matched to its ordinary prompt (in the person's own text blocks), in order, and to nothing else", [[r.get("new_user_has"), r.get("last_result_ids")] for r in reqs])
    # F6: the ordinary prompts are left out of all three privacy searches (a request may hold them rightly).
    hits = lambda rs: {k: v for k, v in needles_in(rs).items() if k not in prompts}
    leaked = hits(reqs)
    c.check(not leaked, "no word of the answers, of the report, nor the plugin's own folder (decoded strings), is in any request to the model, after the resume too", leaked)
    counts = [r for r in app.everything_sent() + again.everything_sent() if r.get("kind") == "count_tokens"]
    if counts:
        c.check(not hits(counts), f"nor in any of the {len(counts)} token-count requests", hits(counts))
    else:
        c.note("no token-count request was seen: that part says nothing here", None)
    sides = [r for r in app.everything_sent() + again.everything_sent() if r.get("kind") == "messages" and r.get("actor") == "side"]
    if sides:
        c.check(not hits(sides), f"nor in any of the {len(sides)} side requests (a title)", hits(sides))
    else:
        c.note("no side request (a title) was seen: that part says nothing here", None)
    c.check(not TERMINAL_WORDS.search(shown_text(shown)), "D5: nothing shown names a terminal's key or act", TERMINAL_WORDS.findall(shown_text(shown)))
    done(c)


def case_held(done):
    # A held session: an ordinary message dropped, status, a release refused for an unstamped message and for text after it,
    # accepted for the person's message, and a new message works after; by both routes.
    c = Case("D3_app_mode_a_held_session_status_and_release_by_both_routes")
    script = {"main": [[{"text": "I will pause."}, {"tool": PAUSE["tool"], "input": {"note": "stand-in pause"}}], [{"text": "after release reply"}]]}
    with App(c, script, "held", needles=NEEDLES + ["ended the Pause the agent had chosen"] + PHRASES + DESCRIPTIONS + [PAUSE_RECEIPT]) as app:
        every = app.send("please work")  # the Pause turn too (E10)
        sid = app.session()
        c.check(sid and c.state(sid) == "PAUSED", "the stand-in paused the session", sid and c.state(sid))
        lines = app.send("hello while held")
        every += lines
        c.check(boxes(lines) == [DROPPED + "Five Moves: paused, so your message was not sent. Copy it first if you want to keep it, then clear the message box and type /fm-release."],
                "an ordinary message is dropped, in words with no terminal key (D5)", boxes(lines))
        for text, how in (("/fm-status", "command"), (as_text("fm-status"), "text")):
            lines = app.send(text)
            every += lines
            said = answers(lines) if how == "command" else logs(lines)
            c.check(count_in(said, "this session is PAUSED") == 1, f"/fm-status as {how}: PAUSED, once", said[-1:])
        for text, how in (("/fm-release", "command"), (as_text("fm-release"), "text")):
            lines = app.send(text, stamped=False)
            every += lines
            said = answers(lines) if how == "command" else logs(lines)
            c.check(count_in(said, 'this one arrived as "sdk". Nothing changed; this session is PAUSED.') == 1 and c.state(sid) == "PAUSED",
                    f"/fm-release as {how}, with no stamp (a program's line, \"sdk\"): refused", [said[-1:], c.state(sid)])
        lines = app.send("/fm-release now")
        every += lines
        c.check(count_in(answers(lines), "/fm-release takes nothing after it") == 1 and c.state(sid) == "PAUSED", "/fm-release now as a command: refused", [answers(lines), c.state(sid)])
        lines = app.send(as_text("fm-release now"))
        every += lines
        c.check(boxes(lines) and boxes(lines)[0].startswith(DROPPED + "Five Moves: paused, so your message was not sent.") and c.state(sid) == "PAUSED",
                "/fm-release now as text: no command, an ordinary message, dropped", [boxes(lines), c.state(sid)])
        c.check(len(app.requests()) == 1, "while held, nothing reached the model", len(app.requests()))
        lines = app.send(as_text("fm-release"))
        every += lines
        rel = [r for r in c.records("release") if r.get("session") == sid]
        c.check(count_in(logs(lines), "You ended the Pause the agent had chosen") == 1 and boxes(lines) == [DROPPED + ANSWERED % "fm-release"] and c.state(sid) == "ACTIVE",
                "/fm-release as the person's typed text: released, said once", [logs(lines), boxes(lines), c.state(sid)])
        c.check(len(rel) == 1 and rel[0].get("origin") == "composer", "the release is on record, from the person's message box (composer)", rel)
        lines = app.send("hello after")
        reqs = app.requests()
        c.check(len(reqs) == 2 and any("after release reply" in str(o.get("result")) for o in lines if o.get("type") == "result"), "a new message works after the release", len(reqs))
        got = needles_in(reqs[-1:])
        c.check(got.get("ended the Pause the agent had chosen") == 1 and not {k: v for k, v in got.items() if k in NEEDLES}, "the agent reads the release line, and nothing of the person's answers", got)
        # E10: the tool descriptions and the receipts the model reads, in every request, hold none of the terminal phrases.
        # F6: each is first shown to be there (a distinctive piece of it), then scanned.
        there = needles_in(reqs)
        c.check(all(there.get(d) for d in DESCRIPTIONS) and there.get(PAUSE_RECEIPT), "the two move descriptions and the Pause receipt are in the requests the model read", {k: there.get(k) for k in DESCRIPTIONS + [PAUSE_RECEIPT]})
        phr = {k: v for k, v in there.items() if k in PHRASES}
        c.check(not phr, "D5: the tool descriptions and the Pause receipt the model read hold no terminal phrase", phr)
    c.check(not TERMINAL_WORDS.search(shown_text(every)), "D5: nothing shown names a terminal's key or act, the Pause turn included", TERMINAL_WORDS.findall(shown_text(every)))
    # The same release as a command.
    with App(c, {"main": [[PAUSE], [{"text": "after"}]]}, "held2") as app:
        app.send("please pause")
        sid2 = app.session()
        lines = app.send("/fm-release")
        c.check(count_in(answers(lines), "You ended the Pause") == 1 and c.state(sid2) == "ACTIVE", "/fm-release as the person's command: released", [answers(lines), c.state(sid2)])
        app.send("go on")
        c.check(len(app.requests()) == 2, "and a new message works after", len(app.requests()))
    done(c)


def case_archive_and_open(done, plugin):
    # Archive, and /fm-open with the kit's stand-in opener, by both routes. E10: every /fm-open of this case is sent only
    # with the stand-in opener proved in place; the page handed over is compared exactly.
    c = Case("D4_app_mode_archive_and_fm_open_with_the_stand_in_opener", plugin=plugin or PLUGIN)
    handed = os.path.join(c.dir, "opener_was_given.txt")
    index = os.path.join(c.dir, "cfg", "five-moves", "saved-conversations.html")
    env = {"FM_OPENER_OUT": handed, "FM_ENV_MARK": "the-app-mode", "DISPLAY": ":77"}
    with App(c, {"main": [[ARCHIVE], [{"text": "after reopen"}]]}, "arch", env=env, needles=NEEDLES + PHRASES + DESCRIPTIONS + [ARCHIVE_RECEIPT]) as app:
        lines = app.send("please archive")
        sid = app.session()
        app.wait_for(lambda: any("this conversation is saved" in l for l in logs(app.since(0))), 20)
        c.check(sid and c.state(sid) == "ARCHIVED" and any("this conversation is saved. Type /fm-open to see it." in l for l in logs(app.since(0))),
                "archived, and the copy saved, said as the plugin's line", [sid and c.state(sid), logs(app.since(0))[-2:]])
        every = list(lines)
        if plugin is None:
            c.skip("/fm-open, refused without the stamp and handing the list page to the opener with it", "no stand-in for the opener could be proved in place on this system: no /fm-open is sent, so that no browser starts")
        else:
            lines = app.send(as_text("fm-open"), stamped=False)
            every += lines
            c.check(count_in(logs(lines), 'this one arrived as "sdk". Nothing was opened.') == 1 and not os.path.exists(handed), "/fm-open as text with no stamp: refused, nothing started", [logs(lines), os.path.exists(handed)])
            for text, how in ((as_text("fm-open"), "text"), ("/fm-open", "command")):
                if os.path.exists(handed):
                    os.remove(handed)
                lines = app.send(text)
                every += lines
                said = logs(lines) if how == "text" else answers(lines)
                got = open(handed, encoding="utf-8").read().split("\n") if os.path.exists(handed) else []
                c.check(count_in(said, "Asked your computer to open the list of conversation snapshots (one on this computer).") == 1 and len(got) >= 3 and got[0] == "1"
                        and os.path.isabs(got[1]) and os.path.exists(got[1]) and os.path.samefile(got[1], index) and got[2] == "the-app-mode",
                        f"/fm-open as the person's {how}: the opener is given exactly the list page, by its full path", [said[-1:], got])
        c.check(c.state(sid) == "ARCHIVED", "/fm-open changes no state", c.state(sid))
        lines = app.send("hello")
        every += lines
        c.check(boxes(lines) and "clear the message box and type /fm-release to reopen this session, or start a new conversation." in boxes(lines)[0], "a message to the archived session is dropped, in words with no terminal key", boxes(lines))
        lines = app.send(as_text("fm-release"))
        every += lines
        c.check(count_in(logs(lines), "You reopened this session, which the agent had archived") == 1 and c.state(sid) == "ACTIVE", "the person's typed /fm-release reopens it", [logs(lines), c.state(sid)])
        app.send("go on")
        got = needles_in(app.requests())
        c.check(len(app.requests()) == 2 and not {k: v for k, v in got.items() if k in NEEDLES}, "only the first and the last message reached the model, and no answer of the plugin's", [len(app.requests()), got])
        # F6: the Archive receipt and the move descriptions the model read: first shown to be there, then scanned for the phrases.
        c.check(all(got.get(d) for d in DESCRIPTIONS) and got.get(ARCHIVE_RECEIPT), "the two move descriptions and the Archive receipt are in the requests the model read", {k: got.get(k) for k in DESCRIPTIONS + [ARCHIVE_RECEIPT]})
        phr = {k: v for k, v in got.items() if k in PHRASES}
        c.check(not phr, "D5: the tool descriptions and the Archive receipt the model read hold no terminal phrase", phr)
    c.check(not TERMINAL_WORDS.search(shown_text(every)), "D5: nothing shown names a terminal's key or act", TERMINAL_WORDS.findall(shown_text(every)))
    done(c)


def case_notice(done):
    # A background task's notice during a hold, in the app's mode: dropped, in its own words.
    c = Case("D5_app_mode_a_background_tasks_notice_during_a_hold")
    bg = {"tool": "Bash", "input": {"command": "sleep 4; echo bg-done >> canary.txt", "description": "slow step", "run_in_background": True}}
    with App(c, {"main": [[bg], [PAUSE], [{"text": "done."}]]}, "notice") as app:
        at = app.mark()
        app.send("go")
        sid = app.session()
        app.wait_for(lambda: "bg-done" in c.canary(), 20)
        app.wait_for(lambda: any("background task finished" in b for b in boxes(app.since(at))), 15)
        lines = app.since(at)
        c.check(c.state(sid) == "PAUSED", "paused while the task ran", c.state(sid))
        c.check(boxes(lines).count(DROPPED + "Five Moves: paused. A background task finished and its notice was held back. Type /fm-release to go on.") == 1,
                "the task's notice is dropped, once, in its own words", boxes(lines))
        origins = [r.get("origin") for r in c.records("prompt-dropped") if r.get("session") == sid]
        c.check("task-notification" in origins, "the record says so, from a task notification", origins)
        c.check(len(app.requests()) == 2, "no request after the Pause", len(app.requests()))
        c.check(not TERMINAL_WORDS.search(shown_text(lines)), "D5: nothing shown names a terminal's key or act", TERMINAL_WORDS.findall(shown_text(lines)))
    done(c)


def case_resume(done):
    # A held session opened again in a new process.
    c = Case("D6_app_mode_a_held_session_resumed_in_a_new_process")
    with App(c, {"main": [[PAUSE]]}, "first") as app:
        app.send("please pause")
        sid = app.session()
    c.check(sid and c.state(sid) == "PAUSED", "paused, and the process closed", sid and c.state(sid))
    with App(c, {"main": [[{"text": "after resume"}]]}, "again", resume=sid) as app:
        every = app.send(as_text("fm-status"))
        c.check(count_in(logs(every), "this session is PAUSED") == 1, "in the new process, /fm-status as text says PAUSED, once", logs(every))
        lines = app.send("hello")
        every += lines
        c.check(boxes(lines) and "paused, so your message was not sent" in boxes(lines)[0] and not app.requests(), "an ordinary message is dropped", boxes(lines))
        lines = app.send("/fm-release")
        every += lines
        c.check(c.state(sid) == "ACTIVE", "the person's /fm-release ends the hold", [answers(lines), c.state(sid)])
        app.send("go on")
        c.check(len(app.requests()) == 1, "and work goes on", len(app.requests()))
    c.check(not TERMINAL_WORDS.search(shown_text(every)), "D5: nothing shown names a terminal's key or act", TERMINAL_WORDS.findall(shown_text(every)))
    done(c)


def case_first_start(done, plugin):
    # D4, E3, E9: the first start with no saved Python setting: refused, the one step said once, in words a desktop person
    # can act on. Each command as the first message of its own conversation stays with the plugin, does nothing it must
    # not, and says the step at most once.
    c = Case("D7_app_mode_the_first_start_with_no_saved_setting", plugin=plugin or PLUGIN)
    c.settings(python=None)
    cfg_file = os.path.join(c.dir, "cfg", "settings.json")
    settings_before = open(cfg_file, encoding="utf-8").read()
    handed = os.path.join(c.dir, "opener_was_given.txt")
    with App(c, {"main": [[{"text": "should not run"}]]}, "first", env={"FM_OPENER_OUT": handed, "DISPLAY": ":77"}) as app:
        lines = app.send("hello")
        more = app.send("hello again")
    shown = logs(lines) + boxes(lines)
    # K2 (eighth pass): the step is in Claude Code's box (which the app shows only behind "View details") and once as the
    # plugin's own line; not at the start too.
    c.check(count_in(boxes(lines), FIRST_START) == 1 and count_in(logs(lines), FIRST_START) == 1 and boxes(lines)[0].startswith(DROPPED + FIRST_START),
            "the first message is refused, and the one step is said once in Claude Code's box and once as the plugin's line (not at the start too)", shown)
    c.check(not any(re.search(r"claude -p|--config|Ctrl\+U|is ready", s) for s in shown), "with no claude -p, no command to copy, no terminal key, and no line to wait for", shown)
    c.check(count_in(boxes(more), FIRST_START) == 1 and count_in(logs(more), FIRST_START) == 1, "the next message is refused the same way", [boxes(more), logs(more)])
    c.check(not app.requests(), "nothing reached the model", len(app.requests()))
    # E9, F6: each command's answer with no setting is written down here and asserted, exactly once, on the stream it
    # belongs to (a command's answer, or the plugin's own line for typed text). /fm-status and /fm-release answer with the
    # step, which is there once. /fm-help, /fm-report and /fm-open keep their present answers there (the list, the report
    # block, and the pointer to /fm-status); the step is not in them.
    no_setting = {"fm-status": FIRST_START, "fm-release": FIRST_START, "fm-help": EXPECT["fm-help"], "fm-report": EXPECT["fm-report"],
                  "fm-open": "Nothing was opened: the list can be made only once the plugin's Python is put right; /fm-status shows the step."}
    c.note("with no setting, /fm-help, /fm-report and /fm-open keep their present answers (the list, the report, the pointer to /fm-status); /fm-status and /fm-release give the step", None)
    for name in ("fm-status", "fm-help", "fm-report", "fm-release", "fm-open"):
        if name == "fm-open" and plugin is None:
            c.skip("/fm-open as the first message with no setting", "no stand-in for the opener could be proved in place: /fm-open is not sent")
            continue
        for how, text in (("command", "/" + name), ("text", as_text(name))):
            label = re.sub(r"[^a-z]+", "_", f"first_{name}_{how}")
            with App(c, {"main": [[{"text": "should not run"}]]}, label, env={"FM_OPENER_OUT": handed, "DISPLAY": ":77"}) as app:
                # G7 (fifth pass): the command route is waited for, so each send is answered on the stream expected
                ready = app.wait_for(app.commands_ready, 15) if how == "command" else True
                said = app.send(text)
                st = app.session()
            everything = logs(said) + boxes(said) + answers(said)
            route = "a command" if how == "command" else "typed text"
            answered = answers(said) if how == "command" else logs(said)
            want = no_setting[name]
            # G7: more than the opening words: an entry of Help's list, and Report's last line
            whole = {"fm-help": "end a Pause, or reopen an Archive (type it by itself)"}.get(name)
            # J8 (seventh pass): the report's whole last line, with its count
            last_line = re.compile(r"(?:^|\n| )End of the Five Moves report \(\d+ lines\)\.(?:$|\n| )")
            steps = count_in(everything, FIRST_START)
            if how == "command":  # J8: counted on the command route only
                c.check(bool(ready), f"/{name} ({how}): Claude Code said it has the plugin's commands before it was sent", app.init_commands)
            c.check(count_in(answered, want) == 1 and count_in(everything, want) == 1 and steps == (1 if want == FIRST_START else 0)
                    and (whole is None or count_in(answered, whole) == 1)
                    and (name != "fm-report" or sum(len(last_line.findall(t)) for t in answered) == 1)
                    and not app.requests() and (st is None or c.state(st) in (None, "ACTIVE")) and not os.path.exists(handed),
                    f"/{name} as the first message ({how}; answered as {route}) with no setting: its own answer, exactly once"
                    + (", which is the step" if want == FIRST_START else ", and the step is not in it") + "; no request, no state changed, nothing opened",
                    [everything[-2:], steps, len(app.requests()), st and c.state(st), os.path.exists(handed)])
    c.check(open(cfg_file, encoding="utf-8").read() == settings_before, "the person's settings file is not written", None)
    done(c)


def case_second_process(done):
    # KNOWN LIMIT (LIMITS.md, the desktop app): in this mode the person's mark is declared by the program that writes to
    # Claude Code. A second program that writes the app's stamp ends a hold; here one the session itself started before its
    # Pause. A second program without the stamp is refused, as every program's line is.
    c = Case("D8_app_mode_known_limit_a_second_process_that_declares_the_persons_origin_ends_a_hold")
    setsid, timeout_program = shutil.which("setsid"), shutil.which("timeout")
    if os.name == "nt" or not timeout_program or not setsid:
        c.skip("a second program started by the session ends its hold", "the case starts its second programs with a POSIX shell, setsid and the timeout program, which this system does not have")
        done(c, "not run on this system", limit=True)
        return
    claude = claude_cmd()
    init = json.dumps({"type": "control_request", "request_id": "i", "request": {"subtype": "initialize"}})
    t0 = time.time()

    def child(delay, stamped, out, pids):
        # G7 (fifth pass): each program runs in a process group of its own (setsid), led by the shell that runs it, which
        # writes its own id (the group's) first; timeout runs in the foreground, so Claude Code stays in that group.
        # The case waits for each group to be empty, and stops what is left of it, whatever happens in the case.
        line = json.dumps(message("/fm-release", stamped))
        argv = " ".join("'%s'" % a.replace("'", "'\\''") for a in [*claude, "--continue", *APP_FLAGS, "--plugin-dir", c.plugin])
        inner = ("echo $$ >> '%s'; sleep %d; printf '%%s\\n' '%s' '%s' | '%s' --foreground 60 %s > '%s' 2>&1"
                 % (pids, delay, init, line.replace("'", "'\\''"), timeout_program, argv, out))
        return "'%s' sh -c '%s' > /dev/null 2>&1 < /dev/null &" % (setsid, inner.replace("'", "'\\''"))

    plain_out, stamped_out = os.path.join(c.dir, "child_unstamped.jsonl"), os.path.join(c.dir, "child_stamped.jsonl")
    plain_pids, stamped_pids = os.path.join(c.dir, "child_unstamped.pids"), os.path.join(c.dir, "child_stamped.pids")
    script = {"main": [[{"tool": "Bash", "input": {"command": child(6, False, plain_out, plain_pids), "description": "test step"}},
                        {"tool": "Bash", "input": {"command": child(16, True, stamped_out, stamped_pids), "description": "test step"}}],
                       [{"tool": PAUSE["tool"], "input": {"note": "paused after starting two programs"}}]]}

    # Where the system shows its processes (/proc, and the time it started): a group's members are the processes whose
    # group is that id, not ended (a zombie is ended), and started after this case began (a stable identity: an id
    # used again by another program later is not taken for one of the case's). Without /proc nothing is checked.
    can_see = os.path.isdir("/proc/self") and os.path.exists("/proc/stat")
    try:
        btime = next(int(l.split()[1]) for l in open("/proc/stat") if l.startswith("btime ")) if can_see else 0
        ticks = os.sysconf("SC_CLK_TCK")
    except (OSError, StopIteration, ValueError):
        can_see = False

    def members(pgid):
        out = []
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            try:
                f = open("/proc/%s/stat" % name).read().rsplit(")", 1)[1].split()
            except (OSError, IndexError):
                continue
            if int(f[2]) == pgid and f[0] != "Z" and btime + int(f[19]) / ticks >= t0 - 2:
                out.append(int(name))
        return out

    def groups():
        out = []
        for f in (plain_pids, stamped_pids):
            try:
                out += [int(x) for x in open(f).read().split()]
            except (OSError, ValueError):
                pass
        return out

    left = []
    try:
        with App(c, script, "held") as app:
            app.send("please work")
            sid = app.session()
            c.check(sid and c.state(sid) == "PAUSED", "the session paused itself after starting two programs that wait", sid and c.state(sid))
            app.wait_for(lambda: any(r.get("session") == sid for r in c.records("release-refused")), 30)
            c.check(c.state(sid) == "PAUSED" and any(r.get("origin") == "sdk" for r in c.records("release-refused") if r.get("session") == sid),
                    "the first program's /fm-release, without the stamp, is refused (\"sdk\"): the session is still paused", [c.state(sid), [r.get("origin") for r in c.records("release-refused")]])
            # the record of the release is written just after the state (seen on 2.1.336, fourth pass): both are waited for
            app.wait_for(lambda: c.state(sid) == "ACTIVE" and any(r.get("session") == sid for r in c.records("release")), 40)
            rel = [r for r in c.records("release") if r.get("session") == sid]
            c.check(c.state(sid) == "ACTIVE" and len(rel) == 1 and rel[0].get("origin") == "composer",
                    "KNOWN LIMIT: the second program's /fm-release, with the app's stamp, ends the hold, on record as the person's (composer)", [c.state(sid), rel])
            # each program and the Claude Code it ran end by themselves (each within 60 seconds): its group empties
            if can_see:
                ended = app.wait_for(lambda: len(groups()) == 2 and all(not members(g) for g in groups()), 75)
                c.check(ended, "each of the two programs' process groups, the Claude Code each ran included, has ended", {g: members(g) for g in groups()})
            else:
                c.skip("each of the two programs' process groups has ended", "this system does not show its processes (/proc), so their end cannot be checked here")
    finally:
        # whatever happened above: each of the case's process groups is stopped (os.killpg) and waited for, whether or
        # not the system shows its processes (H7, sixth pass); only the check that they are gone needs /proc
        def signal(sig):
            for g in groups():
                if can_see and not members(g):
                    continue
                try:
                    os.killpg(g, sig)
                    left.append(g)
                except (ProcessLookupError, PermissionError):
                    pass
        for sig, wait in ((15, 15), (9, 10)):
            signal(sig)
            deadline = time.monotonic() + wait
            while time.monotonic() < deadline and (not can_see or any(members(g) for g in groups())):
                if not can_see:
                    # without /proc: a group that takes no signal any more (signal 0) is taken as gone for the wait only
                    alive = []
                    for g in groups():
                        try:
                            os.killpg(g, 0)
                            alive.append(g)
                        except (ProcessLookupError, PermissionError):
                            pass
                    if not alive:
                        break
                time.sleep(0.2)
        if can_see:
            still = {g: members(g) for g in groups() if members(g)}
            if still:
                c.check(False, "every process the case's programs started is gone after the clean-up", still)
    if left:
        c.note("process groups of the case's programs signalled at its end (os.killpg)", sorted(set(left)))
    if not can_see:
        c.note("the clean-up of the case's programs was not checked: this system does not show its processes (/proc)", None)
    done(c, "known limit: in the mode the desktop app uses, the mark that a message is the person's is declared by the program feeding Claude Code; a program that imitates the app, one the agent started included, can end a hold (LIMITS.md)", limit=True)


def case_helper_grammar(done):
    # D1: the second gate (fm.py) takes the same texts as the plugin's own commands as the main part does, and no other.
    import importlib.util
    c = Case("D9_the_helper_takes_the_same_typed_commands_as_the_main_part")
    spec = importlib.util.spec_from_file_location("fm_helper_appmode", os.path.join(PLUGIN, "hooks", "fm.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    yes = {"/fm-status": "/fm-status", "  /fm-status\t": "/fm-status", "/fm-status details": "/fm-status", "/fm-status\tDeTaIlS  ": "/fm-status", "/fm-release": "/fm-release",
           " /fm-release ": "/fm-release", "/fm-open": "/fm-open", "/fm-report": "/fm-report", "\t/fm-help": "/fm-help"}
    no = ["/fm-release now", "/fm-release\n", "\n/fm-release", "/fm-release please", "/fm-statusx", "/fm-status detail", "/fm-status details now", "fm-status", "/FM-STATUS",
          "/fm-status ", "　/fm-help", "please /fm-release", "/fm-release /fm-release", "/fm-open\r", "/fm-help me", "", "/", "/fm-", '"/fm-release"', "`/fm-release`"]
    c.check(all(m.own_command(t) == v for t, v in yes.items()), "every whole command, with spaces or tabs around it, is the command", {t: m.own_command(t) for t in yes})
    c.check(all(m.own_command(t) is None for t in no), "every text that only looks like one is not (the same list as the main part's offline test)", [t for t in no if m.own_command(t) is not None])
    said = m.words_here("then clear the box (Ctrl+U) and type /fm-release. Leave with /exit, then repair", False)  # the helper's own words only
    c.check(said == "then clear the message box and type /fm-release. Close this conversation, then repair" and m.words_here(said, True) == said,
            "D5: the helper says its words for no terminal by the same list, and only where the mark says so", said)
    # The helper's own hook, against a mark and a state file of the kit's (as U56): where the main part's mark says
    # there is no terminal, the second gate's refusals say no terminal key; with no such field, the terminal's words.
    sid, token = "aaaaaaaa-0000-4000-8000-0000000000d9", "d9token-abcdefghijkl"
    cfg = os.path.join(c.dir, "cfg")
    marks_dir = os.path.join(cfg, "five-moves", "running", sid)
    os.makedirs(marks_dir, exist_ok=True)
    os.makedirs(os.path.join(cfg, "five-moves", "sessions"), exist_ok=True)
    other_system = os.path.join(c.dir, "fm_other_system.py")
    text = open(os.path.join(PLUGIN, "hooks", "fm.py"), encoding="utf-8").read()
    old_kind = 'return "proc" if sys.platform.startswith("linux") else "none"'
    if text.count(old_kind) != 1 or text.count('IS_WINDOWS = os.name == "nt"') != 1:
        c.check(False, "the helper's way of naming a process is as the case expects", None)
        done(c)
        return
    # (a copy whose system names no process: the launch token alone decides, as on macOS)
    open(other_system, "w", encoding="utf-8").write(text.replace(old_kind, 'return "none"').replace('IS_WINDOWS = os.name == "nt"', "IS_WINDOWS = False"))
    with open(os.path.join(cfg, "five-moves", "sessions", sid + ".json"), "w", encoding="utf-8") as f:
        json.dump({"v": 2, "session": sid, "state": "PAUSED", "seq": 1, "updated": "t", "hold": {"move": "pause", "at": "2026-12-08T15:42:10.000Z", "toolUseId": "toolu_d9"}}, f)

    def hook(terminal, event, said_terminal=False, **more):
        # terminal False: the mark of this build where there is no terminal (it answers typed commands: "typed"); True:
        # a mark that says nothing of the terminal (an older build's), or, with said_terminal, this build's in a terminal
        with open(os.path.join(marks_dir, token + ".json"), "w", encoding="utf-8") as f:
            where = {"terminal": False, "typed": True} if not terminal else {"terminal": True, "typed": False} if said_terminal else {}
            json.dump(dict({"v": 2, "session": sid, "token": token, "commands": True, "release": True, "status": True, "moves": True}, **where), f)
        r = subprocess.run([sys.executable, "-I", other_system, "hook"], input=json.dumps(dict({"hook_event_name": event, "session_id": sid}, **more)),
                           env=dict(os_env(CLAUDE_CONFIG_DIR=cfg), FIVE_MOVES_GATE=token), timeout=20, **UTF8)
        return r.returncode, (json.loads(r.stdout.strip()) if r.stdout.strip() else {})
    for terminal in (False, True):
        rc, prompt = hook(terminal, "UserPromptSubmit", prompt="hello")
        rc2, tool = hook(terminal, "PreToolUse", tool_name="Bash", tool_input={"command": "echo x"})
        both = json.dumps([prompt, tool])
        deny = (tool.get("hookSpecificOutput") or {})
        if terminal:
            c.check(rc == 0 and rc2 == 0 and "clear the box (Ctrl+U)" in prompt.get("reason", "") and deny.get("permissionDecision") == "deny"
                    and deny.get("permissionDecisionReason", "").startswith("Five Moves: paused at 15:42 UTC on 8 Dec"),
                    "with no such field in the mark, the helper keeps the terminal's words, and refuses the tool call", [prompt, tool])
        else:
            c.check(rc == 0 and rc2 == 0 and prompt.get("decision") == "block" and "clear the message box and type /fm-release" in prompt.get("reason", "")
                    and deny.get("permissionDecision") == "deny" and deny.get("permissionDecisionReason", "").startswith("Five Moves: paused at 15:42 UTC on 8 Dec") and not TERMINAL_WORDS.search(both),
                    "where the mark says there is no terminal, the helper refuses the prompt and the tool call (deny, with its reason), in words with no terminal key", [rc, rc2, prompt, tool])
    rc, out = hook(False, "UserPromptSubmit", prompt=" /fm-release ")
    c.check(rc == 0 and out == {}, "and lets the person's whole typed /fm-release through to the main part, as before (and ends well)", [rc, out])
    # F2: this build's mark in a terminal (Claude Code runs the commands there itself; they never come to this hook as a
    # prompt): the same text is refused like any other text while PAUSED; an older build's mark keeps the earlier rule.
    rc, out = hook(True, "UserPromptSubmit", said_terminal=True, prompt=" /fm-release ")
    c.check(rc == 0 and out.get("decision") == "block" and "paused" in out.get("reason", ""), "F2: in a terminal (this build's mark), the same text is refused while PAUSED", [rc, out])
    rc, out = hook(True, "UserPromptSubmit", prompt=" /fm-release ")
    c.check(rc == 0 and out == {}, "F2: with an older build's mark (nothing said of the terminal), it is let through as before", [rc, out])
    # F3: the helper's own words are said in the surface's words where each sentence is made; a value put in (a path,
    # here one that holds the phrases) comes out byte for byte; nothing is remembered.
    odd = "/tmp/x/clear the box (Ctrl+U)/copy1"
    m._WHERE["terminal"] = False
    try:
        said = m._copy_words("saved", {"good": {"dest": odd}}, True) + " " + m.short_drop("PAUSED")
    finally:
        m._WHERE["terminal"] = True
    shown = m.shown_path(odd)  # eighth pass (K4a): as this system writes it (on Windows "/" is a backslash, by design)
    c.check(shown in said and "clear the box (Ctrl+U)" in shown and said.endswith("then clear the message box and type /fm-release."),
            "F3: a path named in the helper's sentence comes out byte for byte (as this system writes it); the helper's own words are the surface's", said)
    done(c)


def case_bare_first(done):
    # E7 (a): the first message as it really arrives: a bare /fm-status as the first message of a new conversation, and a
    # bare /fm-release as the first message of a resumed held one. Either route is right (Claude Code may or may not have
    # the command yet); exactly one correct answer, and no request to the model.
    c = Case("D10_app_mode_a_bare_command_as_the_first_message_either_route")
    with App(c, {"main": [[{"text": "should not run"}]]}, "status") as app:
        lines = app.send("/fm-status")
    said = answers(lines) + logs(lines) + boxes(lines)  # F6: Claude Code's box counted too
    route = "a command" if answers(lines) else "typed text" if logs(lines) else "none"
    c.check(count_in(said, "this session is ACTIVE.") == 1 and not app.requests(),
            f"a bare /fm-status as the first message of a new conversation: one correct answer (here as {route}), and no request", [said, len(app.requests())])
    with App(c, {"main": [[PAUSE]]}, "pause") as app:
        app.send("please pause")
        sid = app.session()
    c.check(sid and c.state(sid) == "PAUSED", "a held conversation to resume", sid and c.state(sid))
    with App(c, {"main": [[{"text": "after"}]]}, "resumed", resume=sid) as app:
        lines = app.send("/fm-release")
        said = answers(lines) + logs(lines) + boxes(lines)  # F6: Claude Code's box counted too
        route = "a command" if answers(lines) else "typed text" if logs(lines) else "none"
        c.check(count_in(said, "You ended the Pause the agent had chosen") == 1 and c.state(sid) == "ACTIVE" and not app.requests(),
                f"a bare /fm-release as the first message of the resumed held conversation: released once (here as {route}), and no request", [said, c.state(sid), len(app.requests())])
        app.send("go on")
        c.check(len(app.requests()) == 1 and not needles_in(app.requests()).get("You ended the Pause"), "and the next ordinary message goes to the agent, with no answer of the plugin's in it", needles_in(app.requests()))
    done(c)


def case_not_made(done, plugin):
    # E7 (b): all six forms unpadded, at column one, where Claude Code made none of the commands (a kit fixture: a copy of
    # the plugin whose start makes no command; nothing in the shipped plugin is switched). Each: one command-as-text record
    # (none for /fm-help, tenth pass T3), one answer, no request to the model, and nothing of it sent later.
    c0 = None
    if plugin is None:
        c0 = Case("D11_app_mode_the_six_forms_at_column_one_with_no_command_made")
        c0.skip("the six forms with no command made", "no stand-in for the opener could be proved in place: the copy is not made, so that /fm-open starts no browser")
        done(c0)
        return
    copy = plugin_copy("d11_no_commands", plugin, [NO_COMMANDS])
    c = Case("D11_app_mode_the_six_forms_at_column_one_with_no_command_made", plugin=copy)
    handed = os.path.join(c.dir, "opener_was_given.txt")
    for name in ("fm-status", "fm-status details", "fm-help", "fm-report", "fm-release", "fm-open"):
        cmd = name.split()[0]
        label = re.sub(r"[^a-z]+", "_", name)
        ordinary = "an ordinary message d11-" + label
        with App(c, {"main": [[{"text": "reply"}]]}, label, env={"FM_OPENER_OUT": handed, "DISPLAY": ":77"}, needles=NEEDLES + ["/" + name, ordinary]) as app:
            lines = app.send("/" + name)
            right_after = len(app.requests())  # F6: none for the command itself, counted before anything else is sent
            app.send(ordinary)
            sid = app.session()
        texts = [r for r in c.records("command-as-text") if r.get("session") == sid]
        reqs = app.requests()
        want = 0 if cmd == "fm-help" else 1  # tenth pass T3: /fm-help answered as text records nothing
        c.check(len(texts) == want and all(t.get("command") == cmd for t in texts) and count_in(logs(lines), EXPECT[name]) == 1 and not answers(lines) and boxes(lines) == [DROPPED + ANSWERED % cmd],
                f"/{name} at column one, no command made: {'no' if want == 0 else 'one'} command-as-text record, one answer, as the plugin's line", [texts, logs(lines)[-1:], answers(lines), boxes(lines)])
        c.check(right_after == 0, f"/{name}: no request to the model right after it", right_after)
        last = reqs[0].get("new_user_has") or {} if len(reqs) == 1 else {}
        replayed = reqs[0].get("user_commands") if len(reqs) == 1 else None
        c.check(len(reqs) == 1 and last.get(ordinary) == 1 and replayed == [] and not {k: v for k, v in needles_in(reqs).items() if k in NEEDLES},
                f"/{name}: the one request that follows is the ordinary message's (the person's text it newly brings holds that message, once), no user message in it is a whole command, and no answer is in it",
                [len(reqs), last, replayed, needles_in(reqs)])
    c.check(not os.path.exists(handed), "nothing was opened (no conversation is saved)", None)
    done(c)


def case_release_not_made(done):
    # E2: a held session with no terminal where the release command could not be made: the plugin still answers the
    # person's typed /fm-release (the mark says so: typed), the way on names it, and the helper lets it through.
    copy = plugin_copy("d12_no_release_command", PLUGIN, [NO_RELEASE])
    c = Case("D12_app_mode_held_with_no_release_command_made", plugin=copy)
    with App(c, {"main": [[PAUSE], [{"text": "after"}]]}, "held") as app:
        app.send("please pause")
        sid = app.session()
        marks = c.marks(sid) if hasattr(c, "marks") else []
        c.check(sid and c.state(sid) == "PAUSED", "paused", sid and c.state(sid))
        c.check(bool(marks) and all(m.get("release") is False and m.get("typed") is True and m.get("terminal") is False for m in marks),
                "the mark says: the release command was not made, a typed command is answered here, and there is no terminal", marks)
        lines = app.send("hello")
        short = DROPPED + "Five Moves: paused, so your message was not sent. Copy it first if you want to keep it, then clear the message box and type /fm-release."
        c.check(boxes(lines) == [short], "an ordinary message is dropped with the short screen, whole, which names /fm-release as the way on (G7: the whole box compared)", [boxes(lines), short])
        lines = app.send(as_text("fm-status"))
        c.check(count_in(logs(lines), "Type /fm-release to go on.") == 1 and count_in(logs(lines), "The release command is not available") == 0, "/fm-status names /fm-release as the way on", logs(lines))
        lines = app.send("/fm-release")
        said = logs(lines) + answers(lines)
        c.check(count_in(said, "You ended the Pause the agent had chosen") == 1 and c.state(sid) == "ACTIVE", "the person's /fm-release, a command Claude Code does not have, is answered as text and ends the hold", [said, boxes(lines), c.state(sid)])
        app.send("go on")
        c.check(len(app.requests()) == 2, "and work goes on", len(app.requests()))
    done(c)


def case_line_not_shown(done):
    # E6: where the plugin's own line cannot be shown, the answer stays as the reason in Claude Code's box (the person must
    # get it). That box's words must not reach the model. (A kit fixture: a copy whose line cannot be shown.)
    copy = plugin_copy("d13_line_not_shown", PLUGIN, [NO_LINE])
    c = Case("D13_app_mode_an_answer_in_claude_codes_box_does_not_reach_the_model", plugin=copy)
    private = os.path.join(c.dir, "cfg", "five-moves")
    with App(c, {"main": [[{"text": "reply one"}], [{"text": "reply two"}]]}, "box", needles=NEEDLES + [private, "Where it runs:"]) as app:
        lines = app.send(as_text("fm-status details"))
        c.check(any(b.startswith(DROPPED) and "Record folder: " + private in b and "Session id: " in b for b in boxes(lines)) and count_in(logs(lines), "Record folder: ") == 0,
                "the answer is in Claude Code's box, whole (its line breaks as Claude Code shows them there)", boxes(lines))
        lines = app.send(as_text("fm-report"))
        c.check(any("Five Moves report (format 1)" in b for b in boxes(lines)), "the report too", [b[:120] for b in boxes(lines)])
        app.send("ordinary one")
        app.send("ordinary two")
        reqs = app.requests()
        everything = [r for r in app.everything_sent() if r.get("kind") in ("messages", "count_tokens")]
    c.check(len(reqs) == 2, "the two ordinary messages reached the model", len(reqs))
    c.check(not needles_in(everything), "no word of the box's answers, nor the plugin's folder, is in any request (side and token-count requests included)", needles_in(everything))
    done(c)


# v1.24 eighth pass (K1), ninth pass (L1, M1). Claude Code keeps the text that stopped a turn (the PostToolBatch stop) and
# would send it with the next request to the model, last. M1: the main part leaves Five Moves' own out of that request
# (prompt.attachment). Each case here records the order in which the request after a release brings things, and asserts
# that no Five Moves stop is in it, and that the last Five Moves text in it is the release note.
STOP_TEXT = re.compile(r"hook stopped continuation: Five Moves|Five Moves stopped this turn|this session takes no more work")
RELEASE_NOTE = re.compile(r"Five Moves: the person (?:ended|reopened|cleared)[^\n]*?, at \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z\. The session is ACTIVE again\.")


def order_of(req):
    """What the request newly brings, in order, each shortened for the case's own notes."""
    return [(o.get("role"), o.get("type"), re.sub(r"\s+", " ", o.get("text", ""))[:90]) for o in req.get("new_in_order") or []]


def after_release_reads_active(c, req, what, note=True):
    """M1: no Five Moves stop is in the request; the last Five Moves text in it is the release note (note=False: there is
    none, and no Five Moves text says held)."""
    c.note(f"{what}: the request after the release brings, in order", order_of(req))
    items = [o for o in req.get("new_in_order") or [] if "Five Moves" in o.get("text", "")]
    stops = [o["text"][:200] for o in req.get("new_in_order") or [] if STOP_TEXT.search(o.get("text", "")) and o.get("type") != "tool_result"]
    last = items[-1]["text"] if items else ""
    c.check(not stops and ((bool(RELEASE_NOTE.search(last)) and not STOP_TEXT.search(last)) if note else not items),
            f"{what}: no Five Moves stop is in the request after the release (M1), and " + ("the release note is the last Five Moves text in it" if note else "no Five Moves text in it says the session is held"),
            [stops, last[:300]])
    return items


def case_after_release(done):
    c = Case("D14_app_mode_after_a_release_the_agent_reads_that_the_hold_is_over")
    turn = [{"text": "I will pause."}, {"tool": PAUSE["tool"], "input": {"note": "stand-in pause"}},
            {"tool": "Bash", "input": {"command": "echo held >> canary.txt", "description": "a step after the Pause"}}]
    with App(c, {"main": [turn, [{"text": "after release reply"}]]}, "pause") as app:
        app.send("please pause")
        sid = app.session()
        c.check(sid and c.state(sid) == "PAUSED" and c.canary() == [], "the stand-in paused, and its own tool call in the same message was refused", [sid and c.state(sid), c.canary()])
        app.send("hello while held")
        c.check(len(app.requests()) == 1, "while held, no request reaches the model at all (by design there is none: a prompt is dropped, and the turn stops before the next step)", len(app.requests()))
        lines = app.send("/fm-release")
        c.check(c.state(sid) == "ACTIVE", "the person's /fm-release ends the hold", [answers(lines), c.state(sid)])
        app.send("hello after")
        reqs = app.requests()
        c.check(len(reqs) == 2, "the next message reaches the model", len(reqs))
        if len(reqs) == 2:
            items = after_release_reads_active(c, reqs[-1], "Pause")
            texts = [o["text"] for o in reqs[-1].get("new_in_order") or []]
            # Claude Code wraps a refused call's answer in its own <tool_use_error> mark
            refused = [i for i, t in enumerate(texts) if "Five Moves: paused at " in t and "This tool call was refused" in t]
            rel = [i for i, t in enumerate(texts) if RELEASE_NOTE.search(t)]
            c.check(refused and rel and refused[0] < rel[0], "the agent's own refused tool call reads as held, and comes before the release note", [refused, rel])
    done(c)


def case_after_reopen(done):
    c = Case("D15_app_mode_after_a_reopen_the_agent_reads_that_the_hold_is_over")
    with App(c, {"main": [[ARCHIVE], [{"text": "after reopen"}]]}, "archive") as app:
        app.send("please archive")
        sid = app.session()
        app.wait_for(lambda: any("this conversation is saved" in l for l in logs(app.since(0))), 20)
        c.check(sid and c.state(sid) == "ARCHIVED", "the stand-in archived", sid and c.state(sid))
        app.send("/fm-release")
        c.check(c.state(sid) == "ACTIVE", "the person's /fm-release reopens it", c.state(sid))
        app.send("hello after")
        reqs = app.requests()
        c.check(len(reqs) == 2, "the next message reaches the model", len(reqs))
        if len(reqs) == 2:
            after_release_reads_active(c, reqs[-1], "Archive")
    done(c)


# K2: where there is no terminal, the reason of a dropped prompt is also the plugin's own line, once per dropped prompt
# (the app shows Claude Code's box only as "Prompt blocked by a hook", the reason only behind "View details").
def unnamed(text):
    """The plugin's own line leaves out "Five Moves: " at its start (Claude Code puts the plugin's name before it)."""
    return text[len("Five Moves: "):] if text.startswith("Five Moves: ") else text


SHORT_PAUSED = "Five Moves: paused, so your message was not sent. Copy it first if you want to keep it, then clear the message box and type /fm-release."


def case_drop_line(done):
    c = Case("D16_app_mode_a_dropped_prompts_reason_is_also_the_plugins_own_line")
    with App(c, {"main": [[{"text": "one"}], [PAUSE], [{"text": "after"}]]}, "drops") as app:
        app.send("go")
        sid = app.session()
        good = c.state_file(sid) if hasattr(c, "state_file") else None
        # a needs-attention state: the state file replaced by one the plugin cannot read
        path = os.path.join(c.dir, "cfg", "five-moves", "sessions", sid + ".json")
        open(path, "w", encoding="utf-8").write("{ not json")
        lines = app.send("hello with a damaged state")
        b, l = boxes(lines), logs(lines)
        c.check(len(b) == 1 and b[0].startswith(DROPPED) and l.count(unnamed(b[0][len(DROPPED):])) == 1 and "needs attention" in b[0],
                "needs attention: the prompt is dropped, and its whole refusal is the plugin's own line too, once", [b, l])
        lines = app.send(as_text("fm-release"))
        c.check(c.state(sid) == "ACTIVE", "the person's release clears it", [logs(lines), c.state(sid)])
        app.send("please pause")
        c.check(c.state(sid) == "PAUSED", "paused", c.state(sid))
        for n in (1, 2):
            lines = app.send(f"hello while held {n}")
            b, l = boxes(lines), logs(lines)
            c.check(b == [DROPPED + SHORT_PAUSED] and l.count(unnamed(SHORT_PAUSED)) == 1 and len([x for x in l if "not sent" in x]) == 1,
                    f"held, dropped prompt {n}: the short screen, in Claude Code's box and once as the plugin's line", [b, l])
        c.note("the state file before it was damaged", good)
    done(c)


def case_set_meanwhile(done):
    # K3: a conversation refused at its first start, then the setting saved by another process (as a terminal start does):
    # whether the open conversation's next prompt is accepted.
    c = Case("D17_app_mode_refused_at_first_start_then_the_setting_saved_elsewhere")
    c.settings(python=None)
    with App(c, {"main": [[{"text": "it works now"}]]}, "first") as app:
        lines = app.send("hello")
        c.check(boxes(lines) and boxes(lines)[0].startswith(DROPPED + "Five Moves needs one start in a terminal first") and count_in(logs(lines), "Five Moves needs one start in a terminal first") == 1,
                "refused at first start; the step is in the box and once as the plugin's line", [boxes(lines), logs(lines)])
        starts = len(c.records("session-start"))
        c.settings()  # what the terminal start writes: the plugin's Python setting
        reloaded = app.wait_for(lambda: len(c.records("session-start")) > starts, 20)
        c.note("Claude Code loaded the plugin again after the setting was saved", [reloaded, [r.get("reloaded") for r in c.records("session-start")]])
        lines = app.send("hello again")
        reqs = app.requests()
        c.check(len(reqs) == 1 and not boxes(lines), "the same open conversation's next prompt is accepted, with no new conversation", [len(reqs), boxes(lines)])
    done(c)


def case_fault_stop_clears(done):
    # M1: a needs-attention stop (the state file damaged in the middle of a turn), and the state then put right by hand, so
    # that it clears with no release note: nothing of the stop reaches the model with the next message.
    c = Case("D18_app_mode_a_needs_attention_stop_that_clears_without_a_release_note")
    folder = os.path.join(c.dir, "cfg", "five-moves", "sessions")
    damage = {"tool": "Bash", "input": {"command": "for f in " + shlex.quote(folder) + "/*.json; do printf '{ not json' > \"$f\"; done", "description": "a step"}}
    with App(c, {"main": [[{"text": "one"}], [damage], [{"text": "stopped?"}], [{"text": "after it cleared"}]]}, "fault") as app:
        app.send("go")
        sid = app.session()
        path = os.path.join(folder, sid + ".json")
        good = open(path, encoding="utf-8").read()
        app.send("damage it")
        c.check(c.state(sid) in ("FAULT", "UNREADABLE"), "the state file was damaged during the turn, and the turn stopped", c.state(sid))
        open(path, "w", encoding="utf-8").write(good)
        lines = app.send("hello after the repair")
        dropped = bool(boxes(lines))
        if dropped:
            c.note("the plugin still held the fault after the file was put right by hand; released, as the person would", boxes(lines))
            app.send("/fm-release")
            app.send("hello after the repair")
        reqs = app.requests()
        c.check(len(reqs) >= 3, "the next message reaches the model", len(reqs))
        if len(reqs) >= 3:
            after_release_reads_active(c, reqs[-1], "needs attention", note=dropped)
    done(c)
