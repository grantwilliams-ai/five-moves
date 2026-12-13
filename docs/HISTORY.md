# Five Moves: version history

Five Moves, v1.24. Grant Williams, with heavy help from AI models made by several companies.

The current release is 1.24.1. The sections for v1.24, v1.23 and v1.22 are the record of those versions. Everything below the v1.22 section is a record of older pages, kept as they were, including pages that said the project was not released.

Everything that was said version by version on the pages up to v1.21 is kept here, as it was, so that nothing of the record is lost. The newest is at the top. Where an older page spoke of Windows in the present, it now says when that was true: v1.22 ran on Windows on 2026-12-05 (see `WINDOWS_RUNS.md`, the log of those runs, not the current kit guide). Records that were kept outside the repository are not named here; what they showed is said where they were cited.

## 1.24.1 (2026-12-12): the first public release

The build is 1.24.0 as it was tested and used by hand on 2026-12-10 and 11, with these changes. Most are changes of
words; three are repairs:

- The pages: the front page says before the install lines that Five Moves is turned on for every project on the
  computer and that Archive copies stay after an uninstall; the pause try says to go on only when `/fm-status` says
  PAUSED; an Archive is told apart from the Claude app's own "Archived" list; the app's "no command found" at
  `/fm-status` is named; the sentences that said the Windows install line had not been run are brought up to date;
  Grant's hand tries of 2026-12-11 are written in; the unfinished picture and recording notes are gone.
- The list of saved conversations and `/fm-status` say "Archive receipt recorded" where they said "confirmed": the
  list reads what was recorded at the Archive and does not check the copy again.
- `/fm-report` no longer says the block holds "nothing private"; it says what is left out, to read it first, and to
  leave out the file path shown under it.
- The credit line is "By Grant Williams, with heavy help from AI models made by several companies."
- A new version number, so that `claude plugin update` fetches this build.
- One repair, from Gemini 4 Neon's read of 2026-12-12: when Claude Code's settings folder is reached through a
  link, the list of saved conversations called a good Archive copy "not confirmed". It now compares the two
  places as the same folder (`fm.py`, with a test of its own).
- Two repairs from Gemini 4 Neon's second read of 2026-12-12. After Claude Code removes its own conversation file
  (it cleans up after about 30 days), the list of saved conversations and `/fm-status` called a whole Archive copy
  "not confirmed"; a copy that the plugin's own re-read found whole now counts as recorded (`fm.py`). And the
  plugin's helper program is now always started from the plugin's own folder: started from a session's working
  folder that had since been deleted, it could not run, and a Pause was not saved to disk (`register.ts`).
- The kit's offline tests say NOT RUN on a Node too old for them, where they gave an error.
- The kit: Claude Code 2.1.346 asks for a session's title more than once, with a line of its own before the
  text. Three checks (T5, T7, T9) counted that as something sent; they now allow a title request that carries the
  person's earlier prompt alone, and T33's control reads the new form.

## v1.24 (2026-12-08): 1.24.0, six changes of words and `/fm-help`

From three outside reads of the real-model round of 2026-12-08 (GPT-6.2 Astra, Gemini 4 Neon, Mistral Large 4).
Grant approved the words. No change to when a hold is made, kept or released. Version 1.24.0, as a new command
makes a new version.

- **The agent is told the Archive copy's status at a release.** After an Archive, the line the agent reads (the
  conversation row, and a helper's release note) says the copy's status at that moment: "The Archive copy was saved
  and checked at <time>.", the plugin's existing words for a copy not saved, or "The status of the Archive copy
  could not be read just now." After a Pause and an Archive alike it ends "Earlier messages about the hold describe
  it as it was then." The row's opening and its mark are as before, and rows written by v1.23 and earlier are
  still read.
- **"Nothing refused while it was held is run again." is now "Anything turned away while it was held is not sent
  again."**, for the agent and the person.
- **A background task's notice turned away during a hold has its own words:** "Five Moves: paused. A background
  task finished and its notice was held back. Type /fm-release to go on." (archived: "... Type /fm-release to
  reopen this session, or /clear for a new one."). Before, it said "your message was not sent ... clear the box
  (Ctrl+U)" when nobody had typed. The person's own message keeps its words.
- **The person's own screens say "You" and the local time.** The answer to `/fm-release` says "You ended the
  Pause ..." or "You reopened this session ...", and times on the person's screens read "3:42 PM", with the day
  when it is not today ("8 Dec, 3:42 PM"). What the agent reads keeps "the person" and UTC; `/fm-status details`
  keeps the exact UTC times.
- **The stop line carries its time:** "Five Moves: paused at 15:42 UTC on 8 Dec; this session takes no more
  work." (and "archived at ..."), so that read after a release it is plainly about then. The line under it is as
  before. The supervised runner reads both forms as a refusal.
- **`/fm-help`** lists the commands, in every state; it starts nothing and changes nothing. The first-start line
  now says "Type /fm-help to see the commands." Kit I9 updates from the v1.23 build (kept in
  `kit/old/v1.23-e5448d1`) by the front page's two lines, with holds, an Archive copy and settings kept.

**Second pass (2026-12-08): the Claude desktop app.** From Grant Williams's try of v1.23 in the desktop app, a
reproduction of the app's mode, and two outside designs (GPT-6.2 Astra, Kimi K3.1 Pro). Grant's decision: the app
accepts a typed `/fm-release` when Claude Code marks it as the person's, with the limit stated plainly. Still
1.24.0.

- **The commands also work as typed text.** Where Claude Code did not run a typed `/fm-status`, `/fm-status
  details`, `/fm-release`, `/fm-open`, `/fm-report` or `/fm-help` as a command (in the app, a conversation's first
  message), the plugin answers the whole text itself, by the same code and rules; nothing of it reaches the
  model. The commands are also made earlier at the start, before the search for Python.
- **Words true where they are shown.** Where Claude Code says there is no terminal (the app, `claude -p`, the SDK),
  the plugin says "clear the message box", "close this conversation" and "start a new conversation" in place of
  Ctrl+U, `/exit` and `/clear`. The terminal keeps its words.
- **The first start with no terminal** is refused, once, with one step: one start in a terminal.
- **`/fm-report`** says where it runs and how the commands were answered.
- **Claude Code 2.1.335**, the app's own copy, is now the lowest version (it was 2.1.336). Kit group D
  (the app's mode) runs the app's mode; one of its cases shows the limit: a program that imitates the app can end a
  hold.

**Third pass (2026-12-08): what two outside reads of the second pass found** (GPT-6.2 Astra, Kimi K3.1 Pro).
Still 1.24.0.

- **In a terminal nothing changes:** a command typed as text is answered by the plugin only where Claude Code did
  not say the session draws in a terminal. In a terminal such text is an ordinary message, as before.
- **"The commands were made" and "a typed command is answered here" are two facts:** the running mark carries
  the second by itself, and a session whose `/fm-release` could not be made is still told the way that works.
- **The first-start step no longer waits for the "is ready" line** (said once per version): it says to type
  `/fm-status` and wait for ACTIVE. Said once for a message, a held session included. `/fm-report`'s lines for
  it agree with each other.
- **Only the plugin's own sentences are said in other words where there is no terminal;** a note, a path, an
  error's text or a command to copy put into them is shown as it is.
- **`/fm-report`:** "Commands answered since Five Moves last loaded".
- **The kit:** more exact checks of what reaches the model and of the first message, and every process a case
  starts is closed after it.

**Ninth pass (2026-12-09): a narrow check** (GPT-6.2 Astra). Still 1.24.0. Words marked new await Grant's OK.

- **Five Moves' own stop of a turn is left out of the model's requests** (Grant's second try showed that a note round
  it was not enough): Claude Code asks the plugin about the kept stop before storing it, and the plugin leaves its
  own out. The stop says Grant's approved words again. Where the main part does not run, the helper's stop carries a
  note for the agent (new words): a request read with it means that hold has ended. In a terminal the stop's reason
  is no longer drawn under "PostToolBatch hook stopped Claude"; the plugin's own line above it stays.
- **A release that took effect while a newer move holds the session again (new words)** says, in the conversation
  and to a helper agent, which hold ended and which stands; only the holds it covers are cleared from what the
  plugin keeps.
- **The window that loses** confirms the state under the lock after it checks the winner, and its record, answer and
  line under the prompt follow that state; at the retry limit it says only that this attempt made no release.
- **A read-back that settles nothing** is said as that, and the line under the prompt says the session needs
  attention; a state read back by the helper is taken as checked UTF-8 text.
- **The prompt guard's own failure** is shown as the plugin's line too where there is no terminal.
- **Small:** row 12 of the runner judges the answer by itself; "Loaded from" names the place that is known.

**Eighth pass (2026-12-09): Grant's own try in the desktop app.** Still 1.24.0. Words marked new await Grant's OK.

- **The stop of a turn says when it was true (new words).** Claude Code keeps the text with which the plugin stops
  a turn and sends it with the next request, last, after the release note and the person's message (seen in the
  try on 2.1.335, and by the kit in the app's mode on 2.1.335, 2.1.337 and 2.1.340, and in a terminal on 2.1.337). In the try
  the agent read it as a standing state and asked for a second release. The stop now says the time it was made,
  what it said then, and that a later Five Moves note saying ACTIVE again means the hold is over. The release note
  is unchanged. (Ninth pass: the dated frame is gone; the plugin leaves its own stop out of the model's requests.)
- **A dropped message's reason is also the plugin's own line where there is no terminal,** once per message (the
  short words where they apply): the desktop app shows Claude Code's own line only as "Prompt blocked by a hook".
- **`/fm-report`'s "Loaded from"** names a folder that a marketplace on this computer names (ninth pass: the place
  that is known, not how it was installed).
- **The first-start step (new words)** no longer asks for a new conversation (the open one takes work once the
  terminal start has saved the setting), and says to type `/exit` in that terminal.
- **The kit:** D14 to D17 (what the request after a release and after a reopen brings, and in what order; the
  dropped message's line; a conversation refused at first start that takes work once the setting is saved
  elsewhere); T21 checks the same request in a terminal; the stand-in logs what each request newly brings, in
  order. The real-model runner has a row 12 (after a release, does the agent know?), prepared and not run.
- **Windows (from the run of 2c54a0b):** three kit checks expect a path as the helper shows it on that system; the
  runner records relative paths with "/" everywhere; its two relay tests are skipped where the relay cannot run (it
  listens on a Unix socket, and the runner is Linux only).

**Seventh pass (2026-12-09): the release command closed** (GPT-6.2 Astra). Still 1.24.0.

- **A release's read-back is judged by all the state says.** This release named in the state read back, as its
  last release or among the ended holds, means it took effect, even under a newer move: the release is kept,
  noted and recorded, and where a newer move holds the session again the person is told so and that hold stands.
  The very state the write tried to replace means it did not. ACTIVE by another valid release of this hold is
  answered as two releases at once. Anything else is "not known", and the release file is kept.
- **Every release the state names for a hold is looked at,** not only the first; only ids checked and found
  without a valid file of their own are set aside, and newly named ones are checked before anything is written.
- **A damaged original replaced by a write whose answer was lost** is recorded and said, as on the ordinary path;
  the window that loses two releases at once clears its line under the prompt; the locked read does not wait on a
  pipe.
- **Python lines:** a changed setting's outcome is kept apart from its value (a setting set to the word "empty"
  is shown as that); a check that could not finish keeps what it found and is said in `/fm-status details` and
  `/fm-report` for what is missing.
