# Five Moves: the full list of limits

Five Moves, v1.24. Grant Williams, with heavy help from AI models made by several companies.

Everything known that the plugin does not do, or does only in part. The front page names the few a person must know first.

## New in v1.24: the Claude desktop app

A hold ends only by a deliberate act through Claude Code's person channel; a program built to imitate that
channel could do the same.

- **A program that imitates the desktop app can end a hold.** A release counts only when Claude Code marks the
  message as the person's own: `/fm-release` typed by itself in the message box. In a terminal, Claude Code sets
  that mark itself. In the mode the Claude desktop app uses there is no terminal: the program that feeds Claude Code
  its messages (the app) declares which of them are the person's, and Claude Code passes that on. So a program
  written to imitate the app can end a hold, one the agent itself started before its move included. The project
  has a test of this limit (group D of the kit). Scheduled tasks, background task notices, messages from other sessions and ordinary scripts
  (`claude -p`, the SDK) are still refused. Five Moves is a tool for people who mean to honor it, not a lock.
- **The first start needs a terminal, after the plain install line.** The front page's install lines give the
  Python setting at once, or install nothing when they find no Python 3.10 or later. After the plain line
  (`claude plugin install five-moves@grantwilliams-ai`, no setting): with no terminal Claude Code does not let a plugin save its setting, so
  the Python setting cannot be saved from the desktop app. Until one start in a terminal has saved it, every
  ordinary message in the app is refused (the commands still answer), also in conversations that were already open
  when the plugin was installed (a background task's notice refused then is not offered again), and the refusal
  says the one step (open a
  terminal, type `claude`, then `/fm-status`; when it says ACTIVE, type `/exit` in that terminal; then send the
  message again). The open conversation takes work then: Claude Code loads the plugin again in it once the setting
  is saved (seen in the app and in the kit), so no new conversation is needed.
  The step does not wait for the "is ready" line, which is said once per version. It is said once for a message,
  as the answer to it, not at the start too, also for a held session.
- **The commands as typed text.** In the app a conversation starts with its first message, and the plugin makes
  its commands just after, so a command typed as the first message may not be a command yet. Five Moves then
  answers the command itself, by the same rules (a release and `/fm-open` only from the person's message box,
  with nothing after them). That answer is the plugin's own line, Claude Code's box for the prompt says "Five
  Moves answered /fm-status. Nothing was sent to the agent.", and nothing of it goes to the model. In a terminal
  the plugin does not answer such text: there it is an ordinary message, as before. In the kit's
  runs of the app's mode the commands were there at the first message too; how the app draws these lines was not
  seen by the kit, only what Claude Code sends the app.
- **Words for no terminal.** Where Claude Code says at the start that there is no terminal (the desktop app, a
  `claude -p` run, the SDK), the plugin says "clear the message box" and "close this conversation" in place of
  Ctrl+U, `/exit` and `/clear`. In a terminal the words are as before. Only the plugin's own sentences change:
  a note, a path, an error's text or a command to copy that is put into them is shown as it is. Where Claude Code
  did not say whether there is a terminal, and where the helper has no usable mark of the main part, the
  terminal's words stay.
- **A release cut short.** If Claude Code stops in the moment after a release is saved, before its note is written
  into the conversation and its row into the record, the release stands but those two are missing: a copy of the
  conversation made later may start held and need one more `/fm-release`, and the record lacks that release. When
  the plugin could not tell whether a release took effect and `/fm-status` later shows ACTIVE, the record keeps its
  "not known" row; nothing later adds the release row.
- **The stop of a turn is kept out of the model's requests (eighth and ninth passes).** Claude Code keeps the text
  with which a hook stops a turn and would send it with the next request to the model, last, after the release note:
  a small model took it for the state now (Grant's tries). Where the plugin's main part runs, it leaves its own stop
  out of every later request (Claude Code asks a plugin about each such text before it stores it; tried on 2.1.335,
  2.1.337 and 2.1.340, in the desktop app's mode and in a terminal). In a terminal the stop's reason is then not drawn
  under "PostToolBatch hook stopped Claude"; the plugin's own line just above it says what happened, and the line
  under the prompt says what holds. Where the main part does not run, the helper's stop is sent, with a note for the
  agent: Five Moves lets a request through only while the session is ACTIVE, so a stop read with a new request means
  that hold has ended. A session opened without the plugin is not held at all.
- **A dropped message in the app (eighth pass).** The desktop app shows a dropped message as "Prompt blocked by a
  hook", with the plugin's reason only behind "View details". Where there is no terminal the plugin therefore also
  says the reason as its own line (the short words where they apply), once per dropped message. Someone who opens
  the details reads it twice. A `claude -p` run prints only Claude Code's own line; a program that reads the
  stream-json output (the SDK) gets both.
- **VS Code and Remote Control were not tried.** A message from Remote Control (phone or web) is refused while a
  session is held, `/fm-release` included.

## New in v1.22

- **Python inside the session's folder is never used.** At every start, whoever chose the Python (the
  plugin, the person, or v1.21's setting), a Python program that lies inside the folder the session is
  open in is not used: the agent and the project's own files can put a program there, and the plugin's
  helper must not be one of them. Links are followed first, so a link outside that leads inside counts as
  inside. The search names programs without running them, and starts only one that passed this rule, by
  its full path. A value the person set is never replaced (one the install line gave is the plugin's own: see
  the next item); when it fails the rule, the plugin says so and gives one step. When the session is open in the home folder itself (or above it, the root of the file
  system `/` included), this test is not made, because every install of the person's lies there. Where
  the real place of the session's folder cannot be found, no Python is used and nothing is started; the
  message says the place could not be checked.
- **One case where "never replaced" cannot be told apart.** The plugin keeps a note of a
  value it found and saved itself; a value with no such note is the person's, and is never replaced. A value
  that is there before the plugin's first start, with no note at all (the front page's install line gives such
  a value), is noted as the plugin's own if it passes at that very first start; a value set by hand before any
  start is taken the same way, and one set under an earlier version (which has run, with no note) stays the
  person's. A first start where no Python passes (in the desktop app, for one, the plugin cannot save the one it
  finds) leaves a retired note, so a value set by hand after it stays the person's. A note once retired (the
  person changed the setting) is never written again for the value then set. If the person sets by hand the very path the plugin had found and saved, the plugin cannot tell: that value is
  then taken as the plugin's own, and if it later stops passing, the plugin looks for another and saves
  it. If the plugin saved a Python it found but could not write its note, the next start may treat that Python
  as one you set. If a note could not be written, `/fm-status details` says so. For a Python the install line gave,
  the next start retries the note only if the setting still names that Python and it passes again.
  A different setting stays yours.
  If the plugin cannot save any record of a failed write, a fresh process can mistake a later manual
  setting for one that was there at the first start. The plugin reads the setting again when the app
  lists it. If the app omits the setting or cannot list it, the plugin uses the value it received at startup.
  Another load can still change the setting or the note between the last check and the write.
