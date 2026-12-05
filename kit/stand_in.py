#!/usr/bin/env python3
"""A stand-in for Claude Code, for the tests of the helper alone (group U). No shell needed.

In real use Claude Code starts the second gate (fm.py hook) directly, as its own child, after
the mod has written a mark that names the Claude Code process. This program does the same: it
writes a mark that names ITSELF (unless told otherwise) and starts the hook, in one of several
shapes. What it reads from its environment:

  FM_HELPER       path of fm.py
  FM_MARK_PATH    where the mark goes
  FM_MARK         the mark as JSON, or "none". "pid" and "start" are filled in for this very
                  process unless the mark gives them; a key given as null is left out.
  FM_TOKEN        the token for the hook's environment, or "none"
  FM_SHAPE        direct   this process starts the hook itself (as Claude Code does)
                  nested   another process running this same program sits in between
                  shell    a shell sits in between (another program): sh, or on Windows cmd
                           running a small script of this program's own making
                  exec     a shell that REPLACES itself with the hook (sh -c 'exec ...'): the
                           hook is then this process's own child after all. Linux and macOS.
                  copy     a COPY of this program's file sits in between. Linux and macOS.
                  link     a hard link to such a copy sits in between. Linux and macOS.
                  orphan   the hook is started by a process that exits at once, so the hook is
                           left without its parent and the system hands it to another process
                  adopted  the same, after this process has asked the system to hand it such
                           left-behind processes (Linux: PR_SET_CHILD_SUBREAPER)
  FM_STARTED      a file the in-between process writes when it runs: proof that the shape was
                  really built (a shape that never started would also "refuse")
  FM_PYTHON       the Python to start the hook with (default: the one running this)
  FM_REMOVE_SELF  "1": delete this process's own program file once the mark is written (what
                  an update that replaces the program does while it runs). Linux and macOS.
  FM_REPEAT       N: start the hook N times and print each call's time in milliseconds

Its standard input goes to the hook; the hook's output and exit code come back. Exit codes of
its own: 7 the shape cannot be built on this system, 8 a timed call did not pass, 9 unknown shape.
"""
import sys
sys.dont_write_bytecode = True  # leave no __pycache__ folders in the kit or in the plugin
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

UTF8 = dict(capture_output=True, text=True, encoding="utf-8")
# The in-between process: says that it started, then starts what follows as its own child.
BETWEEN = ("import os,subprocess,sys\n"
           "if os.environ.get('FM_STARTED'): open(os.environ['FM_STARTED'],'w').write('started')\n"
           "r=subprocess.run(sys.argv[1:],input=sys.stdin.read(),capture_output=True,text=True,encoding='utf-8')\n"
           "sys.stdout.write(r.stdout);sys.stderr.write(r.stderr);sys.exit(r.returncode)\n")
# The same for Windows' own shell, as a script: says that it started, then starts the hook as
# its own child. The two paths come in through the environment, so that a path with spaces,
# quotes' rules or letters outside ASCII never has to be written into the script or onto cmd's
# command line (run on one Windows laptop: case U1 in step 1, and step 2).
CMD_BETWEEN = ('@echo off\r\n'
               'if defined FM_STARTED echo started>"%FM_STARTED%"\r\n'
               '"%FM_BETWEEN_PYTHON%" -I "%FM_BETWEEN_HELPER%" hook\r\n'
               'exit /b %ERRORLEVEL%\r\n')
# Starts what follows with its input and output on files, and is gone at once.
LEAVER = ("import os,subprocess,sys\n"
          "if os.environ.get('FM_STARTED'): open(os.environ['FM_STARTED'],'w').write('started')\n"
          "subprocess.Popen(sys.argv[3:],stdin=open(sys.argv[1],'rb'),stdout=open(sys.argv[2],'wb'),stderr=subprocess.DEVNULL)\n"
          "os._exit(0)\n")
# Waits until it has been left behind, then becomes the hook (same process, new program).
LATE = "import os,sys,time\ntime.sleep(0.4)\nos.execv(sys.argv[1],sys.argv[1:])\n"