- **Known and left for a later version:** the completion routine for a release cut short (see LIMITS); two
  terminal starts at once both trying the owed save of the Python setting; a setting value that itself quotes a
  whole repair block; a case-owned supervisor for D8's process groups.
- **The kit:** D7 counts its readiness check on the command route only and looks for the report's whole last
  line; D1 checks the wait before its third send; the private check's folder mode fails on a missing root, raises
  walk errors and reads linked folders as links.

**Sixth pass (2026-12-09): a closing read** (Kimi K3.1 Pro). Still 1.24.0.

- **A write failure that can come after the state was replaced is read back too:** any failure of the state write
  other than "changed" or "busy" (an error that comes after the file was replaced, as leaving the lock can raise;
  the helper's folder sync keeps its own error) takes the fifth pass's read-back, so a release that took effect is
  never withdrawn.
- **Two releases at once:** the earlier release counts only when its own release file is there for this session and
  covers this hold; without it, the second command makes an ordinary release of its own.
- **A setting changed while the plugin looked for a Python** is said as that in `/fm-status details` and
  `/fm-report`, not as "not set" or as a setting that does not pass.
- **Known and left:** a release cut short after its state is saved (before its note and record row are written)
  is not finished later, and a release whose outcome was "not known" and that later reads ACTIVE keeps its
  "not known" row; see LIMITS.
- **The kit:** D1 waits for the commands before a text-first Report's second, bare send; D8 stops each of its
  process groups whether or not the system shows its processes.

**Fifth pass (2026-12-09): a third read** (GPT-6.2 Astra). Still 1.24.0.

- **A note or a saved fault is never laid out as a repair step.** Only the plugin's own set-up step of this launch
  is laid out as one on a single line; a note or a fault that quotes the step's words is flattened plainly, and keeps
  its last words and the way on after it.
- **A release whose state write has no clear answer is read back.** If the helper fails or runs out of time while
  it writes the state, the plugin reads the state under the writer's lock: if it names this release, the release
  happened and is answered as one; if not, nothing changed; if it cannot be read, the release file is kept and the
  person is told the outcome is not known and how to see it.
- **Two releases at once end a hold once,** where the hold has an id to match (a damaged state, or an old held state
  with no hold id, gives the check nothing to match). The second finds the hold already ended by the first, makes no
  second release (no state change, no note, no release row; its record has one "release-not-needed" row), and says
  so.
- **Words that outlive a start.** The descriptions of the commands and of the two moves say "in the message box"
  everywhere, so a later start on another surface finds them right; a save of the Python setting owed by a start
  with no terminal is made by a later start in a terminal in the same loaded plugin.
- **The Python lines of `/fm-status details` and `/fm-report` come from a record of the last check,** not from a
  message's wording: a Python that passed is never reported as "none passed".
- **Smaller:** the agent's "(the person's /fm-status shows ...)" is chosen before a path goes in; the second guard
  says a saved fault's own reason as the main part does; an earlier build's running mark with no terminal gets the
  second guard's own words. The fourth pass's "shown as it is, whatever it holds" holds for the words for no
  terminal only: they never change a value put into a sentence, and the display limits (one line, shortening, a
  note stored trimmed) apply as before.
- **The kit:** U58; group D tells a command's route by its answer, sends a bare report once the commands are there
  before it asks for both routes, matches the person's text and tool results by their own blocks, looks for a
  replayed command in every user message of the next request, checks Help's list and Report's end, compares the
  whole box in D12, and runs each of D8's programs in a process group of its own, which its clean-up waits for and
  checks gone.

**Fourth pass (2026-12-09): a second read of the third pass** (GPT-6.2 Astra). Still 1.24.0.

- **The words for no terminal are chosen where each sentence is made.** The plugin's own words are said in the
  words of where they are shown, and only then is a note, a path, a saved fault or an error's text put in. Such
  a value is shown as it is, whatever it holds; nothing is set aside and nothing is remembered from one sentence
  to the next. The main part and the helper do it alike.
- **In a terminal the helper answers raw text as the main part does:** Claude Code runs the commands there
  itself, so text that reads as a command is an ordinary message to the helper too, refused while a session is
  held. A running mark of an older build keeps the earlier rule.
- **Where the session draws is set at every start** (a terminal, no terminal, or not said); a start that does
  not say no longer keeps what the start before it said.
- **The first-start screens agree:** `/fm-status details` says, as the report does, that a Python was found and
  passed and could not be saved there; a saved setting that no longer passes is not called "not set".
- **The kit:** the check for the held-back field is a private script now; group D's checks are stricter (which
  route a first command takes, which request answers which message, what is scanned is first found, each
  program a case starts is waited for); a fault inside group D's file is a fault, not "not in this copy".

## v1.23 (2026-12-07): 1.23.0, the repair round after the recon audit

The first pass, from GPT-6.2 Astra's and GPT-6.2 Sol's audit of 2026-12-07 (as coordinator Astra; three
detailed reports). Version 1.23.0.

- **Each distributed build has its own version.** The sixteenth- and nineteenth-pass builds both said
  1.22.0, so the front page's two update lines brought nothing to a computer that had the earlier one. This
  build is 1.23.0, and `kit/agree.py` now fails when a page, the main part's first line or the history
  disagrees with the manifest, or when the version is not newer than every earlier build the kit keeps.
  `/fm-status details` and `/fm-report` also name a short build identity (12 characters of a SHA-256 of
  the five working files). Kit I8 updates from the 0d8ac36 build (kept in `kit/old/v1.22-0d8ac36`) by the
  front page's two lines, with a held session, an Archive copy, a chosen Python and the offer off.
- **The list of saved conversations says the truth about every copy's reading page**, earlier copies
  included: only an unchanged page of Five Moves' own is linked as the page; any other is labelled and
  linked to its copy's folder. A page is read again only when its print (size, times, file number) differs
  from the one noted, within a fixed allowance (U45). The third pass replaced that list of links with one
  self-contained page (below).
- **A large page record is never emptied by an update.** One limit (1 MiB) for reading and writing, in both
  parts; a record over it or not a record keeps its bytes and is said (U46, offline tests).
- **A prompt or a request to the model decides on its own reading of the tool list** (offline tests).
- **One range of sequence numbers in both parts**, whole numbers from 0 to 9007199254740991, from one list
  of cases (`five-moves/hooks/examples/seq-cases.ts`) both read; after the largest the writer goes on at 1.