- **What the install line does, and does not.** It takes the first Python it finds (`python3` on Linux, `py -3`
  on Windows) and checks only that it is 3.10 or later and gives its full path; the plugin's own search, after
  the plain line, looks in more places and checks more. Running the install line again, when Five Moves is
  already installed, replaces the Python setting with the line's Python, also one set by hand. After a removal
  and an install again with the install line, the plugin's folder is still there: if the line gives the same
  Python as before, it is still the plugin's own; if it gives another, that one is the person's from then on, and
  the plugin does not replace it later when it stops passing.
- **What the plugin itself starts.** The place
  of a program is checked before anything is started: a program inside the session's folder, or one whose
  place (or the session folder's) could not be checked, is not started at all. A candidate in an allowed
  place is started for the plugin's own short checks: once for its version and whether it is the Python
  program itself, and once or twice more to name its launch, each with a time limit. Only a program
  that passed both runs the helper's work in that start. The setting's text is still shown, and used in
  the repair step. Two limits sit beside this: the py launcher, and any script that starts another
  program, is started to ask which Python it runs before that Python's place is known (below); and
  **Claude Code itself starts the setting's value:**
  the second guard is a command hook (`hooks.json`), and Claude Code starts `${user_config.python}` for
  it whatever the plugin thinks of that value. The plugin's interface gives no way to change what such a
  hook starts. What the plugin can do, and does: its own guards answer first and refuse in the hooks'
  place, so Claude Code does not reach the command hooks while the plugin refuses (Claude Code's chain:
  managed settings hooks, then plugin modules, then the other settings hooks). Kit G38 shows it on
  2.1.336: a refused value inside the session's folder was started by neither the plugin nor Claude Code,
  through a `claude -p` prompt, a typed prompt, `/fm-status` and `/fm-release`. Where the plugin's main part
  did not load, or one of its guards failed, Claude Code does start that value as the second guard, until
  the setting is changed. A tool call never reaches the hooks in that state (every prompt is refused first);
  whether Claude Code would reach the PreToolUse command hook after the plugin's own tool guard refused
  one was not tried.
- **The py launcher is started before its Python's place is known** (Windows; written, not run). To ask
  which Python `py -3` runs, the plugin starts `py -3` itself (the launcher file was checked, the Python it
  picks was not: the launcher may pick a Python inside the session's folder, for example by a setting of
  its own). The answer is then checked by the rule before it is used. The same holds for any file the
  search finds that is a script which starts another program.
- **The 20 seconds of the search are an allowance for the programs it starts**, not a longest
  wait. Each self-check and both launch answers of each candidate start
  only within what is left of it, and each is cut off at 4 seconds (a launch answer at 5) or at what is
  left, whichever is less. The look at a file's place and kind, and the listing of a folder (Claude Code's
  own file calls), cannot be cut off; the search checks the time between them and stops there. One such
  call that hangs (a folder on a slow or gone drive) is not covered by the 20 seconds. Candidates are tried
  after the places have been looked at, not each as it is found, so a slow look at a later folder also
  delays the first try. The time before the first message is therefore not bounded by the plugin: it is
  the search, any file call that is slow, and the reload that follows a saved setting.
- **Saving the setting is not a conditional write.** Claude Code's `$.config.set` takes
  a key and a value only. The plugin reads the menu's rows first and does not write when the setting
  cannot be read, when a value of the person's is there, or when a value that was there before the search
  is gone or empty now (cleared meanwhile, or its row is not shown). A change made between that reading
  and the write is still written over. A row a trusted source owns is refused by Claude Code; the message
  says so, and only whoever owns that setting can change it.
- **Marks of starts with no usable Python.** Such a start's mark names no process. It is
  removed by that start itself at its close; one left by a start that ended without a close (a crash, a
  killed terminal) stays, as on macOS: the `running/` folder can be deleted while no Claude Code is open.
- **Two loads at the first start, with no process named.** The hand-over of the launch
  token between two loads of one program compares the loads' marks of that program. Where no process can
  be named (macOS, or a start with no usable Python), the one mark a load can tie to its program is the
  one the token in its environment names; the hand-over is decided between those two only.
- **A mark that cannot be moved into place.** A mark is written under its own part name and
  moved into place. Claude Code's reference says a move fails where removing either name would, as on
  Windows for a file another program has open (the helper reads the mark at every hook). The plugin then
  tries again three times within a quarter of a second, and after that writes the mark in place, where the
  helper could read it half-written for that moment and refuse once. Written, not run on Windows.
  A part file left by a start that ended between the two steps is removed by a later start's clean-up
  once it is a minute old.
- **Some places show a line break as a mark (�), so the plugin's words there have none** (Claude Code
  2.1.336, seen on screen and in `claude -p`, kit T30, T31, I5). The notice line, a dropped prompt and a
  delivery turned away are one line of words, wrapped at the terminal's edge; a printed command is the
  last thing there. The longer way to set the Python (a line pasted into `claude plugin configure ...
  --values-stdin`) cannot stand on one line: there `/fm-status` is named, which shows it; where `/fm-status`
  cannot answer, the line says the step in words and ends with the line to paste. The table is in
  `HOW_IT_WORKS.md`.
- **A Windows network path** (`\\server\share\...`, also written `//server/share/...`) is not used as the
  Python setting: Claude Code's file calls do not take network locations, so the plugin cannot check it.
  The message says it is a network path. Nor is a path in Windows' long-path or device form (`\\?\C:\...`,
  `\\.\...`): the message says so and that the plain form can be checked. (Written, not run on Windows.)
- **A run with no terminal cannot save the Python setting** (`claude -p`, the SDK, the Claude desktop app).
  Claude Code refuses a plugin's own save there. Until the setting exists, such a run refuses every ordinary
  prompt, and the plugin says the one step: one start in a terminal (type `claude`, then `/fm-status`; when it
  says ACTIVE, `/exit`). The command that sets the value by hand is on the plugin's page, under Options.
- **Where the plugin cannot speak, Claude Code does.** If the plugin's main part does not load at all and
  no Python is set, Claude Code's own words are what the person sees, at the first prompt:
  `Plugin option "python" isn't set. Open /plugin manage to configure it, or check that the plugin's
  userConfig schema declares "python".` Everything is refused there too.
- **Windows: finding Python has run on one laptop only** (2026-12-05, in each run of the kit there: it
  found and saved python.org's Python 3.13 and the first prompt worked). The other ways in `HOW_IT_WORKS.md` (the
  Store's Python, the other folders, the newest across them) are written, not run on Windows.
- **How the plugin tells Windows.** One decision: the helper's own answer, else the shape of
  the session's folder, else the shape of the plugin's own folder. Only when none of these says anything
  does Windows' setting `OS` decide alone, so a wrong `OS` can still mislead the plugin there; no such
  start has been seen. Without `OS` on Windows, and with `OS=Windows_NT` on Linux, the plugin works as
  usual (offline tests; kit G39 on Linux, and with `OS` taken out on one Windows laptop).
- **Older Claude Code is not supported.** The plugin needs 2.1.335 or later. A marketplace install on an
  older version is refused by Claude Code itself ("needs Claude Code >=2.1.335 ... Run `claude update`").
  Tried on 2.1.323 with the plugin loaded by hand: its main part does not load (it uses an event 2.1.323
  does not know), so the second gate refuses every prompt.
- **Disabled is the same as not installed.** `claude plugin disable` lets a held session take work; enabling
  it again holds that session again (kit I1).
- **What an uninstall leaves** (kit I1, Claude Code 2.1.336): the plugin's own folder (`five-moves/` in the
  Claude Code config folder: states, record, Archive copies); the marketplace in Claude Code's settings
  until `claude plugin marketplace remove grantwilliams-ai`; and a copy of the plugin's files in Claude
  Code's own plugin cache (`plugins/cache/grantwilliams-ai/five-moves/1.23.0`), which is Claude Code's,
  not the plugin's. The plugin's option (`pluginConfigs`) is emptied by the uninstall.
