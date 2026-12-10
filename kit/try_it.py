#!/usr/bin/env python3
"""Try Five Moves by hand, with no account and no real model.

    python3 kit/try_it.py                  (Linux or macOS; Python 3.10 or later, git, Claude Code)
    python3 kit/try_it.py --claude FILE    the Claude Code program to use (default: claude on PATH)
    python3 kit/try_it.py --auto           also type the two install lines for you

It opens a terminal shell of its own, in which Claude Code:
  - has an empty config folder and home folder of their own (made new in the system's temporary
    folder), so nothing of your own Claude Code is read or changed, and no login is needed;
  - talks to the kit's scripted stand-in on 127.0.0.1 instead of a model. Nothing is sent anywhere.
  - finds "grantwilliams-ai/five-moves" in a local copy of this repository: the shell's own git
    settings send that address there, so the front page's install lines work as written, and nothing
    is asked of GitHub.

In that shell, follow the front page (README.md): type the two install lines, then `claude`. The
stand-in answers by turns, the same whatever you type:
  1st message: it says hello;
  2nd message: it pauses the session (as an agent can). Try a message: it is dropped. Look at the line
               under the prompt. Claude Code may put your unsent text back in the box. Copy it first if
               you want to keep it, then empty the box (Ctrl+U in most terminals), then type /fm-status,
               and in the same way /fm-release;
  3rd message: it says thank you;
  4th message: it archives the session. /fm-release reopens it, or /clear starts a new one.
Type /exit to leave Claude Code, then `exit` to leave the shell. Everything this made is in one
folder; at the end the launcher prints the one line that deletes it. If a step of the set-up fails,
cannot start or runs out of time, the launcher stops and says which. If the terminal is closed, the
stand-in is stopped as well.
"""
import sys
sys.dont_write_bytecode = True
import argparse, json, os, pathlib, re, shlex, shutil, signal, subprocess, tempfile

KIT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(KIT, ".."))
sys.path.insert(0, KIT)
from harness import PAUSE, ARCHIVE, start_standin  # noqa: E402

NAMES = json.load(open(os.path.join(REPO, "names.json"), encoding="utf-8"))
SCRIPT = {"main": [
    [{"text": "Hello. I am the kit's stand-in, not a real model: I answer by turns. Send me one more message and I will pause this session, as an agent can."}],
    [{"tool": PAUSE["tool"], "input": {"note": "This is the stand-in pausing, as the second message asks."}}],
    [{"text": "Thank you for releasing the session. Send me one more message and I will archive it."}],
    [{"tool": ARCHIVE["tool"], "input": {"note": "The stand-in archives the session now."}}],
]}


def front_page_lines():
    """The front page's install lines for Linux and macOS, as the page gives them: every line of the
    ```bash blocks of its section "1. Add the plugin" (the PowerShell block is for Windows)."""
    readme = open(os.path.join(REPO, "README.md"), encoding="utf-8").read()
    m = re.search(r"^### 1\. Add the plugin[ \t]*\n(.*?)(?=^#{2,3} )", readme, re.M | re.S)
    return [ln.strip() for block in re.findall(r"^```bash\n(.*?)^```", m.group(1) if m else "", re.M | re.S)
            for ln in block.splitlines() if ln.strip()]


def git(*args, cwd, home):
    return ["git", "-c", "user.name=try", "-c", "user.email=try@localhost", "-c", "init.defaultBranch=main", *args], \
        dict(cwd=cwd, env={"PATH": os.environ.get("PATH", ""), "HOME": home, "GIT_CONFIG_NOSYSTEM": "1"}, capture_output=True, text=True, timeout=60)


def must(step, what):
    """Run one step of the set-up. Stop at a step that failed, could not start or ran out of time, and
    say which."""
    argv, opts = step
    try:
        r = subprocess.run(argv, **opts)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"Stopped: {what} ran out of time (more than {opts.get('timeout')} seconds).")
    except OSError as err:
        raise SystemExit(f"Stopped: {what} could not start ({err}).")
    if r.returncode != 0:
        raise SystemExit(f"Stopped: {what} failed ({(r.stderr or r.stdout or '').strip()[-300:] or 'exit code ' + str(r.returncode)}).")
    return r


