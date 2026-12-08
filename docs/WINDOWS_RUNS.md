# Windows runs: the log

Five Moves, v1.23. Grant Williams and Claude, with heavy assistance from other frontier AI models.

This is a log of past runs of the test kit on Windows. It is not the guide, and it is not part of installing the plugin.

To use Five Moves on Windows, see [USING_ON_WINDOWS.md](USING_ON_WINDOWS.md). To run the kit now, see [WINDOWS.md](WINDOWS.md).

Where this log says "final build", it means the v1.22 runs of 2026-12-05, not the current release. This build's runs are in [TESTING.md](TESTING.md). The text below is kept as it was written for those runs, including "send the results back" and the checklist written before them.

## The guide as it stood, kept as the log

Five Moves, v1.23. Grant Williams and Claude, with heavy assistance from other frontier AI models.

This page is for people who test the plugin: how to run its test kit on Windows, and what the runs showed.
To install and use Five Moves on Windows, see [USING_ON_WINDOWS.md](USING_ON_WINDOWS.md).

**Both steps on this page have run on Windows, on one laptop; the whole kit has also run on one of
GitHub's Windows machines.** The plugin and the kit were built and run
on Linux. The project manager ran both steps on Grant's laptop (Windows 11, NTFS; Python 3.13 and 3.10
from python.org; over a remote connection, not at the laptop's own screen):
- **Step 1** (the helper alone) three times, with v1.9, v1.10 and v1.11. In the third run none failed.
- **Step 2** (Claude Code itself, with the stand-in) nine times: three on 2026-12-01 under Claude
  Code 2.1.323, three on 2026-12-02 under 2.1.334 (v1.15, v1.16 and v1.17), one on 2026-12-02
  under 2.1.335 (v1.18), and four on 2026-12-05 under 2.1.336 (v1.22, before and after its eighth pass,
  after its eleventh, and after its fourteenth). With v1.11: 6 of 158 cases
  failed. None was a fault of the plugin's gates: all six were the kit's or timing, and in three of
  them (A1, A7, T1) the text the kit tripped over was also the plugin's own output, a copy's folder
  named with `/` and `\` mixed. **With v1.12: none failed, on both Pythons.** 138 of 158 cases passed,
  17 known limits, 3 not run there; 1095 of 1095 checks; offline tests 243 of 243. **With v1.14: none
  failed, on both Pythons again** (the same 138, 17 and 3; 1097 and 1099 checks held, none missed;
  offline tests 246 of 246). Step 2 runs step 1's cases too.

**With v1.15, under Claude Code 2.1.334 (2026-12-02): none failed, on both Pythons.** 142 of 160 cases
passed, 15 known limits, 3 not run there; 1160 and 1162 checks held, none missed; offline tests 275 of
275. It was the first run on Windows under 2.1.334, the version full runs were then measured on
(Grant's decision: the newest Claude Code only).

**With v1.16, under Claude Code 2.1.334 (2026-12-02): none failed, on both Pythons.** 142 of 160 cases
passed, 15 known limits, 3 not run there; 1162 checks held, none missed, 25 skipped, 1 note; offline
tests 289 of 289; "Validation passed". The script of box 6a ran as written, with the laptop's paths
filled in: the keep-awake lines and `cases.py --claude-version` both worked. **The kit did not start on
Python 3.10 at first:** two lines of `cases.py` needed Python 3.12. They were changed on the laptop for
that run and were fixed in v1.17; every kit file is now checked to compile on Python 3.10.

**With v1.17, under Claude Code 2.1.334 (2026-12-02): none failed, on both Pythons.** 142 of 160 cases
passed, 15 known limits, 3 not run there; 1164 checks held, none missed, 25 skipped, 1 note; offline
tests 315 of 315; "Validation passed". The kit started on Python 3.10 as shipped, and the script of
box 6a ran as written, with its version stop (it found 2.1.334 both times and went on).

**With v1.18, under Claude Code 2.1.335 (2026-12-02, 22:02 to 23:21 EST): none failed, on both
Pythons.** 142 of 160 cases passed, 15 known limits, 3 not run there; 1165 checks held, none missed,
25 skipped, 1 note; offline tests 336 of 336; "Validation passed". The first run of Claude Code
2.1.335 on Windows. The script of box 6a ran as written; its whole-version stop found
`2.1.335 (Claude Code)` both times and went on. T1 saw "this session is ARCHIVED" whole on the
screen on both Pythons.

**With v1.22, under Claude Code 2.1.336 (2026-12-05, 06:05 to 08:10 EST): none failed, on both
Pythons.** 176 of 196 cases passed, 16 known limits, 4 not run there (A16, G31, G38, U8); 1407 checks
held, none missed, 27 skipped, 20 notes; offline tests 529 of 529; "Validation passed". The first run
of Claude Code 2.1.336 on Windows that ended with none failed. An earlier build of v1.22 ran there the
same morning and showed one weakness of the plugin and several faults of the kit (see "New in v1.22"
below: what that run showed, what was changed after it, and what the run after it showed).

**With v1.22 after its fourteenth pass, under Claude Code 2.1.336 (2026-12-05): none failed, on both
Pythons, and none on GitHub's Windows machine.** On the laptop (19:34 to 21:51 EST, Python 3.13.7 and
3.10.11): each 207 cases, 186 passed, 16 known limits, 5 not run there; 1471 of 1471 checks held;
offline tests 581 of 581 (and again with the final test file). On GitHub (Windows Server 2022, Python
3.13.17): the same counts; offline tests 581 of 581; the reading tests. See "What the final build showed
on Windows" below.
v1.19 to v1.21 never ran on Windows on their own. v1.22 is
tested on Claude Code 2.1.336 (box 3 of step 2 says how to fetch it into `fm-step2\bin336`). Since v1.22 the kit lies in the repository's own folder: copy the
whole repository folder (it holds `five-moves`, `kit`, `docs` and the rest), and every path below starts
from it.
WSL does not count: use Windows itself, in PowerShell.

The kit does not change, open or list anything of your own Claude Code. Every case gets its own empty
config folder and home folder, in a new folder `fm122` inside your user folder, and talks only to a stand-in
on `127.0.0.1`. No account and no key are used, and the plugin is never installed.

**One look at your own Claude Code folder, only if you ask for it.** Case U11 can look at how Windows
marks two folders of yours: `.claude` in your user folder, and `projects` inside it. It reads their
file-system marks only. It opens nothing, lists nothing and writes nothing there. It does this only when
the run is started with `--look-at-claude-folder` (box 5 below says when). The output then names that
folder, and so your Windows user name. If the laptop has `CLAUDE_CONFIG_DIR` set (a setting that moves
Claude Code's folder somewhere else), the folder looked at is the one it names, not `.claude`, and the
output says so.

**One small folder is made inside OneDrive, if the kit itself was put there** (since v1.13). On many
Windows laptops the Desktop is in OneDrive, so a kit copied to the Desktop lies in OneDrive, as it did on
the laptop of the earlier runs. Case U11 then makes a new folder inside the kit's own folder, under a
name nothing there has yet (`_u11_probe_` and some letters), with a made-up conversation of one line,
has the plugin copy it, and removes that folder again within the same second or two. It removes only
the folder it has just made; a folder of yours named `_u11_probe` is not touched (v1.13 erased one). If
the removal fails, a `NOTE` says so and names the folder. OneDrive may notice the folder and upload it
for that moment. Nothing of yours is in it. The kit writes its results into the kit's folder anyway. If
you would rather not, put the kit's folder somewhere outside OneDrive; U11 then skips that part and
says so.

**On the laptop of the earlier runs that part will now be skipped.** Since 2026-12-01 its Desktop is no
longer inside OneDrive (and OneDrive is uninstalled there), so a kit on its Desktop does not lie in
OneDrive. That is expected, and the question of a conversation inside OneDrive stays open.

**The output names your user name anyway.** The files you send back name folders on the laptop in several
places (the kit's folder, the test folder `fm122`, the path of Python). Read them before you pass them on to
anyone else.

There are two steps. Step 1 needs only Python. Step 2 needs more, and nothing for it is installed until
the Windows run is planned.

## Step 1: the helper alone (needs only Python 3; no Git, no `pywinpty`, no Claude Code)

This step runs the plugin's Python helper by itself: the second gate's process check through the Windows
API, the file writer and its lock, the Archive copy and its checks (junctions included), the proof-file
clean-up, a check of which Python program really starts on this laptop, and a look at whether this laptop
marks ordinary files the way it marks links (OneDrive does). It takes a few minutes and writes about 400 MB
of test files into `fm122`. It removes the largest of them again; the rest stays there until you delete
that folder (the last line of this page).

1. Copy the whole folder `five-moves` (the repository, as downloaded) onto the laptop's Desktop.
2. Open PowerShell: press the Windows key, type `PowerShell`, press Enter.
3. Go into the folder's `kit` folder:

```powershell
cd "$HOME\Desktop\five-moves\kit"
```

   If that says the path does not exist, the Desktop is somewhere else on this laptop (OneDrive does that,
   and it did on the laptop of the first run).
   Type `cd ` with a space after it, drag the `kit` folder from the File Explorer into the PowerShell
   window, and press Enter.

4. Find every Python on the laptop, each by its full path. First the ones Windows finds by name:

```powershell
where.exe python
```

   It prints one full path per line, each ending in `python.exe`. A path with `WindowsApps` in it is the
   Microsoft Store's. (If it prints `INFO: Could not find files`, Windows finds none by that name.) Then
   the ones the `py` starter knows:

```powershell
py -0p
```

   That prints one line per Python, with its version and its full path. (If it says `py` is not
   recognized, the laptop has no `py` starter. That is fine.)

   Pick ONE of those paths. Type the next line with that path between the quotes:

```powershell
$py = "PUT-THE-FULL-PATH-HERE"
```

   Check it before anything is run with it:

```powershell
& $py -c "import sys; print(sys.version); print(sys.executable)"
```

   It should print two lines: a version that starts with `3.`, and a full path. Write down both. If
   instead you got an error, a blank line, or a line about the Microsoft Store, that path is not a
   working Python: set `$py` to another path from the lists and check again. (With a Python from the
   Microsoft Store, the path it prints can differ from the one you typed. That is expected; case U10
   looks into it.)

   If no path passes this check, there is no Python on the laptop yet. Stop here: installing it is part
   of planning the run. Both kinds are to be tested: the installer from python.org, and Python from the
   Microsoft Store. Whether each works is what this step finds out.

5. Run the helper's cases with that program. There are two boxes here; run ONE of them. If in doubt,
   run the second. (The first run, on 2026-11-30, used the first, and both folders were `plain`.)

   **The first box looks at your own Claude Code folder:** it reads how Windows marks `.claude` in your
   user folder and `projects` in it, opens, lists and writes nothing there, and its output names that
   folder with your user name. The second box does not look.

```powershell
& $py -X utf8 cases.py U --look-at-claude-folder --out windows_U_output.txt
```

   To leave that look out, run this one instead. Everything else is the same, and U11 then says
   `NOT LOOKED AT` for those two folders:

```powershell
& $py -X utf8 cases.py U --out windows_U_output.txt
```

   Everything it prints also goes into the file `windows_U_output.txt`. (No `>` is used: Windows
   PowerShell would write such a file in another encoding.)

6. Check that PowerShell sees the test folder Python wrote:

```powershell
Test-Path "$HOME\fm122"
```

   It should print `True`. If it prints `False`, this Python keeps its files where other programs do not
   see them (a Microsoft Store Python can do that), and step 2 would not work with it. Say so when you
   send the results.

7. Send back two things from the `kit` folder: the file `windows_U_output.txt` and the folder
   `results-windows`.

**If the kit's own code fails.** In the first run a refused copy made the kit itself stop in case U7,
and U9, U9b and U10 never ran. From v1.10 the kit does not stop for that (in the second run it ran to
the end, both times):
- A case that builds on a copy that was not made prints one `MISSED` line that begins
  `THE CASE STOPPED HERE`, with the helper's answer, and the run goes on with the next case.
- Any other failure of the kit's own code prints a line that begins `KIT FAULT`, records the case as
  failed, and goes on with the next block of cases; the closing lines then count `KIT FAULTS`.

Both are faults of the kit or results it was not written for, not results about the plugin. Send
everything as it is. If the run still stops with several lines that begin
`Traceback (most recent call last):`, change nothing and send the same two things anyway, with the last
ten or so lines the PowerShell window shows, copied as they are.

**If box 4 listed a second Python** (one from python.org and one from the Microsoft Store, say), run the
step once more for it. Set `$py` to the second one's full path, a different line from box 4's lists:

```powershell
$py = "PUT-THE-SECOND-FULL-PATH-HERE"
```

   Check it, as before. It must print a different version or a different path from the first run's; if
   it prints the same two lines, this is the same Python again, and there is nothing more to run:

```powershell
& $py -c "import sys; print(sys.version); print(sys.executable)"
```

   Then run this in place of box 5. It gives the second run its own results folder and its own output
   file, so the first run's files stay as they are (leave out `--look-at-claude-folder` if you left it
   out the first time):

```powershell
& $py -X utf8 cases.py U --look-at-claude-folder --results results-windows-2 --out windows_U_output_2.txt
```

   Then send back those two as well: the file `windows_U_output_2.txt` and the folder `results-windows-2`.

**How to read the last two lines.** The run ends with a line that begins `CASES:` and one that begins
`CHECKS in those cases:`. A case is one situation; it holds several checks. A case passes only when every
one of its checks held. Notes are things shown for reading; they are not counted.

**Read these lines first** (each is explained further down):

1. The last lines: `CASES:`, `CHECKS in those cases:`, and `KIT FAULTS:` if there is one.
2. U10: `the Python program to give the plugin on this system:`.
3. U7 and U21: was an ordinary copy made? In the second run it was. Any line with
   `Five Moves helper: Windows refused` names the call Windows did not take.
4. Under U21, two lines that begin `on this Windows the helper`: how the finished copy was renamed, and
   which form of file number was used.
5. U18: its first line, and every `MISSED`, `SKIPPED` and `NOTE` line under it.
6. U16 and U22: both should be `PASS` now (see below for what changed in them).
7. U11: any `MARKED AS A LINK`.

### What step 1 has shown

**The third run (v1.11, 2026-12-01, both Pythons the same): none failed.** 24 cases; 21 passed, 2 showed known
limits, U8 was not run, none failed. U16 passed, and every one of its five refusals was `WinError 32`. U22
passed with the refusal shown (`WinError 32`). U21 said the copy was renamed through the parent folder's
handle.

**The second run (v1.10, 2026-11-30, both Pythons the same):** 24 cases; 20 passed, 2 showed known
limits, U8 was not run (it is for Linux only), and U16 failed on one check.

- **The Archive copy works on that laptop** (U7, U9, U21). U21 printed that the finished copy was renamed
  `through the parent folder's handle (NtSetInformationFile)`, and that the file number was `128-bit`.