- **An update takes effect at the next start.** `claude plugin update` says "Restart to apply changes".
  When the files change in place (with `--plugin-dir` or a local marketplace), an open Claude Code
  reloads the plugin right away. Earlier versions could show "five-moves: reloaded".
  [Claude Code 2.1.347](https://github.com/anthropics/claude-code/releases/tag/v2.1.347) stopped
  showing routine reload messages. Use `/fm-status` to check whether the session is held.
  The hold stays if the new load finds the saved state, the move's call and receipt, or a hold line
  in the conversation. Five Moves still shows new announcements, skips repeats and removes the
  previous load's proof file (kit T25). A hold that lived only in memory (its state
  could not be saved) is gone with that memory; the move's call and receipt in the conversation hold the
  session again, once Claude Code has written them where the new load reads them. If neither is there
  yet, the new load cannot know of that hold.
- **A reload on macOS: what the code does, not run there.** macOS names no process, so a load there ties
  itself to the load before it by the launch token in the program's environment alone, as a start with no
  usable Python does (the offline tests act that out on Linux): the new load knows the earlier one, does
  not say its start lines again, and removes the earlier load's proof file. A proof file left by a load that
  ended without a close (a crash, a killed terminal) stays; the `running/` folder can be deleted while no
  Claude Code is open.
- **A held session opened with `/resume` inside a terminal session** shows its line under the prompt from its first
  prompt or tool call, not at the opening (kit T24).

## Every known limit

- **The reading page is for reading, not the record.** It is made from the checked copy by rules of its
  own: some parts are shortened or left out (recorded thinking, long tool output, images), and it counts
  what it left out; the raw files beside it are the record. It holds the conversation, so it is as private
  as the copy. Only the copy's main conversation and its helpers' files are read; nothing outside the copy.
  It is made after the copy is saved, so for a moment after an Archive there is none. No page is made at
  close (there is no time there): a copy finished at close gets its page at the next start of Claude Code
  with the plugin (one missing page per start, among the sessions that start looks at) or at `/fm-status` in
  that session. A page cut off while "being made" (the computer stopped) is made again at a later start
  once two minutes have passed (S3); before, it stayed "being made" until `/fm-status` in that session.
  Until the next `/fm-open`, a page of saved conversations opened by hand may not yet hold that view.
  A copy whose files no longer match their check (changed
  by hand, or a disk fault) gets no page. A copy over 64 MiB,
  a page maker that runs out of its time or memory, or a copy it cannot read gets no page, and `/fm-status`
  says why. On Windows the page maker reads the copy by its paths (no folder held open). What ran there:
  the kit's page cases in its whole runs on Windows, none failed: A20, A21, U38 and U39 on one laptop
  (Windows 11, the fourteenth-pass build of v1.22, Claude Code 2.1.336, 2026-12-05), and those with U41 and
  U43 on one of GitHub's machines (Windows Server 2022, the nineteenth-pass build, Claude Code 2.1.337, run
  47756978721; U41's check of owner-only rights is not made on Windows). v1.23:
  the whole kit ran on the project's Windows 11 laptop (Claude Code 2.1.337, Python 3.13.7 and 3.10.11,
  2026-12-07 and 12-08), none failed. Its two Windows repairs passed there as the kit acts them out: the
  reading page is published by a rename that is tried again for about half a second while another program
  (a virus scan, the search indexer) holds the new file, and never writes over a page (U50, with two
  refusals acted out); and a long-form path (`\\?\C:\...`) is handed to Windows' own opener in its ordinary
  form where that is short enough (U52, on the converter). Not tried: a file really held by another
  program. Windows' own opening of the page by a typed `/fm-open` was tried once by hand (2026-12-08, the
  same laptop) and worked; the kit still never runs it.
  A page made on Windows was opened in a browser by hand in that try, once. A page the person opened while it is replaced: not tested.
- **The page record has one limit, 1 MiB per conversation** (v1.23), the same for reading and writing, in
  both parts: about 3,600 copies of one conversation (each entry about 285 bytes). A record over it, or one that is not a
  record, is left as it is (its bytes are kept), and `/fm-status` and the list say so; no page is made for
  that conversation's copies until it is moved away. Both parts take as damaged a record whose version is
  not the number 1 (`true` included), one with NaN, one with the character U+FFFD, and one over 1 MiB in
  bytes. A page whose note would take the record past the
  limit is not made, and that is said too. Where a page is found changed and the record cannot take that
  finding, `/fm-status` says the page is not the one Five Moves made and adds "This finding could NOT be
  recorded (...)". The copies themselves are not touched.

