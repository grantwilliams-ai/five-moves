#!/usr/bin/env python3
"""Drives the real interactive Claude Code terminal app in a pseudo-terminal, against the
scripted stand-in, with the Five Moves plugin loaded. Based on tui_check.py of the 2026-11-29
no-model check; this one can close the app and open it again on the same session.

The keys are typed by this program into the app's own message box. The app stamps what arrives
there "composer", the same stamp a person's typing gets: this shows which channel is accepted,
not whose hands were on the keyboard.
"""
import json, os, re, signal, threading, time
from harness import base_env, claude_cmd, start_standin
import drawn
from drawn import Drawn, Shown

drawn.WORD_LOG = os.environ.get("FM_WORD_LOG") or None

# Two ways to give the app a terminal. On Linux and macOS: Python's own pty module. On Windows:
# the pywinpty package (ConPTY), which is not part of Python and must be installed first
# (see WINDOWS.md). The Windows way has run on one laptop, with pywinpty 3.1.2 under Python
# 3.13 and 3.10 (step 2, seven runs from 2026-12-01 to v1.18 on 2026-12-02: every interactive case ran).
if os.name == "nt":
    try:
        from winpty import PtyProcess
    except ImportError:
        PtyProcess = None
    AVAILABLE = PtyProcess is not None
    WHY_NOT = ("the interactive cases need the pywinpty package on Windows (see WINDOWS.md). If it is installed and still not found: "
               "run cases.py without -I, which hides packages installed for the person only")
else:
    import pty, select
    AVAILABLE, WHY_NOT = True, ""


def trust(case):
    """Skip the first-run screens for the case's own throwaway config and workspace."""
    seen = {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}
    # The workspace under both spellings of its path: Windows writes it with backslashes, and
    # Claude Code may look it up with forward slashes (run on Windows in step 2; which of the two
    # spellings Claude Code used there was not looked at).
    projects = {key: dict(seen) for key in {case.ws, case.ws.replace("\\", "/")}}
    with open(os.path.join(case.dir, "cfg", ".claude.json"), "w", encoding="utf-8") as f:
        json.dump({"hasCompletedOnboarding": True, "theme": "dark", "numStartups": 5, "projects": projects}, f)


class _PosixTerminal:
    def __init__(self, cmd, cwd, env):
        self._closed, self._reaped = False, False
        # Ninth pass (B3): one decoder for the whole stream, so a character whose bytes come in two
        # reads is read whole (decoding each read alone turned its two halves into marks U+FFFD,
        # which the kit's mark checks would then count as the app's).
        import codecs
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            # v1.19: the terminal is given its size, the same the Windows driver gives (45 lines
            # of 140). Up to v1.18 it had none on Linux; the app was told 140 by 45 through
            # COLUMNS and LINES and drew for another size, so what a person would see could not
            # be read from what it sent (T1: "this session is ARCHIVED" came in pieces, drawn over).
            try:
                import fcntl, struct, termios
                fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 140, 0, 0))
            except Exception:
                pass
            os.chdir(cwd)
            os.execve(cmd[0], cmd, env)

    def read(self, secs):
        """Whatever the app printed within secs, or "" for nothing, or None when it is closed."""
        if self._closed:
            return None
        r, _, _ = select.select([self.fd], [], [], secs)
        if not r:
            return ""
        try:
            data = os.read(self.fd, 65536)
        except OSError:
            return None
        if not data:
            return self._decoder.decode(b"", final=True)  # (as before: an empty read is "nothing")
        return self._decoder.decode(data)

    def write(self, data):
        os.write(self.fd, data)

    def alive(self):
        if self._reaped:
            return False
        try:
            pid, _ = os.waitpid(self.pid, os.WNOHANG)
            if pid != 0:
                self._reaped = True
                return False
            return True
        except ChildProcessError:
            self._reaped = True
            return False

    def stop(self, hard=False):  # only ever the app this driver started
        try:
            os.kill(self.pid, signal.SIGKILL if hard else signal.SIGTERM)
        except ProcessLookupError:
            pass
        if hard:
            for _ in range(20):
                if not self.alive():
                    break
                time.sleep(0.1)

    def close(self):
        if not self._closed:
            self._closed = True
            try:
                os.close(self.fd)
            except OSError:
                pass


class _WindowsTerminal:
    """Run on one Windows laptop (step 2, seven times to v1.18), with pywinpty 3.1.2."""

    def __init__(self, cmd, cwd, env):
        self.p = PtyProcess.spawn(cmd, cwd=cwd, env=env, dimensions=(45, 140))
        self.chunks, self.lock, self.closed = [], threading.Lock(), False
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        while True:
            try:
                data = self.p.read(65536)
            except Exception:
                self.closed = True
                return
            if data:
                with self.lock:
                    self.chunks.append(data)

    def read(self, secs):
        end = time.time() + secs
        while time.time() < end:
            with self.lock:
                if self.chunks:
                    out, self.chunks = "".join(self.chunks), []
                    return out
            if self.closed:
                return None
            time.sleep(0.05)
        return ""

    def write(self, data):
        self.p.write(data.decode("utf-8", "replace"))

    def alive(self):
        return self.p.isalive()

    def stop(self, hard=False):
        try:
            self.p.terminate(force=hard)
        except Exception:
            pass

    def close(self):
        pass


