#!/usr/bin/env python3
"""Checks, with no Claude Code and no network, that the repository's own pages and files agree with each other,
so that a page cannot fall behind unseen:

  - the plugin's version (plugin.json) is the one the pages and the front page's example name;
  - the Claude Code version the plugin was tested on is the same in the main part, the helper and the
    workflow, and the pages name it; the lowest version the pages name is the one plugin.json asks for;
  - every link between the pages leads to a file of the repository, and every link to a heading leads to a
    heading of that page;
  - every message that says work stays refused gives the command that turns the plugin off, and both front
    pages give it;
  - both front pages name every command the plugin makes;
  - the front page's removal starts with the two uninstall lines; the optional move of the copies (on
    docs/REMOVING_SAVED_COPIES.md) deletes nothing and stops at the first error;
  - no page holds a "GOES HERE" or "GO HERE" marker in square brackets.

    python -X utf8 kit/agree.py       prints one line per check and ends with 0 only when every check held

offline.py test runs it too, into agree.txt.
"""
import sys
sys.dont_write_bytecode = True
import json, os, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PAGES = ["README.md", "five-moves/README.md"] + sorted("docs/" + n for n in os.listdir(os.path.join(ROOT, "docs")) if n.endswith(".md"))
OFF = "claude plugin disable five-moves@grantwilliams-ai"
REPO_URL = "https://github.com/grantwilliams-ai/five-moves"
# The pages the repository ships (Markdown and HTML, the kit's old builds apart), for the marker check (tenth pass E4).
SHIPPED_PAGES = ["CONTRIBUTING.md", "README.md", "SECURITY.md", "docs/CREDITS.md", "docs/DAILY_USE.md", "docs/HISTORY.md", "docs/HOW_IT_WORKS.md",
                 "docs/LIMITS.md", "docs/REMOVING_SAVED_COPIES.md", "docs/REPORTING.md", "docs/RUNNER.md", "docs/TESTING.md", "docs/THE_OFFER.md",
                 "docs/USING_ON_WINDOWS.md", "docs/WINDOWS.md", "docs/WINDOWS_RUNS.md", "five-moves/README.md",
                 "kit/WINDOWS.md", "kit/reading/Archive sample.html", "kit/reading/Helper sample.html"]


