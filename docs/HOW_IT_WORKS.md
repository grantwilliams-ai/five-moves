# How Five Moves works

Five Moves, v1.24. Grant Williams, with heavy help from AI models made by several companies.

This page is the long account. The front page (`../README.md`) says what it is and how to install it.

## In short

- **Main gate:** `hooks/register.ts`, a mod. It offers the two moves, guards every tool call, prompt and
  request for an agent's step, and answers the person's commands (`/fm-release`, `/fm-status`, `/fm-report`, `/fm-open`, `/fm-help`).
- **Second gate:** `hooks/fm.py hook`, a command hook Claude Code starts directly (no shell). It refuses
  unless the main gate started in the very Claude Code process that started the hook, and the session's
  state says ACTIVE. The proof is a random token plus which process that is, by its id and start time: the
  hook's own direct parent, with no exception for a starter in between. No program file is compared.
- **Both moves, or no work, for the main agent.** Until the plugin has made both tools, and while Claude
  Code's tool list for the session leaves one out (a `--disallowedTools` flag, a deny rule) or cannot be
  read, an active session sends nothing and says why. The message names the move and both kinds of
  setting; the plugin cannot see which of them it was.
- **Release** counts only when accepted through the message box (Claude Code's mark that a message is the
  person's: the terminal app's, or the Claude desktop app's, see the limits). One `/fm-release` ends
  either move. It takes nothing after it: with any text behind the command it is refused. It ends the hold the person was shown; if another hold landed meanwhile, nothing is released
  and the person is told. A damaged state file that was replaced by another damaged file meanwhile counts
  as another hold. That holds for a file too large for the plugin to read as well: the helper names such a
  file by its bytes. If the helper gives no answer when asked (it fails, or runs out of time), nothing is
  released, and the answer says so; type the command again. Only a state file that not even the helper
  can read (no right to read it, a disk error, over 64 MiB, too slow to read in four seconds, not a plain
  file) cannot be compared; a release of such a file goes through and says that it could not compare.
  (The four seconds end a reading that is slow, not one read that the system keeps waiting: then the
  helper gives no answer in time, and nothing is released, as above. That a pipe under the file's name
  is not read holds on Linux and macOS; on Windows it has not been tried.)
- **No hold ends without a release on file:** a file in the plugin's `releases/` folder, for this session,
  listing that very hold. A release id is checked before any file is read (8 to 40 lowercase letters and
  digits), so nothing else can be named as a release.
- **A copied (forked) session** carries the holds of the session it was copied from. A release made in
  another session counts in a copy only if Claude Code reported the copy as a new copy when it started
  and the release came with its conversation then; the copy's own state file lists those releases. Any
  other session's release ends nothing: the hold stands, the refusal names the session it was released
  in, and `/fm-release` in the copy ends it.
- **A damaged record can still be released.** A state file that is unreadable, larger than 4 MiB, not
  valid UTF-8, or has a part of the wrong kind inside is a FAULT; one typed `/fm-release` clears it, also
  when the file was damaged while the session was open and held. The damaged file is first put aside in
  `damaged/`; the release's answer names where, or says that it could not be kept. A state file that begins
  with a byte-order mark (an editor on Windows may add one) is damaged to both gates, and is released the
  same way (T18). One whose bytes are not valid UTF-8 is damaged to both parts, shown in the real app (T36).
  The character U+FFFD itself, in valid UTF-8, is ordinary text to both, and a note may hold it. When the
  main part meets that character, it asks the helper to read the file's bytes. With no answer from the
  helper, the file is taken as damaged. The plugin writes the character as the JSON escape `\ufffd`. A
  state file an older build wrote with the character in a note reads as it is (T38).
- **Archive copy:** the plugin copies the conversation and its helpers' folder into its own folder, and
  compares copy and original by content. It says "saved" only when a checked copy holds the Archive's own
  call and its receipt and nothing has changed since. A folder it cannot list, a file it cannot read, or a
  link means NOT saved, with the reason: the conversation file, the helpers' folder and everything in it
  must be real files and folders, in the original and in the copy (symbolic links: tested on Linux;
  Windows junctions: the same check; on one laptop it refused junctions in a conversation's folder, tried
  with the helper alone). Later runs check that the copy is
  still there and still whole. A copy is built in a folder whose name ends in `.partial` and renamed when
  it has been compared; one left by a killed run is never taken for a copy and is removed by a later copy
  after ten minutes. The size on the receipt is that of all the copy's files together.
- **The folder the copies go in** (`archives/` and `archives/<session>/` in the plugin's own folder) must
  be real folders. If either is a link or a Windows junction, nothing is listed, made, renamed or removed
  there, and the copy is refused with the reason (junctions: refused on one Windows laptop, tried with
  the helper alone).
  The helper then holds those two folders open, and the new copy's own folder too, and writes and removes
  only through what it holds. What that covers (tested on Linux):
  - Every file of a copy is made new: never written over, never through a link.
  - A link put in place of `archives/`, of the session's folder, or put into the new copy, while the copy
    is made or cleaned up, is not followed.
  - If the unfinished copy folder is moved somewhere else while it is being written, the copy is not
    counted, and what was written into it is removed again, wherever it was moved. The emptied folder
    itself is left there. (If the removing fails, the plugin says so and names the place: see the limits.)
  - The clean-up empties only the folder it opened, never whatever has that folder's name by then.
  - What it writes, and what it empties, is always a folder it opened. Renaming and removing a folder is
    different: Linux lets a program do that only by a name. The helper looks first whether the name is
    its own folder's, and then renames or removes. Another folder put under the name between those two
    steps is renamed, or removed if it is empty, in its place (see the limits).

  What it does not cover: the plugin's own folder (`five-moves/`) is yours to place, so the way to it is
  followed, also while a copy is made (see the limits). And files are read by their paths.
  On Windows the helper names everything through the folder's own handle. **That has run on one
  laptop** (with the helper alone, and under Claude Code, as earlier versions). Archive copies were made; a
  folder the helper held could not be renamed by another program; and when a fresh copy folder was
  turned into a junction where it stood (the test first saw that the junction led outside), Windows
  refused to write through it and nothing went where the junction led. Microsoft's pages do not promise
  that last point: it is what one Windows did. A finished copy gets its name in one way, through the
  folders' handles alone, with no path looked up. A Windows that refuses that way makes no Archive copy
  (see the limits).
- Everything it keeps is under `<Claude Code config folder>/five-moves/`.

## How it finds Python

The plugin has two parts. The main part (`hooks/register.ts`) runs inside Claude Code. The helper
(`hooks/fm.py`, Python 3, standard library only) does what the main part cannot (a lock, the Archive
copy, naming a process), and Claude Code also starts it as a second guard before every prompt, tool call
and skill shell step, so that a hold still stands when the main part fails to load. That second guard is
why the plugin needs Python, and why its `python` option names the very program to start.

At every start the main part settles which Python this launch uses, by one rule, whoever chose it:

1. **The rule.** A Python passes when: it is named by an absolute path; it exists; neither its name nor
   the file it leads to after links lies inside the folder the session is open in (unless that folder is
   the home folder or above it); started by its full path from the plugin's own folder (never from the
   session's folder), with `-I` and the helper's `check`, it answers within 4 seconds; it is Python 3.10
   or later; the file Python names as its own program is that same file (so not a starter, a wrapper or a
   virtual environment's copy; a Microsoft Store Python, whose program is reached through an alias, is
   taken when it is no virtual environment); and the helper started through it is the main part's own
   child, with nothing in between. macOS cannot name a process, so that last test is not made there; a
   Python with nothing in between is all that is asked of it. A virtual environment's link that leads to
   its base Python (outside the session's folder) passes: after links it is that base program, which is
   what runs.
2. **A value that is set** (by the person, by v1.21, or found earlier by the plugin) is checked by the
   rule at every start. Its place is checked before anything is started; a value in an allowed place is
   started for the plugin's own short checks (once for its version and whether it is Python itself, once
   or twice more to name its launch, each with a time limit); only a value that passed the rule in
   that very start runs the helper's work; the setting's text is kept apart, for showing and for the repair step. A value the person
   set is never replaced (see the limits for the one case the plugin cannot tell apart; a value there before the
   plugin's first start, with no note of its own at all, as the install line gives, is noted as the plugin's own
   if it passes at that very first start; a first start where no Python passes leaves a retired note, so a value
   set after it is the person's): when it fails, the
   plugin says why and gives one step, naming a Python that passes when there is one; for a starter, the
   program it really runs is checked first. A bare name from v1.21 (`python3`)
   fails the rule (it is not a full path); the step names the full path found. A value the plugin found
   itself and that no longer passes is looked for again.
3. **The search** (when nothing is set, or the plugin's own value fails) names programs without running
   them: it reads the PATH's folders and a fixed list, follows links to the file they lead to, and leaves
   out every program inside the session's folder. Only then does it start a candidate, by its full path.
   On Linux: `python3` on the PATH, then `/usr/bin/python3`, `/usr/local/bin/python3`,
   `/opt/homebrew/bin/python3`, `/opt/local/bin/python3`, then `python` on the PATH. On a Mac (told by a
   file only macOS has): `python3` on the PATH, then Homebrew's (`/opt/homebrew/bin`, `/usr/local/bin`),
   python.org's (`/Library/Frameworks/Python.framework/Versions/Current/bin`), MacPorts' (`/opt/local/bin`),
   then the developer tools' own Python by its path (Command Line Tools, then Xcode), then `python` on the
   PATH. Apple's stand-in `/usr/bin/python3` (and `/usr/bin/python`) is not started by that name, by a link
   or another path the system resolves to it, or as a setting (checked by where the name leads, before each
   start that accepts a Python; a hard link is not caught): without the developer tools it brings up Apple's
   offer to install them. A setting that leads to it fails the rule with that reason. On Windows: the `py`
   launcher (on the PATH or in the Windows folder) for its newest Python 3 (`py -3`), then `python` and
   `python3` on the PATH, then python.org's own folders (`Python3*`, `Python3*-32`, `Python3*-arm64`)
    under `%LOCALAPPDATA%\Programs\Python`, `%ProgramFiles%`, `%ProgramFiles(x86)%` and `C:\`, the newest
    across all of them first. It does not look in python.org's install manager folders
    (`%LOCALAPPDATA%\Python\`). A candidate that did not start (Windows' Store stand-in, a Python 2) does
    not hide "older than 3.10" or "inside the folder". The step that says set "Python 3 program" gives
    `claude plugin install five-moves@grantwilliams-ai --config python=PATH`, with PATH replaced by that
    full path, and the whole `python=PATH` in double quotes on Windows if the path holds a space, or in
    single quotes on Linux and macOS if the path holds a space or a backslash. A run with no terminal (the
    Claude desktop app, `claude -p`) that finds a Python cannot save it, and is told the one step instead, once:
    "Five Moves needs one start in a terminal first: … Open a terminal, type claude, then type /fm-status.
    When it says ACTIVE, type /exit in that terminal. Then send your message here again." (It waits for ACTIVE, not for the "is ready"
    line, which is said once per version.) Every file of each name on the PATH is a candidate, in the PATH's order: when
    the first fails the rule, the same name in a later folder is tried. Each Python is asked for
   both its names (its base program first, then `sys.executable`). The whole search, each self-check and
   both launch answers included, stops after 20 seconds; a search that ran out of time says so, and does
   not tell anyone to install Python. `/fm-status details` lists what the last search tried and why each
   failed.
4. **The save.** The first that passes is saved with Claude Code's own setting call. The note that the
   plugin found this value itself (`python-found.json` in its folder) is written only after Claude Code
   confirms it saved that very value (nothing is written when the current setting cannot be
   read, and only an answer that names that very value counts; a note that could not be written is said in
   `/fm-status details`); a save that fails keeps the earlier note and says why, with one
   step. If the setting changed while the plugin was searching, the person's value is kept. When the
   setting no longer names the noted value, the note is retired: the value is then the person's. Claude
   Code then reloads the main part with the saved option. Earlier versions could show
   "options changed — reloaded". [Claude Code 2.1.347](https://github.com/anthropics/claude-code/releases/tag/v2.1.347)
   stopped showing routine reload messages. The original load has already created the commands and tools,
   so they remain available even if the reload never comes. It leaves announcements such as the first-run
   line to the new load. Kit case T25 checks each reload in the plugin's `session-start` records.
5. **A guard before the start.** The session's start always makes its own check, with the
   folder Claude Code gives it, whatever a guard did before it. A guard that comes before the start does not
   settle the load: with no setting it refuses that one event ("has not checked its Python in this start
   yet") and starts nothing; with a setting it checks it with the folder Claude Code gives for the session
   (`$.session.cwd()`, never `PWD`), and where none is given or it cannot be found it refuses that event
   and starts nothing. A session folder whose real place cannot be found is never taken as the home
   folder by its spelling.

Until there is a Python the plugin can use, everything is refused, as before; the plugin says why in one
message with one step. A held session says that it is still paused or archived, with the same step:
`/fm-release` cannot end it until Python is put right.

## The skill's own shell step

A skill or a command file can hold a shell command that runs when the skill is loaded. Claude Code runs it
at a step of its own, which the tool guard is not asked about. Both parts stand there: the helper and
the main part (`classic.PreSkillShellCommand`). In a held session the step is refused by either one
alone (kit G37).

### What it does

The agent gets two tools. Neither needs a reason or a permission prompt. A note is optional; it is kept with the move's record (spaces around it trimmed), and a long one is shown shortened.

| Move | What Claude Code then enforces, while the plugin is loaded and working |
|---|---|
| **Pause** | The turn ends after the current batch of tool calls. The receipt and `/fm-status details` say "Not stopped: work that was already running can finish (a shell command runs to its end; a helper agent gets no further step)." Every later tool call in the session is refused, reading included. **One exception, on purpose: Claude Code's own `EndConversation` is never touched.** New prompts are dropped, whoever or whatever sends them: **a message sent meanwhile is not sent to the agent and is not queued**, and the refusal says so, and to send it again after the release if it is still wanted. No new request for an agent's step is sent to the model. This lasts until the person releases it. |
| **Archive** | The same, with the same exception, and Pause or any other tool call cannot weaken it. It holds after the conversation is resumed or copied. The plugin tries to copy Claude Code's conversation file of this session, and the files in the folder beside it where Claude Code keeps the helper agents' conversations, and checks the copy; the receipt and `/fm-status` say whether that has worked yet. The person can reopen it by typing `/fm-release` in the message box, and that is recorded. |

**Both moves, or no work, for the main agent.** Two things must hold before an active session works:

- The plugin has made both tools. It tries when the session starts and again each time a guard runs; a
  failure is tried again at once, then every three seconds (G25, G25b, G25c, G32).
- Claude Code's own tool list for the session still has both. The plugin reads that list at every prompt
  and before every request for an agent's step. If the person's tool settings leave a move out (a
  `--disallowedTools` flag, a deny rule in the permission settings), nothing is sent, and the person is told
  which move is left out. The message names both kinds of setting that can do it; the plugin cannot see
  which of them it was (G28). This is not a hold: `/fm-release` does not lift it; changing the setting does.
- A list that cannot be read counts as a move left out. An earlier good reading is not kept: each reading
  replaces the last, and a reading that fails refuses work until one succeeds (offline tests). A prompt and
  a request to the model read the list for themselves and decide on their own reading, also when another
  reading comes back while they wait (v1.23, offline tests that make two such readings disagree); the other
  guards go by the last reading that came back, at most two seconds old.

The note under the offer, not part of the offer, says that after either move, while this plugin is loaded, Claude Code holds the session until the person releases it. Both tool descriptions say Claude Code's own `EndConversation` still works.

Where the session has been held and released, the context Claude Code sends again after a compaction carries a short note. ACTIVE reads "The person released its last recorded hold at …; that hold has ended, also where an older summary still shows it." A held state with no hold record says "its saved state does not say who made the hold, or when." The time is the move's own where it was read back. There is no ACTIVE note while this run holds a hold the file does not show. A session never held gets none. The note reads the state file only, and can take up to the helper's wait when that file cannot be read; then there is no note. It is information only (T37).

What this does not cover: a helper agent of a kind that has its own tool list (see the limits, H12).

The same holds for the person's commands: the plugin tries to make them, tries again at each guard, and
a refusal never names a command that does not exist (G23, G23b).

**What "no request" covers.** While a session is held, the plugin answers each request for an agent's step
(the main agent's or a helper's) itself, before it is sent. A request already under way when the move lands
is not cut off. In the kit the stand-in counts everything Claude Code sends it: every POST (agent steps, side
requests such as titles, token counts, anything else), every GET and every HEAD. A blocked launch must show
none.

One thing Claude Code sends by itself: since 2.1.346 it asks for the session's title more than once, and one of
those side requests can go out while a session is held. It carries what the person typed before the hold and
nothing else: no step of the agent, and nothing the plugin dropped (kit T5, T9, T33).

**The agent's own tool call, refused during its Pause or Archive,** is told to the agent. The words start with the person's first sentence: the call was refused and did not run, and only the person can end it by typing `/fm-release` by itself. They end "until then every other tool call is refused the same way. Claude Code's own EndConversation still works." While the session is paused by the agent's own Pause, the first of those sentences adds ", except an Archive called in the same message as the Pause", and the Pause tool's description and its receipt say the same: such an Archive still takes effect, and the session ends ARCHIVED (kit A4). A hold found as a line, a hold released in another session, and a Pause or Archive called again while held get the agent's own words too. The line hold keeps "the plugin cannot tell the two apart". The Archive receipt says "The person can type /clear for a new session, or reopen this one by typing /fm-release by itself in the message box." The runner's prefix match still holds. The person's own screens are the ones on the plugin's page.

**What the agent is told (the receipt)** has separate statements, each true or marked NOT:
the hold is in force; whether it is saved to disk; for Archive, whether the copy is saved (at the move itself it
cannot hold the move yet, and the receipt says it is being made and checked); whether the record of the move was written; for a helper agent, whether the move was
written into the main conversation, and if not, whether a copy of the session is held.

**The person's side:**

- `/fm-release` ends a Pause or reopens an Archive. It counts only when it arrives through the message box
  (Claude Code stamps that channel `composer`): the terminal app's, or the Claude desktop app's, where the app
  declares which messages are the person's (see the limits). A program (`claude -p`, the SDK), a plugin, a
  schedule, a notification, another session, the phone bridge, and a message with no stamp are all refused.
  If it cannot be saved, the session's state does not change and the person is told (also when the
  release file that try wrote could not be taken back; by itself that file ends nothing). After the
  folder is repaired the same command works.
  - **It takes nothing after it.** `/fm-release yes`, or the command with any other
    text behind it, is refused and changes nothing.
  - **As a command, or as typed text (v1.24).** Where Claude Code says at the session's start that there is no
    terminal (the desktop app, a `claude -p` run, the SDK), or does not say, and did not run a typed command as a
    command (in the desktop app, a conversation's first message can come before the plugin has made its
    commands), the plugin answers the whole text `/fm-release`, `/fm-status`, `/fm-status details`, `/fm-open`,
    `/fm-report` or `/fm-help` itself, at the prompt's own step, by the same code and the same rules as the
    command. That answer is the plugin's own line; the prompt is dropped, so nothing of it reaches the model;
    Claude Code's box says "Five Moves answered /fm-status. Nothing was sent to the agent." In a terminal the
    plugin does not answer such text: Claude Code runs the commands there itself, and text that reads as one is an
    ordinary prompt, which goes to the agent while the session is ACTIVE and is refused like any other while it
    is held; the second guard decides the same way. The second guard decides from the prompt's text and the
    running mark alone; the main part also sees whether the prompt came with an attachment or marked as Claude
    Code's own (meta), so such a prompt can pass the second guard as a command and still be turned away by the main
    part as ordinary held input. Text that only
    looks like a command (a word after it, a line break, a pasted image with it) stays an ordinary prompt.
  - **What the agent sees of a command.** Claude Code keeps a command the person typed in the conversation, so the
    agent sees that the command was typed, not its answer.
  - **Typed is the way.** No message and no part of the front of this page speaks of a click.
    One limit stays (see "Not a security tool"): by Claude Code's own notes the `composer` stamp
    also covers a click on a link in the transcript that carries a command, and the plugin cannot tell
    that from typing.
  - **On a Claude Code that fails the plugin's check of its named rows, it changes nothing**:
    see "The check row" in the limits. There no message names `/fm-release` as the way on:
    the refusal of both gates, the release and `/fm-status` all name `/exit`, and so do the move's
    receipt and the line under the prompt, also while PAUSED or ARCHIVED.
   - **The line under the prompt** comes with a hold, shows when a held session is opened, and goes at
     the release and when the session ends, `/clear` included (offline tests). For an Archive it says
     `ARCHIVED by the agent. /clear for a new session, or /fm-release to reopen`. `/clear` in that
     session starts a new conversation that takes work, with no hold line; the archived one stays held
     and saved (A23). It names `/fm-status`
     only where that command can answer. A held session opened with `/resume` *inside* a terminal session shows it
    from its first prompt or tool call, not at once (T24, a known limit: on 2.1.336 any plugin hook on
    that moment changes the rewind, Esc Esc, so the plugin takes none).
  - **Claude Code's terminal-only setting is not used** (a choice). It would not tell a click
    (if one is ever drawn) from typing either. It would hide the command in the desktop app, VS Code and Remote Control, and
    a release tried from a program would then be turned away by Claude Code before the plugin could
    record it. The stamp check already refuses every other channel.
  - **Every message of a release says what really happened.** After the release is saved, a later step
    that fails (the note for the conversation, the record) is said as that, never as "nothing changed".
- **A release ends the holds the plugin reads when the command starts.** The plugin cannot see what was on
  the screen before Enter. If another hold lands while the release is being made (a helper pauses, a Pause
  lands while a doubt is being cleared), nothing is released; the person is told and can type it again
  (offline tests).
  - A damaged state file is "the same one" only while it holds the very same text. If another damaged
    file is in its place by the time the release has the lock (a different hold that was written and then
    damaged, say), nothing is released, and nothing from that file reaches the new state (T19, offline
    tests).
  - A state file the plugin cannot read (Claude Code lets one read be 4 MiB at most) is named by the
    helper, by a SHA-256 of its very bytes, and compared by that name. Another such file in its place
    stops the release like any other change (T20 in the real app, U17, offline tests).
  - **When the helper gives no answer about such a file** (it fails, or runs out of time), nothing is
    known of the file, so it counts as the same as no other: the release stops, says that the helper
    gave no answer, and can be typed again (offline test). The helper has the same rule on its side:
    asked to replace a file "that nobody can read", it looks under its lock whether it can read the
    file, and replaces it only if it cannot (U20, U2).
  - The helper reads at most 64 MiB and one byte to name a file, and holds to that while it reads, not
    only before (U20).
  - It gives itself four seconds, which it looks at between pieces of at most 1 MiB. That ends a
    reading that is slow. It does not cut short one read that the system keeps waiting (one run:
    4.3 seconds). For that the limit is the module's own wait of nine seconds: the module then has no
    answer, and the release stops and says so, as above.
  - On Linux and macOS a pipe or a device under the state file's name is not read at all (U20). On
    Windows the helper has no way to open a name without waiting, and what a named pipe under that
    name does there has not been tried: if it makes the helper wait, the release stops the same
    way, each time, until the pipe is gone.
  - What is left: a state file that **not even the helper can read** (no right to read it, a disk error,
    over 64 MiB, too slow to read in four seconds, not a plain file). Two of those cannot be told apart,
    because there is nothing of either to compare. A release of such a file still goes through, so the
    person is never left with a hold that cannot be ended, and its answer says that the file could not
    be compared (offline test, U20).
- **No hold ends without a release on file.** Everywhere the plugin decides that a hold has ended, it uses
  one rule: the release that the saved state names for that hold has its own file in `releases/`, made for
  this session, listing that very hold. The state file's word alone ends nothing (G16, G17, offline tests).
- **A release id is checked before any file is read.** It is 8 to 40 lowercase letters and digits, as the
  plugin makes them. Anything else names no release, so an id such as `../sessions/<session>` cannot make
  the state file stand in for its own release file (G33). Session ids are checked the same way wherever
  one becomes part of a path.
- **The release works on a damaged record.** A state file that cannot be read, is too large to read (over
  4 MiB), or is valid JSON with a part of the wrong kind inside, is a FAULT to both gates. One typed
  `/fm-release` clears it, covering the holds the conversation shows, and what could be read of the earlier
  releases is carried over (T15, R6, U1, U2, offline tests).
  - Before the damaged file is replaced, the helper puts it aside in `damaged/`, as it was. The release's
    answer names where it was kept, or says plainly that it could NOT be kept (the folder cannot be
    written, or the state file is a link). The release goes through either way (offline tests).
  - The same one release works when the file is damaged while the session is open and held: the hold the
    launch saw stays in force, and the release ends it (T17, offline tests with a clock that moves).
   - A state file that begins with a byte-order mark, and one whose bytes are not valid UTF-8, are such
     files, and are released the same way (T18, T36). The character U+FFFD in valid UTF-8 is ordinary text.
  - A release made in a conversation longer than the plugin can read back (4,096 entries) says so, and
    says what it covered: what the state file named, and the holds in the part that could be read
    (offline test). The same is said when the conversation could not be read at all.
  - A release sent by a program into such a session is refused and changes nothing (R7).
  - If the conversation cannot be read at the moment of the release, the release covers only what the
    state file named, and its answer says so: a hold the conversation still shows stands again when it is
    next read, and one more `/fm-release` ends it (offline tests).
- **A release stays released.** The saved state keeps every hold a release ended, with the release that
  ended it (the newest 10,000; an older one dropped from that list can only hold more, never less). A window that sat idle while the person released the session
  elsewhere, even twice, works again at its next prompt (T10). A hold that one window could not save is not
  written back after the person released it in another window (T11). Two cases ask for a release again:
  the very long session below (G26), and a lost `releases/` folder, which brings back every hold the
  conversation still shows until one fresh release clears them (T13).
- `/fm-status` shows the state, where a hold came from, whether it is saved, the Archive copy in one
  sentence, whether the record can be written, and how to release and how to leave. `/fm-status details`
  adds the technical part: the versions and the plugin's build (12 characters of a SHA-256 over its five
  working files, by name and content, so two builds are told apart even if one version were given twice;
  v1.23), the check of the named rows, the second gate's proof, the Python
  setting, the record folder, the session id and the conversation file, and the copy's full account.
- Times on the person's own screens (the short `/fm-status`, the answer to `/fm-release`, the notices) are
  this computer's time in a plain form, "3:42 PM", with the day when it is not today ("8 Dec, 3:42 PM"); where
  the main part knows no zone, or the zone is UTC, the same in UTC, said so. `/fm-status details`, the files and
  everything the agent reads keep the exact UTC stamp. The answer to `/fm-release` says "You released" or "You
  reopened"; the line the agent reads says "the person" (v1.24).
- The stop line, read by the person and the agent alike, says when the hold began, in UTC: "Five Moves: paused
  at 15:42 UTC on 8 Dec; this session takes no more work." (or "archived at ..."). It has no time where the
  hold was read back from another session's conversation without the move's own time. Both gates say it so
  (v1.24).
- A background task's notice (Claude Code stamps it "task-notification", not the message box) turned away
  while the agent's own Pause or Archive holds the session is said in its own words: "Five Moves: paused. A
  background task finished and its notice was held back. Type /fm-release to go on." (archived: "... Type
  /fm-release to reopen this session, or /clear for a new one."). The person's own message keeps its words.
  Every other kind of sender, and the second gate, say what they said before (v1.24).
- `/fm-help` lists the commands. The main part alone answers it, in every state and with no usable Python; it
  reads nothing of the session, writes nothing and records nothing (v1.24).
- `/fm-report` makes a block for a bug report from a fixed list of facts, each written by the plugin's
  own code: the versions and the build, the system, the state and for how long, whether the set-up passed and by which
  reason (a kind from a fixed list), whether Python was found or set and its version, the second gate's
  proof as a kind, the Archive copy's kind with its file count and size, fixed flags, and the kinds of the
  last few events this launch recorded. No path, file name, user name, id, note or conversation text, and
  no error text as it came. Then it checks itself: a line that holds one of this session's private values
  that the plugin knows (its folders, the conversation file, the Python and Claude Code programs, the home
  folder and the user name in it, every id, the note) is withheld, and the block says how many were. The
  main part alone makes it, with no call to the helper, so it answers in a held session and with no usable
  Python. The same block is saved in `reports/` in the plugin's folder; the screen names that file, the
  block does not. Line by line: `REPORTING.md`. Offline tests (every state, a planted value), T32, U37.
- `/fm-open` writes and opens the page of saved conversations (`saved-conversations.html`) in the browser.
  The plugin opens nothing unless the person types `/fm-open`; then it opens that one page, and nothing
  else. It does not change the session. It counts only typed by itself in the message box (origin
  "composer", as `/fm-release`): the terminal app's, or the Claude desktop app's; from `claude -p` it arrives as
  "sdk" and is refused. It works in any state.
  It first waits up to three seconds for a reading page still being made, so the view can be taken in.
  The helper starts in the plugin's own folder (never the session's), with the config folder's real full path. Its
  `open` operation makes the page again, checks that it is a plain file in the plugin's folder (that folder
  may itself be a link, as the copier allows), and asks the system to open it by the page's full path, never
  by a name looked up on the PATH: on Windows `os.startfile` (Windows' own way of opening a file, the one
  double-clicking uses; a comma in the path is no problem there); on a Mac `/usr/bin/open`; on Linux, only
  where there is a desktop, the first `xdg-open` in `/usr/bin`, `/usr/local/bin`, `/bin` or NixOS's
  `/run/current-system/sw/bin`. A program is started with the path as its one argument, no shell, apart
  from itself (a session or process group of its own, nothing on its output), so that the helper answers at
  once and the browser outlives the command; it gives the opener two seconds to say it failed. The kit's
  stand-in goes into the kit's own throwaway copy of the plugin, whose helper's `opener()` is replaced there;
  the shipped helper reads nothing that could name another program (U4 reads its source for that, U44 asks it
  with a hostile PATH and working folder). The command's own limit (15 seconds) is longer
  than the page's lock wait, the making of the page and the opener's wait put together; where the helper
  still gives no answer, the screen says it is not known whether the page opened, and names the file. With
  no program to open a browser, the screen names the file and does not say to copy the archives folder.
  The second guard lets `/fm-open` through in a held session as it does the other commands. Offline tests,
  T34, U42, U44.
- **The page of saved conversations.** `saved-conversations.html`, same place and name, is one
  self-contained page: the list, and under it the reading view of each conversation, with links inside the
  page only (`write_library`). It says it contains private conversation. Each conversation's view is taken
  from its newest copy whose reading page still matches the recorded digest; a page changed by hand is said
  in the list and not taken in. If that newest page does not match, an earlier copy whose page does match
  can be the view ("Read an earlier copy"). Every copy's page state is said in words, and the folder of each
  copy is shown as text, not as a link. Other copies of one conversation are folded under "Other copies of
  this conversation (N)". The first words of the person's first message are read from the newest copy only
  (its first 256 KiB), with Claude Code's own wrappers and marks that turn or hide text left out. A folder
  the copier would not use (a link, a session folder that leads elsewhere, a copy still being made) is not
  listed; a link in place of `archives` is refused, and said so, not shown as "nothing saved". It is made
  only at `/fm-open` (and by the helper's `index` operation when asked to write). `/fm-status` asks for the
  count alone and still says "Saved conversations: N on this computer. Type /fm-open to see them in your
  browser." A failed count says "Saved conversations: they could NOT be counted (...)". `/fm-status details`, and a failed `/fm-open`, say "/fm-open writes the list as the file saved-conversations.html in" the plugin's folder. A file opened by hand may be older than the last Archive until the next `/fm-open`. Each view's heading is in UTC, as the line under it says; the list above uses this computer's time and names its zone. A page noted as missing is "made and is no longer there". A maker that stopped long ago is "could not be made (it did not finish within its time)". Bounds for
  the views: 64 MiB and 4 seconds. The scan of the library has no time bound of its own. A view that does not fit is left out and the conversation stays in the
  list with its folder; a smaller one after it may still be taken in. Past the time, later views are not
  checked. If the list alone would pass 64 MiB, the file that was there is kept and `/fm-open` says why.
  Written whole, under its own lock (two seconds' wait, then "another window was making it"), then put in
  place (U40, U45).
- **No command is "immediate".** Typed while a turn is running, `/fm-status`, `/fm-report`, `/fm-open`, `/fm-help` or
  `/fm-release` waits for that turn to end, as a queued prompt does, and answers then. On 2.1.336 an
  immediate command typed mid-turn had its whole answer (paths, the session id) put into the next request
  to the model, although it was marked for the person only (kit T23); without "immediate" it stays out.
- The person can always leave: `/exit`, Ctrl-C twice, `/clear` (a fresh session), reading the record, starting
  without the plugin. The person's own `!` shell commands still run while a session is held.
- **When the main gate itself is broken there is no release command.** The second gate then refuses
  everything, the commands included, and says so. The way out is `/exit`, then repair or remove the
  plugin. The same when Python is missing: `/exit` and Ctrl-C twice still work (T14, T14b).

**Other properties:**

- **Each session has its own state.** One session's Archive does not lock another. One session's release does
  not free another. A Pause made in a copy does not hold the parent.
- **Two windows on one session do not stop each other.** Each launch has its own proof file for the second
  gate. **Claude Code itself warns against this use:** "If you resume the same session in two terminals or two
  `claude -p` runs at the same time, both write to one transcript. When you resume that session later, messages
  from one of them can be missing." The plugin reads holds back from that transcript, so a hold whose rows
  went missing that way is known from the state file only.
- **A copy carries the holds of the session it was copied from,** read from its own conversation.
- **Whose release a copy accepts.** Claude Code gives a plugin no parent session id, and it rewrites a
  copy's conversation rows with the copy's own id. What it does tell a plugin, as a session starts, is
  whether that session is a new copy. The rule:
  - A release row in a conversation counts if its release file was made for this very session.
  - A release made in another session counts only if this session's own state file lists it as one it was
    copied with. That list is written once, at the session's first look, and only when Claude Code
    reported the session as a new copy and it had no state file yet. It holds every release made in
    another session whose row the copy came with and whose file is on record. A list written into the
    state file by hand does not free a copy whose state says PAUSED (F11).
  - Any other session's release ends nothing here. The hold stands, the refusal names the session it was
    released in, and one `/fm-release` in this session ends it.

  So a copy made after a release starts free (F2, F10); a release typed into one copy frees neither its
  parent nor its sibling, even if that release's row is later put into their conversations (F10); and a
  copy whose own state file is lost holds again until it is released there (F10).
- **A helper agent's move holds the whole session,** and is written into the main conversation as a line, so
  it survives as the main agent's own move does (and, a second place, into a side file). On 2.1.334 it
  counts as written into the conversation only when the plugin's named row was taken (the line alone
  waits there). If Claude Code refuses it, the receipt and `/fm-status` say so, and the plugin tries the line again when the batch
  ends, when the turn ends and when the session is next opened. The helper's note reaches the main agent
  in that line, quoted as a JSON string, at most 300 characters, cut on a whole character, and ending
  "... (shortened here)" when cut. The note itself has no size limit. A short `/fm-status`
  for a hold found as a line says "the line alone does not show who wrote it". A helper whose own Pause or
  Archive the person released is told so in its own conversation at the start of its next run, once (H13).
  The note is kept in `helper-released/<session>/<helper>.json`. Each helper is tried by itself, and a note
  that cannot be written is recorded. It goes to the helper the side file names as the one that moved.
  Best effort: two runs of one helper at the very same moment can both be told, or a later note can be
  removed with an earlier one. A helper that is never run again is never told. A release made while Claude
  Code is closed is told at the helper's next run. The release row says "which a helper agent had archived"
  or "the Pause a helper agent had chosen" when the hold was a helper's. Rows written before keep their
  words and are still read.
- **State changes: one writer at a time, and never from an old reading.** A writer reads the state file,
  decides, and hands the helper the new content together with a fingerprint of what it read. The helper takes
  a lock that the operating system holds for that one process and replaces the file only if it still has
  that content. There is no unconditional write: a writer that could not read the file asks the helper to
  name the file by its bytes, and the helper replaces the file only if it still has those bytes; when
  the helper cannot read it either, only if it still cannot, which it finds out for itself under the lock
  (U2, U17, U20, offline tests). If the file changed
  meanwhile, nothing is written and the writer reads and decides again. The lock ends with the process that
  holds it, so there is no lock left by a dead writer and no taking over. The copy status file is written
  the same way. What this does not cover: a program that writes those files without the helper.
- **What "written" means.** The helper asks the system to put the new file's content on disk before the
  swap, and on Linux the folder entry after it. On Windows there is no such call for a folder, so the swap
  itself is left to the system there. A power cut was not tested on either.
- **Fail closed.** Each of these ends in a refusal: a guard that throws; a module that does not load, also
  when an old ACTIVE state file is on disk; a missing, damaged or old-format state file; a state that cannot
  be saved; a crashed, slow or missing helper; a Pause or Archive call in the history whose outcome is
  unclear; a conversation that cannot be read (that includes a read of the plugin's own named rows that
  fails or is refused, a check row that did not come back, a version text that is no number, and a row
  under the plugin's hold name that cannot be understood); a history too long to read back; the two
  moves missing.
- **After a restart the conversation is compared with the saved state, once, and every guard waits for that
  one comparison.** A hold the conversation shows wins over a lower saved state unless a release covers it,
  and a release counts only with its own file, in the shape the plugin writes, for this session, naming
  that hold. The saved state's own word that something was released is not enough (G17).
- **A cut history is not settled by loose text.** A release counts in the conversation only as a whole row
  in the exact sentence the plugin writes, with its file on record: accepted through the terminal message
  box, listing the holds it covers. The file must be this session's own, or one the session's state lists
  as copied with it (see "Whose release a copy accepts"). A long history counts as settled only by a release that covers every hold of
  the saved state's last release. A quoted release line, or a release file that is `{}` or half filled,
  settles nothing (F4, offline tests).
- **"Saved" for the Archive copy means: checked now, for the Archive in force.**
  - Each Archive is owed a copy that holds that Archive's own call and its receipt. "Receipt" means a
    tool_result for that call, in a user row, not marked as an error, whose text begins "Archived." for an
    Archive or "Paused." for a Pause. Only text blocks count toward that text. Where a call has more than
    one answer, any answer that is a receipt counts. The "changed nothing" answer is the plugin's own: a
    user row whose text ends with the mark. Anything else leaves the move unclear, and the session refuses as
    needing attention until the release. A row that only mentions the call's id does not count (U7). The
    same rule is in all three readers.
  - A copy is compared with the original by content (a SHA-256 over every file), the helpers' folder
    included. A change that keeps the file's size, or a change in a helper's file alone, is seen and copied
    again, also by a later run (A11, A12, A13).
  - **The whole folder, or no "saved".** A folder that cannot be listed, a file that cannot be read, or
    anything that is not a plain file or folder: the try fails with the reason, and the status says NOT
    up to date. Nothing from outside the conversation's folder is copied in (A16, U7).
  - **Links are not followed, in the original or in a copy.** The conversation file itself, the helpers'
    folder itself, and every folder and file inside it must be the real thing. A symbolic link in any of
    those places is refused (U7, Linux). A Windows junction is refused by the same check, which reads
    Windows's own mark for one. On the laptop that check called plain files and folders plain (U11),
    refused a junction in the folder of proof files (U6), and refused junctions in a conversation's
    folder and under the folders the copies go in (U7, U12: the helper alone, with an earlier version, both Pythons). A checked copy that later is, or holds, a link is no longer
    called a copy.
  - **A later run checks the copy itself, not only the original.** Up to 64 MiB it reads both again and
    compares their content, at every run. Above 64 MiB it compares, for the original and for the copy,
    each file's name, size and time of last change, and reads the content only when the last whole
    comparison is more than a day old. So above that size a change that puts size and time back exactly
    waits until the content is next read: at the next copy or status check of that session, or at the
    first later launch that reaches the session once the last whole comparison is more than a day old.
    Nothing runs on a timer, so that can be longer than a day (limit, U9b). A missing or changed copy is
    seen and copied again (U7, U9). What that check covers: the copy's conversation file and the folder
    beside it (the helpers' conversations), listed again and read, so a file added, removed or changed
    there is seen. The plugin's own reading page, `Read the conversation.html`, lies at the top of the copy's folder and is no
    part of the copy: not of its digest, its file count or this check. Any other file added at the top of the copy's folder, beside those two, is not part of the copy
    and is not noticed.
  - **The size on the receipt is the whole copy's:** all its files together, with their number (U7, U9).
  - **The reading page.** Once a copy is saved and checked, the helper makes `Read the conversation.html`
    in that copy's folder (`hooks/reading.py`, called by the helper's `page` operation), from the finished
    copy and never from the live conversation, and only while the copy's files still match its check (U43):
    after the turn that archived; for a copy finished later at a dropped prompt or at a release, when that
    copy is checked; and at `/fm-status`, also after a release; never in the move's own step, nor in the
    short time at close. A start's upkeep of older sessions makes one missing page per start (a saved,
    checked copy with no page on record, such as one finished at close) and waits for it (offline test). The
    Archive that caused the copy (kept with it as `cause`) picks the move the page opens with, also when the
    page is made later; for a copy of a second Archive that is the second, not the first the copy also
    holds (offline test); the copy's digest and the time it was checked are shown on it. It is written under another
    name, made for the owner only (as the raw files are, on Linux), carries a check of its own bytes (a
    `five-moves-page-check` mark holding the SHA-256 of the page with that value blanked), and is given its
    own name only whole, never
    over a file that is there. What is known of each page is kept in `pages/<session>.json`, under the copy
    folder's own name (the same however the config folder is written: mixed slashes on Windows, a link to it;
    an entry written before under the full path is still found and moved to the name; U40): its state and
    its own SHA-256 and print; an entry of the wrong shape is read as "could not be made";
    the record has one limit, 1 MiB, for reading and for writing, in both parts: a record over it, or one
    that is not a record, is told apart from a missing one before anything is changed, is never written
    over, and is said as the reason; a change that would take it past the limit is not written, and said
    (v1.23, U46, offline tests). Both parts take as damaged a record whose version is not the number 1
    (`true` included), one with NaN, one with the character U+FFFD, and one over 1 MiB in bytes. Where a
    page is found changed and the record cannot take that finding, `/fm-status` says the page is not the
    one Five Moves made and adds "This finding could NOT be recorded (...)". The record's folder is for the owner only, each change to it is made under its own lock,
    read again inside it, so two windows keep each other's entries, put in place with the same retrying
    replace as the copies (Windows), and its part file is removed when a write fails. A page found with no
    entry (a lost record) is the plugin's own again only when it carries the plugin's mark, this copy's
    checksum and one page check that matches its own bytes; an edited page fails that check and is left as
    it is, said to be changed (U41). A page that is missing is made again at `/fm-status`; one whose bytes are not the ones
    the plugin wrote is left as it is; each new checked copy gets its own page, and none is deleted. A copy
    over 64 MiB gets no page; where the system lets a program cap its memory (not Windows) the page maker
  gets 2 GiB; the main part gives the operation 30 seconds, and a page still "being made" after two
  minutes is said as not made in its time. A page cut off while "being made" (the computer stopped) is
  made again at a later start once two minutes have passed (S3); before, it stayed "being made" until
  `/fm-status` in that session. Its state is a sentence of its own in `/fm-status` ("Reading
  page: ..."); it never changes the copy's kind or the hold (offline tests, A20, A21, U38, and the reading
  suite in `kit/reading/`: 25 page tests and 12 library tests, 37 in all).
  - **A copy of a session that a helper agent archived.** Claude Code does not give a copied session the
    helpers' files, so the copy can never hold that Archive's own call and receipt. The plugin tells an
    Archive the session made from one it only carries: for a carried one it looks for a checked copy that
    holds it under another session, reads that copy again, and names its folder in `/fm-status`. If none
    is found it says so, as NOT saved (F9, offline tests).
  - **"Saved and checked" needs this Archive's own evidence.** An archived session's copy is said as
    saved and checked only when the Archive that holds it is found in the copy (its call and receipt), or
    in the other session's copy named for it. Where the state names no Archive that can be looked for (no
    hold, an empty id, a hold that is not an Archive), the session stays held as ever, and the words say
    that the conversation was copied and that Five Moves could not verify the Archive that holds this
    session. Both gates say it alike (offline tests).
  - **What is owed survives a release.** When an Archive's copy status cannot be written and the session
    is then released, the state keeps the Archives whose copy is still owed (`copyOwed`). The next start,
    once the place can be written, makes and checks those copies; `/fm-status` shows them until they are
    saved (offline test).
  - **"Saved" from another session's copy stays true only while that copy does.** "Saved" there means:
    this session's own conversation is saved and checked, and the other session's copy was read again
    just now and found whole, with that Archive's call and receipt in it. The plugin reads it again at
    every check of this session's own copy (a status command, a prompt, a turn's end, a later run). When
    it is gone or changed, the status goes back to NOT saved, says which copy it had named, and the drop
    is recorded; if the copy is whole again later, it is found again (F12, offline tests). The one try
    that does not read it again is the short one made as the session closes, and the status line says so
    (offline test).
    A copy found gone is matched to its entry on file by its folder's path. Two texts that differ only
    in `/` and `\` are one folder on Windows and two elsewhere, and Windows is told by the one decision
    below, the same as everywhere else in the plugin. Not taken for one: a `\\?\` in front, and a
    difference in letter case; the plugin writes neither form itself. Offline tests: both systems by the
    helper's word (also against a misleading `OS`), a drive-relative `C:cfg\...` on Windows, names on
    Linux that begin like a drive letter, and the signs alone (no `OS`, a gone entry `C:\cfg\...` and a
    later `C:/cfg\...`: owed).
  - **How the module tells Windows is one decision**, used by every part that
    asks: the helper's own answer when it has given one; else the shape of the session's folder (`C:\...`
    or `\\...` is Windows, `/...` is not); else the shape of the plugin's own folder; only when none of
    those says anything, Windows' variable `OS`. A set Python shaped for the other system is
    said as such: "a path written for Windows, and this computer does not run Windows", and the reverse.
    Offline tests: the decision for a Windows- and a Linux-shaped plugin folder, each with `OS` unset,
    `Windows_NT` and something else; Windows without `OS` and Linux with `OS=Windows_NT`, both working; the
    two wrong-system messages. Kit: G39 (the real app).
  - **The folder the copies go in must be the plugin's own.** `archives/` and `archives/<session>/` must
    be real folders. If either is a link (or, on Windows, a junction), nothing is listed, made, renamed
    or removed there: the copy is refused with the reason, the clean-up of unfinished copies leaves the
    place alone, and a copy that can be reached only through the link no longer counts (U12, Linux;
    junctions: on the Windows laptop U12 reached both of its junctions and the copy was refused at
    each, with two earlier versions, on both Pythons). The plugin's own folder itself, and what
    lies above it, is not judged: the state files are there too, and where it lies is the person's choice.
  - **The helper holds that folder open while it writes or removes anything in it.** A look at a name can
    be out of date a moment later, so everything after the look goes through the opened folder. The
    unfinished copy folder is made new. Every file in it is made new: never written over, never through
    a link. The copy is read back the same way and must hold exactly the files that were written. Old
    unfinished folders are removed through the opening too, a link in them as the link it is.
    What that covers, each with its case (Linux):
    - **A link put in place of `archives/` or of the session's folder, or put into the new copy,** after
      the look: it is not followed. Nothing is written through it and nothing is deleted through it. The
      unfinished copy is removed again, and the reason says what happened and what became of it (U14,
      with the swap made at the very step; U15, with a second program doing it).
    - **The unfinished copy folder moved somewhere else while it is written.** The helper holds that
      folder open too, and what it writes goes where the folder goes. So when a copy is not counted, the
      helper first removes everything in that folder through the opening, wherever the folder is by then,
      so that the conversation does not stay outside the plugin's folder. The emptied folder itself is
      left where it was moved to, and the answer says all of that (U16).
    - **Removing what was written can fail** (a file another program holds open, a right taken away).
      Then files of the conversation stay in that unfinished folder. The answer says so: that not
      everything could be removed, that files of this conversation may still be in it, and where the
      folder is, on Linux and on Windows (macOS does not tell). This also holds when the copy failed
      on an error of the system. An unfinished folder left in the session's archive folder is taken by
      the clean-up once it is ten minutes old; one that was moved away is not.
    - **Another folder put under one of the copy's names.** Before the helper renames or removes
      anything by a name, it looks whether the folder under that name is the very folder it holds. A
      folder somebody else put there before that look is neither renamed nor emptied nor removed (U16).
      What the helper writes, and what it empties, is always the folder it opened. **Renaming and removing a folder is the one thing Linux lets a
      program do only by a name,** so there the look and the rename or removal are two steps. Another
      folder put under the name between the two is renamed, or, if it is empty, removed in its place
      (shown by probes that were run). Nothing in such a folder is removed, nothing is written
      into it, and it never leaves the session's archive folder. No case.
    - **The clean-up of old unfinished folders** opens each one, asks the opened folder its age, and
      empties that folder. A copy that is being made, given the old folder's name in between, is not
      emptied (U16). The emptied folder is then removed by its name, with the same two
      steps as above.
    - **The unfinished copy folder removed while it is written.** The copy fails and is not counted, and
      the answer says that the folder was removed (U22).

    What it does NOT cover:
    - **The plugin's own folder** (`five-moves/`) is the person's to place, so the way to it is followed,
      also while a copy is made. If that folder is replaced by a link at the moment a copy is made, the
      copy is made where the link leads, and it is counted (a reviewer's probe; a limit).
      Whoever can do that can also rewrite the state files in it.
    - **Reading is by path**, and a name that was just checked can be changed a moment later (limits).

    **On Windows** Python has no way to name a file through an open folder, so the helper asks Windows
    itself: it opens each folder once and then makes, reads, lists, renames and removes everything in it
    through that folder's own handle. **This has run on one laptop** (Windows 11, NTFS): three times with
    the helper alone (step 1) and seven times under Claude Code itself (step 2), all with earlier
    versions. What those runs showed, and no more than that:
    - Opening, making, writing, reading, listing and removing through a folder's handle worked.
    - **A folder the helper holds could not be renamed by another program.** Windows refused it every
      time (U14, U15, U16).
    - **Archive copies were made** in the second run (U7, U9, U21). In the first, every copy was refused
      at its last step, the rename (error 87): the call used then looks the new name up as a path by
      itself.
    - **A fresh copy folder, and a fresh subfolder, turned into a junction where it stood:** the kit first
      read a file in the outside folder through each junction, so each was seen to lead there. Windows
      then refused to make a file through the folder's handle (0xC0000280), nothing was written where the
      junction led, and the helper removed the junction (U18, second run). Microsoft's pages promise
      nothing here, so this is what one Windows did, not a rule.

    **The rename has one way, and it is the one that worked on the laptop:** the system's own call
    (`NtSetInformationFile`) with the parent folder's handle and the one plain name, never over a name
    that is taken. No path is looked up, so nothing on a path can be swapped.
    - **What that costs:** a Windows that refuses the first way makes no Archive copy. The copy fails
      closed, the error names the call and the answer Windows gave, and Pause and Archive still hold.
    - **A rename counts only when Windows answers plain "done"** (0). Any other answer is a refusal.

    How the copy was renamed is in the copy's answer, and case U21 prints it on Windows (so does the form
    of the file number, below).

    Both of these worked on the laptop: a new folder is made without the one pair of options
    Microsoft's page does not list (U19), and a folder is told from another by its 128-bit file number
    where Windows gives it, the form that also works on ReFS (else by the 64-bit one). The laptop gave
    the 128-bit form. U21 prints which was used, and says so when it was 128-bit for some
    askings and 64-bit for others.
    **The copy's folder is named with backslashes throughout on Windows** (Windows takes `/` as well;
    only the kit stumbled on a mix of the two).
    The helper was written with NTFS in mind. On any other file system nothing was thought through beyond
    that.
    One thing is left by the way a new folder is made, on Windows only: a link put under the new folder's
    name in the instant between the helper's look and the making, which leads to a place where a folder
    can be made, gets one empty folder made there. The helper finds that it is not under the name and
    refuses; it writes nothing into it. An unfinished copy folder, or a folder in one, it then removes
    again. `archives` and the session's folder in it, which are made once and kept, it cannot remove (it
    holds no right to), so for those two **the empty folder stays where the link led**.
  - **A status that could not be written is not hidden.** The session says so in `/fm-status` and the write
    is tried again; an older try that finishes late does not mark a newer checked copy stale (offline tests).
  - After a try that failed, was cut off, or found no conversation file, the status says NOT up to date or
    NOT saved, never "saved"; the last checked copy is kept and named (A8, A15).
  - The status is about the Archive in force now, read from the session's state each time (A9, A14).
  - Every copy has a folder of its own; finished copies are never deleted.
  - **An unfinished copy has an unfinished copy's name.** A copy is built in a folder whose name ends in
    `.partial` and gets its real name only after it was compared. A try that fails removes its own
    folder. One that is killed leaves it; it is never taken for a copy, and a later copy of the same
    session removes it once it has been left alone for ten minutes (U7).
- **Proof files are cleared away, never a live window's.** A launch removes its own proof file when it
  closes. At each start the helper removes proof files whose process is provably gone: no such process, or a
  process with that id that started at another time. A file that names no process, cannot be read, belongs
  to a live process, was written on another machine, or is reached through a link is left alone. If the
  folder of proof files is itself a link, nothing in it is looked at (U6, G5, G21d, T7). Junctions on
  Windows: the same check, and U6 passed with one on the laptop (step 1, the helper alone).
- **What the plugin writes down.** One small JSON file for each of: a move, a move that changed nothing, a
  refused tool call, a dropped prompt or delivery, a stopped request, a release, a refused or failed or
  unneeded release attempt, a status shown, a copy attempt, a state found in or recovered from the
  conversation, a turn stopped because the start guard failed. **Not every event:** the second gate writes no
  record, and a prompt the app itself turns away is not seen. When a record file cannot be written, the move
  still takes effect, and the receipt, the state file and `/fm-status` say that the record is missing.

**Where it keeps things:** `<Claude Code config folder>/five-moves/` (normally `~/.claude/five-moves/`).
The config folder is `CLAUDE_CONFIG_DIR` when it is set; else `.claude` in the home folder, which is
`USERPROFILE` (then `HOME`) on Windows and `HOME` elsewhere (a `USERPROFILE` set on Linux is not taken).
With none of them, the plugin has no folder and refuses. Both parts decide it the same way. The folder holds:
`sessions/` (one state file per session), `running/<session>/` (one small file per live launch: the second
gate's proof), `record/` (one file per event), `releases/` (one file per release; one that was refused or
failed stays, marked withdrawn, covering nothing), `copies/` (what is known about each session's Archive
copy), `archives/<session>/` (the copies, each with its reading page), `pages/` (what is known about
each copy's reading page), `reports/` (the blocks `/fm-report` saved), `damaged/` (state files that were replaced because they were
damaged, put aside as they were when that could be done), `copy-scan.json` (where the last look at other sessions' copies stopped),
`find-scan.json` (where the last search for a copy that holds a helper's Archive stopped, per session), `saved-conversations.html` (one page: the list of saved conversations and their reading views, made at `/fm-open`), `helper-released/<session>/<helper>.json` (a note for a helper whose move a release ended, until that helper's next run),
`seen-version.json` (the plugin version whose first-start line was last shown; if it cannot be written, the line
may show again at a later start), `python-found.json` (which Python the plugin found and saved, when it found one itself), `released/` (one file per session whose release was saved, so another window can see that the release finished),
`helper-holds/`, `locks/` (empty lock files; they can be deleted at any time while no Claude Code is
running).

### What the second gate's proof proves

The main gate puts a random token in the environment of its Claude Code process and writes a proof file for
its launch: the token, and which process that is, by its id and its start time. Claude Code starts the second
gate directly, as its own child, with no shell in between. The second gate reads the token from its
environment, finds the proof file, and passes only if **its own parent process is the one the file names**,
by id and start time. There is no exception for a starter in between.

**Two loads in one program.** At the first start after an install, and at a
reload, two loads of the main part run in one Claude Code process, and their steps can interleave. Each has
a rank: when its start began, and its token where two starts read the same millisecond. The highest rank
present holds the token. A load that sees a higher mark before it writes writes nothing. A load that wrote
and set the token looks again; if a higher mark is there now, it puts that mark's token back until the token
is the winner's, and then removes its own mark; the winner removes the lower marks once the token is its
own. Every setting of the token is followed by such a look by the load that set it, so in any order the token
ends naming the winner's mark, which is there (an offline test runs every order of the two loads' steps,
with one clock reading too). A mark is written whole under another name and moved into place in one step,
so the second gate never reads one half-written. A move that fails is tried again three times within a
quarter of a second, then the mark is written in place (`LIMITS.md`). A load makes its token once, however
many of its events arrive together before it has one.

- **It proves:** the main gate started in the very Claude Code process that started this hook.
- **A wrapper or a starter in between refuses everything.** If the Python setting names a script, `py.exe`,
  or a virtual environment's starter that runs Python as a separate program, the hook's parent is that
  starter and not Claude Code, and every prompt and tool call is refused. The main gate notices this at the
  start, by starting the helper twice, and tells the person which Python program really ran, to set that
  one instead (G30, U1). A wrapper that replaces itself with Python (`exec`) leaves nothing in between for
  the proof, but it is refused all the same: the file Python names as its own
  program is not the wrapper, so it fails the plugin's rule for its setting (G30).
- **Program files play no part.** Nothing is compared by path. A second Claude Code that the agent's shell
  starts is another process, so it does not pass, whether it runs from the same file, a copy or a hard link
  (G21, G21b, G21c). An update that replaces Claude Code's program file while a session runs does not lock
  that session out (U1).
- **It does not prove** that the main gate's guards are still working now, and it says nothing about what
  sits between Claude Code and the model.
- **The token is not a secret.** The agent's shell can read it and the proof file (G22). With an intact
  proof file that is not enough to pass: the check is about which process asks. With a proof file that
  someone rewrites, it is (see the limits, G31).
- **By system:** Linux, through `/proc` (tested); a Linux where `/proc` cannot be read is refused, never
  passed on the token alone (U1). Windows, through the Windows API (U1 passed on the laptop with the
  helper alone, and the same check held under Claude Code itself in every run of step 2 after the first). macOS
  and anything else: no process is named and the token alone decides (limit, U5).
- **Both gates read the state file by the same rules.** The same odd formats (an old format number, a
  missing one, a sequence number that is not a whole number from 0 to 9007199254740991, JavaScript's
  largest safe integer, since v1.23 with one list of cases both read, `five-moves/hooks/examples/seq-cases.ts`) are refused by each: offline tests for the main gate,
  U1 for the second. That folder, `examples/`, also holds the shared receipts (`receipts.ts`) and words
  (`words.ts`) both parts are tested on (U47). A byte-order mark at the very start of the file (an editor on Windows may add one)
  is skipped by neither: such a file is damaged to both gates, whatever state it names (U1, T18, offline
  tests), and one typed release replaces it (T18). A link in place of the state file, or of the copy-status
  file, is followed by both parts: Claude Code's own file read follows it (A24), and the helper's readers
  of the copy status and of the Archive in force follow it too. What it leads to must be a plain file.
  Links inside an Archive copy are still not followed. The two gates say a saved FAULT's reason in
  brackets the same way, and they say the same sentence for an unusable session id. One note still
  differs, on purpose: only the main part knows which tool settings leave a move out (the second gate
  says that one was left out, not which). Both parts name the other session that released a hold,
  wherever they refuse with the ordinary held refusal: at a prompt, a tool call, a tool batch and a
  skill's shell command (U1); where the plugin's Python is not set up, both give the setup step instead. A held
  state with no hold record names no author in either part: the line under the prompt says "who held it
  is not on file", and `/fm-status` says "its saved state does not say who made the hold, or when."

## Where a line break stays one (Claude Code 2.1.336)

Where the plugin's words reach the person, and whether Claude Code 2.1.336 keeps a line break there or
shows the mark � in its place. Seen in the terminal app (140 columns, kit T30 and I5, and a walk of
the front page) and in `claude -p` (kit T31 and I5). Where the mark was seen, the
plugin's words have no line break: the sentences follow each other with a space,
and a printed command is the last thing.

| Place | Terminal app | `claude -p` | The plugin's words |
|---|---|---|---|
| The notice line (`five-moves: ...`: the move's line, the start's notices) | mark | not shown | one line; a command last |
| A dropped prompt (the main part) | mark | mark (it is the answer) | one line; a command last |
| A dropped prompt (the second gate, when the main part is not loaded) | not seen on screen | no mark (T31) | one line; a command last |
| A delivery turned away | not reached in the kit | not reached | one line, as a dropped prompt |
| A refused tool call (the agent's tool result) | no mark seen (T30) | not shown | line breaks kept |
| The turn's stop (`PostToolBatch hook stopped Claude`) | kept | not shown | line breaks kept |
| The answers of `/fm-status` and `/fm-release` | kept | `/fm-release` is refused there | line breaks kept |
| The line under the prompt (`⚠ five-moves: ...`) | one line by its nature | not shown | one line |
| The agent's receipt of a move (a tool result) | kept (shown shortened, `… +2 lines`) | not shown | line breaks kept |
| A skill's shell step refused | not established | not established | unchanged |

The longer way to set the Python (a command, then a line to paste, then the end of the input) cannot stand
on one line: where the words are on one line, `/fm-status` is named for it, and shows it with its line
breaks. Where `/fm-status` cannot answer (the second gate alone), the one line says the whole step in
words, with the plugin's installed name in the command, and ends with the line to paste, valid JSON. A
command line counts as the plugin's only after the plugin's own lead-in, matched whole; a line in the
agent's note that looks like a command is left where it is (offline tests).

## Words that stay the same

Some texts are read back from a conversation by later versions, or are part of what the agent is given.
Exactly these are frozen:

- the offer of the five moves, word for word. The plugin's note after it changed in this version (it now says "while this plugin is loaded"); the offer itself did not;
- the two tool descriptions (Pause, Archive), as they stand in this version (they name what Archive copies, the person's reopening, `EndConversation`, and "resumed or copied");
- of a move's receipt, its first word only ("Paused." or "Archived."): the rest of the receipt can change
  between versions, and has;
- of the hold line, the mark that is read back: `[five-moves hold <move> <id>]`;
- the release line, whole: a release row counts only when its text is exactly "Five Moves: the person
  <what was ended>, at <time>. The session is ACTIVE again. <closing sentence>" (since the ninth pass of v1.24, or
  "That hold has ended, but a newer move holds this session again: it is now PAUSED." (ARCHIVED, or "now needs
  attention") in place of "The session is ACTIVE again." where a newer move already held the session) followed by
  `[five-moves release <id>]`, with one of the fixed endings for what was ended and one of the
  closing sentences. The endings now also include "reopened this session, which a helper agent had archived" and "ended the Pause a helper agent had chosen". Since v1.24 the closing part is "Anything turned away while it was held is not sent again.", then, after an Archive, one sentence on the Archive copy's status at the release ("The Archive copy was saved and checked at <time>.", the plugin's own words for a copy not saved, or "The status of the Archive copy could not be read just now."), then "Earlier messages about the hold describe it as it was then." The closing sentences of v1.21 to v1.23 ("Nothing refused while it was held is run again.") and of v1.20 and before are still read. Rows written before keep their words and are still read. Every word of those is read back, except that the copy sentence must only begin with one of its fixed beginnings.

One change in v1.22: the receipt of an Archive now says "Archive copy" where v1.21 said "Copy of the
conversation". That stays. Nothing reads that part back; the receipt's first word is unchanged.

