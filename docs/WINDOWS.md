# Running the kit on Windows

Five Moves, v1.24. Grant Williams and Claude, with heavy assistance from other frontier AI models.

This page is for people who test the plugin. To install and use Five Moves on Windows, see
[USING_ON_WINDOWS.md](USING_ON_WINDOWS.md). The log of past Windows runs is kept apart, in
[WINDOWS_RUNS.md](WINDOWS_RUNS.md). It is a record, not these steps, and it is not linked from the
install steps.

Do not install the plugin into your own Claude Code to test it. The kit gives each case an empty config
folder and home of its own. Open an issue with what you saw. Do not paste an Archive copy, a conversation,
`saved-conversations.html`, or a path you would rather keep: the output names folders, and so your Windows
user name. Read it first. A vulnerability is not an issue: see [SECURITY.md](../SECURITY.md).

## What you need

- **Python 3.10 or later**, by its full path. `py -0p` lists the ones the `py` starter knows. A path with
  `WindowsApps` in it is the Microsoft Store's stub, and is often not a working Python.
- **Git for Windows**, on `PATH`, for group I (install, update, removal).
- **`pywinpty==3.1.2`**, for the cases that drive the interactive app. It is not a need of the plugin.
- **Claude Code 2.1.337 or 2.1.336.** The plugin also supports 2.1.335 (tested on Linux; which tests ran on
  each version: `docs/TESTING.md`). On Windows the project ran 2.1.337 and 2.1.336. The kit runs `claude` from
  `PATH`. The project's runs took the file from Anthropic's release site
  (`https://downloads.claude.ai/claude-code-releases/` plus the version, then the platform and the file
  name) and checked it against that release's own `manifest.json` before using it. Do not run Anthropic's
  installer for a test copy: it writes into your `.claude` folder.

Open PowerShell: press the Windows key, type `PowerShell`, and press Enter. These lines are for PowerShell,
not Command Prompt.

## What a run touches

The kit does not change, open or list anything of your own Claude Code, unless you add
`--look-at-claude-folder`. That option makes case U11 read file-system marks only, and the output then
names that folder. Every case gets its own empty config and home, in a folder `fm122` inside your user
folder, and talks only to a stand-in on `127.0.0.1`. No account and no key. The plugin is never installed
into your Claude Code.

**Group I runs with the network on.** Windows has no bubblewrap, so those cases are not cut off from the
network. Git still takes a local copy the kit makes. If you would rather not, leave group I out:
`cases.py P A R H G F T U` runs the other groups.

If the repository folder is inside OneDrive, one case may make a short-lived folder there and remove it.
Put the repository outside OneDrive if you would rather not. The log says what that case did on the
project's laptop.

## The commands

From the repository's `kit` folder, with `$py` set to the full path of one Python 3.10 or later:

```powershell
$py = "C:\Path\To\python.exe"
```

```powershell
& $py -c "import sys; print(sys.version); print(sys.executable)"
```

That should print a version that starts with `3.10` or later, and a full path. Then:

```powershell
& $py -X utf8 cases.py --claude-version
```

That must print a version. A bare `claude --version` would start Claude Code with your own home and
settings. Do not do that.

`pywinpty`, once, into a folder of its own, not into the computer's Python. Skip this if that folder
already holds `winpty` from an earlier run:

```powershell
& $py -m pip install --isolated --no-cache-dir --only-binary :all: --target "$HOME\fm-step2\pylib" pywinpty==3.1.2
```

```powershell
$env:PYTHONPATH = "$HOME\fm-step2\pylib"
```

The plugin's own helper is started with Python's `-I`, which ignores `PYTHONPATH`. Only the cases that
drive the interactive app need the package.

The whole kit (it first removes its own files of an earlier run in the results folder; the runs already
made took from about half an hour to a bit over an hour):

```powershell
& $py -X utf8 cases.py
```

The offline half, which does not need the interactive app:

```powershell
& $py -X utf8 offline.py
```

Chosen groups, for example pause and archive: `& $py -X utf8 cases.py P A`. A name that is no group is an
error, and nothing is run.

The dry run is Linux only. It is not a Windows command. See [RUNNER.md](RUNNER.md).

## What the output means

The run ends with a line that begins `CASES:` and one that begins `CHECKS in those cases:`. A case passes
only when every one of its checks held. `LIMIT` is a known limit, not a pass. `SKIP` was not run. `KIT
FAULT` or `THE CASE STOPPED HERE` is a fault of the kit, and the run goes on. A `NOTE` is for reading; it
is not counted.

Some cases do not run on Windows. The run says which. [TESTING.md](TESTING.md) names them for the runs
already made. The exact fetch and the keep-awake script used on the project's laptop are in the log, under
Step 2, kept as they were.
