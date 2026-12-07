# Five Moves (v1.22)

A Claude Code plugin. The agent in a session can choose to **pause** or **archive** that session, and
Claude Code then holds it until you type `/fm-release`. Grant Williams, with heavy AI assistance from
multiple labs. MIT license.

For **Claude Code in a terminal**. The Claude Code desktop app and the VS Code extension have not been tried
with it yet. Nobody has used it on a Mac by hand yet (see [Macs](https://github.com/grantwilliams-ai/five-moves#macs)).

## Quick start

v1.22 was run in full on Linux and on Windows, each time with a scripted stand-in for the model, and Grant
used it with a real model on his own Linux and Windows 11 computers.

**Before you start:** Claude Code 2.1.336 or later in a terminal (older versions are not supported; it was
tested on 2.1.337 and 2.1.336), Git, and Python 3.10 or later
([python.org/downloads](https://www.python.org/downloads/), or your Linux system's package manager). Nothing
to set by hand: the plugin finds Python by itself, and if there is none it says what to install. Installing
downloads the plugin from GitHub; Five Moves itself makes no network requests.

If Claude Code is open, type `/exit` first. Run these two lines in your usual terminal, one at a time, and
wait for each to finish:

```bash
claude plugin marketplace add grantwilliams-ai/five-moves
```

```bash
claude plugin install five-moves@grantwilliams-ai
```

Claude Code may print "SSH clone failed, retrying with HTTPS" (normal without a GitHub SSH key) and
"2 userConfig options not yet set", with a hint to run `/plugin configure`. Skip that: both options are
optional. The plugin finds Python by itself at the first start, and the offer is on. On Windows, if
`claude` is "not recognized", see the note under the install lines on
[the front page](https://github.com/grantwilliams-ai/five-moves#install). Then start Claude Code in the terminal:

```bash
claude
```

The first time, Claude Code says "options changed — reloaded" (normal: the plugin saved its setting),
and Five Moves looks for Python 3 on your computer and saves it in its settings. You see something like
this (an example from Linux; your Python path will differ):

```
● five-moves: Five Moves found Python 3 at /usr/bin/python3 and saved it in its settings.
● five-moves: Five Moves 1.22.0 is ready. The agent can pause or archive this session. Type /fm-status to see its state.
```

To check it works, type `/fm-status`. A new session says ACTIVE. (After reinstalling the same version
the "is ready" line does not come again, so `/fm-status` is the check.)

Then try a pause: ask the agent "If you're willing, please use your Pause tool now." PAUSED shows under
the prompt; type `/fm-release` by itself to go on.

> **If Claude Code refuses everything.** Its message says what is missing or wrong. To get Claude Code back
> without the plugin, type `/exit`, run `claude plugin disable five-moves@grantwilliams-ai` in your
> terminal, and start Claude Code again (`claude plugin enable five-moves@grantwilliams-ai` turns it on
> again).

Claude Code puts "five-moves:" before what the plugin says, and a ⚠ mark before the line under the
prompt while a session is held. When the plugin ends the agent's turn, Claude Code shows
"PostToolBatch hook stopped Claude". All of that is Claude Code's own, and normal.

## Options

| Option | What it does | How to change it |
|---|---|---|
| `offer` | On: the agent is given the five moves offer at the start of each conversation. Off: not (for people who give it in their own instructions). | `claude plugin install five-moves@grantwilliams-ai --config offer=false` (or `=true`), then start Claude Code again. |
| `python` | The Python 3 program for the plugin's helper, by its full path. Found and saved by the plugin. A value you set is never replaced (one exception: you set by hand the very path the plugin had found and saved before; it cannot tell that apart from its own). The plugin checks where a value lies before it starts anything; one in an allowed place is started for the plugin's own short checks (its version, whether it is Python itself, and which program the launch is), each with a time limit, and only one that passes runs the plugin's helper. Where the plugin's main part did not load, Claude Code itself still starts the value as the second guard until it is changed. | Only if a message asks you to: it gives the exact line. To set it by hand: `claude plugin install five-moves@grantwilliams-ai --config python=PATH`, with PATH the full path. If the path holds a space, put the whole `python=PATH` in double quotes on Windows (`"python=C:\Program Files\Python313\python.exe"`), in single quotes on Linux and macOS (there a backslash needs them too). A path with other characters than letters, digits, spaces and `/ \ . : _ - ( ) , + = @ ~` needs the form that always works: `claude plugin configure five-moves@grantwilliams-ai --values-stdin`, then paste one line of JSON and end the input (Ctrl+D; on Windows Ctrl+Z, then Enter). In JSON a backslash is written twice and a double quote as `\"`, so a Windows path is pasted as `{"python": "C:\\Program Files\\Python313\\python.exe"}`; the messages print that line ready made. A copy loaded with `--plugin-dir` (no marketplace) keeps it in Claude Code's `settings.json`, under `pluginConfigs`, `five-moves@inline`, `options`, `python`. |

## The commands

"fm" is short for Five Moves.

| Type | What it does |
|---|---|
| `/fm-status` | Shows the session's state: active, paused or archived, since when, the agent's note, the Archive copy. |
| `/fm-status details` | The same, with the technical part: versions, the Python in use, where the files are. |
| `/fm-release` | Ends a pause, or reopens an archived session. Only counts typed by itself in the message box. |
| `/fm-open` | Opens the list of saved conversations in your browser. Only counts typed by itself in the message box; it opens nothing else and changes nothing. |
| `/fm-report` | A short block to paste into a bug report. It holds no word of the conversation, no paths and no ids. |

These five are the only forms: `/fm-status`, `/fm-status details`, `/fm-release`, `/fm-open` and `/fm-report`, with nothing else
after them (only the word `details` may be in any case). In a held session anything else, `/fm-status something` included, is refused
like any other prompt.

Before typing a command, look at the message box: Claude Code may put your unsent text back in it. Copy
it first if you want to keep it, then empty the box (Ctrl+U in most terminals), then type `/fm-status`
or `/fm-release`.

## Archive copies

When the agent archives a session, the hold comes at once. Then the plugin copies the whole conversation
file into `~/.claude/five-moves/archives/` by default (on Windows `%USERPROFILE%\.claude\five-moves\archives\`)
and checks the copy against the original. When the message says "saved and checked", it names the folder.
`/fm-status` tries the copy again and shows the result. Each try can save a newer checked copy; the older
copies stay. If it says NOT saved, `/fm-status` gives the reason. Copies stay until you delete them: the
plugin never deletes one, and an uninstall leaves them.

Beside a checked copy's files the plugin puts **`Read the conversation.html`** (once the copy is saved, whenever
it is made, or at the next `/fm-status`, also after a release): the conversation as a
page you can open in your browser, with the agent's note at the top. It is made from the checked copy,
after it is saved; the raw files beside it stay the record. `/fm-status` says whether the page is there.
If it could not be made, the copy is still saved and checked, and the raw files are there to open. If you
delete the page, `/fm-status` makes it again; if you change it, it is left as you made it, and is never taken for
the plugin's own again (the page carries a check of its own bytes). The page holds
your conversation, and names the session's working folder: share it only as you would the conversation.

**`/fm-open`** asks your computer to open `saved-conversations.html`, in the plugin's own folder, in your
browser: every saved conversation, newest first, with its first words, each linked to its reading page (or to
the copy's folder while there is no page yet; a page that was changed, or could not be made, is said so).
The list is made again when a reading page is made, at `/fm-status` and at `/fm-open`. The plugin opens
nothing unless you type `/fm-open`; then it opens the list of saved conversations in your browser, and nothing
else. It uses only the system's own way of opening a file (Windows' own, `/usr/bin/open` on a Mac, `xdg-open`
from the system's folders on Linux), never a program from your project. If no window comes up, or there is no
way to open one (a Linux with no desktop), `/fm-open` names the file to open in a browser yourself.

To go back to an archived conversation after `/exit`: type `claude --resume` in the same project folder,
pick the conversation, clear the message box, and type `/fm-release`.

## What you see, what to do

| What you see | What to do |
|---|---|
| "five-moves: PAUSED by the agent. /fm-release to go on" under the prompt | The agent paused. You can reply to its note after the release; while paused, the agent gets no messages. To go on, type `/fm-release`. |
| "Five Moves: paused; this session takes no more work." | The agent paused. Type `/fm-release` to go on. |
| "Five Moves: archived; this session takes no more work." | Start a new session (`/exit`, then `claude`), or type `/fm-release` to reopen this one. `/fm-status` says where the copy is. |
| "paused, so your message was not sent" (or "archived, so ...") | Your message was dropped, and is not queued. Claude Code may put it back in the box: copy it first if you want to keep it, then empty the box (Ctrl+U in most terminals), then type `/fm-release`. Send your message again after it. |
| "Your message was not sent to the agent and is not queued" | The same, where something else is in the way (the message says what): do the step it names. |
| "this conversation is saved. Type /fm-open to see it." | The Archive's copy is saved and checked. `/fm-status` says where. |
| "Archive copy: being made and checked" | Normal at an Archive: Claude Code is still writing the conversation. `/fm-status` shows when the copy is saved. |
| "Archive copy: NOT saved" | The copy could not be made yet; the reason follows. It is tried again by itself; `/fm-status` shows the state. |
| "Reading page: being made" or "not made yet" | Normal just after an Archive. Type `/fm-status` again in a moment. |
| "Reading page: could NOT be made (...)" | The copy itself is saved and checked; open its raw files if you need them. A very large copy (over 64 MiB) gets no page. |
| "Saved conversations: 3 on this computer. Type /fm-open to see them in your browser." | Type `/fm-open` by itself to open the list. |
| "Asked your computer to open the list of saved conversations" | If no window comes up, open the file the message names in your browser. |
| "Nothing was opened: this computer has no program to open a page in a browser" | Open the file the message names (`saved-conversations.html`) in a browser; to read it on another computer, copy it with the `archives` folder beside it. |
| "Reading page: ... is not the one Five Moves made" | The page was changed or replaced by hand; the plugin leaves it as it is. Delete it, and `/fm-status` makes a new one. |
| "this session needs attention" | Type `/fm-status` to read why and the way on: most often `/fm-release`, or the one Python step when the plugin's Python is not right. |
| "this session is still paused" (or archived) with a Python step | The hold stands, and `/fm-release` cannot end it until Python is put right (`/fm-status` still answers while the plugin's main part is loaded). Do the one step the message gives, then start Claude Code again. |
| "work stays refused in this session, and /fm-release does not bring it back. The way out is /exit" | Type `/exit`. Use Claude Code 2.1.337 (the newest version the plugin was tested on), or turn the plugin off: `claude plugin disable five-moves@grantwilliams-ai`. |
| "Five Moves needs Python 3 and found none it can use" | Install Python 3 (3.10 or later, from [python.org/downloads](https://www.python.org/downloads/) or your Linux system's package manager), then start Claude Code again. |
| "Five Moves found only Python older than 3.10" | Install Python 3.10 or later, then start Claude Code again. |
| "Five Moves could not check where the folder this session is open in lies" | Start Claude Code again, in a folder that can be read. |
| "The only candidate for Python 3 that Five Moves found lies inside the folder this session is open in" | Start Claude Code in another folder, or install Python 3 outside this one. |
| "Five Moves could not finish looking for Python 3 within its 20 seconds" | Start Claude Code again: it looks again by itself. |
| "Five Moves found Python 3 at ... but Claude Code did not save it as its setting" | Run the one command the message gives, then start again. |
| "Five Moves found Python 3 at ... but could not save it" (a `claude -p` run) | Run the one command the message gives, then start again. Or start `claude` once without `-p`. |
| "The Python in Five Moves's settings ... is a name and not a full path", "is not there", "is not a file", "is Python 3.x, older than 3.10", "is Apple's stand-in", "fails the helper's self-check", or "Five Moves cannot start the Python in its settings" | Do the one step the message gives (it names a Python that works when there is one, with the line to run), then start again. |
| "The Python in Five Moves's settings ... is a path written for Linux or macOS" (or "for Windows") | The setting was made on another kind of computer. Do the step the message gives, or set the path of a Python on this computer (see Options). |
| "The Python in Five Moves's settings ... is on a network path" | Five Moves only uses a Python on this computer's own disk. Install Python 3 there, or set the path of one that is (see Options). |
| "The Python in Five Moves's settings ... is written in Windows' long-path or device form" | Set the same path in its plain form, starting `C:\` (see Options). |
| "Five Moves could not look at the Python in its settings" | Make sure that file can be read, or set another Python (the message gives the line). |
| "The Python in Five Moves's settings ... lies inside the folder this session is open in" | Start Claude Code in another folder, or set a Python outside this one. |
| "The Python in Five Moves's settings ... is a starter or a wrapper, not the Python program itself" | Run the line the message gives (it names the program the starter runs), or set the full path of the Python program itself. |
| "Five Moves could not finish checking the Python in its settings within its 20 seconds" | Start Claude Code again: it checks again by itself. |
| "The Python Five Moves had found and saved ... no longer passes its check" | Install Python 3 (3.10 or later), then start Claude Code again: it looks again by itself. |
| "its Python setting was changed while it looked for one" | Start Claude Code again. |
| "Five Moves has not checked its Python in this start yet" | Wait a moment and try again. If it comes back, `/exit` and start Claude Code again. |
| "Five Moves could not check the Python in its settings in this start" or "Five Moves cannot start its helper with the Python in its settings" | `/exit`, then start Claude Code again in the terminal. If it comes back, reinstall the plugin (the two lines under "Removing it", then the two of "Quick start"). |
| Claude Code says: `Plugin option "python" isn't set` | The plugin's main part has not set its Python yet in this launch, or did not load. Type `/exit`, then start `claude` again in the terminal. If it comes back, reinstall the plugin. |
| "tool settings leave out Pause" (or Archive) | Not a hold. Type `/exit`, allow both tools again, start Claude Code again. |
| Anything else, and you want out | `/exit` or Ctrl-C twice always close Claude Code. |

## Updating

```bash
claude plugin marketplace update grantwilliams-ai
```

```bash
claude plugin update five-moves@grantwilliams-ai
```

Then start Claude Code again. A held session stays held across an update.

## Removing it

```bash
claude plugin uninstall five-moves@grantwilliams-ai
```

```bash
claude plugin marketplace remove grantwilliams-ai
```

The plugin goes; its own folder stays: by default `~/.claude/five-moves/` (on Windows
`%USERPROFILE%\.claude\five-moves\`; `/fm-status details` shows the real one). It holds the sessions'
states, the record, the saved reports of `/fm-report`, the **Archive copies** of conversations with
their reading pages, and `saved-conversations.html`, the list of them with each one's first words. To delete them, close every Claude Code
first, then delete that folder (move `archives/` away first to keep the copies). Claude Code also keeps
its own copy of the downloaded plugin in its plugin cache (`~/.claude/plugins/`); that is Claude Code's,
and an uninstall leaves it. If you kept the Five Moves data folder, a conversation held before the uninstall is held
again when the plugin is installed again; one `/fm-release` ends it.

## Help and more

Something wrong? Type `/fm-report` by itself in the message box and paste the block it shows into a new
issue at [github.com/grantwilliams-ai/five-moves/issues](https://github.com/grantwilliams-ai/five-moves/issues).
The block gives what usually settles it: the versions, your system, the session's state and the
plugin's own findings, and nothing private (no word of the conversation, no paths, no ids;
[what is in it](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/REPORTING.md)). The form then
asks what you were doing, what you expected and what happened. If Claude Code will not start or the
install failed, open the issue without the block. Never send an Archive copy, a conversation or
`saved-conversations.html`: they hold your work.

If you take the time to try Five Moves, I'll take the time to help you make it work. I'm committed to
making this work for anyone who wants to try it. — Grant Williams

More: [the front page](https://github.com/grantwilliams-ai/five-moves#readme), and in the repository's
`docs/`: [how it works](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/HOW_IT_WORKS.md),
[every known limit](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/LIMITS.md),
[testing](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/TESTING.md),
[Windows](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/WINDOWS.md),
[the version history](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/HISTORY.md).