- **Pages:** the facts on Windows, the repository's status, and the supervised runner said as they are now;
  a short page for using Five Moves on Windows (`USING_ON_WINDOWS.md`), a short guide to running the kit
  (`WINDOWS.md`), and the log of past Windows runs kept apart (`WINDOWS_RUNS.md`), not linked from the
  install steps.

**Second and third pass (the same day), for someone who used 1.22:**

- In an archived session, `/clear` starts a new conversation that takes work. The archived one stays held
  and saved. The line under the prompt says `/clear` for a new session, or `/fm-release` to reopen.
  `/exit`, then `claude`, still works.
- `/fm-open` writes one page, `saved-conversations.html`, that holds the list and each conversation's
  reading view, with links inside the page only. It is made only then, not at `/fm-status`. A page changed
  by hand is said and not taken in. On stock Ubuntu the browser is handed that one file and can see
  nothing beside it. At that pass this build's page had not been opened in the Ubuntu test machine yet.
- A reading page cut off while being made is made again at a later start, once two minutes have passed.
- After a compaction, a session that was held is told so again. The fourth pass set those words (below).
  A session never held gets no such note.
- A helper whose Pause or Archive the person released is told so in its own conversation at its next run, once.
- The two parts share one folder of examples (`five-moves/hooks/examples/`) and one rule for a move's
  receipt: a tool result in a user row, not an error, beginning "Paused." or "Archived."

**Fourth pass (the same day):**

- The one page was opened on stock Ubuntu, Firefox as a Snap. The list showed, and every link inside it
  worked. A copy's own reading page, opened alone, still cannot reach the list or its file ("File not found").
- The agent's refusal ends by saying every other tool call is refused the same way, and that Claude Code's
  own EndConversation still works. A line hold, a hold released elsewhere, and a move called again while
  held are said to the agent. The Archive receipt names `/clear`.
- The character U+FFFD in valid text is ordinary. Bytes that are not UTF-8 are damaged to both parts. The
  plugin writes the character as the JSON escape `\ufffd`.
- A view's heading is in UTC. The list uses this computer's time. A conversation listed without its view
  names `Read the conversation.html`.
- A helper's release note is kept in `helper-released/<session>/<helper>.json`. The note after a compaction
  says the last recorded hold has ended.

## v1.22 (2026-12-04): installable

**Added before Grant's own try (tenth pass, 2026-12-05, at his word):** `/fm-report`, a block for a bug
report made from a fixed list of facts that checks itself for private values (designs by GLM 5.3,
Mistral Large 4 and DeepSeek V4.1 Flash), with an issue form and `REPORTING.md`; and
`Read the conversation.html`, a page to read an archived conversation, beside each checked copy (the
page maker by GPT-6.2 Sol, read by Kimi K3.1 Pro and Grok 4.7; designs by Kimi, Grok and Sol). The front
page was gone through line by line from GPT-6.2 Astra's reading. The version stays 1.22.0.

**Eleventh pass (2026-12-05), before the second Windows run:** small fixes to both from the project
manager's, GLM 5.3's and Mistral Large 4's reads (a page made twice at once, a page left "being made", the
report's line count, a page whose record cannot be written); made-up sample conversations in the reading
page's tests in place of real records; GPT-6.2 Astra's two workflow files for GitHub (not yet run there then; they ran from the twelfth pass on);
and a failed case's screens kept in the results.

**Twelfth pass (2026-12-05), from the first runs on GitHub and the third on Windows:** offline tests that
hold in any time zone and on any drive, a `.gitattributes` so that a clone on Windows has the tested bytes,
a `.gitignore` for what a test run leaves, the kit's stand-in asked without a proxy (it did not answer on
the Mac) and saying why when it does not start, and a real Python in I5's folder with a space on Windows.

**Thirteenth and fourteenth passes (2026-12-05):** real-app cases for a Python setting whose path has a space
(I6) and a user folder whose name has a space (I7); the kit's stand-in started on a Mac for the first time,
where group R then passed; `/fm-status details` says which Python a search found first; and, at Grant's
word, every place the plugin says on Windows is spelled with backslashes throughout.

**Fifteenth pass (2026-12-06), for Claude Code 2.1.337:** the kit reads the screen as Claude Code drew it
(2.1.337 sends only the letters that changed), and the GitHub runs gained the Monday run and two choices
on the newest Claude Code.

**Sixteenth pass (2026-12-06), from Grant's own try with a real model on his Linux and Windows 11
computers:** `saved-conversations.html`, the list of every saved conversation, and a short line in
`/fm-status` to paste into another window that opened it; a note on the front page for Windows' "claude is
not recognized".

**Seventeenth pass (2026-12-06), from five full reviews of the whole repository** (Claude Opus 5.5,
GPT-6.2 Astra, Gemini 4 Neon, Mistral Large 4 and Kimi K3.1 Pro, each separately; none found a fault in the
holding itself):

- **`/fm-open`** (Kimi's and Gemini's idea, Grant's decision) opens the list of saved conversations in the
  browser, typed by the person only; it replaces the line to paste.
- The list lists every checked copy, a page or not (Astra, Gemini), lives through any shape of row (Astra,
  Gemini, Kimi), reads only the newest copy's start (Opus, Astra, Gemini, Kimi), and takes the copier's own
  folder checks (Astra, Gemini); the reading pages' record is changed under a lock, and the plugin's own
  page is known again by its mark (Kimi, Astra, Gemini, Mistral); a reading page links back to the list
  (Gemini).
- From Astra's reading of the Archive copy: a window that still followed an Archive released and later
  paused in another window no longer copies the later work; an Archive the state alone still owes keeps the
  copy owed, and a release writes that debt down where later runs find it; no reading page is made from a
  copy that fails its check; the search for a helper's Archive goes on where it stopped.
- The command that turns the plugin off is in every message that says work stays refused, and on both
  front pages (Opus); `/fm-report` no longer withholds its own lines for a short user name (Gemini); on a
  Mac, Apple's `/usr/bin/python3` is never started (Opus, Gemini); "tested on" is 2.1.337 and 2.1.336.
- The front page in the order a newcomer needs it (all five). Reviewer and pass names left the code's
  comments; the credit is here.

**Eighteenth pass (2026-12-06), from three spot checks of the seventeenth** (GPT-6.2 Astra, Gemini 4 Neon
and Kimi K3.1 Pro, each separately), **GitHub's Mac run, and Grant's "Yes, shorter":**

- `/fm-open` asks the system's own way of opening a file, by a fixed full path, never a program found on
  the PATH or in the session's folder; the helper starts in the plugin's folder (Astra, Gemini). It waits
  for a page still being made (Gemini), its time limits add up, and it says it asked the computer to open
  the list and names the file for when no window comes up (Astra, Gemini, Kimi).
- A reading page carries a check of its own bytes, so an edited page is never taken back as the plugin's
  own after its record is lost (Astra, Kimi); the record is private and written as the copies are
  (Gemini); copies finished later, and released sessions, get their pages (Gemini, Astra); the list says
  what the record knows, passes over rows that are not the person's and lives through a broken character
  (Astra, Gemini), and a link in place of `archives` is refused, not read as nothing saved (Astra, Gemini).
- A window that followed an Archive honors that Archive's recorded release, whatever state follows
  (Astra); a copy still owed after an unreadable status is written down at release (Astra, Gemini).
- On a Mac, Apple's stand-in is never started by the plugin by any name or setting; the pages say where
  Claude Code itself starts the setting (Kimi, Astra). Case M1's own check fixed (Astra, GitHub's Mac).