def load(path):
    spec = importlib.util.spec_from_file_location("fm_helper", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def left_behind(python, hook, stdin, env, adopt):
    """The hook as a process whose own parent has exited. Returns (exit code or None, output)."""
    if not sys.platform.startswith("linux"):
        sys.exit(7)
    if adopt:
        import ctypes
        if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
            sys.exit(7)
    folder = own_folder()
    fin, fout = os.path.join(folder, "in"), os.path.join(folder, "out")
    with open(fin, "w", encoding="utf-8") as f:
        f.write(stdin)
    subprocess.run([python, "-I", "-c", LEAVER, fin, fout, python, "-I", "-c", LATE, *hook], env=env, timeout=20)
    code = None
    deadline = time.time() + 8
    while adopt and code is None and time.time() < deadline:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)  # the left-behind hook is this process's child now
            if pid:
                code = os.waitstatus_to_exitcode(status)
        except ChildProcessError:
            break
        time.sleep(0.05)
    if not adopt:
        time.sleep(1.6)  # nobody here can wait for it: give it time to answer
    with open(fout, encoding="utf-8") as f:
        return code, f.read()


def own_folder():
    """A new folder for what the stand-in has to put on disk (a small script, a copy of a
    program): inside the test run's own folder, beside the file FM_STARTED names, so that a run
    leaves nothing in the system's temporary folder. Only without FM_STARTED is it made there."""
    started = os.environ.get("FM_STARTED")
    beside = os.path.dirname(started) if started else ""
    return tempfile.mkdtemp(prefix="standin-", dir=beside if beside and os.path.isdir(beside) else None)


def main():
    helper = os.environ["FM_HELPER"]
    fm = load(helper)
    stdin = sys.stdin.read()
    mark = os.environ.get("FM_MARK", "none")
    if mark != "none":
        me = {}
        if fm.proof_kind() != "none":
            me = {"pid": os.getpid(), "start": fm.process(os.getpid())[0]}
        me.update(json.loads(mark))
        me = {k: v for k, v in me.items() if v is not None}
        path = os.environ["FM_MARK_PATH"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(me))
    env = dict(os.environ)
    env.pop("FIVE_MOVES_GATE", None)
    if os.environ.get("FM_TOKEN", "none") != "none":
        env["FIVE_MOVES_GATE"] = os.environ["FM_TOKEN"]
    python = os.environ.get("FM_PYTHON") or sys.executable
    posix = os.name != "nt"
    if os.environ.get("FM_REMOVE_SELF") == "1":
        if not posix:
            sys.exit(7)  # Windows does not let a running program's file be deleted
        os.remove(sys.executable)
    hook = [python, "-I", helper, "hook"]
    shape = os.environ.get("FM_SHAPE", "direct")
    if shape in ("orphan", "adopted"):
        code, out = left_behind(python, hook, stdin, env, shape == "adopted")
        sys.stdout.write(out)
        sys.exit(0 if code is None else code)
    if shape == "direct":
        cmd = hook
    elif shape == "nested":
        cmd = [python, "-I", "-c", BETWEEN, *hook]
    elif shape == "shell" and posix:
        cmd = ["sh", "-c", '[ -n "$FM_STARTED" ] && echo started > "$FM_STARTED"; "$@"; exit $?', "sh", *hook]
    elif shape == "shell":
        folder = own_folder()
        script = os.path.join(folder, "between.cmd")
        with open(script, "w", encoding="ascii", newline="") as f:
            f.write(CMD_BETWEEN)
        env["FM_BETWEEN_PYTHON"], env["FM_BETWEEN_HELPER"] = python, helper
        # One whole command line, as cmd wants it: with /s, cmd drops the outermost pair of
        # quotes and takes the rest as it stands, so the script's path may hold spaces.
        cmd = '"%s" /d /s /c ""%s""' % (os.environ.get("COMSPEC", "cmd.exe"), script)
    elif shape == "exec":
        if not posix:
            sys.exit(7)
        cmd = ["sh", "-c", '[ -n "$FM_STARTED" ] && echo started > "$FM_STARTED"; exec "$@"', "sh", *hook]
    elif shape in ("copy", "link"):
        if not posix:
            sys.exit(7)  # a copied python.exe does not start without the files beside it
        folder = own_folder()
        other = os.path.join(folder, "copy-of-the-program")
        shutil.copy2(os.path.realpath(python), other)
        if shape == "link":
            linked = os.path.join(folder, "link-to-the-program")
            os.link(other, linked)
            other = linked
        cmd = [other, "-I", "-c", BETWEEN, *hook]
    else:
        sys.exit(9)
    repeat = int(os.environ.get("FM_REPEAT", "0"))
    for _ in range(repeat):
        t0 = time.perf_counter()
        r = subprocess.run(cmd, input=stdin, env=env, **UTF8)
        if r.returncode != 0 or r.stdout.strip():
            sys.exit(8)
        print(round((time.perf_counter() - t0) * 1000, 2))
    if repeat:
        sys.exit(0)
    r = subprocess.run(cmd, input=stdin, env=env, **UTF8)
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