class Tui:
    def __init__(self, case, script, label, resume=None, fork=False, plugin=True, flags=(), allowed=("Bash", "Write", "Read", "Agent"), env=None):
        more_env = dict(env or {})  # v1.22 second pass: a case may add to the app's environment (PATH)
        if not AVAILABLE:
            raise RuntimeError(WHY_NOT)
        self.case, self.label = case, label
        self.closed = False
        # Thirteenth pass (A7): the case knows its open terminals, so that a kit fault closes them and
        # their screens are kept, as for any failed case.
        case.terminals = [*getattr(case, "terminals", []), self]
        sp = os.path.join(case.dir, f"script_{label}.json")
        json.dump(script, open(sp, "w"))
        self.mlog = os.path.join(case.dir, f"model_{label}.jsonl")
        self.srv, port = start_standin(sp, self.mlog)
        env = base_env(case.dir, port, term="xterm-256color")
        env.update({"COLUMNS": "140", "LINES": "45"})
        env.update(more_env)

        cmd = [*claude_cmd(), "--allowedTools", *allowed]
        if plugin:
            cmd += ["--plugin-dir", case.plugin if plugin is True else plugin]
        if resume:
            cmd += ["--resume", resume]
            if fork:
                cmd += ["--fork-session"]
        cmd += list(flags)
        try:
            self.term = (_WindowsTerminal if os.name == "nt" else _PosixTerminal)(cmd, case.ws, env)
        except BaseException:
            self.srv.terminate()  # the app did not start: its stand-in is not left running
            raise
        self.pid = self.term.pid if os.name != "nt" else None
        self.screen = []
        # Fifteenth pass (A3): the stream is also played onto a terminal of the app's size, so that words are
        # read as they were drawn (Claude Code 2.1.337 sends only the letters that changed). drawn_at[i] is
        # how many lines had been drawn before the stream's piece screen[i].
        self.drawn, self.drawn_at = Drawn(), []
        self.read_for(7)

    def read_for(self, secs):
        end = time.time() + secs
        while time.time() < end:
            data = self.term.read(0.2)
            if data is None:
                return
            if data:
                self.drawn_at.append(len(self.drawn.lines))
                self.screen.append(data)
                try:
                    self.drawn.feed(data)
                except Exception as e:  # the kit's own terminal must never stop a case; the stream is still read
                    self.drawn.lines.append(f"(the kit could not play this piece onto its terminal: {e!r})")

    def wait_for(self, done, secs, settle=0.5):
        """Read until done() is true (then a moment more for the screen to settle), or until
        secs have passed. Returns whether it came true."""
        end = time.time() + secs
        while time.time() < end:
            if done():
                self.read_for(settle)
                return True
            self.read_for(0.3)
        return bool(done())

    def type(self, text, wait=5):
        self.term.write(b"\x15")  # ctrl+u: clear what a dropped prompt left in the box
        self.term.write(b"\x7f" * 80)
        time.sleep(0.3)
        for ch in text:
            self.term.write(ch.encode())
            time.sleep(0.02)
        time.sleep(0.4)
        self.term.write(b"\r")
        self.read_for(wait)

    def key(self, raw, wait=2):
        self.term.write(raw)
        self.read_for(wait)

    def alive(self):
        return self.term.alive()

    def requests(self):
        if not os.path.exists(self.mlog):
            return []
        return [r for r in (json.loads(line) for line in open(self.mlog, encoding="utf-8"))
                if r.get("kind") == "messages" and r.get("actor") != "side"]

    def sent(self):
        """Everything the app sent that could carry any of the conversation (see Launch.sent)."""
        if not os.path.exists(self.mlog):
            return []
        return [r for r in (json.loads(line) for line in open(self.mlog, encoding="utf-8"))
                if r.get("kind") in ("messages", "count_tokens", "POST-other", "GET", "HEAD")]

    def stream(self):
        """Everything the app sent to the terminal, in the order it was sent (not the screen)."""
        return "".join(self.screen)

    def text(self, mark=0, end=None):
        """Fifteenth pass (A3): what the app sent from the piece numbered mark on (up to the piece numbered end), and
        after it, past a NUL that no word spans, every line it drew meanwhile as it stood on the screen. A word
        looked for is then found when it was sent whole or drawn whole; a word that must not be there must be in
        neither."""
        def at(i):
            return self.drawn_at[i] if i is not None and i < len(self.drawn_at) else len(self.drawn.lines)
        sent = "".join(self.screen[mark:end])
        return Shown(sent + "\x00" + "\n".join(self.drawn.lines[at(mark):at(end)]), sent, self.case.name)

    def close(self, how="kill"):
        """End the app. Returns True when it is gone."""
        if how == "kill":
            self.term.stop()
        gone = False
        for _ in range(40):
            if not self.alive():
                gone = True
                break
            time.sleep(0.25)
        if not gone:
            self.term.stop(hard=True)
            time.sleep(0.5)
        self.term.close()
        time.sleep(0.2)
        self.srv.terminate()
        try:
            self.srv.wait(5)
        except Exception:
            pass
        open(os.path.join(self.case.dir, f"screen_{self.label}.txt"), "w", encoding="utf-8").write(self.stream())
        open(os.path.join(self.case.dir, f"drawn_{self.label}.txt"), "w", encoding="utf-8").write(self.drawn.text())
        self.closed = True
        return gone


def close_open_terminals(case):
    """Thirteenth pass (A7): end every terminal of the case that is still open, keeping its screen."""
    for t in getattr(case, "terminals", []):
        if not getattr(t, "closed", True):
            try:
                t.close("kill")
            except Exception:
                pass