def stop(made):
    """The one way the stand-in is stopped: only the one this launcher started, and waited for."""
    srv = made.pop("srv", None)
    if srv is not None and srv.poll() is None:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
            srv.wait(timeout=10)


def run(made):
    p = argparse.ArgumentParser(description="Try Five Moves by hand, with no account and no real model.")
    p.add_argument("--claude", default=shutil.which("claude"), help="the Claude Code program to use")
    p.add_argument("--auto", action="store_true", help="type the two install lines for me")
    a = p.parse_args()
    if os.name == "nt":
        sys.exit("This launcher is for Linux and macOS. On Windows, see docs/WINDOWS.md.")
    if not a.claude or not os.path.isfile(a.claude):
        sys.exit("Claude Code was not found. Give it with --claude FILE.")
    if not shutil.which("git"):
        sys.exit("git was not found; it is needed for the local copy of the repository.")
    top = made["top"] = tempfile.mkdtemp(prefix="five-moves-try-")
    # Said before the trial, not only after it.
    print(f"This trial keeps everything it makes in {top}; it is not deleted for you. To delete it afterwards, run:\n  rm -rf {shlex.quote(top)}")
    cfg, home, ws, up = (os.path.join(top, d) for d in ("cfg", "home", "ws", "upstream"))
    for d in (cfg, home, ws, up):
        os.makedirs(d)
    # The local copy of the repository: the marketplace file and the plugin, as published.
    work = os.path.join(up, "work")
    os.makedirs(work)
    shutil.copytree(os.path.join(REPO, ".claude-plugin"), os.path.join(work, ".claude-plugin"))
    shutil.copytree(os.path.join(REPO, "five-moves"), os.path.join(work, "five-moves"), ignore=shutil.ignore_patterns("types", "*.test.ts"))
    must(git("init", "-q", cwd=work, home=home), "making the local copy (git init)")
    must(git("add", "-A", cwd=work, home=home), "making the local copy (git add)")
    must(git("commit", "-qm", "release", cwd=work, home=home), "making the local copy (git commit)")
    bare = os.path.join(up, "repo.git")
    must(git("clone", "-q", "--bare", work, bare, cwd=up, home=home), "making the local copy (git clone)")
    uri = pathlib.Path(bare).as_uri()
    # The repository's address, in each spelling Claude Code may use (it tries SSH first, then
    # HTTPS), leads to the local copy; and this git reaches nothing else: every other protocol is
    # refused, so no address can lead out to the network.
    repo = NAMES["repository"]
    spellings = [f"https://github.com/{repo}.git", f"https://github.com/{repo}", f"git@github.com:{repo}.git", f"git@github.com:{repo}",
                 f"ssh://git@github.com/{repo}.git", f"ssh://git@github.com/{repo}"]
    with open(os.path.join(home, ".gitconfig"), "w", encoding="utf-8") as f:
        f.write(f'[url "{uri}"]\n' + "".join(f"\tinsteadOf = {x}\n" for x in spellings)
                + '[protocol]\n\tallow = never\n[protocol "file"]\n\tallow = always\n')
    must(git("ls-remote", f"git@github.com:{repo}.git", cwd=up, home=home), "checking that the repository's address leads to the local copy")
    # Claude Code's first-run screens are skipped for this folder only.
    with open(os.path.join(cfg, ".claude.json"), "w", encoding="utf-8") as f:
        json.dump({"hasCompletedOnboarding": True, "theme": "dark", "numStartups": 5,
                   "projects": {ws: {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}}}, f)
    script = os.path.join(top, "stand-in-script.json")
    with open(script, "w", encoding="utf-8") as f:
        json.dump(SCRIPT, f)
    # The handlers are set before the stand-in starts, so a closed terminal at any
    # moment from here on still stops it (the finally in main).
    def closed(signum, frame):
        raise SystemExit(f"Stopped: the terminal was closed (signal {signum}).")
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, closed)
    try:
        srv, port = start_standin(script, os.path.join(top, "stand-in-log.jsonl"))
    except Exception as err:
        raise SystemExit(f"Stopped: starting the kit's stand-in for the model failed ({err}).")
    made["srv"] = srv
    bindir = os.path.join(top, "bin")
    os.makedirs(bindir)
    os.symlink(os.path.abspath(a.claude), os.path.join(bindir, "claude"))
    # The front page's second line starts python3. In this shell HOME is the trial's own, so a version manager's
    # stand-in (pyenv, asdf, mise) cannot find its versions. Third step: the Python running this launcher, the program
    # itself, is linked as python3 in the trial's own bin folder (first on its PATH), so the line starts that one, and
    # nothing else in that Python's folder comes before the PATH it had.
    own = getattr(sys, "_base_executable", None) or sys.executable or ""
    if os.path.isabs(own) and os.path.isfile(own):
        os.symlink(own, os.path.join(bindir, "python3"))
    env = {"PATH": os.pathsep.join([bindir, os.environ.get("PATH", "")]), "HOME": home, "CLAUDE_CONFIG_DIR": cfg,
           "TERM": os.environ.get("TERM", "xterm-256color"), "USER": os.environ.get("USER", "user"), "LANG": os.environ.get("LANG", "C.UTF-8"),
           "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{port}", "ANTHROPIC_AUTH_TOKEN": "no-real-key",
           "ANTHROPIC_MODEL": "claude-sonnet-5-5", "ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-5-5", "ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-sonnet-5-5",
           "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-sonnet-5-5", "CLAUDE_CODE_SUBAGENT_MODEL": "claude-sonnet-5-5",
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1",
           "DISABLE_ERROR_REPORTING": "1", "DISABLE_BUG_COMMAND": "1", "GIT_CONFIG_NOSYSTEM": "1", "PS1": "(five-moves try) $ "}
    print(f"A shell of its own, in {ws}. Claude Code there has an empty config and home, and talks to the stand-in.")
    lines = front_page_lines()
    if len(lines) != 2:
        raise SystemExit(f"Stopped: the front page's install section does not give two lines for Linux ({lines}).")
    if a.auto:
        for line in lines:
            # Run as the page gives it, by the shell: the second line starts python3, which checks itself and starts claude.
            print("$ " + line)
            must((["/bin/sh", "-c", line], dict(cwd=ws, env=env, timeout=300)), line + " (its output is above)")
        print("Now type: claude")
    else:
        print("Type the front page's lines here, one at a time:")
        for line in lines:
            print("  " + line)
        print("  claude")
    print("When the agent has paused: Claude Code may put your unsent text back in the box. Copy it first if you")
    print("want to keep it, then empty the box (Ctrl+U in most terminals), then type /fm-status or /fm-release.")
    print("Type exit to leave this shell.")
    # The shell starts without its own start files where it has a switch for that (bash
    # --norc, zsh -f; fish, ksh and others with what they have), and one that cannot start is named.
    shell = os.environ.get("SHELL") or "/bin/sh"
    name = os.path.basename(shell)
    quiet = {"bash": ["--norc", "--noprofile"], "zsh": ["-f"], "fish": ["--no-config"]}.get(name, [])
    try:
        r = subprocess.run([shell, *quiet, "-i"], cwd=ws, env=env)
    except OSError as err:
        raise SystemExit(f"Stopped: the shell ({shell}) could not start ({err}).")
    if r.returncode not in (0, 130):
        print(f"(The shell ended with exit code {r.returncode}.)")


def main():
    made = {}
    try:
        run(made)
    finally:
        stop(made)
        if made.get("top"):
            print(f"Everything this made is in {made['top']}. To delete it, run:\n  rm -rf {shlex.quote(made['top'])}")


if __name__ == "__main__":
    main()
