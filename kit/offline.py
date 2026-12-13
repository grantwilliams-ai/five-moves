#!/usr/bin/env python3
"""Runs the plugin's offline tests and its validation (claude plugin test, claude plugin validate)
the way the kit runs everything: with an empty home and config folder of their own, made first,
and nothing of the person's own environment. No model and no network are involved.

    python -X utf8 offline.py            both, into the results folder
    python -X utf8 offline.py test       the offline tests only (the main part's, the reading
                                         page's: kit/reading/test_reading.py, with this Python, the
                                         install line and Python note, the supervised runner's scoring, and
                                         kit/agree.py: that the pages and files agree)
    python -X utf8 offline.py validate   the validation only: of the plugin's folder, and of the
                                         marketplace (the repository's root, which lists the plugin)
    (--results FOLDER puts the output files in another folder, as for cases.py)

Each writes its whole output, as UTF-8, to a file in the results folder (offline_tests.txt,
validate.txt for the plugin, validate_marketplace.txt for the marketplace, reading_tests.txt for the
reading page's tests), notes in _offline.json
when that file was made and by which Claude Code, and prints the last lines. The exit code is 0 only
when what was run passed. Anything else on the command line is an error, and nothing is run.
"""
import sys
sys.dont_write_bytecode = True  # leave no __pycache__ folders in the kit or in the plugin
import json, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import KIT, PLUGIN, RESULTS, SCRATCH, UTF8, CLAUDE, base_env, claude_cmd, note_kit_file, without_results_option

MARKETPLACE = os.path.abspath(os.path.join(KIT, ".."))  # the repository's root: .claude-plugin/marketplace.json


def run(what, name, target=PLUGIN):
    folder = os.path.join(SCRATCH, "_offline_" + what)
    if os.path.exists(folder):
        shutil.rmtree(folder)
    for d in ("cfg", "home", "ws"):
        os.makedirs(os.path.join(folder, d))
    env = base_env(folder, 9)  # port 9: nothing listens there, and nothing here needs a model
    # The output goes straight into the file. Taken through a pipe, a long output (many
    # failed tests) was cut off at 64 KiB on Linux when the program ended.
    os.makedirs(RESULTS, exist_ok=True)
    started = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    note_kit_file(name)
    note_kit_file("_offline.json")
    with open(os.path.join(RESULTS, name), "wb") as f:
        p = subprocess.run([*claude_cmd(), "plugin", what, target], cwd=os.path.join(folder, "ws"), env=env,
                           stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=900)
    with open(os.path.join(RESULTS, name), encoding="utf-8", errors="replace") as f:
        text = f.read()
    tail = [line for line in text.splitlines() if line.strip()][-6:]
    # When each of the two files was made, and by which Claude Code, is written
    # down beside them (_offline.json), so that nobody has to go by the files' own times.
    note_path = os.path.join(RESULTS, "_offline.json")
    try:
        note = json.load(open(note_path, encoding="utf-8"))
    except Exception:
        note = {}
    version = subprocess.run([*claude_cmd(), "--version"], env=env, stdin=subprocess.DEVNULL, **UTF8).stdout.strip()
    note[name] = {"made_by": f"claude plugin {what}", "started": started, "finished": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "exit_code": p.returncode,
                  "claude_code": version, "folder": target}
    with open(note_path, "w", encoding="utf-8") as f:
        json.dump(note, f, indent=1)
    print(f"claude plugin {what}: started {started}, Claude Code {version}, exit code {p.returncode}; whole output in {os.path.join(RESULTS, name)}")
    for line in tail:
        print("    " + line)
    sys.stdout.flush()
    return p.returncode == 0


def run_reading():
    """The reading page's own tests and the one-page library's (kit/reading/test_*.py: unittest, Python alone), into
    reading_tests.txt."""
    name = "reading_tests.txt"
    os.makedirs(RESULTS, exist_ok=True)
    started = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    note_kit_file(name)
    note_kit_file("_offline.json")
    with open(os.path.join(RESULTS, name), "wb") as f:
        p = subprocess.run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", os.path.join(KIT, "reading"), "-p", "test_*.py", "-v"], cwd=os.path.join(KIT, "reading"),
                           stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=900)
    with open(os.path.join(RESULTS, name), encoding="utf-8", errors="replace") as f:
        tail = [line for line in f.read().splitlines() if line.strip()][-3:]
    note_path = os.path.join(RESULTS, "_offline.json")
    try:
        note = json.load(open(note_path, encoding="utf-8"))
    except Exception:
        note = {}
    note[name] = {"made_by": "kit/reading/test_reading.py and test_library.py", "started": started, "finished": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "exit_code": p.returncode, "python": sys.version.split()[0]}
    with open(note_path, "w", encoding="utf-8") as f:
        json.dump(note, f, indent=1)
    print(f"the reading page's tests: started {started}, exit code {p.returncode}; whole output in {os.path.join(RESULTS, name)}")
    for line in tail:
        print("    " + line)
    sys.stdout.flush()
    return p.returncode == 0