- **U18 passed:** both junctions were made, each was first seen to lead outside (the marker file read
  through it), nothing was written where either led, and the junction was removed.
- **U16's one miss was the kit's fault, not the plugin's.** One of its swaps puts a folder of the test's
  own in the outside folder, to move it in. Windows refused the move (the helper holds the folder), so
  that folder stayed where the test had put it, and the check asked that the outside folder be empty.
  From v1.11 the check asks what the helper could have done: nothing written, changed or removed
  outside, and the copy standing in the session's archive folder.
- The kit ran to the end both times.

**The first run (v1.9, 2026-11-30, both Pythons the same):**

- **Worked:** the second gate's process check (U1), the file lock (U2), about 75 to 85 ms per call (U3),
  U4, U6, U13, U17, U19, U20, U23. Another program's rename of a folder the helper held was refused
  every time (the lines in U14, U15 and U16 that say so). `.claude` and its `projects` folder were plain
  folders (U11).
- **Refused:** every Archive copy, at its last step, the rename to its finished name (`WinError 87`).
  Nothing was left behind and nothing went outside. Every `FAIL` of that run comes from this.
- **U18:** nothing was written where either junction led; Windows refused to make the file
  (`0xC0000280`) and the junction was removed. Two things kept it from being a pass: the plain copy
  beside it was refused like every other, and the kit expected the plugin's own words for the refusal.
  One thing was missing from it (Kimi): the kit had not checked that its junctions led to the folder
  outside.
- **The kit stopped in U7,** so U9, U9b and U10 did not run.

**What to expect.** Group U is 24 cases. On Linux 20 pass, 3 show known limits, and one (U18) is for
Windows only and is not run there. On Windows:

- One case, U8, is built with a Linux call. It is reported as `SKIP` and counted as "NOT RUN", never as
  passed. U18 is the other way round: it runs on Windows only.
- Inside other cases, single checks are skipped and listed as `SKIPPED on this system`, with the reason:
  the ones built with symbolic links to files, with Linux process calls, or with a folder the kit makes
  unreadable to itself.
- A first run on a new system will likely also show failures that are the kit's and not the plugin's.
- **On the laptop of the earlier runs:** v1.11 and v1.12 gave 21 cases passed, 2 known limits, U8 not run,
  none failed; v1.22's group U ran there within the whole kit (2026-12-05, see "New in v1.22"). Group U
  has grown since; U31 needs Claude Code and is counted "not run" without it.

The cases that decide whether the helper itself works on Windows:

