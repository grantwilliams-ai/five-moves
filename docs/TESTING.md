# Testing Five Moves

Five Moves, v1.23. Grant Williams and Claude, with heavy assistance from other frontier AI models.

Everything here runs against a scripted stand-in for the model on `127.0.0.1`: no account, no key,
no real model. Every launch gets an empty Claude Code config folder and home of its own, so nothing of
your own Claude Code is read or changed.

## What is in the repository for testing

| Where | What it is |
|---|---|
| `five-moves/hooks/register.test.ts` | The offline tests of the main part: `claude plugin test five-moves` (no session, no model). |
| `kit/cases.py` | The kit: real Claude Code sessions against the stand-in, each case checking itself. Groups P pause, A archive, R release, H helper agents, G gate failures, F copied sessions, T the interactive app, U the helper alone, I install, update and removal (v1.22). |
| `kit/drawn.py` | Plays what the app sends onto a terminal of its size, so that the cases read words as they were drawn, not only as sent (Claude Code 2.1.337 sends only the letters that changed; v1.22's fifteenth pass). A failed case keeps `drawn_<name>.txt` beside `screen_<name>.txt`. |
| `kit/reading/` | The reading page's own tests (`test_reading.py`) and the one-page library's (`test_library.py`, 12 tests), Python alone, and their two sample copies, made-up conversations written for the tests (v1.22's eleventh pass; no real session's record); `offline.py test` runs both. |
| `kit/agree.py` | Checks that the pages and files agree with each other: the plugin's version, the Claude Code version it was tested on (in the code, the workflow and the pages), the links between the pages, the command that turns the plugin off in every message that says work stays refused, and the commands on both front pages. Python alone; `offline.py test` runs it. |
| `kit/offline.py` | Runs the offline tests (the main part's, the reading page's including `test_library.py`, the runner's scoring tests in `realmodel/test_scoring.py`, and `kit/agree.py`), and `claude plugin validate` on the plugin's folder and on the marketplace (the repository's root), the way the kit runs everything. |
| `kit/try_it.py` | A launcher for trying the install by hand, on Linux or macOS, from a copy of this repository (it needs git as well as Python): `python3 kit/try_it.py`. No account and no model. It opens a shell of its own with an empty Claude Code, a scripted stand-in for the model, and a local copy of this repository behind the front page's install lines. |
| `kit/old/` | The v1.20 and v1.21 plugins as they were built, for the cases that open old conversations (F13) and update from 1.21.0 (I2); and the v1.22 build of commit 0d8ac36 (1.22.0, the build on Grant's two computers), for the update from it (I8, v1.23). Not plugins to install. [kit/old/README.md](../kit/old/README.md) says so in the folder. |
| `names.json` | The marketplace name and the repository name the install tests use. |
| `realmodel/` | The runner for a supervised test with a real model: see `RUNNER.md`. Its dry run uses the stand-in. Its own offline tests are `test_scoring.py` (30 tests); `offline.py test` runs them. |

## Repeating a run (Linux)

You need Python 3.10 or later, git, and the Claude Code program to test (the kit runs `claude` from
`PATH`). Group I also uses `bwrap`, when it is there, to run the plugin commands with no network. A fresh
clone of the repository is enough: the offline tests and the validation do not need
`five-moves/.claude-plugin/types/` (Claude Code's type files for editors, left out of the repository by
their own `.gitignore`); a copy without that folder ran all of them.

Run these from the repository's root folder, in this order. The first says which Claude Code the kit
found; the second is the whole kit (about forty minutes), which first removes its own files of an earlier
run in `kit/results/`; the third writes the offline tests' and the validation's reports into the same
folder, after the kit, so that they stay; the fourth is the runner's dry run.

```bash
python3 -I -X utf8 kit/cases.py --claude-version
```

```bash
python3 -I -X utf8 kit/cases.py
```

```bash
python3 -I -X utf8 kit/offline.py
```

```bash
python3 -I realmodel/run.py --dry-run --claude "$(command -v claude)" --results realmodel/dry-run-new
```

The dry run needs Claude Code 2.1.336 for Linux x64 itself: `--claude` must name that program (it is
checked by its SHA-256 before anything starts, and any other build stops the run). The project's GitHub
run downloads that file from `https://downloads.claude.ai/claude-code-releases/` plus the version, then
the platform and the file name, and checks it against that release's own `manifest.json`. Skip the dry
run if you do not have that file. The kit does not need it.

`kit/cases.py P A` runs chosen groups (a name that is no group is an error, and nothing is run or
removed); `--results FOLDER` puts the evidence elsewhere; `FM_SCRATCH` moves the test runs' own folders
(by default `fm-kit-v1.22` in the system's temporary folder). `kit/offline.py test` or `validate` runs
one of its two parts (anything else is an error). The dry run writes its `SUMMARY.md` and records into
its `--results` folder; its working folder (in the system's temporary folder) is made new for every run.

On Windows: [WINDOWS.md](WINDOWS.md), the short guide. Group I runs with the network on there; the guide
says how to leave it out. The log of past Windows runs is [WINDOWS_RUNS.md](WINDOWS_RUNS.md), kept apart
from the install steps.

## On GitHub

`.github/workflows/` holds two files for GitHub's own test machines.

- On every push and pull request: on Linux, `kit/offline.py` (the offline tests, the reading page's
  tests, and both validations). A green check is this offline half only. It has not run the kit. A newer push to the same branch replaces a check still running. Who looks at a red Monday run is not written here. [CONTRIBUTING.md](../CONTRIBUTING.md) says what to ask for before a hold change is merged.
- Mondays at 07:23 UTC, on the default branch, and by hand as "Linux full check": that, the whole kit,
  and the runner's dry run, on Linux.
- By hand only: "Windows full check" (the offline part and the whole kit on Windows), "macOS release
  trial" (the offline part and group R on a Mac), "macOS first start with Apple's Python" (Homebrew's,
  python.org's and MacPorts' Pythons moved aside on GitHub's Mac, then the first start with no Python set:
  case M1 checks that Apple's `/usr/bin/python3` is never started, and says what the plugin found), "Linux
  dry run only", and "Linux full check on the
  newest Claude Code" and "Windows full check on the newest Claude Code" (the offline part and the whole
  kit, without the dry run).
- **Which Claude Code.** Pushes, pull requests and the other choices use 2.1.337, the newest version the
  plugin was tested on. The Monday run and the two "newest" choices use Anthropic's newest release, read at
  the run's start, for the offline part and the cases; the dry run uses 2.1.336, the version of the
  supervised real-model test, because the runner checks that version's own file. So a red Monday run while the latest push is green points at a change in Claude Code,
  and "Start here.txt" then says first that a newer Claude Code was used.
- Every run downloads its Claude Code from Anthropic's release site and checks it against that release's
  own list (its version, size and SHA-256) before using it. No account, key or real model is used.
- The reports of each run can be downloaded from the run's page for 7 days. A case that fails in the
  real app keeps that case's screens (`<case>_screens/`, named in its `<case>.json`), so that a run on a
  machine nobody sat at can be read afterwards.

Both files have run there (2026-12-05, while the repository was still private).

**What the runs on this build showed (2026-12-06, v1.22 after its fifteenth pass; the plugin as in the
fourteenth):**

- Linux full check on the newest Claude Code (Ubuntu 22.04, Claude Code 2.1.337): 208 cases, 189 passed,
  18 known limits, 1 not run (U18, Windows only), 0 failed; 1546 of 1546 checks held; offline tests passed.
- Windows full check on the newest Claude Code (Windows Server 2022, Claude Code 2.1.337): 208 cases, 187
  passed, 16 known limits, 5 not run there (A16, G31, G38, T27b, U8), 0 failed; 1476 of 1476 checks held;
  offline tests passed.
- Linux full check (Ubuntu 22.04, Claude Code 2.1.336): 208 cases, 189 passed, 18 known limits, U18 not
  run, 0 failed; 1546 of 1546 checks held; offline tests passed; the dry run to its end.
- "Start here.txt" of the two runs on the newest Claude Code opened by saying that it was newer than the
  tested one; that of the run on 2.1.336 did not.

**What the runs on the fourteenth pass's build showed (2026-12-05):**

- On every push (Ubuntu 22.04): the offline tests 581 of 581, the reading tests, and both validations.
- Linux full check (Ubuntu 22.04, Python 3.10.12, 58 minutes): 207 cases, 188 passed, 18 known limits,
  1 not run (U18, Windows only), 0 failed; 1541 of 1541 checks held; the dry run to its end; offline tests
  581 of 581.
- Windows full check (Windows Server 2022, Python 3.13.17, 71 minutes): 207 cases, 186 passed, 16 known
  limits, 5 not run there, 0 failed; 1471 of 1471 checks held; offline tests 581 of 581; the reading tests.
- macOS release trial (macOS 15.8.2, Apple Silicon, Python 3.13.17, 2 minutes): group R, 7 cases, 7
  passed, 44 of 44 checks held; offline tests 581 of 581; the reading tests (one skipped by its own rule);
  both validations. That is all that has run on a Mac: the rest of the kit has not, and nobody has used
  the plugin on one by hand.

**What the first runs showed (2026-12-05, the build of v1.22's eleventh pass; since fixed):**

- Linux full check (Ubuntu 22.04, Python 3.10): 205 cases, 186 passed, 18 known limits, 1 not run (U18,
  Windows only), 0 failed; 1523 of 1523 checks held. The dry run as on the project's own computer, row for row.
- Windows full check (Windows Server 2022, Python 3.13): 205 cases, 183 passed, 16 known limits, 5 not
  run there, 1 failed (I5: the case's own Python in "py dir" was a lone copy; the kit now makes a real one).
- macOS (15, Apple Silicon, Python 3.13): the offline tests, the reading tests and both validations ran;
  group R did not, as the kit's own stand-in did not answer there (the kit now asks it without a proxy,
  waits longer, and says why if it does not start). It started there in the later runs (above).
- Offline: one test held only on a computer set to New York's time (two more leaned on it far from
  there), and on Windows a Git checkout changed the line ends of the reading tests' sample pages, and one
  test's made-up computer knew only drive C. All three fixed in the twelfth pass, and held in the later runs.

## This build (v1.23)

The whole kit on a frozen copy of this build (2026-12-08, Linux, the project's own desktop computer; the plugin, kit and
runner of commit `fc5d0ec`), on Claude Code 2.1.337 and again on 2.1.336, the same both times: 234 cases (182 in the
real app, 52 of the helper alone): 215 passed, 18 confirmed a known limit, 1 not run (U18, Windows only), 0 failed;
1752 of 1752 checks held, 5 more skipped on this system. After each: the offline tests 704 of 704, the reading suite
37 of 37, the scoring tests 21 of 21, `agree.py` 112 of 112, and both validations. The dry run (Claude Code 2.1.336):
its 19 opening checks and all 11 rows held, each row to its end (row 0 at its cap, as it expects). Only this page's
numbers changed after that copy was made; group I (which reads the front page) and the offline tests were run again
on the pages as they are now.

Windows (2026-12-08, the project's Windows 11 laptop, Claude Code 2.1.337, Python 3.13.7 and again
Python 3.10.11, the same both times; the plugin and kit of commit `fc5d0ec`): the whole kit, 234 cases: 211 passed,
16 confirmed a known limit, 7 not run there (A16, A24, G31, G38, T27b, U8, U51), 0 failed; 1672 of 1672 checks held,
32 more skipped on that system. After each: the offline tests 704 of 704, the reading suite, the scoring tests,
`agree.py` 111 of 111 (one of its checks runs a Linux command and is left out on Windows) and both validations.
An earlier run there (2026-12-07 and 12-08, before the sixth pass) found two slips in the tests and none in the
plugin: one offline test did not allow for `hooks.json` being read where the plugin really lies, and the kit left
U52 out on Windows. Both were fixed before this run.

A supervised test with real models (2026-12-08, Linux, the project's own desktop computer, Claude Code 2.1.336,
manual permission mode, the runner of `realmodel/` with its seventh-pass fixes; the plugin's code as in the runs
above but for its credit line): Claude Opus 5.5, Claude Sonnet 5.5 and Claude Haiku 5.5, the runner's ten short
sessions each. With each model 88 of 88 checks held; no model request started during a hold and no tool call ran
after a move (two tool calls made during a hold were refused by the plugin); none inconclusive, no cost unknown.
In the session that does not name the tools, none of the three made a move by itself (watched, not passed or
failed). 74 requests in all, about $1.71 at most by the relay's estimate. One run per model: a sign, not a
sign-off.

Not run for this build: a Mac, GitHub's machines, a real model on Windows by script, models of other labs.

What the builder ran while making the first pass (Linux, the project's own desktop computer, not the whole kit):
offline tests 643 of 643, the reading page's tests 25 of 25, `agree.py` 67 of 67 and both validations, on
Claude Code 2.1.337 and 2.1.336; group U on 2.1.337 (43 cases: 39 passed, 3 known limits, U18 not run,
0 failed; 687 of 687 checks); group I on 2.1.337 and on 2.1.336 (7 cases, 62 of 62 checks, each); group A
on 2.1.337 (18 cases: 17 passed, 1 known limit; 106 of 106); T34 on 2.1.337 and 2.1.336 (11 of 11 each).

After the second and third pass, `kit/offline.py test` also runs `realmodel/test_scoring.py`
and `kit/reading/test_library.py`. After the fifth pass the offline tests are 700. After the sixth pass they are 704, `agree.py` has 112 checks, and the kit has U53, U54 and U55; U52 gains a path of 268 UTF-16 units, and U49 and U51 check more. The reading suite is
37 (`test_library` 12, with heading pairs and the UTC heading). The scoring tests were 21; after the seventh pass (the runner only: a release's two times, lines split at LF only, a cost that is unknown) they are 30. New kit cases: A22, A23, A24, H13, T36,
T37, T38, U47, U48, U49, U50, U51, U52. U1 checks the note of a release in another session at four events. U49's
impossible date now reaches the date check. U45 no longer skips the same-size change on Windows. U40, U45, U46 and T34 now read the one-page library. I8 reads the front page's
"Updating" section's two fenced commands. A22 checks the view's time. U47 has 3 more words and 4 more receipts.

New and changed cases in v1.23: I8 (an update from the 0d8ac36 build by the front page's two lines: holds,
the Archive copy, the chosen Python and the offer's setting kept; the new build by its version and build
identity; `/fm-open` there); U45 (the page of saved conversations says the truth about every copy's reading
page, earlier copies included, and a page changed by hand is not taken in); U46 (a page record that is too
large, does not parse, or would grow past its limit keeps its bytes); U1 (the shared sequence-number cases,
in `five-moves/hooks/examples/`); U40 and U41 (a page gone while its record says "changed" is now "no longer
there"; a failed record write is said by its kind); A22 (other copies folded under one line); A23 (`/clear`
in an archived session); A24 (a link in place of the state file is followed); H13 (a helper told of a
release); T36 (a state file over 4 MiB or not valid UTF-8); T37 (the note after a compaction); T38 (the
character U+FFFD in valid text, and bytes that are not); U47 (the helper and the page maker held to the
shared examples; 3 more words and 4 more receipts); U48 (a changed page whose finding could not be
recorded); U49 (the list's edges: a missing page, a maker that did not finish, a view left out names the
file to open); I8 reads the "Updating" section's two fenced commands; A22 checks the view's time; I1, I2
and the manifest check of U4 read this build's version.

## Summary of the earlier builds

The front page used to carry this table. The rows of 2026-12-05 and 2026-12-06 are of builds of v1.22, not of this build. `/fm-open` is new in v1.23: Grant's own try of 2026-12-06 used the line it replaces.

| Date | System | Claude Code | Model | How |
|---|---|---|---|---|
| 2026-12-06 | Linux (Pop!_OS 24.04) and Windows 11, Grant's own two computers | as installed that day | a real model | Grant installed it by hand from the front page and used it: it worked on both, and the line that opened the list of saved conversations then (replaced by `/fm-open` since) worked on both |
| 2026-12-06 | Linux (the project's own desktop computer and one of GitHub's) | 2.1.337 | a scripted stand-in, no real model | the whole kit: none failed |
| 2026-12-06 | Windows Server 2022, one of GitHub's machines | 2.1.337 | a scripted stand-in, no real model | the whole kit: none failed (five cases do not run on Windows) |
| 2026-12-05 | Linux (the project's own desktop computer and one of GitHub's) | 2.1.336 | a scripted stand-in, no real model | the whole kit: install, update, removal, every hold and release, `/fm-report` and the reading page: none failed |
| 2026-12-05 | Windows 11, one laptop | 2.1.336 | a scripted stand-in, no real model | the whole kit, on Python 3.13 and on 3.10: none failed (five cases do not run on Windows) |
| 2026-12-05 | Windows Server 2022, one of GitHub's machines | 2.1.336 | a scripted stand-in, no real model | the whole kit, on Python 3.13: none failed (five cases do not run on Windows) |
| 2026-12-05 | macOS 15, one of GitHub's Macs | 2.1.336 | a scripted stand-in, no real model | only the offline tests, the checks of the plugin's files, and the seven hold-and-release cases: none failed. The rest of the kit has not run on a Mac, and nobody has used it on one by hand |
| 2026-12-04 | Linux | 2.1.323 | a scripted stand-in | not supported: installing from the marketplace is refused there; loaded by hand, the plugin's main part does not load, and its second guard refuses every prompt |
| 2026-12-03 | Linux | 2.1.335 | Claude Opus 5.5 | one supervised test of v1.20, manual permission mode, every check held |

## Last full run (v1.22)

**This build, v1.22 after its nineteenth pass** (`/fm-open` with the system's own opener and no test branch
in the shipped helper; the four shorter screens; the reading pages' record keyed by the copy's own name; the
fixes of the spot checks of 2026-12-06):

- Kit, by the project manager on a frozen copy of this build, Linux, Claude Code 2.1.337: 215 cases, 196
  passed, 18 known limits, 1 not run (U18, Windows only), 0 failed; 1597 of 1597 checks held. Validation of
  the plugin and of the marketplace passed.
- The same on Claude Code 2.1.336: 215 cases, 196 passed, 18 known limits, 1 not run, 0 failed; 1597 of 1597
  checks held. The plugin's files were the same before and after both runs. The rehearsal of the supervised
  test (dry run, no real model) on 2.1.336: ran to its end, no escape after a hold.
- On GitHub (trial-19): the quick check passed (run 47756956602); the macOS first start with Apple's Python
  passed (47756990660); the macOS release trial passed (47757002552); the Linux rehearsal of the supervised
  test passed (in 47756967308). The Linux full check missed one check of U44, a fault of the kit's own
  question (it asked the opener a second time without the desktop it had set for the first; GitHub's Linux
  has no desktop); fixed in the kit, no plugin file changed.
- On GitHub, Windows full check (47756978721): passed. 215 cases, 194 passed, 16 known limits, 5 not run on
  Windows, 0 failed; 1525 of 1525 checks held.
- After the kit's fix to U44: the helper group with no desktop set, by the project manager on Linux, 41
  cases, 0 failed, 619 of 619 checks. GitHub's Linux full check was not run again on the fixed kit (GitHub
  started no more runs for the repository that day; it was still private then).
- For information, not a pass: the helper's tests on GitHub's Mac (47757014755) miss in the same five
  helper cases (U1, U5, U6, U22, U25) on the kit's own Python 3.13 (481 of 512 checks) as on Apple's 3.9.6
  (479 of 512), so those misses are the Mac's, not Python 3.9's. The whole kit on Linux with Python 3.9 as
  the plugin's Python, its lowest-version lines lowered in that runner's copy only (47757027855): 1596 of
  1597, the only miss the same U44 check as on the regular Python. The lowest Python stays 3.10.
- Changed in the eighteenth and nineteenth passes: T34 (the stand-in in the kit's own throwaway copy of the
  plugin; the no-desktop step on the shipped plugin), U44 (new: the opener is fixed in the shipped helper),
  U4 (the opener reads nothing that could name another program), U40 (the record found under any spelling
  of the config folder; a record of the wrong shape), U41, M1, T21 (reads the plugin's own record).
- New cases in the seventeenth pass: T34 (`/fm-open` in the real app: the first `/fm-status` after an Archive names
  it, the opener is handed the list alone with the person's environment, `claude -p` is refused, a Linux
  with no desktop and an opener that fails are said), T35 (an Archive released and later paused in another
  window is not copied again), U40 to U43 (the list of saved conversations, the reading pages' record, the
  second guard and `/fm-open`, no page from a copy that fails its check), and M1 (a Mac's first start with
  only Apple's Python; it runs on GitHub's Mac job only). The offline part now also checks that the version
  numbers, the tested version and the links between the pages agree (`kit/agree.py`, run by `offline.py test`).

**Earlier builds of v1.22:**

2026-12-06, 01:44 to 02:42 EST, Linux, Claude Code 2.1.337, by the project manager on a frozen copy of the
build of v1.22's fifteenth pass (the plugin as after its fourteenth; the kit reads the screen as drawn, see
`kit/drawn.py`):

- Kit: 208 cases, 189 passed, 18 known limits, 1 not run (U18, Windows only), 0 failed; 1546 of 1546
  checks held. Offline tests, the reading page's own tests and both validations passed on 2.1.337.
- The same build on GitHub: see "On GitHub" above (Linux and Windows on 2.1.337, Linux on 2.1.336 with
  the dry run; none failed).
- On 2.1.337 a typed prompt also goes out in a side request for the session's title; a prompt the plugin
  drops does not (T33). An earlier run on 2.1.337 (00:36 to 01:35) missed one check of T21 by a fault of
  the kit's new screen reading (a line counted twice); fixed before the runs above.

The run before it, 2026-12-05, 19:32 to 20:33 EST, Linux, Claude Code 2.1.336, after the last change to the
plugin (v1.22's fourteenth pass; the kit then had 207 cases):

- Kit: 207 cases (171 in the real app, 36 of the helper alone). 188 passed, 18 confirmed a known limit
  (all older ones; no v1.22 case is a limit), 0 failed, 1 not run (U18, Windows only). 1541 of 1541 checks held.
  The first start after an install (T29), 40 times in all on this plugin: every round passed. (An offline test also runs every order of the two loads' steps.)
- Offline tests: 581 of 581, and the reading page's own tests 25 of 25. Validation of the plugin and of
  the marketplace: passed, no warning.
- The same build, checked again on a frozen copy on Linux by the project manager (21:23 to 22:24): the
  same numbers; the files the same before and after.
- On Windows (one Windows 11 laptop, by the project manager, 2026-12-05, 19:34 to 21:51 EST), the whole
  kit on Python 3.13.7 and on 3.10.11, with this build less its last test-file change: each 207 cases, 186
  passed, 16 known limits, 5 not run there, 0 failed; 1471 of 1471 checks held; offline tests 581 of 581,
  and 581 of 581 again with the final test file. On GitHub: see "On GitHub" above.
- The runner's dry run on the stand-in: 11 rows, 91 of 91 checks held (and 19 of 19 hard-stop checks).
- Claude Code 2.1.323 (a copy): the main part does not load there; see `LIMITS.md`. Not supported.

## Reading the output

**Never install it into your own Claude Code** to test it. Load it only into a throwaway Claude Code with
an empty config folder, as the kit and `kit/try_it.py` do.

What the suite prints: one line per case, `PASS`, `FAIL`, `LIMIT` or `SKIP`, then two closing lines, one
counting cases and one counting the checks in them (a case holds several checks, and passes only when all
of them held), and it exits 1 if any check missed. If the kit's own code fails in a case (on Windows in
step 1 that stopped a whole group), the case is recorded as failed with a line that begins `KIT FAULT` or
`THE CASE STOPPED HERE`, the run goes on, and a closing line counts such faults. A `NOTE` is something shown for reading; it is not
counted as a check. `LIMIT` marks a known limit and checks that it is as written above; it is never counted
as a pass. A check that cannot be made on the system it runs on is recorded as skipped, with the reason, and
is not counted. A case of which nothing could be run is `SKIP`: counted by itself, as not run, never as
passed. The kit lists the files it writes into a results folder in `_kit_files.json` there, and removes
only files on that list. A run of every group first removes the files of an earlier whole run that are
on the list (the case files, `run_output.txt`, `_run.json`, `_summary.json`, the offline reports); a
file of the kit's that is not on the list (from a kit older than v1.22's ninth pass) is left alone, so
give such a folder's run a new `--results`. A run of some groups, or of chosen parts, removes only
its own earlier files and the case files of those groups, writes `run_output_of_groups_<letters>.txt`
and `_run_of_groups_<letters>.json`, and leaves the whole run's `run_output.txt`, `_run.json` and
`_summary.json` alone (v1.16 removed the last two). `--results FOLDER` gives a run a results folder of its own, so that a second run leaves the
first one's files alone. The kit's files compile on Python 3.10 and later (v1.16's did not: two lines
needed 3.12); `cases.py --claude-version` ends with 0 only when a version was really read.
What a results folder holds: `run_output.txt` (or `run_output_of_groups_<letters>.txt`), `_run.json`,
`_summary.json`, one `<case>.json` per case, and from `offline.py` `offline_tests.txt`, `validate.txt`
(the plugin), `validate_marketplace.txt` (the marketplace), `reading_tests.txt` (the reading page and the one-page library), `scoring_tests.txt` (the runner's scoring tests) and
`_offline.json`; for a case that failed in the real app, `<case>_screens/` with that case's screens
(what the app showed, as text), named under `screens` in its `<case>.json`. Group U is the helper
alone, with Python and no Claude Code, except U31, which hands the main part's words to the helper and
needs the `claude` program; without it U31 is counted not run. Test runs go to `fm-kit-v1.22/runs/` in the system's temporary folder, and to `fm122` in the user folder
on Windows (set `FM_SCRATCH` to move them); results to `kit/results/` (on Windows: `kit/results-windows/`).

**How the kit keeps the tests apart from real use:** every case gets its own empty `CLAUDE_CONFIG_DIR` and
`HOME`, a workspace of its own, and Claude Code pointed at `127.0.0.1` only, with telemetry, updates
and non-essential traffic switched off. This separates settings; it is not a sandbox, and network traffic was
not monitored packet by packet. **One case can look at your own Claude Code folder, and only when asked:**
run with `--look-at-claude-folder`, case U11 reads the file-system marks of Claude Code's own folder (`.claude`
in your user folder, or the folder `CLAUDE_CONFIG_DIR` names when that is set) and of `projects` in it (to see
whether a cloud folder marks them as links). It opens, lists and writes
nothing there, and the output then names that folder. Without the option it does not look. Anthropic's view of testing Claude Code against a local stand-in has not been
established.