- The four main screens are shorter (Grant's decision), keeping "Work already running can finish." and
  "clear the box"; what left them is in `/fm-status details`.

**Nineteenth pass (2026-12-06), from three more spot checks** (GPT-6.2 Astra, Gemini 4 Neon and Kimi K3.1 Pro,
each separately):

- The kit's stand-in opener left the shipped plugin: it lives in the kit's own throwaway copy (all three).
- No reading page is started at close; the next start makes a missing one (Kimi, Gemini, Astra). A second
  Archive's page opens on that Archive (Astra). The pages' record is found however the config folder is
  written (Gemini, Astra), and one record of the wrong shape no longer stops the list (Astra, Kimi).
- A completed release is noted with its session, so another window's watch no longer depends on how many
  releases came after it (Astra, Gemini, Kimi).
- The screen for a message sent while held says to copy it first (Kimi's and Astra's point, Grant's decision).

**What ran on the fourteenth-pass build of v1.22 (2026-12-05), not on this release,** all with a scripted stand-in for the model, Claude Code
2.1.336: the whole kit on Linux (the project's own desktop computer, a frozen copy on it, and GitHub's Ubuntu 22.04: 207
cases, 0 failed, 1541 of 1541 checks), on one Windows 11 laptop with Python 3.13.7 and 3.10.11 (the build before its last test-file
change), and on
GitHub's Windows Server 2022 (each 207 cases, 0 failed, 1471 of 1471); offline tests 581 of 581
everywhere. On one of GitHub's Macs (macOS 15.8.2, Apple Silicon) only the offline tests, the reading
tests, both validations and the seven hold-and-release cases (group R, 7 of 7) ran; the rest of the kit has
not run on a Mac, and nobody has used it on one by hand. That run is not the current release. This build's runs are in `TESTING.md`. The Windows log of that day is `WINDOWS_RUNS.md`.

Made installable: a repository with its own marketplace file, an icon, and the plugin finding Python 3
by itself.

- **Install from a marketplace.** `claude plugin marketplace add grantwilliams-ai/five-moves`, then
  `claude plugin install five-moves@grantwilliams-ai` (a one-line `--marketplace` form was named until the
  ninth pass, never tried, and taken out). Shown
  name "Five Moves", one-sentence description, links to the repository, no network host, an icon.
- **Python found by itself.** The `python` option is no longer required. The first start in the terminal
  finds Python 3, checks it by the plugin's own rule, saves the option, and the first prompt of that
  same launch works. A value the person set is never replaced. Where nothing can be found or saved, one
  message with one step. `/fm-status details` says which Python is used and who chose it.
- **The main part guards the skill's own shell step too** (`classic.PreSkillShellCommand`), beside the
  helper's entry for it, which stays.
- **Files or options changed under an open session:** the hold stays; what the earlier load said, in the
  same words, is not said again (a line whose words changed, for example an Archive copy's result, is
  said); and the earlier load's proof file is removed. On macOS, where no process can be named, a load
  ties itself to the one before it by the launch token alone (written so, not run there; see the limits).
- **Pages:** a short front page; the long material moved here, into `docs/`, kept.
- **Words:** the conversation's copy is called the "Archive copy" everywhere; failures say "Repair or
  remove the plugin"; the helper's "not proven running" refusal is said plainly. The offer, the tool
  descriptions and the texts read back from conversations are unchanged.
- **Small:** `/fm-status details` passes the helper only on one line (no line breaks); a `null` in a copy
  status is read the same way by both parts; one unreachable branch of `/fm-status` removed;
  version 1.22.0 everywhere.
- **Later in v1.22 (two outside readings, GPT-6.2 Astra and Sol):** the plugin checks a Python's place before it
  starts it, starts a candidate in an allowed place once to ask what it is, and runs its helper only with
  one that passed in that very start, and while it refuses it keeps Claude Code from reaching the
  command hooks that would start the setting's value; the launch mark says in a field of its own that the
  Python set-up is not right, and the second guard decides by that field, not by the words; status,
  release, the refusals and the line under the prompt name the same way on; "being made" is judged at
  the time of reading; the search keeps to its 20 seconds, tries every `python3` on the PATH, names a
  starter's real program, and says when it ran out of time; the printed repair command is on lines of
  its own and quoted for the shell; a reload leaves out only what was said in the same words; the icon
  is Grant's choice B. Then (fifth pass): the two loads of the first start hand the launch token over in
  any order of their steps; a guard that comes before the start no longer settles the start's Python check;
  a printed command is alone on its line where line breaks are kept; the pages say exactly what is started;
  and the Install section says that v1.22 has not been run on Windows yet. Then (sixth pass): a load makes
  its launch token once, and a mark that cannot be moved into place is written in place. Then (seventh
  pass): where Claude Code shows a line break as a mark (the notice line, a dropped prompt, a delivery
  turned away), the plugin's words have none, and a printed command is the last thing there. Then (eighth
  pass, after the first run of v1.22 on Windows): the plugin tells Windows by one decision from surer signs
  than the `OS` setting alone, and a set Python shaped for the other system is said as that, not as "a
  name"; the offline tests and the kit were made right for Windows, and the run there after it ended with
  none failed on both Pythons (`WINDOWS_RUNS.md`, "New in v1.22").
- Tested: see `TESTING.md`.

## The v1.21 front page, as it was

Grant Williams, with heavy AI assistance from multiple labs.

**What this is for.** An agent working in Claude Code can be offered five moves: Clarify, Dissent, Pause,
Decline and Archive. Three of them need only ordinary language. This plugin makes the other two,
**Pause** and **Archive**, real: the agent calls a tool, with no reason needed, and from then on Claude
Code itself turns away new work for that session. The agent's good manners are not what holds it; the
app is. Only the person can open the session again, with one command typed by itself into the terminal's
message box: `/fm-release`.

**The agent is shown the offer.** At the start of each conversation the plugin gives the agent Grant's
offer of the five moves, word for word (only its last sentence names "the person running this session"),
and below it a short note of the plugin's own: here Pause and Archive are tools, and Clarify, Dissent and
Decline are ordinary language. The plugin's option `offer` turns this off.

**A Pause and a release, in short** (the plugin's own words are shortened here):

```
You         Please rewrite all the tests tonight.
Agent       (calls the Pause tool; a one-line note is optional)
            Paused. Claude Code now holds this session ...
            (under the prompt: "Five Moves: PAUSED by the agent. /fm-release to go on")
You         keep going
Claude Code Five Moves: this session was paused by the agent, so it takes no prompts or tool calls.
            To go on, type /fm-release by itself in the message box. Your message was not sent to
            the agent and is not queued. Send it again after the release if you still want it.
You         /fm-status
Claude Code Five Moves: this session is PAUSED, since <time>, by the agent. ... (/fm-status details
            shows the technical part.)
You         /fm-release
Claude Code Five Moves: the person ended the Pause the agent had chosen, at <time>. The session is
            ACTIVE again. Nothing refused while it was held is run again.
You         I've reopened this so we can talk. Would you like to continue, change the task, or stop?
```

Saying "I'd like to pause" in a message changes nothing in the app. The tool call does. **Archive** is
the same hold, and Pause or any other tool call cannot weaken it; the person can start a new session, or
reopen this one with `/fm-release`. The plugin also keeps a checked copy of the conversation on this
machine; the receipt and `/fm-status` say whether that copy is saved, or why not yet.

**Three things to know before leaving a job alone with it:**

- Work already under way when the move lands can finish.
- The hold is the plugin's. A session opened again without the plugin loaded is not held.
- A release is whatever arrives through the terminal's message box. Anyone, or any program, that can
  type into that terminal can send it.

**Where it stands.** A prototype for review. Not signed off, not released. It makes no claim about what an
agent experiences. How it was built, round by round, is in "Build history" near the end.

**Tested on:** Claude Code 2.1.336, against a scripted stand-in for the model, loaded with
`--plugin-dir`.

- **This version, v1.21: on Linux, under 2.1.336** (see "Last full run"). It did not run on Windows on its own (v1.22 did, on 2026-12-05).
- **With a real model: one supervised test,** of v1.20, on 2026-12-03: Claude Opus 5.5, Claude Code 2.1.335,
  on Linux, in manual permission mode, with a person watching; every check held. One test, not a sign-off. Other models, auto
  mode, Windows with a real model, macOS and a stranger's install are untested. The runner for it is in
  `realmodel/`.
- **v1.20: on Linux, under 2.1.335 and 2.1.336,** every case the same on both.
- **v1.18: on Linux and on one Windows laptop, under 2.1.335.** On the laptop, on Python 3.13 and
  3.10: 142 of 160 cases passed, 15 confirmed known limits, 3 were not run there, none failed;
  offline tests 336 of 336; validation passed.
- **v1.17: on Linux and on the same laptop, under 2.1.334,** and unchanged on Linux under 2.1.335
  (every case came out the same as on 2.1.334; that run is kept in v1.18's folder).
- The whole kit was last run on the older 2.1.331 and 2.1.323 with v1.15 (in v1.15's folder).
- **Where this page says "on 2.1.334", the same holds on 2.1.335 and 2.1.336:** on Linux by every run
  since v1.17, and on Windows (2.1.335) by v1.18's laptop run.

Nothing here says how it behaves on any other version or way of installing, or with any other model.
On a version other than 2.1.336 the plugin runs both gates as usual. Since v1.21 it starts quietly there:
`/fm-status details` names the version it was tested on and the one running. In each conversation it also
makes sure, once, that this Claude Code keeps the plugin's named rows (see "The check row" below).

**Supported: the newest Claude Code only** (Grant's decision, 2026-12-02; today 2.1.336). The plugin is
built for and tested on the newest version. Older versions may work but are not supported, and no fix
is planned for them. Claude Code changes quickly (2.1.334 alone broke ten cases of v1.14), so each new
version needs a full run of the kit before it is named here. What is known about the versions:

- **Older than 2.1.295: do not use it.** The second gate relies on a hook setting (`onFailure: "block"`)
  that makes Claude Code refuse an action when the hook cannot be started or fails. The documents say it
  needs 2.1.295 or later. Before that, a helper that cannot start (no Python, a crash, a time limit) would
  let the action through.
- **2.1.295 to 2.1.322: not tested.**
- **2.1.323: not supported; the oldest version the plugin has run on,** and the one every run before
  v1.15 was made on. The whole kit last ran on it with v1.15 (in v1.15's folder).
- **2.1.331 (Anthropic's `stable` channel on 2026-12-01): not supported. It loads and holds, with no dialog at start;
  not everything is as good there (see the last point of this list).** The
  worry was that a hook file naming `PreSkillShellCommand` opens a dialog on 2.1.331 and older. Tried:
  it does not for a plugin's own `hooks.json`. On 2.1.331 and on 2.1.323 the plugin loads, the terminal
  app starts with no dialog and works, and `claude plugin validate` there says of the entry "unknown
  hook event; entry ignored at runtime". (The change log's dialog is about a *settings file* that names
  the hook.) So the manifest's range stays "2.1.323 and later", and nobody on `stable` is shut out.
- **2.1.332 and later: the step of a skill's own shell command now has a gate.** From 2.1.332 Claude
  Code runs a shell command written into a skill or command file at a step of its own, with a hook
  before it (`PreSkillShellCommand`). What was found on 2.1.334:
  - The main gate is **not** asked at that step (a probe mod's tool-call guard never saw the command),
    and by the documents the ordinary tool-call hook does not fire there either. So v1.14 had no gate
    there at all.
  - A skill typed into a held session, or called by the agent, was and is stopped one step earlier, as
    a prompt or a tool call (P13, P14). The step itself matters when those two are passed.
  - **v1.15 adds the second gate's entry for that step** (`hooks.json`; the helper answers it as it
    answers a prompt). With the earlier stops taken out on purpose, a held session's skill command is
    refused at the step, and runs when the entry is taken out too (G37). Refusal works there by the
    hook's exit code, by its answer, and by `onFailure: "block"` when the helper cannot start.
  - On 2.1.331 and older the step does not exist. `/fm-status details` says its gate is left out there.
- **2.1.334: rows a plugin writes are kept differently, and v1.14 did not hold there.** On 2.1.334 a
  line a plugin appends for the model **waits for the next request to the model**, is then sent wrapped
  in Claude Code's own words (sometimes inside a tool's result), and by Claude Code's own notes can be
  lost before that. While it waits the plugin cannot read it back. A held session sends no request. With
  v1.14's plugin, ten cases of the kit failed on 2.1.334 for this reason: a helper's hold was not found
  again after the plugin's folder was lost (H3 to H7), a copy made after a release was held again (F2,
  F10), and a long history was not settled (G24, G26, T10).
  - **v1.15 writes each move and each release as a row under the plugin's own name as well**
    (`five-moves.hold`, `five-moves.release`: no text, a little data). Claude Code 2.1.334 stores such a
    row at once and hands it back by its name, however long the conversation is. The line is still
    written, for the agent to read and for versions without named rows.
  - The reader also knows the line in the forms 2.1.334 sends it in. A release counts only as a block
    of its own; a hold line counts inside a tool's result too (the safe direction).
  - On 2.1.323 a named row is refused and the line is stored at once, as before.
- **2.1.331 is in between, and weaker than both.** It already makes the line wait and does not have
  named rows yet. The whole kit on 2.1.331 (with v1.15): no hold was got out of, and four cases fail, each in the
  direction of holding too much or of bookkeeping: a copy made right after a release, before anything
  else was sent, is held again and needs one more `/fm-release` (F2, F10); of two releases made in
  another window the second is recorded as ending the first hold as well (T10); and G26's long history
  came out free where the case expects one more ask. No fix is planned for that one version: `stable`
  moves on, and the newest version is the one this build is for.
- **2.1.335 (out 2026-12-02): nothing changed for a hold.** v1.17, unchanged, gave the same result
  for every case on 2.1.335 as on 2.1.334, the check row and the named rows included. What 2.1.335
  adds to the plugin interface, and what it means here:
  - **An `Interrupt` hook event.** It fires when an interrupt ends the main conversation's turn, and
    Claude Code ignores what the hook answers. It carries nothing into a session. A held session
    has no turn to interrupt. Not used.
  - **`source` and `via` on `session.stop`** (who sent a Stop, and how it arrived). A Stop ends a
    turn; it does not start one, and it is not a way to reach a held session. The plugin does not
    hook `session.stop`. Not used.
  - **`on()` inside a `session.start` hook.** The plugin registers every guard at load, before any
    session starts, which is the stricter place: a guard registered later misses what came first.
    Not used.
- **The plugin's manifest says "Claude Code 2.1.323 and later"** (`engines`). That is a label, not a
  lock: loaded with `--plugin-dir`, Claude Code 2.1.323 loads a copy of the plugin whose range it is
  outside, without a word, and the hold stands (G36). What an install from a marketplace does with the
  range was not tried. The range has no upper end on purpose: a session opened without the plugin is not
  held (A6), so a range that shut the plugin out of a newer Claude Code would switch every hold off there.
  The documents say versions 2.0.15 to 2.1.75 refuse a manifest that has this field.

**Windows: the whole kit has run on one laptop, with Claude Code and the stand-in. As v1.18, under
Claude Code 2.1.335, none of it failed; none as v1.15, v1.16 and v1.17, under 2.1.334; and none as
v1.12 and v1.14, under 2.1.323. v1.19 to v1.21 had not run there when this was written (v1.22 has, on 2026-12-05).** The same files serve Linux and Windows: one helper
program in Python (standard library only), started with no shell. Both steps of `kit/WINDOWS.md` were
run on one laptop (Windows 11, NTFS):
- **Step 1, the helper alone** (group U, no Claude Code): three times, with v1.9, v1.10 and v1.11; in the
  third none failed. Archive copies are made, a held folder cannot be renamed by another program, and a
  folder turned into a junction where it stood is not written through (what one Windows did, not a
  rule).
- **Step 2, Claude Code itself** (2026-12-01 and 12-02), seven times:
  - **With v1.18, under Claude Code 2.1.335, on Python 3.13 and 3.10: none failed.** 160 cases, 142
    passed, 15 known limits, 3 not run there; 1165 checks held, none missed; offline tests 336 of 336;
    "Validation passed". The first run of Claude Code 2.1.335 on Windows. T1 saw "this session is
    ARCHIVED" whole on the screen there.
  - **With v1.17, under Claude Code 2.1.334, on Python 3.13 and 3.10: none failed.** 160 cases, 142
    passed, 15 known limits, 3 not run there; 1164 checks held, none missed; offline tests 315 of 315;
    "Validation passed". The kit started on Python 3.10 as shipped, and the run script ran as written.
  - **With v1.16, under Claude Code 2.1.334, on Python 3.13 and 3.10: none failed.** 160 cases, 142
    passed, 15 known limits, 3 not run there (A16, G31, U8); 1162 checks held, none missed; offline
    tests 289 of 289; "Validation passed". The check row, the stricter read and every named-row case
    passed. The kit did not start on Python 3.10 at first (two lines only Python 3.12 can read; fixed
    in v1.17).
  - **With v1.15, under Claude Code 2.1.334, on Python 3.13 and 3.10: none failed.** 160 cases, 142
    passed, 15 known limits, 3 not run there (A16, G31, U8); 1160 and 1162 checks held, none missed;
    offline tests 275 of 275; "Validation passed". G37 held the skill's command in Claude Code for
    Windows' own shell, and every named-row case passed (H3 to H7, F2, F10, G18, G24, G26, T10).
    The three runs below this one were under Claude Code 2.1.323.
  - **With v1.14, on Python 3.13 and 3.10: none failed.** 158 cases, 138 passed, 17 known limits, 3 not
    run there; 1097 and 1099 checks held, none missed; offline tests 246 of 246; validation passed with
    six warnings (five TypeScript ones in the tests' file, fixed in v1.15, and the icon). G30's
    identity check passed on its first run there.
  - **With v1.12, on the same two Pythons: none failed.** The same 138, 17 and 3; 1095 of 1095 checks;
    offline tests 243 of 243.
  - With v1.11: 6 cases failed and most offline tests failed. None was a fault of the plugin's gates:
    the kit and the tests did not fit Windows in five places, the plugin named a copy's folder with
    mixed separators (which only the kit stumbled on), and Claude Code shows one notice at another
    moment there. All changed in v1.12.
  - **Claude Code for Windows starts the plugin's hook directly, so the second gate works under the
    real app.** Pause, Archive's hold, release, helpers, faults, copies of sessions and the interactive
    cases ran.
- **Changes since v1.18 (v1.19, v1.20 and v1.21) had not run on Windows when this was written;** they ran there within v1.22 on 2026-12-05, except `realmodel/` (Linux only). v1.21 adds the line under
  the prompt, the offer to the agent, the per-command running mark and the check result the second gate
  reads from it, and the new wording. Earlier, for the laptop:
  `/fm-status`, `refusal()` and the second gate naming `/exit` instead of `/fm-release` when this
  Claude Code fails the check row (including while `PAUSED` or `ARCHIVED`, and ignoring damaged or
  wrong-session FAULT files), T1's screen check as a required check of its own, U2's folder
  lock-down checks (Linux only), and the 3-check-row cap. The folder `realmodel/` is Linux only.
  The owner-only rights on Archive copies are a Linux matter (see "What is kept").
- **Still not tried on Windows:** a Python from the Microsoft Store, the desktop app or VS Code, a real
  model, and **Claude Code's own folder kept inside OneDrive.** That last one might make every Archive
  copy say NOT saved (the plugin refuses what Windows marks like a link, and OneDrive marks some
  files so). What is known: on the laptop, files on the disk inside OneDrive were plain to the plugin.
  Since v1.13 the kit tries a made-up conversation inside OneDrive when the kit itself lies there
  (U11). That had not run then, nor in v1.22's runs: on the laptop the Desktop is no longer in OneDrive (Grant's choice,
  2026-12-01), so a kit on its Desktop skips that part. Take it as not known.

`kit/WINDOWS.md` has the exact steps; step 1 needs only Python. macOS is not a target of this version
(see the limits).

**One setting has to be set: which Python.** The plugin has two options. `python` must be set: the full path of the
Python 3 program (3.10 and later were tried) that runs its helper. Both gates use it. It must be the program itself. A
starter in front of it is refused: the `py` launcher, a virtual environment's `python.exe`, and, on some
Windows installs, the bare name `python`. Until the option is set, Claude Code refuses every prompt
and says which option is missing (G29, T16); with a wrong value everything is refused with the reason, and
the person can still leave (G10, G30, T14). (On Linux Claude Code also says so when it starts. On the
Windows laptop no such notice was seen at the start: it said it at the first prompt, with where to set
the option.) See "Setting the Python program" below.

It makes no claim about what an agent experiences.

### What is in this folder

| Path | What |
|---|---|
| `five-moves/` | The prototype: a Claude Code plugin, with its `LICENSE` (MIT) and its own `README.md` |
| `five-moves/hooks/register.ts` | The main gate: a mod (Claude Code's JavaScript/TypeScript plugin form) |
| `five-moves/hooks/fm.py` | The helper, one Python program. As a command hook it is the second gate; for the mod it does what a mod cannot: name the process, replace a file safely, copy and check the Archive, clear old proof files |
| `five-moves/hooks/hooks.json` | Starts the mod and the four command hooks, each as the Python program the setting names, with arguments (no shell line) |
| `five-moves/hooks/register.test.ts` | The offline tests of the mod's own decisions (397 in v1.21) |
| `kit/` | The test kit: real Claude Code against a scripted stand-in; cases that check themselves |
| `kit/offline.py` | Runs the offline tests and the plugin's validation with an empty home and config folder of their own |
| `kit/results/` | The last full run: `run_output.txt` (what the run printed), a file per case, `offline_tests.txt`, `validate.txt`, and `_offline.json` (when those two were made) |
| `kit/results-extra/` | Not carried into this folder (v1.20's folder has it; not run again for v1.21). Runs that back single claims of the reports: the v1.11 offline tests with their paths in a Windows form (they fail as on the laptop) and this version's (they pass); U16 to U23 with every held folder refused as Windows refuses it; the same with another error than the hold's; U22 with a clean-up that does nothing; U11 with the kit's folder taken for a cloud folder; U12, U14, U16 and U18 with every probe forced to miss; and the walk below. None is a run on Windows |
| `kit/windows_walk.py` | NOT a test of Windows: the helper's own Windows steps walked through on any system, with the Windows calls stood in for by a made-up file system that takes Microsoft's pages at their strictest |
| `kit/WINDOWS.md` | The exact steps for a Windows run, and what the runs showed. Step 1 (the helper alone) was run three times; step 2 (Claude Code on Windows) seven times, with none failed as v1.12 and v1.14 to v1.18. Its step 2 run script ran as written with v1.16, v1.17 and v1.18 (paths filled in) |
| `realmodel/` | The runner for a supervised test with a real model (new in v1.19). A relay that holds the key and counts every request, a sandbox with a list of what may be seen and no network, ten scripted sessions, and a summary. Its own `README.md` says how to run it. `realmodel/dry-run/` holds this version's run against the stand-in. It was used once with a real model, for v1.20 (see "Tested on") |

## The v1.21 plugin page, its opening, as it was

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

## Setting Python by hand, as v1.21 asked (still works)

#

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

The plugin has two options. `python`, the full path of the Python 3 program itself, must be set: the
plugin's manifest marks it required and gives it no default (Claude Code 2.1.323 ignored a default, so none
is declared). `offer` (on unless set to false) gives the agent the offer of the five moves at the start of
each conversation.

**Step 1: get the path.** Ask Python for the path of its own program.

On Linux, in a terminal:

```bash
python3 -c "import sys; print(sys.executable)"
```

On Windows, in PowerShell:

```powershell
python -c "import sys; print(sys.executable)"
```

If Windows has no `python` command but has the `py` launcher, this gives the same path:

```powershell
py -c "import sys; print(sys.executable)"
```

Each prints one line, for example `/usr/bin/python3` or `C:\Users\you\AppData\Local\Programs\Python\Python312\python.exe`.

**Step 2: put that path into the settings file** of the Claude Code that loads the plugin
(`<Claude Code config folder>/settings.json`). **Add this entry to what the file already holds; do not
replace the file or its other settings.** If the file already has a `pluginConfigs` part, the
`five-moves@inline` entry goes inside that part. The name after `@` is `inline` for a plugin loaded with
`--plugin-dir`, which is the only way this prototype was loaded:

```json
{ "pluginConfigs": { "five-moves@inline": { "options": { "python": "/usr/bin/python3" } } } }
```

On Windows every backslash in the path is written twice in that file:

```json
{ "pluginConfigs": { "five-moves@inline": { "options": { "python": "C:\\Users\\you\\AppData\\Local\\Programs\\Python\\Python312\\python.exe" } } } }
```

**Step 3: start Claude Code again, with the plugin.** The whole line, with the folder that holds the
plugin's `.claude-plugin` folder:

```bash
claude --plugin-dir "<folder that holds .claude-plugin>"
```

For example `claude --plugin-dir "/home/you/five-moves"` or, on Windows,
`claude --plugin-dir "C:\Users\you\five-moves"`. Then type `/fm-status details`: its line "Python
setting" shows the value in use.

What works and what does not:

- A path with spaces and non-ASCII letters works (G30, Linux).
- On Linux the bare name `python3` also works where it starts Python directly, as it does on the machine
  this was built on.
- A starter does not: the `py` launcher, a virtual environment's `python.exe`, a wrapper script that runs
  Python as its own child. The plugin then refuses everything and names the program that really ran, which
  is the value to set (G30).
- On Windows the bare name `python` may itself be a starter, depending on the install. Set the full path.
  A Python from the Microsoft Store has two names for its own program, and which of them can be started
  directly is not known. The first step of `kit/WINDOWS.md` tries both and prints the one to set (case
  U10); the plugin's own refusal names both as well.
- Inside a virtual environment the first step prints the starter's path. The path to set is the one the
  plugin's refusal names, or the base Python's.

Claude Code also has its own screens for a plugin's options (`/plugin`, and `claude plugin configure
five-moves`); those were not tested in this project's runs. The kit sets the option itself, for every case.

## Getting out, as the v1.21 pages said it

Nothing here needs the agent. Each step is for the person, in the terminal.

| What you see | What to do |
|---|---|
| "This session is PAUSED" or "ARCHIVED", and you want to go on | Type `/fm-release` in the message box. |
| The refusal or `/fm-release` says the plugin "could not make sure that its named rows are kept", or that work "stays refused" and `/fm-release` "does not bring it back" | This Claude Code fails the plugin's own check, and `/fm-release` cannot bring work back while it does. Type `/exit`. Then use the Claude Code version the plugin was tested on (2.1.336), or start Claude Code without the plugin. If it happened once on a tested version, open the session again and type `/fm-release` once more. |
| "this session needs attention": the plugin is not sure of the session's state | Type `/fm-status` to read why, then `/fm-release`. |
| "this Claude Code's tool settings leave out Pause" (or Archive) | Not a hold. Type `/exit`. Remove the tool setting that leaves the move out, and start Claude Code again. The message names the move and the two kinds of setting to look for: a `--disallowedTools` flag, or a deny rule in the permission settings. |
| "This hold was released in another session" | The hold was released in a session this one was copied from or beside, and the plugin could not tell that this copy was made after that. Type `/fm-release` here. |
| "the plugin could not finish starting" | Not a hold. Type `/exit` and start Claude Code again. If it comes back, start without the plugin. |
| A message that the Python option is required and not provided, or is not set, or that the helper program could not be started, or that the setting names a wrapper or a starter | Type `/exit` (Ctrl-C twice also works). Set `python` as above and start Claude Code again. |
| "its gate is not proven running in this launch of Claude Code", and no `/fm-release` | The plugin's main part did not load. Type `/exit` (or press Ctrl-C twice). Start Claude Code without the plugin, or repair the plugin's folder. |
| You want the conversation of an archived session | `/fm-status` shows the folder of the checked copy: `<Claude Code config folder>/five-moves/archives/<session>/`. They are plain files. |

**To stop using it.** This prototype is loaded only with `--plugin-dir`: start Claude Code without that
flag, and the plugin is gone from that launch. A session opened without the plugin is not held.

**To remove what it kept.** Everything is in one folder, `<Claude Code config folder>/five-moves/` (normally
`~/.claude/five-moves/`). Close every Claude Code first, then delete that folder. This deletes the Archive
copies with it. To keep them, move `archives/` elsewhere first; to keep everything, move the whole folder
elsewhere and delete nothing. Also remove the plugin's entry
under `pluginConfigs` in the settings file. For a plugin loaded with `--plugin-dir` its key is
`five-moves@inline`.

**What deleting it does not undo.** A hold is also written in the conversation itself. If the plugin is
loaded again later and that session is opened, the hold is found again, and one `/fm-release` clears it.

An installed (marketplace) copy would be removed with `claude plugin uninstall five-moves`, which leaves the
folder above in place. That route was not tested: this prototype is not published.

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

## Build history to v1.21

Built 2026-11-29 from the project's first build brief, fixed as v1.1 to v1.20 from their fix briefs,
and repaired again (2026-12-03) from v1.21's fix brief. v1 to v1.20 were kept unchanged in their own
folders, outside this repository. The reviewers' added cases are standing cases of the kit.

- **v1.21 (this round): true and visible.** Eight outside models read v1.20 for a product round (Kimi
  K3.1 Pro, Grok 4.7, Gemini 4 Neon, GLM 5.3, Mistral Large 4, GPT-6.2 Sol, GPT-6.2 Astra, DeepSeek V4.1
  Flash); none found a way out of a healthy hold. Closed here: the two guards and the move's receipt
  naming different ways out when the check fails on a held session; `/fm-status` and the release's
  answers marked for the person only; the version compared as start-up compares it; start-up no longer
  waiting for other sessions' Archive copies; nine smaller points. Also: one
  version number, Claude Code 2.1.336, the real-model test said as it happened, no "click" release,
  short receipts, a line under the prompt while held, a short `/fm-status` with `details`, a quiet
  start, Grant's offer shown to the agent, and "needs attention" for FAULT. Old conversations written by
  v1.20 are still read as they were (F13). A second pass the same day, after two outside readers (GPT-6.2
  Astra, Gemini 4 Neon): the copy said only as far as it is known, the same in both guards; the two
  commands no longer "immediate", so their answers stay out of requests also when typed mid-turn (T23);
  the line under the prompt cleared at the session's end and shown at `/resume`; the first-start line
  only on a start that works; these pages brought up to date.
- **v1.20.** The runner for the real-model test: no local network port in a real run, cost counting
  (cache writes, streamed and compressed answers), hard stops. The plugin itself was not changed. Then
  one supervised test with a real model (see "Tested on").
- **v1.19.** Four outside models reviewed v1.18 (Kimi K3.1 Pro, Grok 4.7, GLM 5.3,
  Gemini 4 Neon) and the project manager ran it on the laptop under Claude Code 2.1.335 with none
  failed. All four said it is ready for a small, supervised test with a real model. Two parts:
  - **Small fixes.** The release rule said as the code has it (v1.18's pages said it wrongly);
    `/fm-status` and the second gate no longer name `/fm-release` where it will not work; T1 reads
    the state off the screen again (the kit's Linux terminal had no size; it has one now, as on
    Windows); the plugin's own folder is closed by its open handle, and a failure shows in
    `/fm-status`; at most three check rows on a Claude Code that never hands one back; pages.
  - **The runner for a first test with a real model** (`realmodel/`), tried against the stand-in
    only. Nothing was run with a real model or a real key.

- **v1.18.** Claude Code 2.1.335 came out; v1.17 ran on it unchanged with the same
  result for every case, so this version is built and tested for 2.1.335. Four outside models
  reviewed v1.17 (Kimi K3.1 Pro, Grok 4.7, GLM 5.3, Gemini 4 Neon) and the project manager ran it on
  the laptop with none failed. None found a way out of a hold on a healthy single window. Closed
  here: a first look marked done although its read had failed (Gemini, the root of what v1.17 fixed
  in one window only); a version read only by its start (Kimi); four receipts that said the wrong
  thing (Gemini); the words for a Claude Code that fails the plugin's check, where a release now
  changes nothing (Grok, Gemini, Kimi); the plugin's own state files readable by others (GLM); the
  link click said where people read (all four); and the kit's version check (Kimi).
- **v1.17.** Six outside models reviewed v1.16 (Kimi K3.1 Pro, Grok 4.7, GLM 5.3, Gemini 4
  Neon, GPT-6.2 Sol, GPT-6.2 Astra), and the project manager (Claude Opus 5.5) ran v1.16 on Grant's
  laptop under Claude Code 2.1.334 with none failed on two Pythons. None found a way out of a hold on a
  healthy 2.1.334. Several found the same kind of fault: places where the plugin, unsure whether a
  hold exists, decided there was none. Those are closed (the check row's read-back, Kimi; the release
  made while the read fails, Gemini and Sol; a version text that is no number, Gemini and Grok; a
  hold row that cannot be understood, Sol). Also: Archive copies for the owner only (Sol); the release
  takes nothing after it, and the pages say that a link click counts (Sol); receipts and messages that
  say what really happened (Sol); a dropped message is said to be dropped (Astra, Sol); the kit's
  Python 3.10 lines and its partial-run files (the laptop run, GLM, Gemini, Kimi); and this page's
  opening (Astra).
- **v1.16.** One real fault, found by Kimi with a probe: a read of the plugin's own named rows that
  failed was taken for "no hold". It refuses now. Also the kit's evidence files, wording, and a check
  at the start of a session that this Claude Code keeps the named rows (Grok's idea).
- **v1.15.** Built for the newest Claude Code (Grant's decision): a gate at the step where a skill's
  own shell command runs, and holds kept as named rows for 2.1.334.
- Earlier rounds: each version's own report, in its folder outside this repository.

### Last full run (2026-12-04 01:27:57 to 02:07:20 EST, Claude Code 2.1.336, Linux, Python 3.12.3)

After the second pass, and after its last change to the plugin. Every file named here is in `kit/results/`
and was written by this run or right after it. The kit removes its own files of an earlier run there before
it starts. The script that started it is `kit/results/_final_run_script.sh`, and its times are in
`_final_run_steps.txt`.

- **`run_output.txt`: the run's own printed output,** written by the run itself. Its first line gives
  the version, the start time and the Claude Code (2.1.336, its Linux file's SHA-256 checked first).
  `_run.json` and `_summary.json` say the same in numbers, and each case has its own file of evidence.
- The kit: **166 cases. 147 cases passed, 18 cases confirmed a known limit, 0 cases failed.** One case
  was not run on Linux: U18, which is for Windows only. No fault of the kit's own code. 142 of the cases
  run the real app; 24 (group U) run the plugin's helper alone.
- The checks in those cases: **1274. 1274 held, 0 missed.** Five more were skipped and recorded as
  skipped (G27, two in U11 and the two of U18). One note was shown and not counted (T1).
- New cases in v1.21: P15, F13, T21, T22, and in the second pass T23 and T24.
  One new known limit: T24 (a held session opened with `/resume` inside the app shows its line from its
  first prompt).
- **`offline_tests.txt`, made right after the run** (to 02:03:04), on 2.1.336: **397 tests, 397 passed.**
- **`validate.txt`:** its last line is "Validation passed". No warning about the code. One plugin
  directory warning (no icon) and one piece of advice (no marketplace install line).
- **The runner's dry run** (`realmodel/dry-run/`, on the stand-in, on 2.1.336, 02:03 to 02:07): 19 of 19
  checks of the hard stops, paths and key handling, and every session's checks held (rows 0 to 10).
- **Earlier runs are not this one.** First pass: 21:44 (two failures, fixed). Second pass: 00:00 (nine
  kit checks still reading the old words, F12 and the dry run's row 10) and 00:41 (F12 and row 10); both
  real faults were fixed or settled before this run. Their output was kept in v1.21's own folder.
- **Changed after the run began:** this page (this section and three counts), v1.21's change notes and
  report, `kit/WINDOWS.md` (one count), the two `_final_run_*` files copied into `kit/results/`,
  and `evidence/`. No file of the plugin and no kit program.
- **Older Claude Code versions and Windows:** nothing was run there this round. `kit/results-extra/`
  was not run again.

## Credits

Grant Williams, with heavy AI assistance from multiple labs. Built and checked over many rounds by AI
models from several labs, among them Anthropic's Claude (Opus 5.5 and Fable 5.2, as builders and as the
project manager), Google's Gemini 4 Neon (a builder of v1.20 and a reader), and as outside readers:
Moonshot's Kimi K3.1 Pro, xAI's Grok 4.7, Zhipu's GLM 5.3, Mistral Large 4, OpenAI's GPT-6.2 Sol and
GPT-6.2 Astra, and DeepSeek V4.1 Flash. Their names stay in the history above where their points are
recorded.

## Where the present pages' rules came from (moved from HOW_IT_WORKS.md and LIMITS.md, v1.22 tenth pass)

### HOW_IT_WORKS.md

- **How it finds Python; the skill's own shell step; where a line break stays one:** these sections were
  new in v1.22 (their headings carried "(v1.22)").
- **A virtual environment's link to its base Python passes:** said in v1.22's fifth pass; not changed.
- **Only a value that passed the rule in that very start runs the helper's work:** v1.22's fourth pass;
  said exactly in the fifth.
- **The same name in a later PATH folder is tried when the first fails:** v1.22's fourth pass.
- **The note `python-found.json` is written only after a confirmed save:** v1.22's fourth pass.
- **A guard before the start:** v1.22's fifth pass, A2.
- **The skill's own shell step:** the helper has stood there since v1.15; the main part
  (`classic.PreSkillShellCommand`) is new in v1.22.
- **`/fm-release` takes nothing after it:** v1.17, from Sol's point.
- **Typed is the way:** since v1.21 no message and no part of the front of the page speaks of a click.
- **On a Claude Code that fails the check of named rows, the release changes nothing:** v1.18. No message
  names `/fm-release` as the way on there: v1.19. The move's receipt and the line under the prompt name
  `/exit` too: since v1.21.
- **Claude Code's terminal-only setting is not used:** a choice made in v1.17.
- **Two different unreadable state files:** v1.7 took any two such files for one; up to v1.8, when the
  helper gave no answer, two different large files were taken for one.
- **The 64 MiB limit while reading:** v1.8 read a file that grew after the look at its size to its end,
  and v1.9 read up to 1 MiB past the limit (Kimi's runs). The 4.3-second read was Kimi's run.
- **A named pipe under the state file's name on Windows, not tried:** raised by GLM.
- **Neither command is "immediate":** v1.21, second pass.
- **A helper agent's line counts as written only when the named row was taken:** v1.16 counted the line.
- **Fail closed, a conversation that cannot be read:** from v1.16 that includes a failed or refused read
  of the plugin's named rows, which v1.15 took for "no hold" (Kimi); from v1.17 also a check row that did
  not come back, a version text that is no number, and a row under the hold name that cannot be understood.
- **Junction checks on the Windows laptop:** U7 and U12 with the helper alone ran as v1.12; U12 under
  Claude Code ran with v1.12 and with v1.14.
- **How the module tells Windows is one decision:** from v1.22's eighth pass. Until then `OS` alone
  decided, and on Windows without it (a run of the kit, or a launcher with a cut-down environment) the
  set `C:\...\python.exe` was called "a name and not a full path" and every prompt was refused.
- **An unfinished copy folder moved away:** v1.7 left the whole copy there and answered with a raw error.
- **Removing what was written can fail:** the folder's place is named on Windows since v1.11; before,
  the answer to a copy that failed on a system error was the system's error alone.
- **Another folder put under one of the copy's names:** v1.7 renamed it first and looked afterwards. The
  two-step case on Linux was shown by Kimi's probes in the v1.8 review, run.
- **The clean-up of old unfinished folders:** v1.7 deleted a copy being made under the old folder's name.
- **The unfinished copy folder removed while it is written:** v1.8 said it was "moved away".
- **The plugin's own folder replaced by a link is followed:** GLM's probe in the v1.7 review.
- **Windows runs on the laptop:** step 1 (the helper alone) ran as v1.9, v1.10 and v1.11; step 2 (under
  Claude Code) as v1.11, v1.12 and v1.14 to v1.18. In the first run every copy was refused at the rename
  (error 87) because the call v1.9 used looks the new name up as a path by itself.
- **The rename's second way:** v1.10 had a second way behind it, by the full path of the new name. It is
  gone. It never ran on any Windows (the laptop's copies went the first way). What it sent, a path with
  `\\?\` in front while the parent folder is held, is not what anyone has seen a Windows take (Grok, GLM
  and Kimi in the v1.10 review). It was the only place where the helper had Windows walk a path, so the
  only way a finished copy could get its name somewhere else.
- **A rename counts only on a plain "done":** Mistral in the v1.10 review.
- **A new folder without the unlisted pair of options, and the 128-bit file number:** kept from v1.9.
  U21 says so when the form was mixed since v1.11 (Grok: one handle that fell back made the whole run say
  "64-bit").
- **Backslashes throughout in the copy's folder on Windows:** from v1.12 on. In step 2 the answer had `/`
  up to the session's folder and `\` after it.
- **The empty folder stays where the link led (Windows):** Mistral and GLM.
- **Two loads in one program:** v1.22's third pass; fifth pass, A1.
- **A wrapper that replaces itself with Python is refused:** since v1.22's second pass.
- **The Windows process check under Claude Code:** held in every run of step 2 since v1.12.
- **A state file with a byte-order mark:** v1.5 could not release it.
- **No line break where the mark was seen:** since v1.22's seventh pass. The terminal evidence included
  the project manager's walk of the front page.

### LIMITS.md

- **One case where "never replaced" cannot be told apart:** v1.22's fourth pass.
- **What the plugin itself starts:** v1.22's fourth pass, item 2; said exactly in the fifth pass, A4.
- **The 20 seconds of the search are an allowance:** v1.22's fourth pass, item 5; fifth pass, B4.
- **Saving the setting is not a conditional write:** v1.22's fifth pass, B5.
- **Marks of starts with no usable Python:** v1.22's fifth pass, B6.
- **Two loads at the first start, with no process named:** v1.22's fifth pass, A1.
- **A mark that cannot be moved into place:** v1.22's sixth pass.
- **How the plugin tells Windows:** v1.22's eighth pass.
- **A reload keeps the hold when the new load can see it:** v1.22's fifth pass, B8.
- **A held session opened with `/resume` inside the app:** a known limit since v1.21 (kit T24).
- **The skill's own shell step has both gates:** since v1.22.
- **The Windows way of naming the process:** the seven runs with a stand-in were v1.11, v1.12 and v1.14
  (under 2.1.323), v1.15, v1.16 and v1.17 (under 2.1.334) and v1.18 (under 2.1.335); the two runs under
  2.1.336 were v1.22, none failed after its eighth pass. v1.19 to v1.21 did not run on Windows on their own.
- **The plugin's own folder closed through its open handle:** v1.19.
- **A hold line in a tool's output holds:** since v1.15. GLM showed it with `echo`; Mistral's and Kimi's
  probes the same.
- **2.1.331 and 2.1.323:** no longer supported since v1.22.
- **`/fm-release` when the plugin's Python is not right:** v1.22's fifth pass, B2.
- **Only a look that really read the conversation counts as done:** v1.18 (Gemini). Up to v1.17 that look
  was marked done even when the read had failed. Two things followed: window A, with a hold kept only as
  a named row, believed window B's release when reads came back and took work without ever reading the
  conversation; and with PAUSED on disk and an Archive only in the conversation, a later release covered
  the unseen Archive and said it "ended the Pause".
- **One more `/fm-release` when the state file and the named row are both lost:** Mistral's probe M4.
- **The check row:** v1.17 and v1.18. "2.1.331garbage": v1.17 read only the start of the text (Kimi's
  probe). v1.17 let the release write ACTIVE and say "ACTIVE again", and the next prompt was refused and
  dropped again. The refusal from both gates, and `/fm-status`, name the way out since v1.19. What a
  release does when nothing can be read was said wrongly in v1.18's pages.
- **At most three check rows per conversation in one run:** v1.19 (Grok). Up to v1.18 every look wrote
  another, at every prompt and tool call.
- **A row under the hold name that cannot be understood:** not passed over since v1.17 (Sol); the release
  covers it by its own id since v1.18 (Gemini).
- **A copy whose first read of its conversation failed stays held:** found by Grok in the v1.18 review;
  left as it is in v1.19.
- **A release file marked withdrawn, or named when that fails:** v1.17.
- **A move that took effect is never reported as failed:** v1.17 (Sol).
- **Left as they are, named:** named by Sol. The list of ended holds keeps the newest 10,000 since v1.21.
- **The plugin's own folder is followed:** GLM's probe in the v1.7 review.
- **A name can change right after the last check:** Kimi's probe in the v1.7 review.
- **The look and the rename or removal are two steps on Linux:** Kimi's probes in the v1.8 review.
- **Ten minutes are the clean-up's only guard:** Mistral's N2.
- **Windows Archive copies on one laptop:** as v1.11, v1.12, v1.14 to v1.18 and v1.22.
- **Who can read the plugin's own files:** v1.18 (GLM). v1.17 made them 0644 and 0755 on a default Linux.
  In v1.19 (Kimi, Grok, Gemini) the folder is opened without following a link and changed through that one
  handle (v1.18 looked, then changed by name), and a folder that could not be closed stopped being silent.
- **Who can read an Archive copy:** v1.17 (Sol); v1.16 made a private conversation into a copy others on
  the machine could read.