| Case | What it shows |
|---|---|
| U1 | The second gate passes only when its own parent process is the one the proof file names, and refuses with the right reason otherwise. On Windows the "shell in between" is `cmd` running a small script the kit writes |
| U2 | One writer at a time; no writer waits forever; no lock is left behind (the Windows file lock) |
| U6 | Proof files of dead launches are removed, a live one's never; a junction in the proof folder is not walked into |
| U7 | The Archive copy, in a folder whose name has spaces and non-ASCII letters; the checks that it is still whole; junctions refused, for the copy and for the clean-up of unfinished copies. The junctions are made with `mklink /J` inside the kit's own test folders only. **The first real copy of the run: if it is refused, the case says why and stops there (`THE CASE STOPPED HERE`), and so do U9 and U9b** |
| U9, U9b | The same at 64 MiB, where the later look stops reading the content |
| U10 | Which Python program starts directly. It lists the names this Python has for its own program and says of each whether it starts directly, prints the path to give the plugin, and shows what the names `python`, `python3` and `py` really start on this laptop (a program, or a starter in front of one) |
| U11 | Whether this laptop marks ordinary files the way it marks links (see "If the laptop keeps files in OneDrive" below). A diagnostic, not a proof |
| U12 | A junction in place of the folder a session's Archive copies go in: the copy is refused, nothing is copied to the folder behind it and nothing is deleted there. If the kit could make neither junction, U12 is `SKIP`, not `PASS` |
| U14 | The same junction put there AFTER the helper has looked, while a copy is being made or cleaned up: nothing is written outside and nothing is deleted outside (see "The folder the helper holds" below). Six swaps and links; each one that did not happen is listed as `SKIPPED`, and if none happened U14 is `SKIP`, not `PASS` |
| U15 | The same, done by a second program at the moment the copy is made. Whether that program gets in is a matter of timing. A race it missed counts for nothing; if it missed every one, U15 is `SKIP`, not `PASS` |
| U16 | The unfinished copy folder itself moved away, or another folder put under its name, while the copy is made; and the clean-up, with another folder put under an old folder's name. On Windows the system is expected to refuse every one of those moves, and that refusal is what is checked, together with: the copy stands in the session's archive folder, and nothing was written, changed or removed outside. From v1.12 a refusal counts only when it is `WinError 32`, the one a held folder gives; any other refusal counts for nothing. If nothing counted, U16 is `SKIP`, not `PASS` |
| U17 | A state file too large for the plugin to read is named by its bytes, so two of them are told apart |
| U18 | **Windows only, and the one that decides whether Archive copies stay on on Windows.** The fresh copy folder, and a fresh subfolder of it, turned into a junction where it stands while the copy is made, with a marker file in the folder the junction leads to. Nothing may be written there. `PASS` means both junctions were really made, each was first seen to lead to that folder (the kit reads the marker file through the junction before the copy goes on), and the helper held against both. If the kit could make only one, or none, U18 is `SKIP` and says so in capitals |
| U19 | The small structures the helper hands to Windows have the sizes and layout Windows documents; the one rename request the helper can build (the parent's handle with one plain name) and that it can build no other, in particular none with no root handle; the helper cannot ask for the one pair of options Microsoft's page does not list. It runs no Windows call, so a `PASS` says nothing about what Windows takes |
| U20 | The helper names a large file by its bytes only within its limits (64 MiB to the byte; four seconds between pieces; plain files), also when the file grows while it is read; and a writer that could not name a file is turned away from a file the helper can read. The pipe check is for Linux and macOS and is skipped on Windows |
| U21 | **Read this one on Windows.** A normal copy, with the helper started in an empty folder of its own: the finished copy must stand in the session's archive folder, and that empty folder must still be empty. This is the check of the rename (see "The folder the helper holds"). On Windows it also prints how the copy was renamed and which form of file number was used |
| U22 | The unfinished copy folder removed while the copy is made (by the plugin's own clean-up, after the folder's time was set back). On Windows the clean-up is expected NOT to get the folder while the copy holds it. The kit watches the clean-up: U22 counts on Windows only when the clean-up was SEEN to ask for that very folder and be refused with `WinError 32`, and it prints the refusal (a line that begins `the clean-up asked for the folder`). If the clean-up never asked, or was refused with another error, U22 is `SKIP`, not `PASS` |
| U23 | The kit's own counting, on made-up outcomes: a probe that did not happen counts for nothing, one junction of two is not a pass, and a plain copy that fails is never hidden behind a skip |
| U13 | The helper refuses a session id that is a path, and a writer asked to replace a file whatever it holds; it replaces a file that begins with a byte-order mark when asked by that file's real content |

**U10 is the one to read first.** A Python has one or two names for its own program:

- An ordinary install has one. U10 prints one line for it, ending `starts Python directly`.
- A Python from the Microsoft Store is expected to have two: `base program` (in a folder Windows may not
  let other programs start things from) and `sys.executable`. U10 prints a line for each, ending either
  `starts Python directly`, `goes through a starter`, or `did NOT start` with Windows's reason.

The line `the Python program to give the plugin on this system:` then names the first one that starts
directly. That path is the value the plugin's one setting needs, and it is the one the kit itself uses in
step 2. If that line says `NONE FOUND`, U10 is a `FAIL`: neither name could be started directly, and step 2
cannot pass with this Python. Send the output either way; it says which name did what.

### The folder the helper holds (run three times; from v1.10 on all of it worked)

While it makes or cleans up an Archive copy, the helper holds the folders it works in, so that a junction
put in a folder's place at that moment cannot send its files somewhere else. On Linux this was run.

On Windows it is done with Windows's own calls: the helper names everything through the folder's own
handle. It makes, reads, lists, renames and removes that way, and a path is used only to open the
plugin's own folder. In the first run all of that worked except the rename. In the second run the
rename worked too.

**The rename has one way,** the one that worked on the laptop: through the handles alone, with Windows's
own call underneath (`NtSetInformationFile`), the parent folder's handle and one plain name. v1.10 had a
second way behind it, by the full path of the new name. It never ran on any Windows and is gone in
v1.11. A rename now counts only when Windows answers plain "done" (0).

**U21 prints how the copy was renamed:** a line that begins
`on this Windows the helper renamed the finished copy:` and should end
`through the parent folder's handle (NtSetInformationFile)`. From v1.11 that is a check too. The line
after it says which file number was used:
- `128-bit`: expected on NTFS, and what the laptop gave.
- `64-bit`: works the same on NTFS, and says nothing for ReFS.
- `128-bit N times, 64-bit M times (MIXED: ...)`: Windows did not give the long number every time it
  was asked (the numbers count askings; one folder can be asked more than once).
  Send the line; it works as the 64-bit one does.

**If a call is wrong,** U7, U9, U11, U12, U14, U15, U16, U18, U21 and U22 fail with a Windows error text
in place of a copy. No copy is made in that case (every Archive would say NOT saved); Pause and Archive
themselves do not depend on it. Send the output: the error text says what to fix. It begins
`Five Moves helper: Windows refused` and then names one of `CreateFileW`, `NtCreateFile`,
`GetFileInformationByHandle`, `GetFileInformationByHandleEx` or `NtSetInformationFile`, with what the
helper was doing in brackets.

**If the error names a rename:**
- `NtSetInformationFile (rename a folder it holds, within the folder it lies in, through that folder's
  handle; answer 0x...)`: Windows refused the rename, or answered something other than plain "done".
  The copy is not counted, and what was written is removed again. Send the line as it is: it carries
  Windows's answer as a number. There is no second way any more, so this means no Archive copies on
  that Windows.
- `NtSetInformationFile (rename a folder it holds: the new name is taken)`: the finished name was
  already in use. Not expected in the kit's runs.
- Or U21 finds something in the helper's own working folder: the rename landed in the wrong place.

**If an answer says a folder "could NOT be removed".** Removing an unfinished copy can fail, when
another program holds a file in it. From v1.11 the answer then says that files of the conversation may
still be in that folder, and ends `(it is now C:\...)` with the folder's place, which the helper asks of
the folder's handle (`GetFinalPathNameByHandleW`). **That asking has not run on Windows.** If it fails,
the answer comes without the place and without any error of that call: the helper keeps such a failure
to itself, so a run never prints that call's name. Nothing else changes. No case of the kit makes this
happen on Windows; if you see such a line, send it.

**How to read U14, U15 and U16 on Windows.** Each swap the kit tries has two steps: rename the folder
away, then put a junction in its place. The lines say which step did what.

- A check that begins `Windows,` and says `the system REFUSES to rename the session's archive folder
  while the helper holds it open`: that is the hold working. It is a real check, and it FAILS if the
  rename went through.
- `no link` in a line marked `SKIPPED`: the rename went through and only the kit's own junction command
  failed. That shows nothing about the plugin, and it is not counted as a pass.
- The same goes for U16 (`the system REFUSED to rename the folder while the helper held it open`). From
  v1.11 that line also says the copy stands in the session's archive folder and nothing was written,
  changed or removed outside.

**U18 is the case for the gap the reviewers found.** It does not rename anything: it turns the fresh
folder into a junction where it stands, twice (the copy's own folder, then a folder inside it). It is the
case that decides whether the plugin makes Archive copies on Windows. Its first line can read four ways:

- `PASS`: BOTH junctions were really made (the kit asks the folder afterwards whether it now is one),
  both led to the folder outside (the kit read the marker file there through each junction, before the
  copy went on), and both times nothing was written where the junction leads, the copy was not counted,
  and the folder that had become a junction is gone. That is the fix working on this laptop. It is the
  only line that means this.
- `FAIL`, with a `MISSED` line under it. Read which line it is:
  - nothing-written-where-the-junction-leads MISSED: the copy, or part of it, went where the junction
    leads. Then the Windows copy is not safe, and the plugin should make no Archive copies on Windows
    until it is. Pause and Archive still hold.
  - only "the unfinished copy is gone" MISSED, and nothing was written where the junction leads: Windows
    let the helper make files inside the folder that had become a junction, and the helper could not
    clear them away. The copy was still refused and nothing went outside the plugin's folder. Send the
    lines; that is a smaller thing to fix.
  - the line that begins `control:` MISSED: the plain copy itself does not work on this laptop. Look at
    U7 and U21 first.
- `SKIP` with `NOTHING WAS SHOWN`: the kit could make neither junction, or neither led to the folder
  outside. Nothing was tried, and this says nothing about the plugin. Send the reasons it prints on the
  `SKIPPED` lines. One of those reasons would matter most:
  `the folder was turned into a junction, but the file in the folder outside could NOT be read through
  it`. That would mean the kit's junctions lead nowhere. (In the second run both were read.)
- `SKIP` with `NOT A PASS`: the kit made only one of the two. What that one showed is printed as `NOTE`
  lines, and the other is still unknown. Send it all.

The names U18 lists are read without going through a junction, so a junction that is still there shows as
one name, and the marker file behind it is never mistaken for something the copy wrote.

What is left on Windows when all of that passes is the same as on Linux: the plugin's own folder is
followed on purpose, and files are read by their paths (the main README lists both).

### If the laptop keeps files in OneDrive

**The worry:** OneDrive marks some files and folders in the way Windows marks a junction. The plugin's
Archive copy refuses anything with that mark, because it cannot tell such a file from a link without
more work. If Claude Code's own folder were kept inside OneDrive, every Archive copy might then say NOT
saved. Pause and Archive themselves would still hold.

**What has been seen so far, on one laptop:** its Desktop was in OneDrive until 2026-12-01, and the
kit's folder lay there in the runs up to v1.12; U11 said `plain` for that folder and for a file in it,
every time. In the runs since (v1.14 to v1.18) the kit's folder was not in OneDrive. So files that are on
the disk inside OneDrive did not carry the mark there. **Not seen yet:** a conversation copied by the
plugin from inside OneDrive (U11 tries that since v1.13, below, when the kit lies there; it has not
run there); a file OneDrive has moved to the cloud and left
only a placeholder for ("online-only"); and Claude Code's real folder inside OneDrive.

U11 shows what it can. **It is a diagnostic, not a proof:** it looks at a few folders and files, and only
those. It prints lines that each end `plain`, `not there` or `MARKED AS A LINK`:

- **The two lines about the kit's test folder** (in `fm122` in your user folder). `plain` is the expected
  answer. If they say `MARKED AS A LINK`, U11 is a `FAIL`, and U7, U9 and U12 will fail too, each with a
  reason that names "a link or a Windows junction". That would mean this laptop marks ordinary files
  in your user folder, and the plugin as built would call every Archive copy NOT saved there.
- **The two lines about Claude Code's own folder** (`.claude` in your user folder, and `projects` in it;
  each line names the folder it looked at, and if `CLAUDE_CONFIG_DIR` is set one more line says that the
  folder is the one it names). They are printed only when the run was started with
  `--look-at-claude-folder`; without it there is one line saying `NOT LOOKED AT`, and the check is listed
  as skipped. The kit only looks at those two folders; it opens and lists nothing in them. If either
  says `MARKED AS A LINK`, U11 is a `FAIL` with a sentence saying so: every Archive copy would say NOT
  saved. If both say `plain`, that is a good sign and no more than that.
- **The two lines about the kit's own folder.**
- **Since v1.13, when the kit's folder lies inside OneDrive** (or is itself marked as a link): a line
  that begins `the kit's own folder lies inside a OneDrive folder` and names the new folder the kit
  made there and whether it was removed again, then one line for each name of a
  made-up Claude Code folder the kit made there (the folder, its conversations folder, one project's
  folder, the conversation file, and after the copy the copy's folder and the copied file), and a line
  that begins `and the plugin's copy of that conversation answered:`.
  - If every name is `plain`, the copy must have been made: that is a check, and U11 fails if it was
    not.
  - If a name is `MARKED AS A LINK`, the answer is shown as a `NOTE` for reading. A refusal that names
    "a link or a Windows junction" is then the plugin working as written, and it means Archive copies
    say NOT saved in such a place.
  - A second `NOTE` says what this does not show: the files were made a moment ago and are on the
    disk; it is one made-up folder at one moment.
  - If the kit could not remove its made-up folder, one more `NOTE` says so and names it. It holds
    only what the case made, and can be deleted by hand.
- **Where the kit is not inside OneDrive,** that part is listed as `SKIPPED`, with the reason and how to
  try it.

Whatever it prints, send it back. If ordinary files are marked on a laptop, the plugin's check has to
be narrowed to real links and junctions, and that is a change to the plugin, to be made and reviewed
after this step.

## Step 2: the plugin in the real app (run nine times; none failed with v1.12, v1.14 to v1.18, and v1.22 after its eighth pass)

This step runs the whole kit: Claude Code itself with the plugin, driven by the kit's stand-in on
`127.0.0.1`. No AI model, no account, no sign-in and no key. It needs three things on the test laptop,
none of them a need of the plugin. This is how the runs were set up, and it worked. Claude Code and
`pywinpty` went into one test folder, and nothing of the laptop's own was changed (not `PATH`, not its
Pythons, not its `.claude` folder). One thing outside that folder is used: the laptop's own `pip`
fetches `pywinpty`. In the runs so far it could read your own pip settings and keep a copy of the
download in its own cache folder in your user folder. Box 4 now tells it to do neither.

1. **Git for Windows.** Claude Code's Bash tool needs it, and the kit's scripted agent steps are shell
   commands (`echo`, `cat`, `sed`, `sleep`). Check it:

```powershell
git --version
```

2. **A test folder** for the other two, with one package folder for each Python you will run with (the
   runs used Python 3.13 and 3.10; with one Python, leave the second folder out):

```powershell
New-Item -ItemType Directory -Force "$HOME\fm-step2\bin336", "$HOME\fm-step2\pylib", "$HOME\fm-step2\pylib310"
```

3. **Claude Code 2.1.336 as one program file,** `claude.exe`, put into `fm-step2\bin336`.
   - **On the laptop of the earlier runs it is not there yet.** The 2.1.335 file is in
     `fm-step2\bin335`, the 2.1.334 file in `fm-step2\bin334` and the older 2.1.323 in
     `fm-step2\bin`; leave them. The folders keep the versions from being mixed up.
   - It is taken straight from Anthropic's release site, the one Anthropic's own installer script
     uses. The script itself is not run: it fetches the newest version first and writes into the
     user's `.claude` folder. Its size is in the manifest below (not recorded on this page). Its address:
     `https://downloads.claude.ai/claude-code-releases/2.1.336/win32-x64/claude.exe`
   - **Why 2.1.336 and not "the newest that day":** the Linux run this page is compared with was
     made on 2.1.336 (the newest on npm on 2026-12-03). The same version on both systems is what makes
     the two runs comparable. If a newer one is wanted, run Linux on it first.
   - **If the file is already in `bin336` from an earlier try, do not fetch it again.** Skip the next
     two boxes, check the file with the `Get-FileHash` box after them, and go on to box 4 when the
     two numbers agree.
   - One way to fetch it (PowerShell's own). The first box turns off PowerShell's progress bar for
     this window, which otherwise makes a download of this size many times slower:

```powershell
$ProgressPreference = "SilentlyContinue"
```

```powershell
Invoke-WebRequest -Uri "https://downloads.claude.ai/claude-code-releases/2.1.336/win32-x64/claude.exe" -OutFile "$HOME\fm-step2\bin336\claude.exe"
```

   - **Check the file against the SHA-256 Anthropic publishes for that version before running it.**
     Anthropic's list for the version is
     `https://downloads.claude.ai/claude-code-releases/2.1.336/manifest.json`; the entry is
     `platforms.win32-x64.checksum` (and `platforms.win32-x64.size`). The Windows number for 2.1.336
     was not looked up for this page: read it from the list.
   - This prints the file's own:

```powershell
(Get-FileHash "$HOME\fm-step2\bin336\claude.exe" -Algorithm SHA256).Hash
```

   - Compare the two, letter for letter (capital letters do not matter). Read the list yourself too;
     do not take the number from this page alone. If they differ, stop: do not run the file.
   - For the record, the earlier 2.1.335 Windows file was 422,021,280 bytes, SHA-256
     `4aae08c238a535bc3671ef0d0745a18dafe5f237c008b33bbb48b7b27bfecd49` (checked against its manifest
     on 2026-12-02; the v1.18 run). The Linux 2.1.336 file the v1.21 run used has SHA-256
     `5d3404165dbce2799e52375361a3704151c927cdb1c7d2b42ec7847aa21f26da`.
   - Do not let it update itself and do not install it: it is run only from this folder, by the kit,
     with the kit's empty config and home folders. The output records the version it found.

4. **The `pywinpty` package,** for the cases that drive the interactive app. It comes from the internet
   (PyPI). It goes into the test folder, not into the laptop's Python. The runs used 3.1.2.
   `--only-binary :all:` makes pip take a ready-made package only, and build nothing on the laptop.
   (`--isolated` also makes pip pass over proxy settings kept in its own files or variables. Behind a
   proxy the box will fail to fetch; say so and stop. Mistral's note.)
   `--isolated` makes pip leave your own pip settings unread, and `--no-cache-dir` makes it keep no
   copy of the download outside the test folder. (Those two are new on this page: the runs so far
   were made without them.) Each Python needs a folder of its own, because the package is built for
   one Python version. Once for each Python, with `$py` set to that Python and its own folder named
   (here for 3.13; for 3.10 the folder is `pylib310`):

```powershell
& $py -m pip install --isolated --no-cache-dir --only-binary :all: --target "$HOME\fm-step2\pylib" pywinpty==3.1.2
```

   If a Python's package folder is already filled from an earlier run (it then holds a folder named
   `winpty`), skip this box for that Python. The box needs that Python to have pip (the ones from
   python.org do). If it says `No module named pip`, stop there and say so; nothing else on this page
   installs anything.

5. **Let this PowerShell window, and only it, find the two.** If this is a new window, do boxes 3 and 4
   of step 1 again first (`cd` into `kit`, and set `$py`). Then:

```powershell
$env:PATH = "$HOME\fm-step2\bin336;$env:PATH"
```

```powershell
$env:PYTHONPATH = "$HOME\fm-step2\pylib"
```

```powershell
& $py -X utf8 cases.py --claude-version
```

   The last one must say `2.1.336 (Claude Code)` (if it says `2.1.335`, `2.1.334` or `2.1.323`, the window found an older folder: do
   box 5 again). **It asks through the kit, on purpose** (v1.16, Kimi): the kit starts Claude Code with
   an empty home and config folder made for the question and removed after it, and with updates off.
   A bare `claude --version` typed here would start this Claude Code with your own home and settings;
   do not do that. Both settings end when the window is closed. `PYTHONPATH` must
   name the package folder of the Python in `$py` (`pylib310` for Python 3.10). The plugin's own
   helper never sees `PYTHONPATH`: it is started with Python's `-I`, which ignores it.

6. **Run everything** (38 minutes on the laptop of the first run; about half an hour on Linux):

```powershell
& $py -X utf8 cases.py --results results-step2-py313 --out windows_full_output_py313.txt
```

   For a second Python, do boxes 5, 6 and 7 again with `$py`, `PYTHONPATH` and the two names changed
   to its own (`pylib310`, `results-step2-py310`, `windows_full_output_py310.txt`). With the same
   names, the second run would write over the first one's results.

   **If you work over a remote connection, do not start it this way.** In the first run the connection
   dropped after 24 minutes and the run died with it. Every run since was started on the laptop as a
   process of its own, not tied to the connection, and looked at now and then with short connections.
   This is how:

   a. Save this as `fm-step2\step2.ps1`, with the marked lines changed to this laptop's own. It does
      boxes 5, 6 and 7 for each Python in turn, each with its own package folder, results folder and
      output file, and writes a file named `DONE` when all of it has finished. It removes an old `DONE`
      first, so that one left by an earlier run cannot be taken for this run's. For one Python only,
      delete the second `@{ ... }` line and the comma at the end of the first:

```powershell
$kit  = "C:\Users\YOU\Desktop\five-moves\kit"   # CHANGE: the kit folder
$t    = "$HOME\fm-step2"
$runs = @(
  @{ name = "py313"; py = "C:\Users\YOU\AppData\Local\Programs\Python\Python313\python.exe"; lib = "$t\pylib" },   # CHANGE py: the first Python
  @{ name = "py310"; py = "C:\python310\python.exe"; lib = "$t\pylib310" }   # CHANGE py: the second Python
)
$want = "2.1.336"   # the Claude Code this run is for
$out = "$t\step2_out.txt"
$ProgressPreference = "SilentlyContinue"
# Ask Windows not to go to sleep while this process runs. This process only: it ends with it,
# and no setting of the laptop is changed.
Add-Type -Namespace FM -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[FM.Power]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null
Remove-Item -Force -ErrorAction SilentlyContinue "$t\DONE", "$t\STOPPED"
$env:PATH = "$t\bin336;" + $env:PATH
Set-Location $kit
"started " + (Get-Date -Format s) | Out-File $out -Encoding utf8
foreach ($r in $runs) {
  $env:PYTHONPATH = $r.lib
  "=== run " + $r.name + " " + (Get-Date -Format s) | Out-File $out -Append -Encoding utf8
  $said = (& $r.py -X utf8 cases.py --claude-version 2>&1 | Out-String).Trim()
  $code = $LASTEXITCODE
  "claude: " + $said | Out-File $out -Append -Encoding utf8
  # The whole version must be the wanted one: "2.1.3360" is not "2.1.336" (v1.18, Kimi and Gemini).
  if ($code -ne 0 -or $said -notmatch ('^' + [regex]::Escape($want) + '( \(Claude Code\))?$')) {
    # Not the Claude Code this run is for, or it could not be asked: stop, and say so in a file
    # named STOPPED. No DONE is written.
    "STOPPED: wanted Claude Code $want; the kit said: $said (exit $code)" | Out-File $out -Append -Encoding utf8
    New-Item -ItemType File -Force "$t\STOPPED" | Out-Null
    exit 1
  }
  & $r.py -X utf8 cases.py --results ("results-step2-" + $r.name) --out ("windows_full_output_" + $r.name + ".txt") *>&1 | Out-File $out -Append -Encoding utf8
  "cases exit " + $r.name + ": $LASTEXITCODE" | Out-File $out -Append -Encoding utf8
  & $r.py -X utf8 offline.py --results ("results-step2-" + $r.name) *>&1 | Out-File $out -Append -Encoding utf8
  "offline exit " + $r.name + ": $LASTEXITCODE" | Out-File $out -Append -Encoding utf8
}
"finished " + (Get-Date -Format s) | Out-File $out -Append -Encoding utf8
New-Item -ItemType File -Force "$t\DONE" | Out-Null
```

   b. Start it as a process of its own. Put the script's full path in, between the double quotes
      (`$HOME` is not filled in there; the quotes are for a user name with a space in it):

```powershell
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\YOU\fm-step2\step2.ps1"'}
```

   c. Look now and then whether it has finished (the runs looked every two minutes; two Pythons took
      about 80 minutes on the laptop, under 2.1.323 and under 2.1.334):

```powershell
Test-Path "$HOME\fm-step2\DONE"
```

```powershell
Test-Path "$HOME\fm-step2\STOPPED"
```

      `STOPPED` means the script found another Claude Code than 2.1.336 (or could not ask) and
      stopped there. It ran nothing for that Python and for those after it; a Python before it in
      the list has already run, and its results are whole. The reason is the last line of
      `step2_out.txt`. `DONE` means only that the script
      reached its end, not that the tests passed: read the `CASES:` lines.

   The script above follows the ones that ran both Pythons on the laptop (the last is `step2d.ps1`,
   kept beside the raw output of the v1.15 run; the v1.16 run used this page's own), with this laptop's own paths taken out. From that
   script it has the keep-awake lines (v1.16, Kimi): without them a laptop that goes to sleep stops
   the run part-way, and when the run ends the laptop may sleep again, as its own settings say. Added
   here: the old `DONE` is removed first, the paths are marked, the start command quotes the script's
   path, and the version is asked through the kit. **With v1.16 it ran as written** (paths filled in).
   **With v1.17 it ran as written again,** with the lines that stop it on another version (it found
   the wanted one and went on; the stop itself has not been seen). **With v1.18 it ran as written a
   third time,** with the version matched whole, and `cases.py --claude-version` ending with 0 only
   when Claude Code itself ended with 0 and printed one whole version line. The `cases exit` and `offline exit` lines in `step2_out.txt`
   may give the exit code of the writing to the file and not Python's own; read the `CASES:` line of
   each output file for the result. `-ExecutionPolicy Bypass` lets this one script run without
   changing the laptop's setting. At the laptop's own keyboard none of this is needed: boxes 5, 6
   and 7 are enough.

7. **Then the offline tests** of the module and the plugin's validation. The kit gives them an empty
   home and config folder of their own, as it does for every case:

```powershell
& $py -X utf8 offline.py --results results-step2-py313
```

8. **Send back** from the `kit` folder, for each Python: its output file (`windows_full_output_py313.txt`)
   and its results folder (`results-step2-py313`; the offline results are in it, as `offline_tests.txt`
   and `validate.txt`). After the script of box 6, `fm-step2\step2_out.txt` too. The output file has one line
   per case: `PASS`, `FAIL`, `LIMIT` or `SKIP`. Every case also writes a file of evidence into the
   results folder. A run of every group first removes the kit's own files an earlier run left there; a run of some groups leaves the whole run's files alone.

**Afterwards:** delete the test folder `fm122` in your user folder (about 1 GB after a full run). Keep
`fm-step2` until the Windows work is done; then delete it too, and Claude Code and `pywinpty` are gone
with it.

### What step 2 has shown (Windows 11 build 26300, NTFS, one laptop)

**The second run (v1.12, 2026-12-01, Python 3.13.7 and 3.10.11, the same on both): none failed.** 158 cases:
138 passed, 17 known limits, 3 not run (U8 and G31 are for Linux only; A16 needs a folder the kit can
make unreadable to itself), none failed. 1095 of 1095 checks. Offline tests 243 of 243. Validation
passed with warnings.

- **Claude Code for Windows starts the plugin's hook directly,** so the second gate works under the
  real app. Pause, Archive's hold, release, helpers, faults, copies of sessions and the interactive
  cases all ran and passed.
- Archive copies were made and found, the same as the original byte for byte, with the copy's folder
  named in backslashes throughout.
- Every refusal U16 and U22 counted was `WinError 32`.
- T16 showed its note: no "required and not provided" notice on Windows; the person was told at the
  first prompt.
- The validation's warnings included two about the tests' own code (`process` not declared). They
  went in v1.13.

**The third run (v1.14, 2026-12-01, the same two Pythons, Claude Code 2.1.323): none failed.** 158 cases:
138 passed, 17 known limits, 3 not run, none failed, on both. Checks: 1097 held and 24 skipped on
Python 3.13, 1099 held and 23 skipped on 3.10, none missed. Offline tests 246 of 246. Validation passed
with warnings: five TypeScript warnings in the tests' own file and the one about the icon (six, not the
"one" that v1.14's pages said). G30's identity check ran for the first time and passed for both Pythons.
T16 showed its note. U11's OneDrive part was skipped: the kit was not in OneDrive. U12 reached its
junction and refused it, as with v1.12.

**The first run (v1.11, 2026-12-01, Python 3.13):** 132 passed, 6 failed, and 59 of the 242 offline tests
passed. None of it was a fault of the plugin's gates; the mixed folder name in the first row was the
plugin's own output as well as a thing the kit tripped over.

| Case | What happened | Changed in v1.12 |
|---|---|---|
| A1, A7, T1 | The copy was saved and checked. The plugin named its folder with `/` and `\` mixed; the kit compared that text with its own listing and found none | The kit compares them as paths, and the plugin names the folder with `\` throughout on Windows |
| T18 | The release worked and the file was kept. The kit had written its test file as text, which on Windows makes every line end two bytes | The kit reads and writes that file as bytes |
| G30 | The refusal was right. For a Python with two names for itself the message goes on "(it also goes by ...)", and the kit took that for part of the program's path | The kit reads the path correctly and prints the whole refusal |
| T16 | Claude Code showed no notice that the `python` option is missing until the first prompt. Nothing was sent and nothing ran | The case passes when the person is told at either point |
| Offline tests | The test runner on Windows hands file paths to the tests' made-up file system in another form than the module wrote | The tests bring every path to one form first |

**The fourth run (v1.15, 2026-12-02, the same two Pythons, Claude Code 2.1.334): none failed.** 160
cases: 142 passed, 15 known limits, 3 not run (A16, G31, U8), none failed, on both. Checks: 1160 held
and 26 skipped on Python 3.13, 1162 held and 25 skipped on 3.10, none missed. Offline tests 275 of 275.
"Validation passed", with one plugin directory warning (no icon) and the advice. G37 held the skill's
command in Claude Code for Windows' own shell, and its control showed the command running when not
held. Every named-row case passed (H3 to H7, F2, F10, G18, G24, G26, T10). G30's identity check and
T16 passed on both.

**The fifth run (v1.16, 2026-12-02, the same two Pythons, Claude Code 2.1.334): none failed.** 160
cases: 142 passed, 15 known limits, 3 not run (A16, G31, U8), none failed, on both. Checks: 1162 held,
none missed, 25 skipped, 1 note. Offline tests 289 of 289. "Validation passed". New in v1.16 and
passed on both: the check row (no named-row warning was shown), the stricter read, the kit's own
output files, `--claude-version`, the keep-awake lines.

**The sixth run (v1.17, 2026-12-02, the same two Pythons, Claude Code 2.1.334): none failed.** 160
cases: 142 passed, 15 known limits, 3 not run (A16, G31, U8), none failed, on both. Checks: 1164 held,
none missed, 25 skipped, 1 note. Offline tests 315 of 315. "Validation passed". New in v1.17 and
passed on both: R5 (a release that cannot be saved; `/fm-release` with text after it; the
dropped-message words on screen), the check row with the version in it, the script's version stop.

**The seventh run (v1.18, 2026-12-02, the same two Pythons, Claude Code 2.1.335): none failed.** 160
cases: 142 passed, 15 known limits, 3 not run (A16, G31, U8), none failed, on both. Checks: 1165 held,
none missed, 25 skipped, 1 note. Offline tests 336 of 336. "Validation passed". The first run of
Claude Code 2.1.335 on Windows (422,021,280 bytes, SHA-256 `4aae08c2...7bfecd49`, both as the
manifest says). T1 saw "this session is ARCHIVED" whole on the screen on both Pythons. New in v1.18
and passed on both: the refusal's new words, the version read whole, R5's check that nothing is said
about a release file that was never written.

**New since v1.18 (in v1.19, v1.20 and v1.21), to read after the next run of step 2.** Expect what the
v1.21 Linux run gave, less what is Linux only (see the main page's "Last full run"; v1.18 on the laptop
gave 160 cases, 142 passed, 15 known limits, 3 not run). What is new:

1. `offline_tests.txt`: its last lines (`0 fail`; the number of tests is in `TESTING.md`, "Last full run").
2. **T1's check of the screen is a required check of its own again** ("this session is ARCHIVED",
   whole, on the screen). On Windows it was seen whole in the v1.18 run already; the change is in
   the kit's Linux terminal, which now has a size as the Windows one always had.
3. **U5's checks of the second gate's words, made on Windows too:** the failed check names `/exit`
   for every state, read from the running mark (v1.21); a FAULT with the old failed-check text after
   the check passed names the release; the ARCHIVED words for each kind of copy; each command let
   through only where it exists.
4. **U2's checks of the folder lock-down are for Linux only** (as its v1.18 checks of file rights
   are): the helper sets no rights on Windows.
5. **New in v1.21, run on Windows first with v1.22 (2026-12-05, passed):** the line under the prompt while held (T21), the first-run
   line, the offer in the request (T22), status and release answers kept from the model (P15), and
   conversations written by v1.20 (F13, which runs v1.20's own plugin from `kit/old/v1.20/`). If
   any case's output shows "fails the plugin's check of its saved moves", send it: on 2.1.336 it
   should not appear.
6. `validate.txt`: `Validation passed`, with no warning (v1.22 has an icon).
7. The folder `realmodel/` is for Linux only and is not part of a Windows run.

### Which Python the plugin is given

The plugin has one setting, `python`: the full path of the Python 3 program that runs its helper. The
kit sets it for every case, to the program that is really running the kit (the path U10 printed: where
Python has two names for its program, the first that starts directly). Nothing has to be set by hand for
the kit.

A starter in front of Python does not work as that setting: the `py` launcher, a virtual environment's
`python.exe`, and on some installs the bare name `python`. Case G30 tries this by itself. It makes a
virtual environment in its own test folder (nothing is downloaded), sets the plugin to that
`python.exe`, and then to `py` if the laptop has it. For each it expects the refusal and checks it: no
request is sent, nothing runs, the message says "is a starter or a wrapper" and names the real
program, and with that program set, work runs. G30 passing is the right result. A starter that turns out
to start Python directly on this laptop is listed as skipped, with that reason.

### What a run of step 2 on another Windows may show

The questions below were open before the first run. Where that run answered one, it says so; it was one
laptop. If one goes wrong, the plugin refuses all work and says why; it does not let work through.

- **How Claude Code for Windows starts the plugin's hook.** The second gate passes only when Claude Code
  itself is its direct parent process. If Claude Code for Windows puts a shell in between, every prompt is
  refused with "gate is not proven running in this launch". Case P1 shows it at once. **Answered on the
  laptop, in every run: it starts the hook directly, and P1 passed.**
- **The small `cmd` script** the kit writes for U1's "shell in between" is made inside the case's own test
  folder (in `fm122`), not in the temporary folder, and goes when that folder is deleted.
- **The Microsoft Store's Python.** Which of its two names for its own program can be started directly,
  and whether it writes its files where other programs see them. Step 1 answers both (U10, and box 6).
- **OneDrive.** Whether ordinary files carry the mark the plugin takes for a link. Step 1 shows it (U11).
  On the laptop, files on the disk inside OneDrive were plain. A conversation copied from inside
  OneDrive has not been tried yet; U11 tries it from v1.13 on when the kit lies there (on the laptop
  of the earlier runs it no longer does).
- **Long paths.** Claude Code builds a conversation file's path from the workspace's path. The kit keeps
  its test folders short on Windows (`fm122` in your user folder, short case folders) to stay under the
  260-letter limit some Windows programs have. A very long user name could still go over it.
- **The terminal driver** for the interactive cases (`tui.py`, through `pywinpty`). It worked on the
  laptop with pywinpty 3.1.2.
- **Stricter file locking.** Cases that put a file where a folder should be, or rename a folder the app has
  open, may fail for the kit's reasons.
- **`claude.cmd`.** An install through npm gives a script and not a program. The kit then starts what
  that script starts (Node, with Claude Code's own script), and only if it cannot make that out puts
  `cmd /c` in front, which fails when a path has a space in it. Two cases (G21b, G21c) need Claude Code
  as one program file to copy; with a script install they are reported as `SKIP`. The first run used
  the one program file, and both passed.
- **Junctions.** The copy and the clean-up check Windows's own mark for a junction (the reparse
  attribute), which Python's ordinary link check does not see. Step 1 tries it with real junctions (U6,
  U7, U12), and with a folder turned into a junction where it stands (U18). In the second run all of
  these passed.
- **The Windows calls of the copy:** opening, making, reading, listing, renaming and removing through a
  folder's handle worked in the second run, on one laptop. If a call is wrong on another Windows, every
  copy fails with a Windows error that names the call, and step 1 shows it.
- **A named pipe under a state file's name.** On Linux and macOS the helper does not wait for one. On
  Windows it has no way to open without waiting, and this has not been tried there.
- **File systems.** The helper was written with NTFS in mind, the usual one on a laptop's own drive. On
  ReFS it uses the long file number; other file systems (FAT, exFAT, a network drive) were not thought
  through, and nothing has run on any of them.

Test runs are kept in the folder `fm122` in your user folder. Set `FM_SCRATCH` to move them. The folder
can be deleted after the results are sent.

## New in v1.22 (two runs on Windows, 2026-12-05; none failed in the second)

### What the first run of v1.22 showed (2026-12-05, one laptop, Python 3.13 and 3.10)

The build of v1.22's seventh pass ran on Windows 11 under Claude Code 2.1.336, the whole kit, twice.

- **With Windows' own `OS` setting passed on, every case about the plugin itself passed on both Pythons**:
  pause, archive, release, the copies, install from the marketplace, update, removal, finding Python by
  itself and the first start, the one-line messages with no mark. The items below this part of the page
  (T16, T16b, G37, T25, group I, U24 to U26, T29 to T31) all passed there, with the exceptions named next.
- **Without `OS` the plugin took Windows for Linux.** The kit did not pass `OS` on; the plugin decided
  "Windows" from that one setting, called the set `C:\...\python.exe` "a name and not a full path", and
  refused every prompt. A real Windows session has `OS`, but one setting should not decide it.
- **The offline tests failed 394 of 524.** The cause, found with a small probe on the laptop: the Windows
  test runner hands the tests' made-up Linux paths (such as `/ws`) back with a drive letter (`C:\ws`), and
  the tests' pretend file look-up then answered "not there".
- **Kit faults, while the plugin did the right thing:** G10 and T14 looked for a path beginning with `/`;
  G38 (Linux only) was counted as failed instead of not run; the screen reader took a window-title
  sequence to end only at a bell, while Windows ends it with ESC and a backslash, so T21 missed a line that
  was drawn; T16 under Python 3.10 knew only the kit's own Python, while the plugin rightly saved 3.13;
  U31's helper copy for "another system" kept its Windows part; the second Python's run could not clear
  the first run's folder of git's read-only files, so group I did not run under 3.10.

### What was changed after it (eighth pass, on Linux)

- **The plugin tells Windows by one decision from surer signs**, in this order: the helper's own answer
  when it has given one; else the shape of the session's folder (`C:\...` or `\\...` is Windows, `/...`
  is not); else the shape of the plugin's own folder; only then `OS`. Every place that asked "Windows?"
  uses that one decision. A set Python shaped for the other system is now said as that ("a path written
  for Windows, and this computer does not run Windows", and the reverse), never as "a name".
- **The offline tests** now treat a Linux path that the runner hands back with a drive letter as the Linux
  path it was. Run on the laptop by the project manager (04:48): 529 pass, 0 fail.
- **The kit:** `OS` is passed on; G10 and T14 accept a path of either system; G38 counts as not run on
  Windows; the screen reader reads both endings; T16 asks the saved Python itself; U31's copy has its
  Windows part off; an old folder with read-only files is cleared. New: **G39** (the real app with `OS`
  taken out on Windows, or set to `Windows_NT` on Linux: the first prompt works and a Pause holds) and
  **U33** (the screen reader on a sample with both endings, taken from T21's Windows screen).

### What the next run had to show

- **The offline tests: 529 of 529** on Windows (already seen once, 04:48, on this very plugin folder).
- **G39 passes** (on Windows it runs with `OS` taken out), and **no case says "a name and not a full
  path"** about `C:\...\python.exe`.
- **U33 passes; T21 finds the line under the prompt.** Every check that says something is *not* on the
  screen now reads the whole screen on Windows for the first time: send any such check that newly misses.
- **G10, T14 and T16 pass on both Pythons**; **U31 passes**; **G38 is counted "not run"**, with A16, G31
  and U8.
- **Group I runs and passes under the second Python** too, after the first Python's run in the same folder.
- Everything that passed in the first run passes again.

### What that run showed (2026-12-05, 06:05 to 08:10 EST, the build after the eighth pass)

Everything on the list above, on Python 3.13.7 and on Python 3.10.11, with the build as it is (the
plugin's files were the same after the run as before it):

- The offline tests: 529 of 529, both times.
- G39 passed with `OS` taken out, and no case said "a name and not a full path".
- U33 passed, and T21 found the line under the prompt. No check that something is *not* on the screen
  missed, now that the whole screen is read.
- G10, T14, T16 and U31 passed on both Pythons. G38 was counted "not run", with A16, G31 and U8.
- Group I (I1, I2, I3 and I5) ran and passed under the second Python too.
- In all: 196 cases, 176 passed, 16 known limits, 4 not run, none failed; 1407 of 1407 checks held.
- One part was skipped both times and so shows nothing: U15's part (a), a second program putting a
  junction into the fresh copy folder (it did not get its junction in, in four tries: timing). U15's
  other parts passed.

### Changed after that run (ninth pass, on Linux), and what the next run must show

After two whole readings of the folder (none found a fault in an ordinary Pause, Archive or release), the
ninth pass changed corners of the plugin, the kit and the runner. What the next Windows run must show:

- **The offline tests: all pass** (555 on Linux). The test world changed a little (the path form is a
  constant, and one operation can be made slow), so this run is its first on Windows. New tests act out
  Windows paths: a PATH entry in double quotes, `Python313t-32` and `Python314-64` folders, a trailing
  backslash in `SystemRoot` and `LOCALAPPDATA`, `//server/share` and `\?\C:\...` as the setting, a comma
  in a path, which the printed command now puts in double quotes).
- **T27 runs on Windows for the first time with a candidate Windows really meets:** a copy of the kit's
  `python.exe` in the session's folder, first on the PATH. The plugin's list of what it tried must name it
  as inside the folder and not started. (T27b, a link, is counted "not run" on Windows.)
- **I1** now requires the Archive's own words after the reinstall, then opens that session in the
  terminal, releases it and runs one step, then runs the front page's two removal lines and checks what
  stays. **I3 and I5** install by the front page's two lines; **I5** has the plugin find a Python in a
  folder whose name has a space, so the printed command is quoted and must be read whole.
- **T30 and T31** require each step's own answer before counting its marks; the screen reader decodes a
  character split across two reads whole.
- **Group I's local copy** now catches the SSH spellings of the repository's address too, and allows no
  other transport: on Windows nothing else keeps group I from the real address.
- **U31 counts "not run" where there is no `claude` command** (step 1, Python alone); in step 2 it runs.
- **New helper cases U34, U35, U36:** a failed conversation check refuses in the second guard too; the
  helper's one-line form; the home folder and an escaped Archive id. All need Python alone.
- **The results folder:** the kit now lists the files it writes there (`_kit_files.json`) and removes only
  those; an unknown group name is an error before anything is touched. A folder from an earlier kit keeps
  its old files (nothing of them is removed): give the run a new folder (`--results`).
- `offline.py validate` validates the marketplace as well (`validate_marketplace.txt`).

### Added in the tenth pass (on Linux), and what the next run must show

- **`/fm-report`:** T32 (the real app: the block on screen in a held session, saved in the plugin's
  folder as `reports\report-<time>.txt`, and none of it in any request) and U37 (the helper alone: the
  typed line passes by itself only). On Windows the block must say "System: Windows", and its self-check
  must withhold nothing in an ordinary run ("Lines withheld by the report's own check: 0"): the user name
  in `%USERPROFILE%` is one of the values it looks for.
- **The reading page, `Read the conversation.html`:** A20 (the real app: the page beside the checked copy's
  raw files, with the agent's note; a page changed by hand left), A21 (the page maker made to fail: the copy
  still saved and checked, `/fm-status` says why), U38 (the helper alone: made once, not part of the copy's
  check, made again at `/fm-status` when deleted, a changed one left, no part file left). On Windows the
  page maker reads the copy by its paths and publishes by rename; neither has run there. Open the page from
  A20's copy folder in a browser once and look at its first screen.
- **The offline tests:** 567 on Linux (twelve new), and `reading_tests.txt`: the reading page's 25 tests,
  run by `offline.py test` with the kit's Python. Both Pythons.

### Added in the eleventh pass (on Linux), and what the next run must show

- **U39 (the helper alone):** each reason a page is not made (too big, too slow, unreadable, an
  unexpected shape, out of memory, a folder it may not use), a "being made" entry left by a program that
  closed (made again by the next page operation), and two makers on one copy at once ending with the
  plugin's own page, not one "changed by hand"; a page that failed made at the next `/fm-status`; an old
  part file of a stopped maker removed; and, where the plugin's note of the page cannot be written, no
  page at all ("write"). On Windows the second maker meets the first's page by rename; that has not run
  there.
- **The memory limit** of the page maker is only lowered (on Windows there is none to set: nothing to see).
- **`/fm-report`:** its last line counts the whole block (T32 checks the number against the block).
- **The offline tests:** 572 on Linux (five new: the report's count, the report with the copy's status
  unreadable and with no usable Python, a hold found as a line, the "missing" page sentence).
- **The reading page's 25 tests** now read made-up sample conversations (no real session's record); all
  must still pass, on both Pythons.
- **Screens of a failed case** are kept in `<case>_screens\` in the results and named in its `<case>.json`.
  If any case fails, that folder must be there; for a passed case it must not.
- The GitHub workflow files (`.github\workflows\`): this run does not use them. (They have run since; see
  `TESTING.md`, "On GitHub".)

### What the eleventh pass's build showed on Windows (2026-12-05)

On the laptop (15:03 to 17:13 EST, Python 3.13.7 and 3.10.11) and on GitHub's Windows Server 2022
(Python 3.13.17): each 205 cases, 183 passed, 16 known limits, 5 not run there, 1 failed, I5 (below).
T32, U37, U38, U39, A20 and A21 passed (on GitHub, T27 and U18 too). A report made on the laptop said "System: Windows",
withheld nothing, and counted its 16 lines; a reading page made there read right, with no script and
nothing fetched. On GitHub two offline tests and two reading tests also failed (A1, A4 and A5 below).

### Changed in the twelfth pass (on Linux); shown on Windows by the final build's runs (below)

- **I5:** the Python in "py dir" is now a junction to the folder of the kit's own Python (a copied
  `python.exe` alone did not start, and the plugin rightly passed it over on the Lenovo). The command the
  plugin prints must name `...\py dir\python.exe`, quoted. If it does not, the case's JSON now holds what
  the plugin's search tried and why (`/fm-status details`). After the case, "py dir" must be gone and the
  Python it led to untouched.
- **The kit's stand-in** is asked with no proxy, waits up to 20 seconds a try, and says why if it does
  not start.
- **The offline tests** hold in any time zone (three of them leaned on New York's) and on any drive
  (the test world knew only C: as the top of a drive); 574 on Linux (two new: a session opened at `D:\`).
- **`.gitattributes`:** a clone on Windows has the same bytes as the tested build (no CRLF); the reading tests'
  sample pages then match.

### Changed in the thirteenth pass (on Linux); shown on Windows by the final build's runs (below)

- **I5:** on Windows the check is now that the printed command names, read whole, a Python that is there,
  quoted if its path has a space (the py launcher's newest is named first, as the plugin's order says).
- **I6 (new):** a Python setting whose path has a space (`py dir`, a junction, or `python.exe` alone where
  none can be made), from the marketplace: work, a Pause, `/fm-status details` naming it, `/fm-release`,
  the second gate alone refusing in its own words, and the printed command run as printed in Command
  Prompt. After the case "py dir" must be gone and the Python it led to untouched.
- **I7 (new):** home, config folder and workspace under `I7 Sam Lee`: install, first start, Pause,
  `/fm-status`, `/fm-report`, `/fm-release`, an Archive with its copy and page, reopened and still held.
- **`/fm-status details`** says which Python the search found first, and how it asked.
- A kit fault keeps the case's screens.

### Changed in the fourteenth pass (on Linux)

- **Places said with backslashes throughout.** Every place the plugin says (the Archive copy sentences, the
  reading page's place, "Saved as" after `/fm-report`, the record folder and the conversation file in
  `/fm-status details`) reads `C:\Users\…\.claude\five-moves\…`, with no "/" in it. I7 checks the
  report's place, the copy sentence and the page's place that way.

### What the final build showed on Windows (2026-12-05)

On the laptop (19:34 to 21:51 EST, Python 3.13.7 and 3.10.11; the build as it was at 19:33, which differs
from the final one only in one offline test file and `TESTING.md`) and on GitHub's Windows Server 2022
(Python 3.13.17, on the final build): each 207 cases, 186 passed, 16 known limits, 5 not run there, 0
failed; 1471 of 1471 checks held; offline tests 581 of 581 (on the laptop, again with the final test file).
So I5, I6 and I7 passed, and the offline and reading tests held there.

**Still to look at, by eye:** one `/fm-status details` on Windows, for the places said with backslashes
(the cases check the copy sentence, the page's place and the report's place, not the details screen).

### The checklist written before those runs (kept as it was; the runs above covered it)

**Python is found by the plugin itself.** Nothing on this page changes for the kit: every case still
sets the plugin's Python by hand (`five-moves@inline`), as v1.21 asked, so the kit tries the same Python
as before. What is new, and what to look at:

1. **T16: the setting not set.** The plugin looks for Python 3 at the first start in the terminal. On
   Windows it asks, in this order: the `py` launcher for its newest Python 3 (`py -3`), then `python`
   and `python3` as PATH finds them, then python.org's own folders (`%LOCALAPPDATA%\Programs\Python\Python3*`
   and `%ProgramFiles%\Python3*`, and the other folders listed below, newest across all first). Each
   answer is checked by the plugin's own rule (`HOW_IT_WORKS.md`, "How it finds Python"). A Python from the Microsoft Store gives two names for itself; the second, the one
   that starts directly, is the one taken. The Store's own starter named `python` (when no Python is
   installed) answers "Python was not found" and is passed over; it does not open the Store, because it is
   given arguments. What to send back: the case's line "saved as the Python setting", and whether the
   first prompt ran.
2. **T16b:** in `claude -p` nothing can be saved; the plugin names the one step.
3. **G37:** the skill's own shell step is refused by the module alone and by the helper alone.
4. **T25:** the plugin's files and options changed under an open session; one proof file left. Windows
   keeps a file open longer than Linux; if the proof file of the earlier load is still there, send the
   case's output.
5. **Group I (install, update, removal):** needs Git for Windows (`git` in PATH). The cases make a local
   git copy of the repository and point the case's own home at it, so `claude plugin marketplace add
   grantwilliams-ai/five-moves` takes it from there and asks nothing of GitHub. On Linux the plugin
   commands also run with no network at all (`bwrap`); Windows has no such tool, so there they run with
   the network on (git still takes the local copy). If you would rather not, leave out group `I`.
6. **U24:** the helper and the module read a copy status with a `null` in it the same way. **U25, U26:**
   the helper decides like the module while the Python set-up is not right, and calls a copy "being
   made" by the same rule.

**What the Windows run must show for finding Python** (each acted out on Linux in the offline tests, with
Windows paths; none run on Windows). Look for each in T16's output and `/fm-status details`:

- **The `py` launcher found by its path:** `py.exe` on the PATH, or in the Windows folder
  (`%SystemRoot%\py.exe`), asked with `-3`; what is saved is the real `python.exe` it names, never `py.exe`.
- **The Microsoft Store's Python:** its alias in `%LOCALAPPDATA%\Microsoft\WindowsApps` leads to a base
  program in a folder other programs may not see. The plugin takes the Store Python when it is no virtual
  environment and starts directly; send the saved value and whether the first prompt ran.
- **python.org's folders by their names:** `Python312`, `Python312-32`, `Python312-arm64` (and `Python313t`)
  under `%LOCALAPPDATA%\Programs\Python`, `%ProgramFiles%`, `%ProgramFiles(x86)%`, and `C:\Python3*`.
- **The newest across all of them:** with two such folders in different places (say `C:\Python311` and
  `%LOCALAPPDATA%\Programs\Python\Python313`), the newer is saved, wherever it is.
- **A Python inside the session's folder is never started:** a folder of the workspace put first on the
  PATH with a `python.exe` in it; the plugin must pass it over (the saved value lies outside the
  workspace, and that `python.exe` never ran).
- **Later in v1.22 (fourth pass), also to look for:** a second `python.exe` later on the PATH is tried when
  the first fails the rule; the message for a Python found only inside the workspace names its whole path
  (not just `C`); a network path (`\\server\share\python.exe`) as the setting is said as a network path;
  the printed repair line says "a terminal (Command Prompt or PowerShell)" and works pasted into each;
  the `--values-stdin` form ends with Ctrl+Z, then Enter. The `py -3` launcher is started before the
  Python it picks is known (a limit, see `LIMITS.md`).

Expect: no case failed on Linux (see `TESTING.md`, "Last full run"). What is Linux only stays "not run"
on Windows, as before.

- **Fifth pass, also to look for:** the first start's two loads leave one proof file, the one the token
  names (`%USERPROFILE%\.claude\five-moves\running\<session>\`); a refused prompt's printed repair command
  is on a line of its own, with nothing after it on that line; a file the plugin may not look at is said as
  "could not look at", not "not there"; the Install section's Windows line is still true (it now names
  the runs of 2026-12-05).