def text(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def one(pattern, source, what):
    m = re.findall(pattern, source)
    if len(set(m)) != 1:
        raise SystemExit(f"agree.py cannot read {what}: {m!r}")
    return m[0]


def slug(heading):
    """GitHub's anchor for a heading: lower case, marks other than letters, digits, spaces, - and _ left out,
    spaces as -."""
    h = re.sub(r"[`*_]", "", heading.strip()).lower()
    h = re.sub(r"[^\w\- ]", "", h)
    return h.replace(" ", "-")


def anchors(page):
    out = set()
    for line in text(page).splitlines():
        m = re.match(r"^#{1,6} (.+?)\s*$", line)
        if m:
            out.add(slug(m.group(1)))
    return out


def links(page):
    """(target, line number) of every Markdown link and HTML href in a page, code blocks left out."""
    found, fenced = [], False
    for n, line in enumerate(text(page).splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        for m in re.finditer(r"\]\(([^)\s]+)\)|href=\"([^\"]+)\"", line):
            found.append((m.group(1) or m.group(2), n))
    return found


def main():
    results = []

    def check(ok, what, seen=None):
        results.append(ok)
        print(("HELD   " if ok else "MISSED ") + what + ("" if ok or seen is None else f"  (saw: {seen})"))

    plugin = json.loads(text("five-moves/.claude-plugin/plugin.json"))
    version = plugin["version"]
    short = ".".join(version.split(".")[:2])
    lowest = one(r">=(\d+\.\d+\.\d+)", plugin["engines"]["claude-code"], "plugin.json's engines")
    ts, py = text("five-moves/hooks/register.ts"), text("five-moves/hooks/fm.py")
    flow = text(".github/workflows/run-one-check.yml")
    tested = one(r"const TESTED_ON = '([0-9.]+)'", ts, "TESTED_ON in register.ts")

    # Versions.
    check(one(r'TESTED_ON = "([0-9.]+)"', py, "TESTED_ON in fm.py") == tested, f"the helper's tested version is the main part's ({tested})")
    check(one(r"CLAUDE_TESTED: '([0-9.]+)'", flow, "CLAUDE_TESTED") == tested, f"the workflow's tested version is the main part's ({tested})")
    listed = re.findall(r"const TESTED = \[([^\]]*)\]", ts)
    tested_list = re.findall(r"'(\d+\.\d+\.\d+)'", listed[0].replace("TESTED_ON", f"'{tested}'")) if listed else [tested]
    check(lowest in tested_list, f"the lowest version plugin.json asks for ({lowest}) is one the plugin was tested on", tested_list)
    for page in ("README.md", "five-moves/README.md"):
        t = text(page)
        check(f"Claude Code {lowest} or later" in t, f"{page} asks for Claude Code {lowest} or later, as plugin.json does")
        check(all(v in t for v in tested_list) and f"tested on {tested}" in t, f"{page} names every version the plugin was tested on, {tested} first", tested_list)
        check(f"Five Moves {version} is ready." in t, f"{page}'s example of the first start names version {version}")
    check(text("five-moves/README.md").startswith(f"# Five Moves (v{short})"), f"the plugin's own page is titled for v{short}")
    # v1.23: every distributed build has its own version. The main part's own first line names the manifest's version,
    # the history has an entry for it, and it is newer than every earlier build the kit keeps (kit/old).
    check(f"(plugin version {version})" in ts.splitlines()[2], f"register.ts's opening names plugin version {version}", ts.splitlines()[2][:90])
    check(re.search(r"(?m)^## v" + re.escape(short) + r" \(", text("docs/HISTORY.md")) is not None and version in text("docs/HISTORY.md"),
          f"docs/HISTORY.md has an entry for v{short} that names {version}")
    as_tuple = lambda v: tuple(int(x) for x in v.split("."))
    older = []
    old_root = os.path.join(ROOT, "kit", "old")
    for name in sorted(os.listdir(old_root)) if os.path.isdir(old_root) else []:
        manifest = os.path.join(old_root, name, "five-moves", ".claude-plugin", "plugin.json")
        if os.path.isfile(manifest):
            older.append(json.load(open(manifest, encoding="utf-8"))["version"])
    check(bool(older) and all(as_tuple(version) > as_tuple(v) for v in older), f"{version} is newer than every earlier build the kit keeps", older)
    for page in PAGES:
        if page.startswith("docs/") and page != "docs/RUNNER.md":
            check(f"Five Moves, v{short}." in text(page), f"{page} says it is for v{short}")

    # Links.
    for page in PAGES:
        here = os.path.dirname(page)
        for target, line in links(page):
            if target.startswith(("http://", "https://", "mailto:")):
                if target.startswith(REPO_URL + "/blob/main/"):
                    path = target[len(REPO_URL + "/blob/main/"):].split("#")[0]
                    check(os.path.exists(os.path.join(ROOT, path)), f"{page}:{line} links to {path}, which is in the repository")
                elif target.startswith(REPO_URL + "#"):
                    name = target.split("#", 1)[1]
                    check(name == "readme" or name in anchors("README.md"), f"{page}:{line} links to the front page's heading #{name}")
                continue
            path, _, name = target.partition("#")
            full = os.path.normpath(os.path.join(here, path)) if path else page
            exists = os.path.exists(os.path.join(ROOT, full))
            check(exists, f"{page}:{line} links to {full}, which is in the repository")
            if exists and name and full.endswith(".md"):
                check(name in anchors(full), f"{page}:{line} links to the heading #{name} of {full}", sorted(anchors(full))[:12])

    # The command that turns the plugin off.
    for name, source in (("register.ts", ts), ("fm.py", py)):
        lines = [l for l in source.splitlines() if not re.match(r"\s*(//|#)", l)]
        bare = [l.strip()[:90] for l in lines if re.search(r"(?i)repair or remove the plugin|without the plugin", l) and OFF not in l and "command failed" not in l]
        check(not bare, f"every message in {name} that says work stays refused gives the command that turns the plugin off", bare)
        check(sum(OFF in l for l in lines) >= 5, f"{name} gives that command in its messages")
    for page in ("README.md", "five-moves/README.md"):
        check(OFF in text(page), f"{page} gives the command that turns the plugin off")

    # The commands.
    names = sorted(set(re.findall(r"const CMD_[A-Z]+ = '(fm-[a-z-]+)'", ts)))
    for page in ("README.md", "five-moves/README.md"):
        t = text(page)
        check(all(f"| `/{n}`" in t for n in names), f"{page}'s table names every command the plugin makes ({', '.join(names)})", [n for n in names if f"| `/{n}`" not in t])

    # 2026-12-10 (install gap): the install line gives the Python setting at once, so that conversations already open in
    # the desktop app take work. Both front pages give the same lines, for Linux and for Windows (PowerShell); kit/try_it.py
    # types the Linux ones as the front page gives them.
    def install_blocks(page):
        t = text(page)
        return {lang: [ln.strip() for blk in re.findall(r"^```" + lang + r"\n(.*?)^```", t, re.M | re.S) for ln in blk.splitlines()
                       if ln.strip().startswith(("claude plugin install", "claude plugin marketplace add", "python3 ", "py "))]
                for lang in ("bash", "powershell")}
    # Second step: Python itself checks its version and starts `claude plugin install` with an argument list, so a missing
    # or too old Python installs nothing (third step: nor one that does not give its full path). These are the exact lines, character for character.
    linux_line = 'python3 -I -c \'import pathlib,sys,shutil,subprocess; p=getattr(sys,"_base_executable",None) or sys.executable; c=shutil.which("claude"); m="Five Moves needs Python 3.10 or later; this one is "+sys.version.split()[0]+", so nothing was installed." if sys.version_info<(3,10) else "Five Moves could not find where this Python is, so nothing was installed." if not p or not pathlib.Path(p).is_absolute() else "" if c else "This terminal does not find claude, so nothing was installed."; sys.exit(m or subprocess.call([c,"plugin","install","five-moves@grantwilliams-ai","--config","python="+p]))\''
    win_line = 'py -3 -I -c "import pathlib,sys,shutil,subprocess; p=sys.executable; c=shutil.which(\'claude\'); m=\'Five Moves needs Python 3.10 or later; this one is \'+sys.version.split()[0]+\', so nothing was installed.\' if sys.version_info<(3,10) else \'Five Moves could not find where this Python is, so nothing was installed.\' if not p or not pathlib.Path(p).is_absolute() else \'\' if c else \'This terminal does not find claude, so nothing was installed.\'; sys.exit(m or subprocess.call([c,\'plugin\',\'install\',\'five-moves@grantwilliams-ai\',\'--config\',\'python=\'+p]))"'
    # The two lines say and do the same, apart from how Python is started and which of its names is given (Linux: the
    # helper's own expression, fm.py real_python(); Windows: sys.executable, which a Store Python can start), and the
    # quotes: third step, the Linux line is in single quotes outside and double quotes inside (literal text in sh, bash,
    # zsh and fish alike), the Windows line the other way round (Windows PowerShell 5.1 does not pass a " inside an
    # argument on to a program). So the Linux line is compared with its two quote characters swapped.
    same = lambda line, start, expr: line.replace(start, "<python>", 1).replace(expr, "<path>", 1)
    swapped = linux_line.translate(str.maketrans({"'": '"', '"': "'"}))
    check(same(swapped, "python3 -I -c", "getattr(sys,'_base_executable',None) or sys.executable") == same(win_line, "py -3 -I -c", "sys.executable")
          and linux_line.startswith("python3 -I -c '") and linux_line.endswith("'") and linux_line.count("'") == 2
          and "getattr(sys, \"_base_executable\", None) or sys.executable" in text("five-moves/hooks/fm.py"),
          "the Linux and Windows install lines are the same program, apart from how Python is started, which of its names is given, and the quotes (the Linux line in single quotes outside, with no single quote inside)")
    for page in ("README.md", "five-moves/README.md"):
        got = install_blocks(page)
        check(got["bash"][:2] == ["claude plugin marketplace add grantwilliams-ai/five-moves", linux_line] and got["powershell"][:1] == [win_line],
              f"{page} gives the install lines that set the Python at once, for Linux and for Windows", got)
        flat = " ".join(text(page).split())
        check("Conversations already open in the Claude desktop app take no messages until Five Moves has its Python setting" in flat
              and "finds no Python 3.10 or later, it stops and installs nothing" in flat and "`claude plugin install five-moves@grantwilliams-ai`" in flat,
              f"{page} says, beside the install lines, that a line with no usable Python installs nothing, gives the plain line, and that open conversations wait for the Python setting")
    check("front_page_lines()" in text("kit/try_it.py") and "claude plugin install five-moves@" not in text("kit/try_it.py"),
          "kit/try_it.py types the front page's own install lines, and has none of its own")

    # v1.24 third pass (E13): the old rules do not come back on a current page (the history page keeps its history).
    STALE = ["counts only when accepted through the terminal app's message box", "typed by itself in the terminal's message box",
             "and other prompts sent by a script are refused", "names the one command that sets it", "Which of the four commands exist",
             "fifteen to twenty lines", "In the desktop app and in VS Code, a command may not arrive", "refuses every message in the app",
             'wait for "Five Moves', "Commands answered in this launch"]
    # 2026-12-09 (front page F4): "Five Moves works in the Claude desktop app" left this list. The front page now says, on
    # purpose, that this release runs in the desktop app; the try by hand is the project manager's marker on that page.
    found = [(page, old) for page in PAGES if not page.endswith("HISTORY.md") for old in STALE if old in " ".join(text(page).split())]
    check(not found, "no current page says the old terminal-only rules or the old first-start step", found)

    # v1.24 second pass (D5): the words said where there is no terminal are the same pairs, in the same order, in the
    # main part (NO_TERMINAL_WORDS in register.ts) and in the helper (NO_TERMINAL_WORDS in fm.py).
    pair = r'"((?:[^"\\]|\\.)*)",\s*"((?:[^"\\]|\\.)*)"'
    ts_block = ts.split("export const NO_TERMINAL_WORDS", 1)[-1].split("\n]\n", 1)[0]
    py_block = py.split("\nNO_TERMINAL_WORDS = [", 1)[-1].split("\n]\n", 1)[0]
    ts_pairs = re.findall(r"\[" + pair + r"\]", ts_block)
    py_pairs = re.findall(r"\(" + pair + r"\)", py_block)
    check(len(ts_pairs) >= 10 and ts_pairs == py_pairs, f"the words for no terminal are the same {len(ts_pairs)} pairs, in the same order, in register.ts and fm.py",
          [p for p in ts_pairs if p not in py_pairs] + [p for p in py_pairs if p not in ts_pairs])

    # Sixth pass H2 (Astra 2): where the testing page's "This build" names a Windows run, no page says this build
    # has not run on Windows.
    build = text("docs/TESTING.md").split("## This build", 1)[-1].split("\n## ", 1)[0]
    if re.search(r"\nWindows \(|On the Windows 11 laptop", build):
        for page in ("README.md", "docs/LIMITS.md", "five-moves/README.md", "docs/USING_ON_WINDOWS.md"):
            flat = " ".join(text(page).split())
            stale = re.findall(r"[^.]{0,60}(?:has not been run on Windows|it has not been run on Windows|has not run on Windows yet|as it is now has not been run)[^.]{0,20}", flat)
            check(not stale, f"{page} does not say this build has not run on Windows (the testing page has its Windows run)", stale)

    # Sixth pass H1 (Astra 1): the front page's removal keeps the copies by default; the optional move goes to a new
    # folder and stops at the first error; the delete is a step of its own; the last /fm-open comes before /exit.
    # 2026-12-09 (front page F4): the two uninstall lines and the /fm-open before /exit stay on the front page; the
    # optional move and the delete moved, word for word, to docs/REMOVING_SAVED_COPIES.md, and are checked there.
    rem = text("README.md").split("## Removing it", 1)[-1].split("\n## ", 1)[0]
    blocks = re.findall(r"```(\w+)\n(.*?)```", rem, re.S)
    first = [b.strip() for _, b in blocks[:2]]
    kept = text("docs/REMOVING_SAVED_COPIES.md")
    check("](../README.md#removing-it)" in kept and "](docs/REMOVING_SAVED_COPIES.md)" in rem, "the front page's removal and docs/REMOVING_SAVED_COPIES.md link to each other")
    blocks = re.findall(r"```(\w+)\n(.*?)```", kept, re.S)
    check(first == ["claude plugin uninstall five-moves@grantwilliams-ai", "claude plugin marketplace remove grantwilliams-ai"],
          "the front page's removal starts with the two uninstall lines and nothing else", first)
    check(rem.find("/fm-open") != -1 and rem.find("/fm-open") < rem.find("/exit"), "the last /fm-open is offered before /exit and the uninstall")
    moves = [b for _, b in blocks if re.search(r"\bmv\b|Move-Item", b)]
    check(len(moves) == 2 and not any(re.search(r"rm -rf|Remove-Item", b) for b in moves),
          "the optional moves (Linux and PowerShell) delete nothing; the delete is a block of its own", moves)
    check(any('mkdir "$dest" &&' in b and "mkdir -p" not in b for b in moves), "on Linux the move needs a new folder and stops at the first error (&&)")
    check(any("-ErrorAction Stop" in b and "try {" in b and "-Force" not in b for b in moves), "in PowerShell the move needs a new folder and stops at the first error")
    if os.name != "nt" and moves:
        import subprocess, tempfile
        line = [l for l in moves[0].splitlines() if l.strip()][0]
        with tempfile.TemporaryDirectory() as home:
            src = os.path.join(home, ".claude", "five-moves")
            os.makedirs(os.path.join(src, "archives", "s1"))
            os.makedirs(os.path.join(home, "five-moves-kept", "archives"))  # a destination left from an earlier try
            rc = subprocess.run(["bash", "-c", line], env={"HOME": home, "PATH": os.environ.get("PATH", "")}, capture_output=True).returncode
            check(rc != 0 and os.path.isdir(os.path.join(src, "archives", "s1")),
                  "run in a throwaway home where five-moves-kept is already there, the Linux move stops and moves nothing", rc)

    # Tenth pass T7, C10, E4: a release does not ship a page that still holds a "GOES HERE" or "GO HERE" marker in square
    # brackets. The pages read: the Markdown and HTML files Git tracks, where Git's top folder is this project's own
    # (the kit's old builds apart); elsewhere (an exported copy, perhaps inside another repository) the shipped pages
    # named in SHIPPED_PAGES, each of which must be there. Where Git is used, every page it tracks must be named there too.
    import subprocess
    git = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, timeout=60, check=True).stdout
    try:
        is_ours = os.path.realpath(git("rev-parse", "--show-toplevel").decode("utf-8").strip()) == os.path.realpath(ROOT)
        tracked = git("ls-files", "-z").decode("utf-8").split("\0") if is_ours else []
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        is_ours, tracked = False, []
    from_git = sorted(p for p in tracked if p.endswith((".md", ".html")) and not p.startswith("kit/old/"))
    pages = from_git if is_ours else SHIPPED_PAGES
    gaps = [p for p in SHIPPED_PAGES if not os.path.isfile(os.path.join(ROOT, p))] + ([p for p in from_git if p not in SHIPPED_PAGES] if is_ours else [])
    markers = []
    for page in pages:
        if os.path.isfile(os.path.join(ROOT, page)):
            t = text(page)
            markers += [f"{page}:{t.count(chr(10), 0, m.start()) + 1}" for m in re.finditer(r"\[[^\[\]]*(?:\bGO(?:ES)?\s+HERE\b|\bplaceholder\b)[^\[\]]*\]", t)]
    check(not markers and not gaps, f"no page holds a GOES HERE or GO HERE marker in square brackets ({len(markers)} found)", markers + [f"not as listed: {p}" for p in gaps])

    held = sum(results)
    print(f"CHECKS: {len(results)}. {held} held, {len(results) - held} missed.")
    return 0 if held == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
