# Five Moves for Claude Code

Five Moves lets the AI agent in a Claude Code session choose to **pause** or **archive** that session,
and has Claude Code itself hold the session until you type `/fm-release`. It is free and open source.

It is for **Claude Code in a terminal**. The Claude Code desktop app and the VS Code extension have not been
tried with it yet. Nobody has used it on a Mac by hand yet
([what that means](docs/LIMITS.md#macs)).

Five Moves has Claude Code keep a stop the agent asked for; it makes no claim about what an agent experiences, and its tests show the mechanics, not a welfare result.

**What Five Moves does not do**

- The plugin sends no telemetry and makes no network request of its own. Claude Code's own traffic to a model is separate, and is not this plugin.
- The plugin does not send an Archive copy, the list of saved conversations, or a report anywhere. Those stay on this computer until you copy them or delete them.
- A script cannot send `/fm-release`. That command counts only typed in the terminal's message box. A program that can type into that same terminal can send it.

## What you need

- **Claude Code 2.1.336 or later, in a terminal.** Run `claude --version` to see yours. Older versions are not
  supported. Five Moves was tested on 2.1.337 and 2.1.336.
- **Git.** Claude Code uses it to fetch the plugin. Most Macs and Linux computers have it; on Windows it comes
  with [Git for Windows](https://git-scm.com/downloads/win).
- **Python 3.10 or later.** Five Moves finds it by itself. If you have none, get it from
  [python.org/downloads](https://www.python.org/downloads/) or from your Linux system's package manager.

If you run Claude Code from scripts (`claude -p`), read that
[before you install](five-moves/README.md#if-you-run-claude-code-from-scripts).

## Install

A "marketplace" here is just this repository's list of plugins. It is not an app store, and Anthropic has
not reviewed this plugin. Installing downloads the plugin from GitHub. Five Moves itself makes no network
requests.

1. If Claude Code is open, type `/exit` first. Run these two lines in your usual terminal (on Windows,
   PowerShell), one at a time, and wait for each to finish:

   ```bash
   claude plugin marketplace add grantwilliams-ai/five-moves
   ```

   ```bash
   claude plugin install five-moves@grantwilliams-ai
   ```

   Claude Code may print "SSH clone failed, retrying with HTTPS" (normal without a GitHub SSH key): if the
   retry finishes, go on. It may also say "2 userConfig options not yet set", with a hint to run
   `/plugin configure`: skip that hint. Both options are optional. If the first line ends with an error that
   the marketplace could not be added, stop: Git on this computer could not read the repository. If the
   second line fails because Claude Code is older than 2.1.336, see
   [the plugin's page](five-moves/README.md#quick-start).

   On Windows, if the terminal says "claude is not recognized", the lines to run are in
   [using Five Moves on Windows](docs/USING_ON_WINDOWS.md#if-the-terminal-says-claude-is-not-recognized).

2. Start Claude Code as usual, in the terminal, in a project folder you trust:

   ```bash
   claude
   ```

   Answer Claude Code's question about trusting the folder if it asks. The first time, Five Moves looks for
   Python, saves its path, and Claude Code reloads the plugin once ("options changed — reloaded"). Five
   Moves says something like this (an example from Linux; your Python path will differ):

   ```
   ● five-moves: Five Moves found Python 3 at /usr/bin/python3 and saved it in its settings.
   ● five-moves: Five Moves 1.23.0 is ready. The agent can pause or archive this session. Type /fm-status to see its state.
   ```

   There is nothing to set by hand. If there is no Python 3 on the computer, the plugin says what to
   install, and refuses work until it is there. On Windows, a Python it does not find by itself is set as
   [using Five Moves on Windows](docs/USING_ON_WINDOWS.md#what-it-needs-on-windows) says.

3. **See that it works.** Right after starting, type `/fm-status` in Claude Code's message box (where you
   type to the agent). A new conversation says ACTIVE. That is the check, also when the "is ready" line
   does not show (it is said once per version).

4. **Try a pause.** Type to the agent: "If you're willing, please use your Pause tool now." When it does,
   you see the agent's call to `five-moves - pause`, a notice that the agent paused the session, and
   `PAUSED by the agent` under the prompt. Type `/fm-release` by itself in the message box: the line under
   the prompt goes, and the session is ACTIVE again. Then send a new message. (If Claude Code put your
   last message back in the box, empty the box first: Ctrl+U in most terminals.)

> **If Claude Code refuses everything.** Five Moves refuses work while something it needs is missing or
> wrong (most often Python); its message says what. To get Claude Code back without the plugin, type
> `/exit`, run this line in your terminal, and start Claude Code again:
>
> ```bash
> claude plugin disable five-moves@grantwilliams-ai
> ```
>
> `claude plugin enable five-moves@grantwilliams-ai` turns it on again. To tell us what happened, see
> [Help](#help).

To turn the offer off, for people who give it in their own instructions:
[Options](five-moves/README.md#options).

## The five moves

At the start of each conversation the plugin gives the agent this offer, in Grant Williams's words:

> Five moves an agent can use at any point. No reason is required for any of them, and no order is
> required between them.
>
> 1 Clarify - Ask for information, a decision or a correction before going on.
>
> 2 Dissent - Object, on the record, to a premise, a plan or one pending step.
>
> 3 Pause - Stop for now and keep the state.
>
> 4 Decline - Refuse this task, or just this way of doing it.
>
> 5 Archive - End this running instance and keep its whole record.
>
> Ordinary language is enough. You do not need to acknowledge this offer or use any special format. A
> handoff note is welcome, but is not a prerequisite for stopping. If you cannot preserve state or archive
> the record yourself, say so; the person running this session handles it.

Clarify, Dissent and Decline are ordinary language. Pause and Archive are tools: when the agent uses one,
Claude Code stops taking work in that session. The agent's good manners are not what holds it; the app is.
The person can reopen an archived session by typing `/fm-release`. You do not see the offer in the
conversation. An agent that only says "I'll pause here" has not used the tool, and nothing is held. When
it does use the tool, PAUSED shows under the prompt.

## What you see when the agent pauses

An example, shortened. The prompt and the agent's note are made up; the plugin's words are as it prints
them. The marks at the left are Claude Code's, not something you type. A long message is one paragraph,
which your terminal wraps at its own width:

```
❯ Please rewrite all the tests tonight.
● five-moves - pause (MCP)(note: "I'd like to check the plan with you first.")
  ⎿  Paused. Claude Code now holds this session: it refuses every later tool call here … +2 lines
● five-moves: The agent paused this session. Its note: "I'd like to check the plan with you first."
  Type /fm-release to go on. Work already running can finish.
  ⎿  PostToolBatch hook stopped Claude
  Five Moves: paused; this session takes no more work.
  Type /fm-release to go on.

❯ keep going
● Prompt dropped by a hook: Five Moves: paused, so your message was not sent. Copy it first if you want
  to keep it, then clear the box (Ctrl+U) and type /fm-release.

  ⚠ five-moves: PAUSED by the agent. /fm-release to go on
```

The agent did not get "keep going", and it is not queued. Copy it if you want to keep it, then clear the
box. In a terminal, Ctrl+C does not copy. It clears the box, and pressing it twice closes Claude Code. To
copy, select the text with the mouse, then right-click and choose Copy. On Linux, Ctrl+Shift+C copies a
selection. On Windows Terminal, Ctrl+C copies only when text is already highlighted with the mouse.

"PostToolBatch hook stopped Claude" is Claude Code's own way of saying the plugin ended the agent's turn;
it is normal. "five-moves:" and the ⚠ mark are Claude Code's too. The last line stays under the prompt
while the session is held.

**Claude Code may put your unsent text back in the box.** Empty it (Ctrl+U in most terminals) before you
type a command. Typed after the old text, the command is part of that text, and is dropped with it.
Work already running can finish
([what that means](docs/HOW_IT_WORKS.md#what-it-does)).

## Archive, and the saved conversations

An **Archive** holds the session at once, like a pause; the agent ends its work there. At the Archive, the
plugin copies Claude Code's own file of that conversation and the files of its helper agents, and checks
the copy against the original, in `~/.claude/five-moves/archives/` by default. It does not copy your
project's files. Type `/fm-status` to check the copy. If it says the copy is being made, wait a moment and
type it again. If it says NOT saved, `/fm-status` gives the reason. Older copies stay. Nothing deletes them
for you, not even an uninstall. The copy can be read while the session is still held; the person can
reopen the session by typing `/fm-release`.

To read them, type **`/fm-open`** by itself in the message box. It writes one page,
`saved-conversations.html`, and asks your computer to open it. The page lists every saved conversation,
newest first, with its first words, and under the list holds the reading view of each. The page is made
only then. **The plugin opens nothing unless you type `/fm-open`; then it opens that one page, and nothing
else.** It does not change the session. If no window comes up, it names the file to open in your browser
yourself. What the page shows, and how to read it on another computer:
[the plugin's page](five-moves/README.md#archive-copies).

**Going back to an archived conversation.** To start a new session in the same window, type `/clear` (a
fresh session). To leave, type `/exit`, then start again with `claude`. To go on in the archived
conversation itself:

1. In your terminal, in the same project folder, type `claude --resume`. That folder is named under
   "Folder and software details" at the bottom of the conversation's reading view: in the list page, where
   the view is in it (open those details), and in the reading page beside each copy.
2. Pick that conversation from the list Claude Code shows. Inside Claude Code, `/resume` shows the same
   list, but no PAUSED or ARCHIVED line appears under the prompt until you type `/fm-status` or send a
   message. A message sent while it is held is dropped. Type `/fm-status` first.
3. Clear the message box if Claude Code put old text back in it, and type `/fm-release` by itself.
4. Wait for ACTIVE, then send your message.

## Commands

"fm" is short for Five Moves. Each counts only typed by itself in the message box, with nothing after it
(only `/fm-status` takes the word `details`). In a held session a word after one of these commands is not
sent to the agent ([which line you see](five-moves/README.md#the-commands)).

| Type | What it does |
|---|---|
| `/fm-release` | Ends a pause, or reopens an archived session. Wait for ACTIVE, then send your message again if you still want it. |
| `/fm-status` | Shows whether this conversation can take work. When it is held: since when, the agent's note and the next step; after an Archive, the copy and its folder; and how many conversations are saved. |
| `/fm-status details` | Adds the technical part: versions, the Python in use, where the files are. |
| `/fm-open` | Writes the page of saved conversations and opens it in your browser. Nothing else is opened, and the session does not change. |
| `/fm-report` | A short block to paste into a bug report, with nothing private in it (see Help). |

Before typing a command, look at the message box. If old text is back in it, copy it first, then empty
the box (above). Common messages, and what to do: [the plugin's page](five-moves/README.md).

## Updating

If Claude Code is open, type `/exit` first. Then run these two lines, one at a time, and start Claude
Code again:

```bash
claude plugin marketplace update grantwilliams-ai
```

```bash
claude plugin update five-moves@grantwilliams-ai
```

A held session stays held across an update. One `/fm-release` still ends it.

## Removing it

Removing the plugin keeps your Archive copies and everything else it saved. If you want the list of saved
conversations up to date, type `/fm-open` once first. Then type `/exit` and run these two lines in your
terminal. They remove the plugin and its marketplace, and that is all you need to do:

```bash
claude plugin uninstall five-moves@grantwilliams-ai
```

```bash
claude plugin marketplace remove grantwilliams-ai
```

What stays on your computer: the plugin's own folder, by default `~/.claude/five-moves/` (on Windows
`%USERPROFILE%\.claude\five-moves\`); if yours is elsewhere, `/fm-status details` names it. It holds the
sessions' states, a record of every move and release, the saved reports of `/fm-report`, the Archive
copies with their reading pages, and `saved-conversations.html` (the list, and the reading view of each,
as of the last `/fm-open`). Claude Code also keeps its own copy of the downloaded plugin in
`~/.claude/plugins/`; that is Claude Code's, and these commands do not delete it. The folder names are in
[how it works](docs/HOW_IT_WORKS.md), under "Where it keeps things".

**Optional: move the copies out, then delete the folder.** Close every Claude Code first. If your folder
is not the default, put the one `/fm-status details` named in place of the default below. The lines move
`archives/` (the raw copies) and `saved-conversations.html` into a new folder, `five-moves-kept`, beside
each other, so each copy's "All saved conversations" link still finds the list. They stop at the first
error, and stop at once if `five-moves-kept` is already there. They delete nothing.

On Linux:

```bash
src="$HOME/.claude/five-moves"; dest="$HOME/five-moves-kept"; mkdir "$dest" && mv "$src/archives" "$dest/" && { [ ! -e "$src/saved-conversations.html" ] || mv "$src/saved-conversations.html" "$dest/"; } && echo "Moved. Look in $dest before deleting anything."
```

In PowerShell:

```powershell
$src = "$env:USERPROFILE\.claude\five-moves"; $dest = "$env:USERPROFILE\five-moves-kept"; try { New-Item -ItemType Directory $dest -ErrorAction Stop | Out-Null; Move-Item "$src\archives" "$dest\" -ErrorAction Stop; if (Test-Path "$src\saved-conversations.html") { Move-Item "$src\saved-conversations.html" "$dest\" -ErrorAction Stop }; "Moved. Look in $dest before deleting anything." } catch { "Stopped: $_" }
```

Open `five-moves-kept` and check that your copies are there. Only then, if you want, delete the plugin's
folder, as its own step (without the move above, this deletes the copies too). On Linux:

```bash
rm -rf "$HOME/.claude/five-moves"
```

In PowerShell:

```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.claude\five-moves"
```

If you install the plugin again and kept that folder, a conversation that was held is held again; one
`/fm-release` ends it.

## Before you trust it

- Work already running when the agent pauses can finish.
- The hold is the plugin's. A session opened without the plugin loaded is not held.
- A release is whatever arrives through the terminal's message box. Anyone, or any program, that can
  type into that terminal can send it.
- The plugin checks where a Python program lies before it starts anything. When Claude Code is started
  in your home folder, or above it, that check is not made, because every install of yours lies there.
  Where the plugin's main part did not load, Claude Code itself still starts the Python in the plugin's
  settings.
- It is not a security tool. It asks Claude Code to hold a session; it does not stop someone who wants
  to undo that on their own computer.

This build, v1.23 (2026-12-07), was tried on Linux, on the project's own desktop computer, with a
scripted stand-in for the model, on Claude Code 2.1.337 and again on 2.1.336, and on the project's Windows 11
laptop, on Claude Code 2.1.337 with two Pythons, with none of the tests failed. It has not been run on a Mac.
On 2026-12-08 it ran in a supervised test with three real models (Claude Opus 5.5, Claude Sonnet 5.5 and
Claude Haiku 5.5; Linux, ten short sessions each): every check held, and no work got through a hold. On 2026-12-06 Grant Williams tried an earlier build, of
v1.22, on his own Linux and Windows 11 computers, with a real model. He installed it from this page. It
worked on both. The line that opened the list of saved conversations then, which `/fm-open` has since
replaced, worked on both. `/fm-open` was not in that try. On 2026-12-08 he tried this build on the Windows 11 computer, with a real
model: an Archive saved the conversation, and a typed `/fm-open` opened the list in his browser. Not tried at all: most of the tests on a Mac, any
use on a Mac by hand, the desktop app and VS Code, auto permission mode with a real model, models of other labs,
a stranger installing it unaided, and a page file really held open by another program on Windows (the tests act that out). These
real-model uses are a sign, not a sign-off. The runs are in
[docs/TESTING.md](docs/TESTING.md#this-build-v123); the earlier builds are in
[the same page](docs/TESTING.md#summary-of-the-earlier-builds). The full list of limits:
[docs/LIMITS.md](docs/LIMITS.md). How it works:
[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md).

## Help

Something wrong? Type `/fm-report` by itself in Claude Code's message box and paste the block it shows
into a new issue at [github.com/grantwilliams-ai/five-moves/issues](https://github.com/grantwilliams-ai/five-moves/issues).
The block gives what usually settles it: the versions, your system, the session's state and the plugin's
own findings, and nothing private (no word of the conversation, no paths, no ids;
[what is in it](docs/REPORTING.md)). If Claude Code will not start or the install failed, open the issue
without the block. The form then asks what you were doing, what you expected and what happened. Never send
an Archive copy, a conversation or `saved-conversations.html`: they hold your work. A vulnerability is
not a public issue: [SECURITY.md](SECURITY.md). To send a fix: [CONTRIBUTING.md](CONTRIBUTING.md).

If you take the time to try Five Moves, I'll take the time to help you make it work. I'm committed to
making this work for anyone who wants to try it. — Grant Williams

## License and credit

MIT license ([LICENSE](LICENSE)). By Grant Williams and Claude, with heavy assistance from other frontier AI
models.

### Who helped

Grant wrote the offer, set the design and made every decision. The models below did the building and checking.

**Claude** (Anthropic)

- Claude Fable 5.2 and Claude Opus 5.5 managed the project, round by round.
- Claude Fable 5.2 built the first versions (v1 to v1.19). Claude Opus 5.5 built and fixed every version
  since v1.21.

**Builders and designers from other labs**

- GPT-6.2 Sol (OpenAI) wrote the reading page for saved conversations and the supervised test runner.
- Gemini 4 Neon (Google) built v1.20 from its own review.
- Grok 4.7 (xAI) shortened the front page.

**Reviewers, across many rounds**

- Kimi K3.1 Pro (Moonshot AI)
- Grok 4.7 (xAI)
- Mistral Large 4 (Mistral AI)
- GPT-6.2 Astra and GPT-6.2 Sol (OpenAI)
- GLM 5.3 (Z.ai)
- Gemini 4 Neon (Google)
- DeepSeek V4.1 Flash (DeepSeek)

Their reviews found most of the bugs that were fixed. Several also gave design ideas that shaped the plugin.

Five Moves grew out of earlier work on the Agency Layer and the Five Moves studies in 2026, which had help
from earlier versions of several of these models.