- **The page of saved conversations, and `/fm-open`.** `saved-conversations.html`, same place and name, is
  one self-contained page: the list, and under it the reading view of each conversation, with links inside
  the page only. It says it contains private conversation. Each view is taken from the newest copy whose
  reading page still matches the recorded digest; a page changed by hand is said in the list and not taken
  in. An earlier copy whose page matches can be the view. Every copy's page state is said in words, and
  the folder of each copy is shown as text. Other copies are folded under "Other copies of this
  conversation (N)". Each view's heading is in UTC, as the line under it says; the list above uses this
  computer's time and names its zone. A page noted as missing is "made and is no longer there". A
  maker that stopped long ago is "could not be made (it did not finish within its time)". A view that does not fit in 64 MiB, or is not checked within 4 seconds, is left out
  and the conversation stays listed with its folder; a smaller one after a view that did not fit may still
  be taken in. If the list alone would pass 64 MiB, the file that was there is kept and `/fm-open` says
  why. It is made only at `/fm-open`. `/fm-status` asks for the count alone and still says "Saved
  conversations: N on this computer. Type /fm-open to see them in your browser." A file opened by hand may
  be older than the last Archive until the next `/fm-open`. Only the newest copy of each conversation is
  read, and only its first 256 KiB, for the first words; rows the conversation marks as not the person's
  (made-up context, the system's own prompts, task notices) are passed over. Two windows making the page
  at once: the second waits two seconds, then says the other was making it. A page that cannot be written
  changes nothing else, and `/fm-open` says why. A link in place of the `archives` folder is refused, and
  the page says so rather than "nothing saved". On stock Ubuntu, Firefox as a Snap is handed that one file
  through the desktop's document portal and can see nothing beside it, which is why the list is now one
  page. The opener returns 0 with no words, so the plugin cannot know whether a window showed it. Before
  v1.23, with the old list of links, the list showed and every link from it ended in "File not found".
  On 2026-12-07 that one page was opened there: the list showed, and every link inside it worked. A copy's
  own reading page, opened alone, still shows, but its links out of that one file do not: the browser says
  "File not found".
  Each copy's own `Read the conversation.html` still links "All saved conversations"
  (`../../../saved-conversations.html`). That link works where the browser can see the plugin's folder, and
  not through the portal: open the list with `/fm-open` instead. The plugin opens nothing unless the person types
  `/fm-open`; then it asks the computer to open that one page, and nothing
  else. It does not change the session. `/fm-open` counts only typed by itself in the message box (as `/fm-release`; the terminal app's or the Claude
  desktop app's): from `claude -p` or any other origin it is refused and opens nothing. It waits up to three seconds for a
  reading page still being made. The way it opens the file is the system's own, never a program from the
  PATH or the session's folder: Windows' own way of opening a file (the one double-clicking uses), Apple's
  `/usr/bin/open` on a Mac, and on Linux `xdg-open` from the system's own folders only (`/usr/bin`,
  `/usr/local/bin`, `/bin`, and NixOS's system folder), and only where there is a desktop (`DISPLAY` or
  `WAYLAND_DISPLAY` is set). The helper starts in the plugin's own folder, with the list's full path as
  the one argument and no shell. The answer says it asked the computer to open the list, not that a
  window came up, and names the file for when none does. On Linux and a Mac an opener that stops with an
  error within two seconds is said to have failed; on Windows a failure is one Windows reports at once.
  Nothing the shipped helper reads (no file, setting or variable) can name another program. In the kit a
  stand-in takes the opener's place, put into the kit's own throwaway copy of the plugin, so no real browser
  was started by any test; one case runs the shipped plugin, unchanged, where there is no desktop. On Linux
  the system's `xdg-open` then hands the file to the desktop's own choice of program; which one, the
  plugin does not choose. Windows' own way of opening a file is not run by the kit. The kit's stand-in on
  Windows is built with the C# compiler that comes with Windows; where that compiler is missing, case T34
  skips that part and says so. T34 on GitHub's Windows machine (trial-19, run 47756978721): its own record says "opener: stand-in" for the opening and the failing opener, so the opener stand-in did run on Windows; Windows' own `os.startfile` is still never run by the kit. With this build T34 ran on the project's Windows 11 laptop with the opener stand-in (2026-12-08, none failed); Windows' own opener was run by a typed `/fm-open` there once, by hand, and worked (above); the kit does not run it. On a Mac `/fm-open` has
  not run. In the Claude desktop app's mode `/fm-open` was run by the kit with its stand-in opener, on Linux; a
  person's own try in the app is not written here yet. In VS Code nobody has tried it.

- **`/fm-report` checks itself against what the plugin knows.** It withholds a line that holds one of this
  session's folders, files, ids, the note, the home folder or the user name in it. A value of letters and
  digits alone (a user name) is looked for as a whole word, so "tim" does not take away a line that says
  "time"; one that is a whole word of a fixed line ("made", "state") still takes that line away. A private word the
  plugin does not know of (a name that is in none of those) is not looked for; the block's lines are
  written from a fixed list, so such a word has no way in but a version text or a kind. Its "Record" line
  counts only what this launch wrote. Its time is in UTC. The saved file stays in `reports/` until you
  delete it. Where the main part did not load, there is no `/fm-report`: the issue form's own questions
  carry the report then. In a held session the second guard lets `/fm-report` through only when the main
  part could write its mark saying it made the command; where the plugin's folder cannot be written, the
  command is refused like any other text there, and there is no report.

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
- The step of a skill's own shell command has both gates (the main part's
  `PreSkillShellCommand` hook, and the second gate). With both broken, a skill's command that got past the
  prompt and tool-call gates would run.
- Both gates broken at once is no gate.
- A main gate that stops working after it has loaded is not noticed by the second gate. If the plugin's five
  commands are gone as well while the proof file still says they exist, a prompt that is exactly
  `/fm-release`, `/fm-status`, `/fm-status details`, `/fm-report`, `/fm-open` or `/fm-help` (the last three only
  where the main part's mark says it made them) passes the second gate and nothing answers it; anything else is
  refused.
- A held session opened with `/resume` inside a terminal session shows its line under the prompt only from its
  first prompt or tool call. The plugin takes no hook at that moment: on 2.1.336 any such hook changes
  the rewind (Esc Esc).
- On macOS the second gate checks the launch token alone; a program that inherited the token passes it when
  the main gate is broken.
- If the Claude Code process is process 1 of a container, or has asked the system for left-behind
  processes, a hook started by a program that then exits counts as its own child.
- A wrapper or a shell between Claude Code and the hook refuses everything.
- The Windows way of naming the process has run on one laptop: with the helper alone; in seven runs of
  earlier versions with a stand-in for the model, under Claude Code 2.1.323, 2.1.334 and 2.1.335 (the
  last six with two Pythons); and under 2.1.336 with this version (2026-12-05, twice, two Pythons; none
  failed in the later run).

**Not a security tool**

- It holds an agent to its own move. Its files are plain files. Whoever can write them, and knows what to
  write, can end a hold: a rewritten state file plus a made-up release file in the plugin's own shape (two
  files) frees a session; a made-up release row plus such a file, both there before a copy is made, frees
  that copy.
- The launch token is not a secret; the agent's shell can read it. A program that writes a proof file naming
  itself, sets the token, and then becomes a Claude Code whose main gate is broken, passes the second gate.