def run_suite(label, name, source, command):
    """Keep the suite's output and exit alongside the other offline results."""
    folder = os.path.dirname(os.path.join(MARKETPLACE, source))
    os.makedirs(RESULTS, exist_ok=True)
    note_kit_file(name)
    started = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    with open(os.path.join(RESULTS, name), "wb") as f:
        try:
            p = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=300)
            code = p.returncode
        except (OSError, subprocess.TimeoutExpired) as err:
            f.write((str(err) + "\n").encode("utf-8"))
            code = 1
    with open(os.path.join(RESULTS, name), encoding="utf-8", errors="replace") as f:
        tail = [line for line in f.read().splitlines() if line.strip()][-3:]
    note_path = os.path.join(RESULTS, "_offline.json")
    try:
        note = json.load(open(note_path, encoding="utf-8"))
    except Exception:
        note = {}
    note[name] = {"made_by": source, "started": started, "finished": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "exit_code": code}
    if command[0] == sys.executable:
        note[name]["python"] = sys.version.split()[0]
    with open(note_path, "w", encoding="utf-8") as f:
        json.dump(note, f, indent=1)
    print(f"{label}: started {started}, exit code {code}; whole output in {os.path.join(RESULTS, name)}")
    for line in tail:
        print("    " + line)
    sys.stdout.flush()
    return code == 0


def node_takes_typescript():
    """Whether there is a node program here that takes --experimental-transform-types (Node 22.7 and later). Asked of
    node itself with an empty program: an older node refuses the option, and its suite is then NOT RUN, not failed."""
    if not shutil.which("node"):
        return False
    try:
        return subprocess.run(["node", "--experimental-transform-types", "-e", ""], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def run_agree():
    """That the pages and files agree with each other (versions, the tested version, links, the command that
    turns the plugin off, the commands): kit/agree.py, Python alone, into agree.txt."""
    name = "agree.txt"
    os.makedirs(RESULTS, exist_ok=True)
    note_kit_file(name)
    with open(os.path.join(RESULTS, name), "wb") as f:
        p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", os.path.join(KIT, "agree.py")], cwd=KIT,
                           stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=300)
    with open(os.path.join(RESULTS, name), encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    note_path = os.path.join(RESULTS, "_offline.json")
    try:
        note = json.load(open(note_path, encoding="utf-8"))
    except Exception:
        note = {}
    note[name] = {"made_by": "kit/agree.py", "finished": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "exit_code": p.returncode, "python": sys.version.split()[0]}
    with open(note_path, "w", encoding="utf-8") as f:
        json.dump(note, f, indent=1)
    print(f"the pages agree: exit code {p.returncode}; whole output in {os.path.join(RESULTS, name)}")
    for line in [x for x in lines if x.startswith("MISSED")][:5] + lines[-1:]:
        print("    " + line)
    sys.stdout.flush()
    return p.returncode == 0


if __name__ == "__main__":
    if not CLAUDE:
        print("Claude Code (the claude command) was not found on this system; nothing was run.")
        sys.exit(2)
    which = without_results_option(sys.argv[1:]) or ["test", "validate"]
    # An unknown word is an error before anything runs (it ran nothing and ended with 0).
    unknown = [w for w in which if w not in ("test", "validate")]
    if unknown:
        print(f"Not something offline.py runs: {' '.join(unknown)}. It takes test, validate, or nothing (both). Nothing was run.")
        sys.exit(2)
    ok = True
    if "test" in which:
        ok = run("test", "offline_tests.txt") and ok
        ok = run_reading() and ok
        ok = run_suite("the install line", "install_line_tests.txt", "kit/test_install_line.py",
                       [sys.executable, "-I", "-B", "-X", "utf8", "test_install_line.py", "-v"]) and ok
        ok = run_suite("the kit scratch folder", "scratch_tests.txt", "kit/test_scratch.py",
                       [sys.executable, "-I", "-B", "test_scratch.py", "-v"]) and ok
        if node_takes_typescript():
            ok = run_suite("the Python note", "python_note_tests.txt", "kit/test_python_note.mjs",
                           ["node", "--experimental-transform-types", "test_python_note.mjs"]) and ok
        else:
            # This suite is run by the node program. Without it nothing of the suite is run, and that is said: neither passed nor failed.
            print("the Python note: NOT RUN on this system (it needs a node program that takes --experimental-transform-types, Node 22.7 or later, which was not found); neither passed nor failed")
            sys.stdout.flush()
        ok = run_suite("the runner's scoring tests", "scoring_tests.txt", "realmodel/test_scoring.py",
                       [sys.executable, "-B", "-X", "utf8", "test_scoring.py"]) and ok
        ok = run_agree() and ok
    if "validate" in which:
        # The plugin's folder and the marketplace, each validated (before
        # only the plugin's folder was).
        ok = run("validate", "validate.txt") and ok
        ok = run("validate", "validate_marketplace.txt", MARKETPLACE) and ok
    sys.exit(0 if ok else 1)
