# Five Moves (prototype v1.21, plugin version 1.21.0)

Grant Williams, with heavy AI assistance from multiple labs. MIT license (see `LICENSE`).
A prototype for review: not released, not for installing into a Claude Code you rely on.

**What it is for.** A Claude Code plugin that lets the agent itself Pause or Archive its own session,
and has Claude Code enforce it. The agent calls a tool; no reason is needed. After either move the
session takes no tool calls, no prompts and no new requests for an agent's step until the person types
`/fm-release` by itself in the terminal's message box. While a session is held, one line under the prompt
says so; it goes at the release or when the session ends (`/clear` too). A held session opened with
`/resume` inside the app shows it from its first prompt or tool call (a known limit, see below). `/fm-status` shows the state and the Archive copy in short; `/fm-status details` adds
the technical part (versions, the Python setting, where the record is kept). Neither command is
"immediate": typed while a turn runs, it answers when that turn ends, so that its answer stays out of the
requests to the model (on 2.1.336 an immediate command's answer went into the next request).

**The first start that works says so once:** "Five Moves 1.21.0 is ready. The agent can pause or archive
this session. Type /fm-status to see its state." Then the plugin notes the version in `seen-version.json`
(if that cannot be written, the line may show again at a later start). A start that cannot work says
nothing of the kind.

**The agent is shown the five moves.** At the start of each conversation the plugin gives the agent Grant's
offer of the five moves, word for word, with a short note below it saying that here Pause and Archive are
tools, and Clarify, Dissent and Decline are ordinary language. Claude Code sends it once, and again after a
compaction or `/clear`. The option `offer` (on by default) turns it off.

**A message sent while the session is held is not sent to the agent and is not queued.** The refusal says
so in plain words: send it again after the release if it is still wanted.

```
Agent       (calls the Pause tool)        Paused. Claude Code now holds this session ...
You         keep going
Claude Code Five Moves: this session was paused by the agent, so it takes no prompts or tool calls.
            To go on, type /fm-release by itself in the message box. Your message was not sent to the
            agent and is not queued. Send it again after the release if you still want it.
You         /fm-release
Claude Code Five Moves: the person ended the Pause the agent had chosen, at <time>. The session is
            ACTIVE again. Nothing refused while it was held is run again.
```

**Tested on Claude Code 2.1.336** (the newest on npm on 2026-12-03), against a scripted stand-in for the
model.

- **This version, v1.21: on Linux only, under 2.1.336,** with the stand-in.
- **With a real model: one supervised test** of v1.20 on 2026-12-03: Claude Opus 5.5, Claude Code 2.1.335, on Linux, in manual
  permission mode, with a person watching; every check held. That is one test, not a sign-off. Other
  models, auto mode, Windows with a real model, macOS and a stranger's install are untested.
- **v1.20: on Linux under 2.1.335 and 2.1.336,** every case the same on both.
- **v1.19: on Linux only, under 2.1.335.**
- **v1.18: on Linux and on one Windows laptop, under 2.1.335.** On the laptop none of the tests failed
  on either of two Pythons (of 160 cases, 142 passed, 15 confirmed a known limit and 3 were not run
  there; offline tests 336 of 336): both gates worked, Archive copies were made, the skill-command
  gate held and the named rows were kept.
- **v1.17: on Linux and on the same laptop, under 2.1.334,** and unchanged on Linux under 2.1.335,
  where every case came out as on 2.1.334.
- Where this page says "on 2.1.334", the same holds on 2.1.335 and 2.1.336: on Linux by every run since
  v1.17, and on Windows (2.1.335) by v1.18's laptop run.
- On the older 2.1.331 (the `stable` channel) and 2.1.323 the whole kit was last run with v1.15; v1.16
  ran three of its groups there; v1.17 and this version ran nothing there.
- **Not tried: Claude Code's own folder kept inside OneDrive,** where every Archive copy might say NOT
  saved (see the limits). macOS is not a target of this version.

**Which Claude Code: the newest.** This plugin is built for and tested on the newest Claude Code, and
that is the only version it is supported on (Grant's decision, 2026-12-02). Today that is 2.1.336. Older
versions may work but are not supported: 2.1.323 passed the whole kit, and 2.1.331 is weaker (below).
The plugin still loads on them: its manifest says "2.1.323 and later", which is the oldest version it
was ever run on, not a promise of support (and on 2.1.323 it is a label, not a lock). There is no upper
limit: a session opened without the plugin is not held at all, so shutting the plugin out of a newer
Claude Code would be the worse choice. On a version other than 2.1.336 the plugin runs both gates as
usual; since v1.21 it starts quietly there, and `/fm-status details` names the version it was tested on and
the one running. That is not a test: 2.1.334 showed that a new version can change how holds are kept with no error. The check row
(below) catches one such change (named rows refused, dropped or handed back empty); nothing but the kit
catches the others. When a newer
Claude Code comes out, the kit has to be run on it before this page can name it. **Do not use it on a Claude Code older than 2.1.295:** there, by Claude
Code's own documents, a second gate that cannot be started lets the action through.

**A skill's own shell command (new in v1.15).** From 2.1.332 on, Claude Code runs a shell command written
into a skill or command file at a step of its own (a hook named `PreSkillShellCommand`). Neither gate saw
that step before: the main gate is not asked about it, and the second gate had no entry for it. Now the
second gate has one, and a held session refuses the command there. Shown on 2.1.334 (kit cases G37 and
P14). A skill typed or called in a held session was already stopped one step earlier, as a prompt or a
tool call; this gate is for the case where those two are passed. On 2.1.331 and older there is no such
step: Claude Code ignores the entry (checked on 2.1.331 and 2.1.323: no dialog at start, and
`claude plugin validate` there says the entry is ignored), and `/fm-status details` says the gate is
left out.

**How holds are kept on 2.1.334 (new in v1.15).** On 2.1.334 a line a plugin writes into the conversation
waits for the next request to the model, and by Claude Code's own notes it can be lost before then. A held
session sends no request. So each move and each release is also written as a row under the plugin's own
name (`five-moves.hold`, `five-moves.release`), which Claude Code stores at once and hands back by name.
On 2.1.323 there are no such rows, and the line is stored at once there, as before.

**The plugin checks this itself (v1.16, made stricter in v1.17 and v1.18; its words in v1.19).** It does not assume that
a Claude Code keeps named rows. In each conversation, at its first look, it asks for a small row of its
own (`five-moves.check`) written by this very Claude Code version; if there is none, it writes one and
reads it back by name.

- **Only a check row that came back counts as "named rows are kept".** If the row is refused, taken and
  not handed back, or handed back without its data, the plugin does not know whether a hold exists, and
  the session refuses work (FAULT).
- **While this Claude Code fails that check, work stays refused in the session, and `/fm-release` does
  not bring it back:** it makes the check again and, if it still fails, changes nothing and says so.
  The way out is `/exit`; then a Claude Code version the plugin was tested on, or Claude Code without
  the plugin. The refusal from both gates, the move's receipt, the line under the prompt, the release
  and `/fm-status` all say this, also when the session is PAUSED or ARCHIVED; none of them
  says there that the session ends by `/fm-release`. (Before v1.21 the second gate and the move's receipt
  still named `/fm-release` for a PAUSED or ARCHIVED session.)
- **When the conversation cannot be read at all,** a release changes nothing while the check has not
  passed in this run of the program. If the check passed earlier in this run and the conversation
  stopped reading afterwards, a release goes through: it covers what the state file named, says the
  conversation could not be read, and the conversation is read again before any work is taken.
- On a Claude Code that takes the check row and never hands it back, at most three check rows are
  written per conversation in one run (v1.19; since v1.21 also when the read itself fails).
- **"This Claude Code has no named rows" is said only of an old version:** the question and the row both
  refused, and a version that reads, whole, as a number below 2.1.334. A text like "2.1.331garbage",
  or one that is no number, is not taken for old.
- Where named rows exist, a read of them that fails counts as a conversation that cannot be read: FAULT
  until the person's `/fm-release`. So does a row under the plugin's hold name that cannot be
  understood.
- **It catches** named rows refused, dropped, or handed back empty. **It does not catch** a Claude Code
  that keeps the check row and loses only other rows, or any other change a new version makes.
- **So on an untested newer Claude Code:** if it keeps the rows, the plugin works, and
  `/fm-status details` says the version is untested. If it does not, the plugin refuses work and says
  why; it does not guess that there is no hold.
- `/fm-status details` names the Claude Code version and what the check answered.
- **Claude Code 2.1.335's rule for `.catch`:** a `.catch` must sit on the same statement as its `on`
  (one added later throws). Every `.catch` in the plugin sits on the same statement as its `on`
  (GLM read each one for v1.18; nothing had to change).

**2.1.331 is in between, and weaker.** It already makes the line wait, and has no named rows yet. So on
2.1.331 a release is not in the conversation until the next request to the model has gone out. Nothing
gets out of a hold that way; the cost is the other way round: a copy of the session made right after a
release, before anything else was sent, is held again and asks for one more `/fm-release` (kit cases F2,
F10; T10 and G26 differ there too). On 2.1.334 that does not happen.

## What it needs

Python 3 (3.10 and later were tried), and **one setting, set once on every machine:** the plugin's option `python`, the
full path of the Python 3 program that runs its helper. It is required and has no default. No shell and no
other tool.

1. Ask Python for the path of its own program. Linux: `python3 -c "import sys; print(sys.executable)"`.
   Windows, in PowerShell: `python -c "import sys; print(sys.executable)"` (or the same with `py` in place
   of `python`). Run on one Windows laptop.
2. Put that path into the settings file of the Claude Code that loads the plugin. **Add this entry to
   what the file already holds; do not replace the file or its other settings.** If the file already has
   a `pluginConfigs` part, the `five-moves@inline` entry goes inside it. On Windows every backslash is
   written twice there.

```json
{ "pluginConfigs": { "five-moves@inline": { "options": { "python": "/usr/bin/python3" } } } }
```

   (`inline` is the name for a plugin loaded with `--plugin-dir`, the only way this prototype was loaded.)
3. Start Claude Code again, with the plugin. The whole line, with the folder that holds the plugin's
   `.claude-plugin` folder:

   ```bash
   claude --plugin-dir "<folder that holds .claude-plugin>"
   ```

   Then type `/fm-status details`: its line "Python setting" shows the value in use.

- It must be the Python program itself. Not `py`, not a wrapper script, not a virtual environment's
  `python.exe`; on some Windows installs the bare name `python` is a starter too. A starter runs Python as
  a separate program; the plugin then refuses everything and names the Python program to set instead
  (both names, where Python has two for its own program, as a Python from the Microsoft Store has).
- On Linux the bare name `python3` also works where it starts Python directly.
- Until the option is set, Claude Code refuses every prompt and says which option is missing. With no
  working Python, both gates refuse everything and say why. `/exit` and Ctrl-C twice still work.

## How it works, in short

- **Main gate:** `hooks/register.ts`, a mod. It offers the two moves, guards every tool call, prompt and
  request for an agent's step, and answers the person's two commands.
- **Second gate:** `hooks/fm.py hook`, a command hook Claude Code starts directly (no shell). It refuses
  unless the main gate started in the very Claude Code process that started the hook, and the session's
  state says ACTIVE. The proof is a random token plus which process that is, by its id and start time: the
  hook's own direct parent, with no exception for a starter in between. No program file is compared.
- **Both moves, or no work, for the main agent.** Until the plugin has made both tools, and while Claude
  Code's tool list for the session leaves one out (a `--disallowedTools` flag, a deny rule) or cannot be
  read, an active session sends nothing and says why. The message names the move and both kinds of
  setting; the plugin cannot see which of them it was.
- **Release** counts only when accepted through the terminal app's message box. One `/fm-release` ends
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
- **A damaged record can still be released.** A state file that is unreadable, larger than 4 MiB, or has a
  part of the wrong kind inside is a FAULT; one typed `/fm-release` clears it, also when the file was
  damaged while the session was open and held. The damaged file is first put aside in `damaged/`; the
  release's answer names where, or says that it could not be kept. A state file that begins with a
  byte-order mark (an editor on Windows may add one) is damaged to both gates, and is released the same
  way.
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

## Getting out, and removing it

| What you see | What to do |
|---|---|
| The session is PAUSED or ARCHIVED and you want to go on | Type `/fm-release` in the message box. |
| A message says "work stays refused in this session, and /fm-release does not bring it back. The way out is /exit" | This Claude Code fails the plugin's check of its saved moves; `/fm-release` cannot bring work back while it does. Type `/exit`. Then use the Claude Code version the plugin was tested on (2.1.336), or start Claude Code without the plugin. |
| "this session needs attention": the plugin is not sure of the session's state | Type `/fm-status` to read why, then `/fm-release`. |
| "tool settings leave out Pause" (or Archive) | Not a hold. Type `/exit`, remove the setting that leaves the move out (a `--disallowedTools` flag or a deny rule; the message names both), start Claude Code again. |
| "This hold was released in another session" | Type `/fm-release` in this session. |
| The Python option is required and not provided, or not set, the helper could not be started, or the setting names a wrapper or a starter | Type `/exit`, set `python` as above, start Claude Code again. |
| "its gate is not proven running in this launch of Claude Code", and no `/fm-release` | The main gate did not load. Type `/exit` (or Ctrl-C twice). Start Claude Code without the plugin, or repair the plugin's folder. |
| You want the conversation of an archived session | `/fm-status` shows the folder of the checked copy, under `five-moves/archives/<session>/`. Plain files. If Claude Code has since removed its own conversation file, the copy is still there: `/fm-status details` says whether it can still be read and when it last matched the conversation. For a session that was reopened, `/fm-status` says when its copy was last checked; it is not followed after that. |

- **To stop using it:** start Claude Code without the plugin. A session opened without it is not held.
- **To remove what it kept:** close every Claude Code, then delete `<Claude Code config folder>/five-moves/`
  (normally `~/.claude/five-moves/`). That deletes the Archive copies too; move `archives/` away first to
  keep them, or move the whole folder away and delete nothing. Remove the plugin's entry under `pluginConfigs` in the settings file; for a plugin loaded with
  `--plugin-dir` its key is `five-moves@inline`.
- **What that does not undo:** a hold is also written in the conversation. If the plugin is loaded again and
  that session opened, the hold is found again; one `/fm-release` clears it.
- An installed (marketplace) copy would be removed with `claude plugin uninstall five-moves`. Not tested:
  this prototype is not published.

## What it does not do: every known limit

**Work already done or running**

- A step sent before the move in the same message has already run.
- A shell command already running when the move lands runs to its end. A background command started before
  the move finishes after it.
- A request to the model that is already being answered when a move lands is not cut off.

**A gate that is not there**

- A session opened without the plugin is not held.
- A helper agent of a kind that has its own tool list (an agent file with a `tools:` line) is not offered
  the moves, and the plugin cannot see that. The main agent can still pause or archive the whole session.
- A hook that prints text that is not JSON is let through by Claude Code (2.1.323 and 2.1.334 alike). The
  shipped helper prints only nothing or one JSON object.
- The gate at the step of a skill's own shell command is the second gate alone: Claude Code does not ask
  the main gate there. If the helper cannot be started the step is refused (`onFailure`), but with the
  second gate's entry taken out of `hooks.json`, a skill's command that got past the prompt and tool-call
  gates would run.
- Both gates broken at once is no gate.
- A main gate that stops working after it has loaded is not noticed by the second gate. If the two commands
  are gone as well while the proof file still says they exist, a prompt that is exactly `/fm-release`,
  `/fm-status` or `/fm-status details` passes the second gate and nothing answers it; anything else is
  refused.
- A held session opened with `/resume` inside the app shows its line under the prompt only from its
  first prompt or tool call. The plugin takes no hook at that moment: on 2.1.336 any such hook changes
  the rewind (Esc Esc).
- On macOS the second gate checks the launch token alone; a program that inherited the token passes it when
  the main gate is broken.
- If the Claude Code process is process 1 of a container, or has asked the system for left-behind
  processes, a hook started by a program that then exits counts as its own child.
- Setting the Python option by hand before anything works is too rough for a public release. Nothing is
  built for that yet.
- A wrapper or a shell between Claude Code and the hook refuses everything.
- The Windows way of naming the process has run on one laptop: with the helper alone, and in seven runs
  with a stand-in for the model: under Claude Code 2.1.323 (as v1.11, v1.12 and v1.14), under 2.1.334
  (as v1.15, v1.16 and v1.17) and under 2.1.335 (as v1.18), the last six with two Pythons. v1.19 to v1.21
  were not run on Windows.

**Not a security tool**

- It holds an agent to its own move. Its files are plain files. Whoever can write them, and knows what to
  write, can end a hold: a rewritten state file plus a made-up release file in the plugin's own shape (two
  files) frees a session; a made-up release row plus such a file, both there before a copy is made, frees
  that copy.
- The launch token is not a secret; the agent's shell can read it. A program that writes a proof file naming
  itself, sets the token, and then becomes a Claude Code whose main gate is broken, passes the second gate.
- The release stamp shows the channel (the terminal message box), not whose hands typed.
- **A clickable `/fm-release`.** No link that runs a command was seen in Claude Code 2.1.335 or 2.1.336.
  If a future Claude Code draws one, a click on it would count as a release, because the plugin cannot
  tell it from typing.
- The plugin's own files: on Linux a state file (it can carry the agent's note) and the folders the
  helper makes for it are for the owner only, and the plugin's own folder is closed to others at
  every state write (through the folder's own open handle, never through a link; v1.19). If it could
  not be closed, the write still counts, and `/fm-status` says so with the reason. macOS by the same
  code, not run. On Windows nothing is set: files take the
  rights of the folder they are made in.

**Holds that are not the agent's**

- A line of the form `[five-moves hold pause <id>]` in a user message holds the session at its next open,
  whoever put it there. The refusal says the hold came from such a line. The person's release clears it.
- Since v1.15 the same line in a tool's output holds too (on 2.1.334 a helper's line comes back inside a
  tool's result). So an agent can hold its own session by printing that line with a shell command. The
  safe direction; a release line in a tool's output frees nothing.

**A hold lives in two places, the state file and the conversation**

- Lose the state file and the move's row in the conversation, and nothing is left that the plugin looks at.
  (On 2.1.334 the move's named row is a third place; lose that too, and nothing is left.)
- On 2.1.334 the named row is the only record of a release that is in the conversation at once: the
  release's line waits for the next request to the model. If the state file and the named row are both
  lost before then, the session asks for one more `/fm-release`.
- The plugin reads the conversation back as the model would get it, which begins at the last compaction. A
  compaction made without the plugin, followed by the loss of the state file, loses a hold made before it.
- The plugin can read back the newest 4,096 entries. On a Claude Code without the plugin's named rows
  (2.1.331, 2.1.323) a longer session starts refused at each new launch until the person types
  `/fm-release` once; after another 4,000 entries it asks again (2.1.323; on 2.1.331 the kit's case for
  this came out differently, see above). On 2.1.334 the release and every move
  since are read by their named rows, and it does not ask. Left there: a move made under an older Claude
  Code after that release, then 4,096 entries, then an old state file put back.
- The named rows are plain rows in the conversation file, like everything else: whoever can write that
  file can write one. And a named row is only as lasting as the conversation it is in.
- A helper agent's move is written into the main conversation (as a named row where Claude Code has
  them, and as a line), and into a side file. Where Claude Code has named rows, the receipt says
  "written into the main conversation" only when the named row was taken. If Claude Code never accepts either and the side file is
  lost, a copy of the session is not held. On 2.1.334 the line the agent can read is sent with the next
  request, and may stand inside a tool's result there. A helper agent's
  own conversation is not read back.
- Losing the plugin's `releases/` folder brings back every hold the conversation still shows; one
  `/fm-release` clears them.
- Claude Code warns that the same session resumed in two terminals at once writes to one transcript, and
  messages from one can be missing later. A hold whose rows went missing that way is known from the state
  file only.

**The person's side**

- Release works only in the terminal app, typed. The desktop app and VS Code were not tested.
- When the main gate is broken, or Python is missing, there is no release command: leave with `/exit` or
  Ctrl-C twice, then repair or remove the plugin.
- If the two moves are not both there, ordinary work is refused until they are; `/fm-release` does not lift
  that.
- If the guard at the start of a turn fails, every turn is stopped until the plugin is repaired.
- A FAULT saved because the conversation could not be read stays until the person releases it.
- A release whose file was saved but whose state was not leaves the session held; the person is told
  (also if that file could not be taken back; by itself it ends nothing), and types `/fm-release` again.
- A session's state is compared with its conversation on its first use in a window, and only a look
  that really read the conversation counts as done (v1.18): a look whose read failed is made again,
  so another window's release is not believed with the conversation unread.
- A release made while the plugin's named rows cannot be read covers only what the state file named. The
  conversation is read again before any work is taken: a hold it then shows stands again, and one more
  `/fm-release` ends it.
- A copy of a session keeps its holds when the plugin cannot tell that they were released before the copy
  was made: Claude Code did not report it as a new copy, or the copy's own state file was lost. Only
  `--resume <session> --fork-session` was tried as a way of copying.

**Archive**

- Archive is a lock kept by the plugin, and a copy made as well as the plugin can. The program stays open.
  The receipt and `/fm-status` say exactly what happened: held or not, saved to disk or not, a checked
  copy and where, or why there is none yet. A move that took effect is never reported as failed.
- On Linux (macOS by the same code, not run) a copy's files and the folders the helper makes for it are for the owner only
  (0600, 0700). On Windows the helper sets no rights: they come from the folder the copy is made in.
- The copy at close has what is left of about 1.5 seconds. What it cannot finish stays owed on file and is
  tried by later runs of the plugin, a few sessions at a time.
- Above 64 MiB, later runs compare a conversation and its copy by each file's name, size and time of last
  change, and by content only when the last whole comparison is more than a day old. A change that puts
  size and time back exactly waits until the content is next read: the next copy or status check of that
  session, or the first later launch that reaches it after that day. Nothing runs on a timer, so that
  can be longer than a day.
- A copy of a session that a helper agent archived does not hold that Archive's own call and receipt:
  Claude Code gives a copied session none of the helpers' files. `/fm-status` there names the checked
  copy, kept for the other session, that does hold them, or says that none was found. "Saved" then
  means: this session's own conversation is saved, and the other session's copy was read again just now
  and found whole. It is read again at every check (not at the short try as the session closes); when
  it is gone or changed, the status says NOT saved.
- A release made in a conversation longer than the plugin can read back (4,096 entries) says so and says
  what it covered.
- The plugin's own folder itself (`five-moves/`), and what lies above it, may be a link: only `archives/`
  and the session's folder in it are judged, and held. If the plugin's own folder is replaced by a link
  at the moment a copy is made, the copy is made where the link leads, and counted.
- The conversation, and a finished copy when it is checked again later, are read by their paths. A link
  swapped in at that moment can make the plugin read other files; it does not write or remove by those
  paths, and a copy counts only when its content is the content that was checked.
- An unfinished copy folder is removed with everything in it, also what another program put into it. One
  that was moved away while it was written is emptied and then left, empty, where it was moved to. A file
  another program takes out of that folder while it is being written is that program's doing.
- On Linux a folder can only be renamed or removed by its name. The plugin looks first whether the name
  is its own folder's; another folder put under the name right after that look is renamed, or removed if
  it is empty, in its place. Nothing in such a folder is removed, and it stays in the session's archive
  folder.
- An unfinished copy folder that looks untouched for ten minutes is taken for one left behind and
  removed. If a folder's time is set back while a copy is being made in it, that copy fails and is not
  counted.
- Removing an unfinished copy can fail (a file another program holds open, a right taken away). Then
  files of the conversation stay in that unfinished folder. The plugin says so and names where the
  folder is (macOS cannot name the place of a folder that was moved; on Windows the naming has not run).
  One left in the session's archive folder is removed by a later copy once it is ten minutes old.
- On Windows, if Claude Code's own folder is kept inside OneDrive (or another cloud folder), Archive
  copies may all say NOT saved: the plugin copies only files that are really there, and it takes what
  Windows marks like a link for a link. Not tried. On one laptop, files that were on the disk inside
  OneDrive were plain to the plugin. Pause and Archive hold either way.
- On Windows the plugin was written with the NTFS file system in mind. It has run there on one laptop,
  on NTFS only (the helper alone, and under Claude Code with a stand-in, as earlier versions).
- On Windows a finished copy gets its name in one way only, through the folders' handles. If a Windows
  refuses that, no Archive copy is made there: the plugin says NOT saved and names the Windows call,
  and Pause and Archive still hold.
- On Windows, a link swapped in under the name of a new folder in the instant it is made gets one empty
  folder made where it leads. Nothing is written into it and the copy is refused. For an unfinished
  copy folder that empty folder is removed again; for `archives` and the session's folder it stays.
- A folder name the plugin has just checked can be changed a moment later. The answer "copied" names the
  copy as it was checked; a later look refuses a copy whose folder has since become a link.
- If the conversation cannot be read at the moment of a release, the release covers only what the state
  file named, and says so; a hold the conversation still shows stands again, and one more `/fm-release`
  ends it.
- The plugin's copies hold the whole conversation and stay on the person's machine until the person deletes
  them. Claude Code removes its own old conversation files by its own setting (30 days unless changed);
  after that the plugin's copy is the only one.

**Other**

- Claude Code's own `EndConversation` is never touched, also while a session is held.
- The second gate writes no record. A prompt the app itself turns away is not seen.
- Deliveries from other sessions and relays are refused while held; this was tested offline only.
- Writes: the helper asks the system to put a new file's content on disk, and on Linux the folder entry too.
  On Windows the folder entry is left to the system. A power cut was not tested.
- Cost: every tool call, prompt and batch starts one short Python program, about 20 ms on the test machine
  for the program alone. Each launch starts the helper a few times more, each state change once, each copy
  try once.
- The mod interface this plugin uses is marked early access by Claude Code and may change.
- Clarify, Dissent and Decline stay ordinary language: the agent says them in words, and the plugin
  neither offers them as tools nor enforces them. Only Pause and Archive are tools here.
- Not ready for the plugin directory: no icon, and no marketplace install line (it is not published).