- The release stamp shows the channel (the message box), not whose hands typed. In the desktop app's mode the
  program feeding Claude Code declares it (see [the desktop app](#new-in-v124-the-claude-desktop-app)).
- **A clickable `/fm-release`.** No link that runs a command was seen in Claude Code 2.1.335 or 2.1.336.
  If a future Claude Code draws one, a click on it would count as a release, because the plugin cannot
  tell it from typing.
- The plugin's own files: on Linux a state file (it can carry the agent's note) and the folders the
  helper makes for it are for the owner only, and the plugin's own folder is closed to others at
  every state write (through the folder's own open handle, never through a link). If it could
  not be closed, the write still counts, and `/fm-status` says so with the reason. macOS by the same
  code, not run. On Windows nothing is set: files take the
  rights of the folder they are made in.

**Holds that are not the agent's**

- A line of the form `[five-moves hold pause <id>]` in a user message holds the session at its next open,
  whoever put it there. The refusal says the hold came from such a line. The person's release clears it.
- The same line in a tool's output holds too (on 2.1.334 a helper's line comes back inside a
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
  Where the session has been held and released, the context Claude Code sends again after a compaction
  carries a short note. ACTIVE reads "The person released its last recorded hold at …; that hold has ended,
  also where an older summary still shows it." A held state with no hold record says "its saved state does
  not say who made the hold, or when." The time is the move's own where it was read back. There is no
  ACTIVE note while this run holds a hold the file does not show. A session never held gets none. The note
  reads the state file only, and can take up to the helper's wait when that file cannot be read; then there
  is no note. It is information only (T37).
- The plugin can read back the newest 4,096 entries. On a Claude Code without the plugin's named rows
  (2.1.331 and 2.1.323, which the plugin no longer supports; found with earlier versions) a longer session
  started refused at each new launch until the person typed `/fm-release` once, and asked again after
  another 4,000 entries. On 2.1.334 the release and every move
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

- Release works only typed by itself in the message box, in the terminal app or the Claude desktop app; so does `/fm-open`. From `claude -p` and the SDK both are refused. VS Code was not tried.

### Macs

macOS is outside the first release's support. What follows are notes from earlier trials.

On a Mac the plugin needs Python 3.10 or later; Apple's own (with the developer tools) is 3.9, which is too old. The project has no Mac. Install Python from [python.org/downloads](https://www.python.org/downloads/macos/) or with Homebrew (`brew install python`). The plugin
  itself does not start Apple's stand-in `/usr/bin/python3` (or `/usr/bin/python`) by that name, or by a
  link or another path that the system resolves to it, whether found in a search or set in its settings
  (without the developer tools the stand-in would bring up Apple's offer to install them). The check is by
  the path a name leads to, at the start that accepts the Python: a hard link, or a link changed to lead
  there after that start, is not caught; it tries the developer tools'
  own Python by its path, after Homebrew's, python.org's and MacPorts'. What it cannot control: Claude Code
  starts the Python in the plugin's settings for the second guard on its own, so a setting hand-set to the
  stand-in is started by Claude Code once per hook (the plugin then says the setting is Apple's stand-in and
  gives the one step). Written so, not run on a Mac by hand. On one of GitHub's Macs the offline tests, the checks of the plugin's files and the hold-and-release cases passed ([the record](TESTING.md#summary-of-the-earlier-builds)); GitHub's Mac ran the search. If you try it on a Mac, please tell us how it went (the front page's [Help](../README.md#help)).
- When the main gate is broken there is no release command: leave with `/exit` or Ctrl-C twice, then
  repair or remove the plugin. When the plugin's Python is not right, `/fm-release` is there but releases
  nothing: it says why and gives the one Python step.
- If the two moves are not both there, ordinary work is refused until they are; `/fm-release` does not lift
  that.
- If the guard at the start of a turn fails, every turn is stopped until the plugin is repaired.
- A FAULT saved because the conversation could not be read stays until the person releases it.
- A release whose file was saved but whose state was not leaves the session held; the person is told
  (also if that file could not be taken back; by itself it ends nothing), and types `/fm-release` again.
- A session's state is compared with its conversation on its first use in a window, and only a look
  that really read the conversation counts as done: a look whose read failed is made again,
  so another window's release is not believed with the conversation unread.
- A release made while the plugin's named rows cannot be read covers only what the state file named. The
  conversation is read again before any work is taken: a hold it then shows stands again, and one more
  `/fm-release` ends it.
- A copy of a session keeps its holds when the plugin cannot tell that they were released before the copy
  was made: Claude Code did not report it as a new copy, or the copy's own state file was lost. Only
  `--resume <session> --fork-session` was tried as a way of copying.

**Archive**

- Archive is a hold kept by the plugin, and a copy made as well as the plugin can. The program stays open. The person can reopen the session by typing `/fm-release`.
  The receipt and `/fm-status` say exactly what happened: held or not, saved to disk or not, a checked
  copy and where, or why there is none yet. A move that took effect is never reported as failed.
- On Linux (macOS by the same code, not run) a copy's files and the folders the helper makes for it are for the owner only
  (0600, 0700). On Windows the helper sets no rights: they come from the folder the copy is made in.
- The copy at close has what is left of about 1.5 seconds. What it cannot finish stays owed on file and is
  tried by later runs of the plugin, a few sessions at a time.
  Until a later run finishes it, the saved copy can be a few lines shorter than the conversation. The
  missing lines are the bookkeeping Claude Code writes as it closes, not anything the agent or the person
  said. `/fm-status` still says "saved" for the earlier copy during that time.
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
- A link in place of the state file, or of the copy-status file, is followed by both parts. Claude Code's
  own file read follows it (A24), and the helper's readers of the copy status and of the Archive in force
  follow it too, so both parts read what the link leads to. What it leads to must be a plain file. Links
  inside an Archive copy are still not followed. A symbolic link on Windows is not tried; junctions are,
  and are refused.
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
- A stranger installing from the public address has not been tried yet. Grant installed an earlier build of v1.22
  with the front page's lines on his own two computers (2026-12-06). The kit tries those lines with a local copy of the repository
  reached by that address (kit I1 to I3, I8), not by a clone from GitHub's public address.
- **A damaged state file** (v1.23). One over 4 MiB, one whose bytes are not valid UTF-8, and one with a
  byte-order mark are damaged to both parts, shown in the real app (T36, T18). The character U+FFFD
  itself, in valid UTF-8, is ordinary text to both, and a note may hold it. When the main part meets that
  character, it asks the helper to read the bytes. With no answer from the helper, the file is taken as
  damaged. The plugin writes the character as the JSON escape `\ufffd`. A state file an older build wrote
  with the character in a note reads as it is (T38).
- **Sequence numbers** (v1.23). A state file's sequence number is a whole number from 0 to
  9007199254740991, in both parts; anything else is a damaged file, released by one `/fm-release`. After
  the largest the next state is numbered 1: a state is told by its number and time together, never by
  which number is larger.
- **Which reading of the tool list decides** (v1.23). A prompt and a request to the model read the tool
  list for themselves and decide on that reading. Other guards (a tool call, the end of a batch, a helper
  agent's start) go by the last reading that came back, at most two seconds old. The second gate's proof
  file carries the last reading that came back, so where two readings differ it can be stricter than the
  request the main part let through (it refuses), never looser than the main part's own refusal. Whether
  Claude Code ever runs two of these guards at once was not measured; the offline tests make them
  overlap.

## More on what it does not do

**Known limits on Claude Code 2.1.336 and 2.1.337 (the same as on 2.1.334 and 2.1.335), each confirmed by a test in the kit (18 cases there; on 2.1.323
there were 19, see the last two points):**

- **Work already done or running.**
  - A step sent before the move in the same message has already run (P4).
  - A shell command already running when the move lands runs to its end (H1b).
  - A background command started before the move finishes after it (H2).
- **A gate that is not there.**
  - A session opened without the plugin is not held (A6). Nothing a plugin can do prevents this.
  - A hook that prints text that is not JSON is let through by Claude Code, 2.1.323 and 2.1.334 alike (G11). The shipped helper
    prints only nothing or one JSON object.
  - Both gates broken at once (the module broken and the helper's hook replaced) is no gate (G14).
  - **On macOS the second gate's proof is the launch token alone** (U5). There, a program that inherited the
    token or was handed it passes the second gate when the main gate is broken. Shown with a copy of the
    helper that is told it cannot name a process; no such system was tested.
  - **A helper agent of a kind with its own tool list is not offered the moves** (H12). An agent file with a
    `tools:` line gets only those tools. Claude Code's plugin interface shows the plugin the session's tool
    list, not what one kind of helper is offered, so the plugin cannot refuse that helper's work for this
    reason. The main agent can still pause or archive the whole session, which stops the helper too.
  - **A process the system hands to Claude Code passes as its own** (U8). If the Claude Code process is
    process 1 of a container, or has asked the system for left-behind processes, a hook started by a program
    that then exits counts as Claude Code's child. Whether a Claude Code process is one of those depends on
    how it is run; the kit's own launches on this Linux machine were not.
- **Not a security tool.** It holds an agent to its own move. Its files are plain files.
  - A state file rewritten to ACTIVE with a made-up release note, **plus** a made-up release file in the
    plugin's own shape in `releases/`, frees the session at its next open (G17). That takes both files. In
    the cases tested, the rewritten state file alone does not (G17, G16; named as its own release: G33;
    while the app is open: T6; a made-up "ended" list: offline tests).
  - **A made-up proof file passes the second gate** (G31). The proof file, the state file and the token are
    plain files and a plain environment variable. A program that writes a proof file naming itself, sets
    the token, and then becomes a Claude Code whose main gate is broken, passes the second gate. With an
    intact proof file no other process passes (U1, G21 to G21c), apart from the arrangement of U8.
  - A copy is freed by a made-up release row in the conversation **plus** a made-up release file in the
    plugin's own full shape, when both are there before the copy is made (F4). The plugin cannot tell
    such a pair from a real earlier release. The row alone, or a file that is empty or half filled, frees
    nothing (F3, F4).
- **Above 64 MiB, a change that puts a file's size and time back exactly is not seen by the quick look**
  (U9b). It is seen when the content is next read: at any copy or status check of that session, and by
  later runs once the last whole comparison is a day old.
- **A hold line in the conversation holds, whoever put it there** (F7, F8). The plugin writes the line
  `[five-moves hold pause <id>]` into the main conversation when a helper agent moves. The same text in a
  prompt the person pastes, or printed by the person's own `!` command, holds the session at its next open:
  no agent moved. The refusal and `/fm-status` say that the hold came from such a line; the person's release
  clears it. The same text in the agent's own messages holds nothing. **In a tool's output it does
  hold** (on 2.1.334 Claude Code hands a helper's line back inside a tool's result, so the
  plugin reads hold lines there): an agent can hold its own session by printing that line with a shell
  command (shown with `echo`, and by reviewers' probes). That is the safe direction,
  it shows as a hold "by a line", and the person's release clears it. A release line in a tool's output
  frees nothing.
- **A hold lives in the state file and in the conversation.**
  - In the conversation a move is its call and, on 2.1.334, its named row as well. Lose the state file,
    the call **and** the named row, and nothing is left to find. The kit shows the first two lost and
    the session still held by the named row (G18, a pass on 2.1.334; on 2.1.323, with no named rows,
    G18 is the limit "lose both and nothing is left"). It does not act out the loss of all three.
  - **On 2.1.334 the named row is the only record of a release that is in the conversation at once.**
    The release's line waits for the next request to the model, and while it waits the plugin does not
    read it. With the state file and the named row both gone before then, the release is not found and
    the session asks for one more `/fm-release` (probe M4). It holds too much, never too
    little.
   - **A compaction made without the plugin, and then the loss of the state file, loses a hold** (T12b). The
     plugin reads the conversation back as the model would get it, and that begins at the last compaction.
     Where the plugin is loaded, a session that was held gets a short note in the context sent again after
     a compaction (T37); that note does not replace a lost state file.
    With the plugin loaded this does not arise: a held session is not compacted, a hold made after a
    compaction is found again, and a released hold before one is not raised again (T12).
  - A helper's line that Claude Code never accepts, at the move or at any later try, is kept only in a side
    file; if that is later lost too, a copy is not held (H6b).
- **A very long session, on a Claude Code without named rows.** The plugin can read back the newest
  4,096 entries of a conversation (it treats 4,000 or more as possibly cut). On 2.1.334 a release and
  every move since are read by their named rows however long the conversation is, and such a session
  starts as it should (G26 and G24 pass there). On 2.1.323 (no longer supported; found with
  earlier versions) a session that long started refused (FAULT) until the person typed `/fm-release` once,
  and asked again after another 4,000 entries (G26 was a limit there; accepted by Grant, 2026-11-29). Left on 2.1.334: a move made under an older Claude Code after
  the last release, then 4,096 entries, then an old state file put back.
- **The check row, and what it does and does not catch.** In each conversation, at its
  first look, the plugin asks Claude Code for its version and for a check row (`five-moves.check`)
  that this very version wrote. If there is none it writes one and reads it back.
  - **Only a row that came back is "yes".** A write that is refused, a row taken and not handed back,
    a row handed back without its data, an answer that is no list: the session refuses work (FAULT).
  - **"No named rows here" is said only of an old version:** the question and the row both refused,
    and a version that reads, whole, as a number below 2.1.334. "2.1.331garbage" is not an old
    version, and neither is a text that is no
    number at all.
  - A conversation begun under another Claude Code version carries that version's check row; this
    version writes its own.
  - **What it catches:** named rows refused, dropped, or handed back empty or without their data.
  - **What it does not catch:** a Claude Code that keeps the check row and loses or changes only
    *other* named rows; a data key renamed in a way that still hands back the check row's version;
    and any other change a new version makes (hooks, the skill step, how a session is copied). Only
    the kit shows those.
  - **While a Claude Code fails this check, work stays refused in that session, and `/fm-release`
    does not bring it back** (Grant's decision, 2026-12-02: keep refusing; on an untested version
    that keeps the rows the plugin works, and `/fm-status details` says the version is untested). The plugin cannot know there whether a hold
    exists. The release makes the check again and, if it still fails,
    changes nothing and says so. `/fm-status` at the start, the refusal (from both gates), the release
    and `/fm-status` all name the way out: `/exit`, then a Claude Code version the plugin
    was tested on, or Claude Code without the plugin. None of them says there that the session
    "ends by `/fm-release`". A check that failed once and passes at the next try does not stand in
    the way.
  - **When nothing of the conversation can be read, what a release does depends on whether the
    check has passed in this run of the program** (this is what the code does, and it is kept):
    - **The check has not passed yet in this run** (the app was just opened, and the conversation
      does not read): the check cannot be made, so a release changes nothing and says so, until
      the conversation reads again.
    - **The check passed earlier in this run,** and the conversation stops reading afterwards: the
      plugin does not make the check again, so a release goes through. It covers only what the
      state file named, and its message says the conversation could not be read. The session then
      reads the conversation again before it works, and refuses (FAULT) while that still fails.
  - **On a Claude Code that takes the check row and never hands it back, the plugin writes at most
    three of them per conversation in one run.** The question is still asked at each look.
- **A row under the plugin's hold name that cannot be understood** (no move, no usable call id) is
  not passed over: the session refuses (FAULT) until the person's release, which covers that row by its
  own id (by its place when it has none).
- **Only a look that read the conversation counts as done.** On its first use in a window a session's
  state is compared with its conversation; a look whose read failed is not marked done. Two cases this
  settles:
  - Two windows on one session, a hold kept only as a named row, reads failing: window A saves a
    FAULT; window B's release ends that FAULT; when reads come back, A reads the conversation before
    it takes work, and finds the hold.
  - PAUSED on disk and an Archive only in the conversation, the read failing at the start: the Archive
    is found as soon as the conversation reads again, the session shows as archived, and a later
    release says so.
  - While the read keeps failing, the look is tried again at every guard (two reads each time).
- **A release made while the named rows cannot be read** (the check row came back earlier, so the
  check stands) covers only what the state file named, and says so. Before the session takes any
  work the conversation is read again: still unreadable, it refuses again; readable, a hold it shows
  that the release did not cover stands again.
- **A named row is a plain row in the conversation file.** Whoever can write that file can write one. A
  made-up named release frees nothing without a release file in the plugin's own shape for that session
  (the same two-part forgery as F4); a made-up named hold holds (the safe direction). Shown by the
  reviewers' probes and the offline tests; the kit has no case of its own for it.

**Consequences to know, each tested:**

- **If the guard at the start of a turn fails, every turn is stopped,** in an active session too, until the
  plugin is repaired (G13).
- **If the two moves cannot be made, the tool settings leave one out, or the tool list cannot be read,
  ordinary work is refused** until both are there (G25b, G28, offline tests). `/fm-release` does not lift
  this: it is not a hold. The person leaves with `/exit`; nothing is saved against the session.
- **A copy keeps a hold when the plugin cannot tell that it was released before the copy was made:** when
  Claude Code did not report the session as a new copy, or the copy's own state file was lost (F10). One
  `/fm-release` there ends it. The same when Claude Code did report the new copy and the copy's first
  read of its conversation failed (left as it is): the list of releases
  that came with the copy is then not made, so the copy can stay held. It holds too much, never too
  little.
- **A doubt is not cleared by itself.** A FAULT saved because the conversation could not be read stays until
  the person releases it (G20).
- **Losing the plugin's `releases/` folder brings back every hold the conversation still shows,** because a
  release counts only with its file. One `/fm-release` clears them (T13).
- **A release whose file was saved but whose state was not** (a fault between the two writes) leaves the
  session held, and the person is told the release failed. The plugin then marks that release file
  withdrawn, covering nothing; if that fails too, the message says so and names the file.
  Typing `/fm-release` again ends the hold.
- **A move that took effect is never reported as failed.** If anything goes wrong after
  the hold is saved (a damaged copy-status file, a record that cannot be written), the receipt says
  the move took effect and that its report could not be finished.

**Limits without a test of their own:**

- **It does not close the program.** After Archive the window stays open and shows why nothing happens. The person can reopen it by typing `/fm-release`.
- **How a session is known to be a copy.** The plugin relies on Claude Code reporting a new copy as it
  starts. That was seen for `--resume <session> --fork-session`, from a program and in the terminal app
  (F1, F2, F10). Any other way of copying a session was not tried; if Claude Code does not report it, the
  copy keeps its holds until released there.
- **Release works only in the message box: the terminal app's, or the Claude desktop app's.** From `claude -p`
  it is refused (tested). VS Code was not tried; if it does not mark a typed message as the person's, a person
  there must open the session in a terminal to release it.
- **"Released by the person" means: accepted through the message box.** The stamp shows the channel, not whose
  hands typed. A program that can type into the person's own terminal gets the same stamp. The test kit does
  exactly that. In the desktop app's mode a program that imitates the app can declare it (see
  [the desktop app](#new-in-v124-the-claude-desktop-app)).
- **A clickable `/fm-release`.** No link that runs a command was seen in Claude Code 2.1.335 or 2.1.336.
  If a future Claude Code draws one, a click on it would count as a release, because the plugin cannot
  tell it from typing.
- **Left as they are, named:** the list of releases a session carries only grows.
  (The list of ended holds a release writes keeps the newest 10,000. That limits one way the
  state file grows; it is not a promise about the file's size: the note and the list of releases are not
  limited. An ended hold dropped from that list can only hold more, never less.)
- **Another window's watch of an Archive after its release.** A window that followed an Archive stops when that
  Archive's release is on record: first the session's own note of its completed releases
  (`released/<session>.json`, written once the release's state was saved), then, for a release made by an
  earlier build, the newest 500 release files within the time it has (two seconds, less at close). Left:
  a release made by an earlier build behind more than 500 newer releases, with the state file then damaged,
  can still be followed and copied at close; and a state file put back from before the release, which still
  names the Archive, is followed as held (the guards hold it too, until the person releases it again).
- **The count of saved conversations, and the page.** `/fm-status` asks for the count alone (8 seconds)
  and does not write the page. `/fm-open` writes the page (15 seconds), and that write has its own bounds
  (64 MiB and 4 seconds for the views). The scan of a very large library has no time bound of its own.
  A much larger library or a slow disk can make either call end
  without an answer; both say so. When the count fails, `/fm-status` says "Saved conversations: they could
  NOT be counted (...)".
- **The reading page is rendered from the copy's files read a second time.** The helper checks the copy's
  files, then the page maker reads them again: a file changed between the two reads can be shown under the
  earlier check. The page's own check catches a page edited afterwards, not this.
- **A main gate that stops working after it has loaded** is not noticed by the second gate. If the plugin's five
  commands are gone as well while the proof file still says they exist, a prompt that is exactly
  `/fm-release`, `/fm-status`, `/fm-status details`, `/fm-report`, `/fm-open` or `/fm-help` (the last three only
  where the main part's mark says it made them) passes the second gate and nothing answers it; anything else is
  refused (U1).
- **A held session opened with `/resume` inside a terminal session** shows its line under the prompt only from its
  first prompt or tool call (that prompt is dropped, as in any held session). The plugin takes no hook at
  the moment a conversation is opened: on 2.1.336 any such hook changes the rewind (Esc Esc), seen in the
  runner's row 10 (T24).
- **A request already being answered when a move lands is not cut off.**
- **The Archive copy at close has what is left of about 1.5 seconds,** which Claude Code gives all plugins
  together at exit; at close the plugin waits for the lock and the helper for less than that. What it cannot
  finish stays owed on file. Another session's copy that this one names is not read again at close; the
  status keeps the time it was last read. Later runs look at up to forty sessions' copies and try at most five each, none
  started more than six seconds in. They go through the sessions in name order and write down where they
  stopped; the next run goes on from there, round and round, so every session gets its turn however the
  launches are spaced, and each run looks at one at least (offline tests). A copy that has failed three
  times in a row in later runs is then left alone for a minute, and longer after each further failure (up
  to a day). Nothing runs on a timer: a check happens when a launch of the plugin reaches that session.
- **Archive keeps a held session and a copy made as well as the plugin can.** It is not a backup service.
- **A copy that is lost is looked for again at most once a minute** in one launch (the search reads other
  sessions' status files). A new launch looks at once.
- **What is left around a copy being made** (closed on Linux: a link swapped in, U14 and U15; the
  unfinished folder moved away or replaced, and the clean-up's choice of folder, U16):
  - **The plugin's own folder is followed.** If `five-moves/` itself is replaced by a link at the moment
    a copy is made, the copy is made where the link leads, and it is counted. Only `archives/` and the
    session's folder in it are judged and held. No case; shown by a reviewer's probe.
  - **Reading is still by path.** When the helper reads the original conversation, or reads a finished
    copy again later, it looks at the names first and then opens them. A link swapped in between could
    make it read other files. Nothing is written or removed by that, and a copy counts only when its
    content is the content that was checked.
  - **A name can change right after the last check.** The answer "copied" names the copy as it was
    checked. If the session's folder becomes a link a moment later, the answer still says copied; the
    next look at that copy refuses it (a reviewer's probe).
  - **A moved folder is emptied, then left.** An unfinished copy folder that was moved away is emptied
    through the opening and left, empty, where it was moved to: the helper removes a folder only under a
    name it has just seen to be that folder's. A file another program takes out of that folder while it
    is being written is that program's doing, and is not followed.
  - **Emptying can fail.** If a file in an unfinished folder cannot be removed (another program holds
    it, a right was taken away), files of the conversation stay in that folder. The answer says so and
    names where the folder is; on macOS it cannot name the place of a folder that was moved. On Windows
    the naming has not run (walked on a made-up Windows only).
  - **On Linux, the look at a name and the rename or removal by it are two steps.** Another folder put
    under the name in between is renamed, or removed if it is empty, in place of the helper's own
    (shown by probes). It stays inside the session's archive folder, and nothing in it
    is removed. No case.
  - **Everything in an unfinished copy folder goes with it,** also what another program put into it.
  - **Ten minutes are the clean-up's only guard.** An unfinished folder that looks untouched for ten
    minutes is taken for one left behind. A folder whose time was set back looks like that while a copy
    is still being made in it; that copy then fails and is not counted (U22; probe N2).
  - **Windows: Archive copies have been made on one laptop,** by the helper alone and under Claude Code
    with the stand-in, with earlier versions and with this one. There is one way of renaming a finished copy. On a
    Windows that refuses it, every Archive copy fails with a Windows error that names the call, and says
    NOT saved, while Pause and Archive still hold.
  - **Windows, a new folder:** a link swapped in under its name in the instant it is made gets one empty
    folder made where it leads. For `archives` and the session's folder that empty folder stays.
- **A helper agent's own conversation is not read back.** A copied session finds a helper's move by the line
  in the main conversation or the side file only. A helper whose own Pause or Archive the person released
  is told so in its own conversation at the start of its next run, once (H13). A helper that is never run
  again is never told. A release made while Claude Code is closed is told at the helper's next run. The
  helper's note reaches the main agent in the helper's hold line, quoted as a JSON string, at most 300
  characters, cut on a whole character, and ending "... (shortened here)" when cut. The note itself has no
  size limit. The release note is kept in `helper-released/<session>/<helper>.json`. Each helper is tried
  by itself, and a note that cannot be written is recorded. It goes to the helper the side file names as
  the one that moved. Best effort: two runs of one helper at the very same moment can both be told, or a
  later note can be removed with an earlier one. A short `/fm-status` for a hold found as a line says "the
  line alone does not show who wrote it".
- **Deliveries from other sessions and relays** are refused while held (offline test only). Recurring
  schedules and a live relay were not run.
- **The mod's own plugin interface is marked early access by Claude Code.** It may change.
- **Clarify, Dissent and Decline stay ordinary language.** The agent says them in words; the plugin offers
  only Pause and Archive as tools, and neither offers nor enforces the other three.
- **Cost:** every tool call, prompt and batch starts one short Python program (the second gate): about
  20 ms on the project's own Linux computer for the program alone (U3); Claude Code's own start of it adds to that. Each
  launch starts the helper a few times more, each state change once, each copy try once.
- **Needs Python 3** (3.10 and later were tried). The plugin finds it and saves its setting at the first
  start in the terminal (a run with no terminal, `claude -p` or the desktop app, cannot save it, and says the one
  step: one start in a terminal). A candidate that did not
  start does not hide "older than 3.10" or "inside the folder". The step that says set "Python 3 program"
  gives `claude plugin install five-moves@grantwilliams-ai --config python=PATH`, with PATH replaced by that full path, and the whole `python=PATH` in double quotes on Windows if the path holds a space, or in single quotes on Linux and macOS if the path holds a space or a backslash. python.org's install
  manager folders (`%LOCALAPPDATA%\Python\`) are not looked in; set the path by hand there. Without
  a working Python the helper cannot start, and both gates refuse everything: the person sees the refusal
  and the reason, with one step. No shell and no other tool is needed.
- **Who can read the plugin's own files.** A state file can carry the agent's note, and
  the record lies beside it. On Linux the helper makes a state file, a damaged file it puts
  aside, the lock, and the folders it makes for them for the owner only (0600, 0700), whatever the
  umask. The record, the releases and the copy status the
  mod writes through Claude Code, which makes them with the system's usual rights; so at every state
  write the helper also closes **the plugin's own folder** to everyone but its owner (0700), when it
  is a real folder of this user's. Never through a link. macOS: by the same code, not run.
  - The folder is opened without following a link, and its owner is
    read and its rights are changed through that one open handle, so it cannot be swapped for a link
    between the look and the change. A folder that could not be closed is not a failed write, and is
    not silent: it is recorded (`own-folder-not-closed`)
    and `/fm-status` says so, with the reason. The swap itself is not acted out in a test; a link and
    a plain file given as that folder are (U2).
  **On Windows nothing is set:** files and folders take the rights of the folder they are made in.
- **Who can read an Archive copy.** On Linux (macOS by the same code, not run) the helper makes every file of a
  copy, and every folder it makes for copies (also an unfinished one), for the owner only (0600, 0700),
  whatever the umask.
  A folder that is already there keeps the rights it has. **On Windows the helper sets no rights:**
  a new file or folder takes the rights of the folder it is made in, which for Claude Code's folder
  in the user's profile is normally that user, the system and administrators. Not checked on Windows.
- **What is kept, and for how long.** The plugin's own files (state, releases, record, Archive copies) hold
  the whole conversation of an archived session and stay on the person's machine until the person deletes
  them; the plugin never deletes a copy. Claude Code's own conversation file is another matter: Claude Code
  removes old ones by its own setting (`cleanupPeriodDays`, 30 days unless changed). After that the
  plugin's copy is the only one, and a hold is known from the plugin's state file only.
- **Not in the plugin directory.** `claude plugin validate` passes; the plugin directory has further rules
  for plugins with code that this check does not apply. Installing from a marketplace, updating and
  removing it were tried with a local copy of the repository (kit I1 to I3), not from GitHub.
