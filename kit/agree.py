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
  - both front pages name every command the plugin makes.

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

    held = sum(results)
    print(f"CHECKS: {len(results)}. {held} held, {len(results) - held} missed.")
    return 0 if held == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
