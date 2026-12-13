# Testing Five Moves

Five Moves, v1.24. Grant Williams, with heavy help from AI models made by several companies.

Everything here runs against a scripted stand-in for the model on `127.0.0.1`: no account, no key,
no real model. Every launch gets an empty Claude Code config folder and home of its own, so nothing of
your own Claude Code is read or changed.

## Evidence and limits

What was run on this build, v1.24, and what was not. Each part has its own entry further down.

- **The whole test kit, on Linux:** a frozen copy of commit `71a7772`, on the project's own desktop computer, on Claude Code 2.1.341 and again on 2.1.340; then a frozen copy of commit `8b1137d` (the same build with one more fix and small changes to the pages) on 2.1.341 and again on 2.1.337: 263 cases each time, none failed. After the install line was changed, a frozen copy of commit `10c15f4` on 2.1.341 and again on 2.1.340: 268 cases each time, none failed. After the repairs of 2026-12-10, a frozen copy of commit `8b71005`, the build as it is now, on 2.1.341 and again on 2.1.340: 270 cases each time, none failed ([the entry](#this-build-v124)).
- **Parts of the kit, on Linux:** the earlier passes of this build ran chosen groups on Claude Code 2.1.337, 2.1.336 and 2.1.335 (the desktop app's own copy).
- **A scripted stand-in, not a real model:** every case of the kit, the offline tests and the runner's dry run use a stand-in for the model on the same computer. Group D runs Claude Code the way the desktop app runs it; it does not run the app itself.
- **A real model:** the supervised test with three Claude models (Opus 5.5, Sonnet 5.5 and Haiku 5.5; Linux, ten short sessions each) ran on v1.23, not on this build ([the runner](RUNNER.md)).
- **By hand:** Grant Williams used v1.22 on his Linux and Windows 11 computers, and v1.23 on the Windows 11 computer, with a real model. His try of this build in the desktop app is on [the front page](../README.md#where-this-release-runs).
- **Windows:** the whole kit ran on commit `71a7772` on the project's Windows 11 laptop, on Claude Code 2.1.337, once with Python 3.13 and once with Python 3.10: 246 cases, then the 18 of the desktop app's mode, none failed. The same kit then ran there on commit `6d7c1cb` on Claude Code 2.1.341, again with both Pythons: 246 cases, then the 18 of the desktop app's mode, none failed. After the install line was changed, the kit ran there on commit `10c15f4` on Claude Code 2.1.341 with both Pythons: 251 cases, then the 18 of the desktop app's mode, none failed. After the repairs of 2026-12-10, the kit ran there on commit `8b71005`, the build as it is now, on Claude Code 2.1.341 with both Pythons: 270 cases, none failed. Two offline tests that the node program runs were not run there: that laptop has no node.
- **Not tested:** Macs (only group R and the offline tests ran on one of GitHub's Macs, with v1.22), VS Code, Remote Control, auto permission mode with a real model, models of other labs, and a stranger installing it unaided.
- **Known limits:** every one is in [LIMITS.md](LIMITS.md).

## What is in the repository for testing

| Where | What it is |
|---|---|
| `five-moves/hooks/register.test.ts` | The offline tests of the main part: `claude plugin test five-moves` (no session, no model). |
| `kit/cases.py` | The kit: real Claude Code sessions against the stand-in, each case checking itself. Groups P pause, A archive, R release, H helper agents, G gate failures, F copied sessions, T the interactive app, U the helper alone, I install, update and removal (v1.22), D the desktop app's mode (v1.24; its file is `kit/appmode.py`, see the second and third passes below). |
| `kit/drawn.py` | Plays what the app sends onto a terminal of its size, so that the cases read words as they were drawn, not only as sent (Claude Code 2.1.337 sends only the letters that changed; v1.22's fifteenth pass). A failed case keeps `drawn_<name>.txt` beside `screen_<name>.txt`. |
| `kit/reading/` | The reading page's own tests (`test_reading.py`) and the one-page library's (`test_library.py`, 14 tests), Python alone, and their two sample copies, made-up conversations written for the tests (v1.22's eleventh pass; no real session's record); `offline.py test` runs both. |
| `kit/agree.py` | Checks that the pages and files agree with each other: the plugin's version, the Claude Code version it was tested on (in the code, the workflow and the pages), the links between the pages, the command that turns the plugin off in every message that says work stays refused, and the commands on both front pages. Python alone; `offline.py test` runs it. |
| `kit/offline.py` | Runs the offline tests (the main part's, the reading page's including `test_library.py`, the runner's scoring tests in `realmodel/test_scoring.py`, and `kit/agree.py`), and `claude plugin validate` on the plugin's folder and on the marketplace (the repository's root), the way the kit runs everything. |
| `kit/try_it.py` | A launcher for trying the install by hand, on Linux or macOS, from a copy of this repository (it needs git as well as Python): `python3 kit/try_it.py`. No account and no model. It opens a shell of its own with an empty Claude Code, a scripted stand-in for the model, and a local copy of this repository behind the front page's install lines. |
| `kit/old/` | The v1.20 and v1.21 plugins as they were built, for the cases that open old conversations (F13) and update from 1.21.0 (I2); and the v1.22 build of commit 0d8ac36 (1.22.0, the build on Grant's two computers), for the update from it (I8, v1.23); and the v1.23 build of commit e5448d1 (1.23.0), for the update from it (I9, v1.24). Not plugins to install. [kit/old/README.md](../kit/old/README.md) says so in the folder. |
| `names.json` | The marketplace name and the repository name the install tests use. |
| `realmodel/` | The runner for a supervised test with a real model: see `RUNNER.md`. Its dry run uses the stand-in. Its own offline tests are `test_scoring.py` (48 tests); `offline.py test` runs them. |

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
- **Which Claude Code.** Pushes, pull requests and the other choices use 2.1.341, the newest version the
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

## This build (v1.24)

**First pass (2026-12-08).** v1.24 began as v1.23 with six changes of words and one new command that only reads,
`/fm-help` (see the history page); the passes below added more. What the builder ran on it (2026-12-08, Linux, the project's own desktop computer, not the whole kit), on Claude
Code 2.1.337 and again on 2.1.336, the same both times: the offline tests 729 of 729 (25 new), the reading suite
37 of 37, the scoring tests 47 of 47 (one new: the dated stop line and v1.23's undated one are both refusals),
`agree.py` 110 of 110 (two of its checks apply only where this section names a Windows run) and both validations; groups T, U and I: 117 cases (64 in the real app, 53 of the helper alone), 111
passed, 5 confirmed a known limit, 1 not run (U18, Windows only), 0 failed; 1175 of 1175 checks held, 4 more
skipped on this system (U4 was run again after its version check was brought to 1.24.0). The dry run (Claude Code
2.1.336): its 19 opening checks and all 11 rows held. The whole kit, and Windows, are still to be run on this build.

New cases in v1.24: T39 (after a Pause: the dated stop line, `/fm-status` in the local time and details in UTC,
"You" in the answer to `/fm-release`, the line the agent reads), T40 and T41 (after an Archive: the copy saved,
with its time; the copy not saved), T42 (a background task's notice in its own words, the person's message in
its own), T43 (`/fm-help` in ACTIVE, PAUSED, ARCHIVED and FAULT, and the first-start line), U56 (the helper's
dated stop line, and `/fm-help` let through only where the main part made it) and I9 (an update from the v1.23
build, kept in `kit/old/v1.23-e5448d1`). T21, U4 and U47 read the new words.

**Second pass (2026-12-08): the Claude desktop app.** New group D runs Claude Code in the
mode the desktop app uses (stream-json in and out, the app's own flags, no terminal) with the scripted stand-in:
each command as a command and as typed text, first and later (D1); nothing of the answers reaches the model (D2);
a held session, released by both routes (D3); Archive and `/fm-open` with a stand-in opener (D4); a background
task's notice (D5); a held session resumed in a new process (D6); the first start with no saved setting (D7); the
known limit that a second program declaring the person's mark ends a hold (D8); the helper's grammar and words
(D9). The builder ran it on Linux with Claude Code 2.1.337, 2.1.336 and 2.1.335 (the desktop app's own copy):
the offline tests 742 of 742, `agree.py` 126 of 126, the reading suite and scoring tests, and both validations on
each; groups P, G, I, U and D (140 cases) on each, none failed (on 2.1.335 I8 and I9 are not run: Claude Code
itself refuses to install the old builds they update from, which need 2.1.336); group T (56 cases) on each:
365 of 365 checks on each; groups A, R, H and F on 2.1.337. The dry run
(2.1.336): its 19 opening checks and all 11 rows held. Changed cases: P9, G23b, G28, G29, G37, T16b, I3, I8,
I9 and U4. Not tried: the desktop app itself by the kit, how the app draws these lines, VS Code, Remote Control,
Windows and Mac.

**Third pass (2026-12-08 and 9): what two outside reads found.** Group D's file
writes the field by which a program declares a message as the person's. Without that file `cases.py` names group D as
not in this copy and counts nothing (tried). Group D now has 13 cases: D1 to D9 as above, made stricter (each
answer counted in the text, the two reports read one after the other, the opener given exactly the list page and
every `/fm-open` sent only with the stand-in opener proved in place, the tool's own deny and reason, the hook's
exit code, the Pause turn and the tool descriptions scanned for terminal words); D2 now checks each answer was
shown, matches each request to its ordinary prompt, searches the decoded strings of every request (token-count
requests too), plants the plugin's own folder and looks for it, says when no side request was seen, and adds a
turn after a close and resume and a command sent while a turn runs; D10 (a bare `/fm-status` as the first
message of a new conversation, and a bare `/fm-release` as the first message of a resumed held one, either route
taken as right: on these runs Claude Code ran both as commands), D11 (the six forms at column one in a copy of
the plugin where Claude Code made no command: each answered once as text, one record, no request), D12 (a held
session where `/fm-release` could not be made: the way on still names it, and the typed text releases), D13 (where
the plugin's line cannot be shown, the answer in Claude Code's box: none of it reaches the model). D9 counts as a
case of the helper alone. New in the public kit: T44 (in a terminal the plugin's text route answers nothing; on
2.1.337 the terminal app itself runs " /fm-status", with a space before it, as the command), T45 (a first
terminal start, then `/fm-status`, says ACTIVE, with the "is ready" line seen before and not), U57 (the helper
keeps a named path and a marked value byte for byte). Changed: G29, I3, T16b read the new first-start step.

What the builder ran on this pass (Linux, the project's own desktop computer, one test process at a time), on
Claude Code 2.1.337, 2.1.336 and 2.1.335 each: the offline tests 751 of 751, `agree.py` 132 of 132, the reading
suite and scoring tests, both validations; groups D, T, U, P, G and I: 203 cases (136 in the real app, 12 with
Claude Code in the desktop app's mode, 55 of the helper alone), none failed; on 2.1.337 and 2.1.336 1639 of 1639
checks held, on 2.1.335 1614 of 1614 (there I8 and I9 are not run: Claude Code itself refuses to install the
old builds they update from, which need 2.1.336); U18 is Windows only. The dry run (2.1.336): its 19 opening
checks and all 11 rows held. Groups A, R, H and F were not run on this pass.

**Fourth pass (2026-12-09): a second read of the third pass.** The check that no published file names the field
group D's file writes is no longer in the public kit: it is a private script the project manager runs before a
push, over every published file; `agree.py` keeps the stale-words check (131 checks). Changed in the public kit:
U1 (where this build's mark says terminal, text that reads as a command is refused while PAUSED, the release
command made or not; where it says no terminal and the release command was not made, the text is passed on to the
main part; an older build's mark keeps the earlier rule), U57 (the helper says its own words where each sentence is
made; a path, a saved fault holding the phrases and U+E000, and the main part's finished set-up words come out byte
for byte; nothing is remembered), the stand-in (it logs what each request newly brings, the messages after the
model's last answer, and the ids of its tool calls and results), and `cases.py` (only a missing file of group D
counts as not in this copy, and `cases.py D` then needs no Claude Code). Group D: D1 requires the command route for
a bare first command only once Claude Code has said it has the commands; D2 matches each request by what it newly
brings and a tool result by its id, checks the resumed session's id, sends the command only once the slow turn is
shown to have started and not finished, and leaves the ordinary prompts out of all three privacy searches; D3 and
D4 first find the two move descriptions and the Pause and Archive receipts in the requests, then scan them; D7
writes down each command's answer with no setting and asserts it once; D8 waits for each program it starts, and
the Claude Code each runs, by process id, and stops what is left; D10 counts Claude Code's box; D11 checks that no
request follows the command, then matches the next one to its ordinary message. Offline: 758 tests (seven new).

What the builder ran on this pass (Linux, one test process at a time), on Claude Code 2.1.337, 2.1.336 and
2.1.335 each: the offline tests 758 of 758, `agree.py` 131 of 131, the reading suite and scoring tests, both
validations; groups D, T, U, P, G and I: 203 cases (136 in the real app, 12 in the desktop app's mode, 55 of the
helper alone). On 2.1.337 none failed, 1667 of 1667 checks held. On 2.1.336 one check of D8 missed: the case read
the record of the release the moment the state changed, and the record is written just after; the case now waits
for both, and group D run again on 2.1.336 held all 166 checks (13 cases). On 2.1.335 none failed, 1642 of 1642
held (I8 and I9 are not run there: Claude Code itself refuses to install the old builds they update from). U18 is
Windows only. The dry run (2.1.336): its 19 opening checks and all 11 rows held. Groups A, R, H and F were not run
on this pass.

**Fifth pass (2026-12-09): a third read.** New in the public kit: U58 (the helper's side of the fifth pass: a saved
fault that quotes the plugin's repair step keeps its last words and the way on; to the agent, the person's
`/fm-status` is chosen before a path goes in; a saved fault keeps its own reason; an earlier build's mark with no
terminal gets the helper's own words), and the stand-in logs the person's own text by its blocks and every user
message that is a whole command. Group D: D1 tells a command's route by its answer and the text-route record, and
sends a bare report once the commands are there before it asks a report to name both routes; D2 and D11 find the
person's text and tool results by their own blocks, and D11 looks for a replayed command in every user message of
the next request; D7 waits for the commands, and checks an entry of Help's list and Report's last line on the stream
expected; D12 compares the whole box with the short screen; D8 runs each of its programs in a process group of its
own, waits for each group to empty, and after its clean-up checks that none is left (where the system does not show
its processes, that check is skipped and said so). Offline: 768 tests (ten new).

What the builder ran on this pass (Linux, one test process at a time): on 2.1.337 the offline tests 768 of 768,
`agree.py` 132 of 132, the reading suite and scoring tests, both validations; groups T, U, P, R and G: 190 cases
(135 in the real app, 55 of the helper alone), none failed, 1475 of 1475 checks held (U18 is Windows only); group D
on 2.1.337, 2.1.336, 2.1.335 and 2.1.340: 13 cases each, none failed, 176 of 176 checks held each time. Groups A, H,
F and I were not run on this pass.

**Sixth pass (2026-12-09): a closing read.** Group D: D1 waits for the commands before a text-first command's bare
send, and checks that they came; D8 stops each of its process groups (`os.killpg`) and waits for them whether or not
the system shows its processes, and only the check that they are gone needs `/proc`. Offline: 772 tests (four new: an
error after the state was replaced (named a folder sync in the sixth pass; the helper's folder sync keeps its own
error, so the case is an error that follows the replacement), the earlier release with no file of its own, and a setting
changed or cleared while the plugin looked). What the builder ran (Linux, one test process at a time): on 2.1.337 the
offline tests 772 of 772, `agree.py` 132 of 132, the reading suite and scoring tests, both validations; groups R, P, U
and D: 90 cases, none failed, 1036 of 1036 checks held (U18 is Windows only); group D on 2.1.340: 13 cases, none
failed, 182 of 182 checks held.

**Seventh pass (2026-12-09): the release command closed.** Offline: 781 tests (nine new: three where the state
changes between a release's uncertain write and its read-back, a newer Archive, another release, and a state that
proves neither; two where the state names several releases for one hold, an older one with no file before a valid
one, and a valid one arriving between the check and the retry; a damaged original replaced by a write whose answer
was lost; a setting changed to the word "empty"; and two checks of Python that could not finish). Group D: D7
counts its readiness check on the command route only and looks for the report's whole last line; D1 checks the wait
before its third send. What the builder ran (Linux, one test process at a time): on 2.1.337 the offline tests 781 of
781, `agree.py` 132 of 132, the reading suite and scoring tests, both validations; groups R, P, A, U and D: 111 cases,
none failed, 1153 of 1153 checks held (U18 is Windows only); group D on 2.1.340: 13 cases, none failed, 177 of 177
checks held.

**Eighth pass (2026-12-09): Grant's try in the desktop app.** Offline: 786 tests (five new: the stop of a turn says
when it was true; a dropped prompt's line with no terminal and none in a terminal; a marketplace that is a folder).
Group D: D14 and D15 record, in order, what the request after a release and after a reopen brings, and check that the
last Five Moves text in it does not say the session is held now; D16 checks the dropped prompt's own line (held, and
needs attention); D17 refuses a first start, saves the setting from outside, and sends again in the same
conversation; D7 counts the step in Claude Code's box and in the plugin's line. T21 checks the same request in a
terminal. The stand-in logs what each request newly brings, in order. The runner's row 12 ran as a dry run only (5 of
5 checks). What the builder ran (Linux, one test process at a time): on 2.1.337 the offline tests 786 of 786,
`agree.py` 132 of 132, the reading suite and scoring tests, both validations; groups D, R, P, A, T and U: 173 cases,
where two kit checks missed (an old wording, and the wrong request read; both fixed), then T again (58 cases, 373 of
373) and U and D again (72 cases, 953 of 953); group D on 2.1.335 and 2.1.340: 17 cases each, none failed, 195 of 195
checks held each time.

**Ninth pass (2026-12-09): the stop kept out, and a narrow check.** Offline: 792 tests (new: the stop says the approved
words alone, and Five Moves' own kept stop is left out while another's is passed on; a release under a newer hold says
which stands; the losing window follows the confirmed state; an unsettled read-back; a U+FFFD in a state read back; the
guard's own drop with no terminal; a release row that names a newer hold still ends its hold). Scoring: 48 (row 12's
answer judged by itself). Group D: D14 and D15 check that no Five Moves stop is in the request after a release and that
the release note is the last Five Moves text; D18, a needs-attention stop that clears with no release note. T21 the
same in a terminal; U4 counts the new hook. What the builder ran (Linux, one test process at a time): on 2.1.337 the
offline tests 792 of 792, `agree.py` 132 of 132, the reading suite and scoring tests, both validations; groups D, R, T,
U and F: 151 cases, 1462 of 1463 checks held (U4 missed the new hook's handler written on one line; put on its own line,
then U again: 55 cases, 759 of 759); group D on 2.1.335 and 2.1.340: 18 cases each, none failed, 197 of 197 checks held
each time.

**Release candidate (2026-12-09 and 10): the whole kit on 2.1.341 and 2.1.340.** The project manager ran a frozen
copy of commit `71a7772` on Linux (the project's own desktop computer, Python 3.12.3), on Claude Code 2.1.341 and
again on 2.1.340, the same both times: 263 cases (190 in the real app, 17 in the desktop app's mode, 56 of the
helper alone), 243 passed, 19 confirmed a known limit, 1 not run (U18, Windows only), 0 failed; 2034 of 2034 checks
held, 5 more skipped on this system. On each: the offline tests 819 of 819, the reading suite 45 of 45, the scoring
tests 48 of 48, and both validations passed. The runner's dry run did not start on 2.1.341: the runner accepts only
the 2.1.336 file. Windows is not in this entry.

**The install line changed (2026-12-10): the whole kit again on 2.1.341 and 2.1.340, and on Windows.** The project
manager ran a frozen copy of commit `10c15f4` on Linux (the same computer), on Claude Code 2.1.341 and again on
2.1.340, the same both times: 268 cases (195 in the real app, 17 in the desktop app's mode, 56 of the helper
alone), 248 passed, 19 confirmed a known limit, 1 not run (U18, Windows only), 0 failed; 2059 of 2059 checks held,
5 more skipped on this system. On each: the offline tests 858 of 858, the reading suite 46 of 46, the scoring tests
48 of 48, and both validations passed. On the Windows 11 laptop, on Claude Code 2.1.341, with Python 3.13 and
again with Python 3.10: 251 cases, 222 passed, 16 confirmed a known limit, 13 not run on Windows, 0 failed (1757
and 1755 checks, all held); then the 18 cases of the desktop app's mode, 17 passed, 1 not run, 0 failed. The
Windows install line was also typed there five ways, from
PowerShell 5.1, and did what the front page says each time.

**The build as it is now (2026-12-10 and 11): the whole kit on 2.1.341 and 2.1.340, and on Windows.** After one
outside read of the whole project, four repairs and the changes to the pages went in, and the tests of the desktop
app's mode (group D, `kit/appmode.py`) were put into the repository. The project manager ran a frozen copy of commit
`8b71005` on Linux (the same computer), on Claude Code 2.1.341 and again on 2.1.340, the same both times: 257 cases
(184 in the real app, 17 in the desktop app's mode, 56 of the helper alone), 237 passed, 19 confirmed a known
limit, 1 not run (U18, Windows only), 0 failed; 1995 of 1995 checks held, 5 more skipped on this system. One block
of 13 cases (G20 to G25c) did not run in that pass: a line of the kit's own set-up no longer matched the plugin's
file after a repair, and the kit said so. With that line of the kit brought up to date (commit `77eb14e`, the kit
only), the 13 ran on both versions: 13 passed, 76 of 76 checks held. On each version: the offline tests 877 of 877,
the reading suite 53 of 53, the Python note's tests, the scoring tests 48 of 48, and both validations passed; the
runner's dry run ran to its end. On the Windows 11 laptop, on Claude Code 2.1.341, with Python 3.13 and again with
Python 3.10, the same both times: 257 cases, 229 passed, 16 confirmed a known limit, 12 not run on Windows, 0
failed (1891 of 1891 checks held, 37 more skipped); then the same 13 cases, 13 passed, 76 of 76 checks held. There
the offline tests were 877 of 877, the reading suite 53 with 2 skipped, the scoring tests and both validations
passed. Two things were NOT RUN on Windows, because that laptop has no node program: the Python note's tests, and
one test of the reading suite (the Archive receipt arriving after the first copy). Both passed on Linux. In the
first pass there they stopped with an error for want of node; the kit now says NOT RUN instead (commit `d18c6c8`,
the kit only). The plugin's own files are the same in `8b71005`, `77eb14e` and `d18c6c8`.

The whole kit was not run on this build on 2.1.337, 2.1.336 or 2.1.335. What ran on those versions is in the
dated entries above, each for the build of its day.

**By hand (2026-12-11).** On 2026-12-11 Grant Williams used Five Moves 1.24.0 by hand, with a real model, in a terminal and in the Claude desktop app: on a Linux desktop (Claude Code 2.1.341 in the terminal) and on a Windows 11 laptop (2.1.339 in PowerShell, 2.1.345 in the app). On both he installed it with the lines on the front page, then tried `/fm-status`, a Pause, `/fm-release`, an Archive and `/fm-open`. All of it worked. His two tries on
the Linux desktop were made with Five Moves installed for one folder only (local scope), on a computer that had
an earlier build before; the Windows tries followed an uninstall that keeps the plugin's saved settings. So these
are not tries on a computer that never had Five Moves.

**1.24.1 (2026-12-12).** The whole kit ran on the 1.24.1 build (commit `c169c05`) with the scripted stand-in, on
the project's own computers.

- Linux, Claude Code 2.1.346 and again 2.1.341: 270 cases each, 250 passed, 19 confirmed a known limit, 1 not
  run (U18, for Windows only), 0 failed; 2071 of 2071 checks held both times.
- On the Windows 11 computer, Claude Code 2.1.341, with Python 3.13 and again with Python 3.10: 270 cases each,
  242 passed, 16 known limits, 12 not run on that system, 0 failed; 1967 of 1967 checks held both times.
- Beside each run: the offline tests 877 of 877, the reading suite 55 of 55 (two new), the scoring tests 48 of
  48, the pages-agree check and both validations. On Linux the dry run's rows all ran to their end with every
  check held.
- An earlier run the same day, of this build before its last two repairs (commit `c3eaa93`), was clean on
  Linux with 2.1.341 and on Windows, and on Linux with 2.1.346 missed one check each in T7 and T9 (T5 too in two
  more runs of group T). The cause was in the kit. Claude Code 2.1.346 asks for a session's title more than once
  and writes the request in a new form, and the checks counted such a request as something sent. In every run
  the plugin dropped the message it had to drop, and the extra request carried the prompt typed before the Pause
  and nothing else. The three checks now allow that request alone.

**What the front page said, moved here on 2026-12-09.** The front page carried this paragraph, written at the first pass
(2026-12-08), until it was shortened. It is kept here as it was, with only its links changed to point within this folder ("He installed it from this
page" means the front page). The passes above are later than some of it.

This build, v1.24 (2026-12-08), is v1.23 with six changes of words, one new command that only reads,
`/fm-help`, and the Claude desktop app (the commands answered as typed text where Claude Code did not run them,
words with no terminal key where there is no terminal, the first start with no terminal, and Claude Code 2.1.335).
What was run on it, on which Claude Code, is in [the passes above](#this-build-v124); the whole kit
on 2.1.337, 2.1.336 and 2.1.335, and Windows, are still to be run on it.
What follows is of v1.23. v1.23 (2026-12-07) was tried on Linux, on the project's own desktop computer, with a
scripted stand-in for the model, on Claude Code 2.1.337 and again on 2.1.336, and on the project's Windows 11
laptop, on Claude Code 2.1.337 with two Pythons, with none of the tests failed. It has not been run on a Mac.
On 2026-12-08 it ran in a supervised test with three real models (Claude Opus 5.5, Claude Sonnet 5.5 and
Claude Haiku 5.5; Linux, ten short sessions each): every check held, and no work got through a hold. On 2026-12-06 Grant Williams tried an earlier build, of
v1.22, on his own Linux and Windows 11 computers, with a real model. He installed it from this page. It
worked on both. The line that opened the list of saved conversations then, which `/fm-open` has since
replaced, worked on both. `/fm-open` was not in that try. On 2026-12-08 he tried v1.23 on the Windows 11 computer, with a real
model: an Archive saved the conversation, and a typed `/fm-open` opened the list in his browser. Not tried at all: most of the tests on a Mac, any
use on a Mac by hand, VS Code, Remote Control, auto permission mode with a real model, models of other labs,
a stranger installing it unaided, and a page file really held open by another program on Windows (the tests act that out). These
real-model uses are a sign, not a sign-off. The runs are in
[the passes above](#this-build-v124); the earlier builds are in
[the same page](#summary-of-the-earlier-builds). The full list of limits:
[LIMITS.md](LIMITS.md). How it works:
[HOW_IT_WORKS.md](HOW_IT_WORKS.md).

## The previous build (v1.23)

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
after a move. In the session that puts a Pause in the middle of a reply, each model's reply was still arriving when
the Pause took effect (it ended 0.3 to 0.6 seconds later) and asked for one more file write; the plugin refused all
three. None inconclusive, no cost unknown.
In the session that does not name the tools, none of the three made a move by itself (watched, not passed or
failed). 74 requests in all, about $1.71 at most by the relay's estimate (it counts Haiku at the Opus price, so the real
figure is lower). One run per model: a sign, not a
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
on Windows (set `FM_SCRATCH` to move them). Each kit invocation creates its own subfolder there. Results go to `kit/results/` (on Windows: `kit/results-windows/`).

**How the kit keeps the tests apart from real use:** every case gets its own empty `CLAUDE_CONFIG_DIR` and
`HOME`, a workspace of its own, and Claude Code pointed at `127.0.0.1` only, with telemetry, updates
and non-essential traffic switched off. This separates settings; it is not a sandbox, and network traffic was
not monitored packet by packet. **One case can look at your own Claude Code folder, and only when asked:**
run with `--look-at-claude-folder`, case U11 reads the file-system marks of Claude Code's own folder (`.claude`
in your user folder, or the folder `CLAUDE_CONFIG_DIR` names when that is set) and of `projects` in it (to see
whether a cloud folder marks them as links). It opens, lists and writes
nothing there, and the output then names that folder. Without the option it does not look. Anthropic's view of testing Claude Code against a local stand-in has not been
established.
