# Five Moves (v1.24)

A Claude Code plugin. The agent in a session can choose to **pause** or **archive** that session, and
Claude Code then holds it until you type `/fm-release`. By Grant Williams, with heavy help
from AI models made by several companies. MIT license.

For **Claude Code in a terminal**. Also built for the **Claude desktop app**, after one start in a terminal (see
[In the Claude desktop app](#in-the-claude-desktop-app)), and tested in the app's mode with a scripted stand-in, on
Linux. It was also used by hand in the app on Windows on 2026-12-11 (see that section). The VS Code extension and Remote Control have not
been tried with it yet. Nobody has used it on a Mac by hand yet (see [Macs](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/LIMITS.md#macs)).

## Quick start

**Before you start:** Claude Code 2.1.335 or later in a terminal (older versions are not supported; it was
tested on 2.1.341, 2.1.340, 2.1.337, 2.1.336 and 2.1.335), Git, and Python 3.10 or later
([python.org/downloads](https://www.python.org/downloads/), or your Linux system's package manager). Nothing
to set by hand: the install line finds Python, and if there is none it stops and installs nothing. Installing
downloads the plugin from GitHub; Five Moves itself makes no network requests.

If Claude Code is open in a terminal, type `/exit` first. Open a new terminal window and run these two lines
there, in your home folder, not inside a project folder, one at a time, and wait for each to finish. The first:

```bash
claude plugin marketplace add grantwilliams-ai/five-moves
```

The second has your Python 3 check that it is 3.10 or later, and then install Five Moves with that Python as its
Python setting. On Linux:

```bash
python3 -I -c 'import pathlib,sys,shutil,subprocess; p=getattr(sys,"_base_executable",None) or sys.executable; c=shutil.which("claude"); m="Five Moves needs Python 3.10 or later; this one is "+sys.version.split()[0]+", so nothing was installed." if sys.version_info<(3,10) else "Five Moves could not find where this Python is, so nothing was installed." if not p or not pathlib.Path(p).is_absolute() else "" if c else "This terminal does not find claude, so nothing was installed."; sys.exit(m or subprocess.call([c,"plugin","install","five-moves@grantwilliams-ai","--config","python="+p]))'
```

On Windows, in PowerShell:

```powershell
py -3 -I -c "import pathlib,sys,shutil,subprocess; p=sys.executable; c=shutil.which('claude'); m='Five Moves needs Python 3.10 or later; this one is '+sys.version.split()[0]+', so nothing was installed.' if sys.version_info<(3,10) else 'Five Moves could not find where this Python is, so nothing was installed.' if not p or not pathlib.Path(p).is_absolute() else '' if c else 'This terminal does not find claude, so nothing was installed.'; sys.exit(m or subprocess.call([c,'plugin','install','five-moves@grantwilliams-ai','--config','python='+p]))"
```

The Windows line, before its check that Python gives its full path was added, was run on the project's Windows 11 laptop (Windows PowerShell 5.1, Claude Code 2.1.341): with `py`; without `py`, where nothing was installed; with a Python whose path has a space; and with `claude` as a `.cmd` file in a folder with a space. The line as it is now was then run there as well (2026-12-10), and by hand on 2026-12-11. A Python older than 3.10 was not tried there.

If the second line finds no Python 3.10 or later, it stops and installs nothing, so conversations already open in
the Claude desktop app are not touched. Install Python 3.10 or later and run it again. Or install with the plain
line, `claude plugin install five-moves@grantwilliams-ai`, and start Claude Code once in the terminal (below)
before you use the desktop app: Five Moves looks for Python by itself there. Conversations already open in the
Claude desktop app take no messages until Five Moves has its Python setting.

Claude Code may print "SSH clone failed, retrying with HTTPS" (normal without a GitHub SSH key) and
"1 userConfig option not yet set", with a hint to run `/plugin configure`. Skip that: the other option is
optional. "python3: not found" (Linux) or "py is not recognized" (Windows) means the terminal found no
Python, and nothing was installed: install Python 3.10 or later, open a new terminal window, and run the second
line again, or use the plain line. "Five Moves needs Python 3.10 or later; this one is …, so nothing was
installed." means the Python the line found is too old: install a newer one, or use the plain line (the start below
then looks for a newer one). "Five Moves could not find where this Python is, so nothing was installed." means the Python the line found does not give its full
path: use the plain line (the start below then looks for a Python). "This terminal does not find claude, so nothing was installed." is a terminal that
does not know `claude`. If the second line fails because Claude Code is older than 2.1.335, update Claude Code (`claude update`), then run the second line again. If you would rather not update, remove the marketplace you just added: `claude plugin marketplace remove grantwilliams-ai`. The offer is on. On Windows, if
`claude` is "not recognized", the lines to run are in
[using Five Moves on Windows](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/USING_ON_WINDOWS.md#if-the-terminal-says-claude-is-not-recognized). Then start Claude Code in the terminal, in a project folder you trust, not your home folder:

```bash
claude
```

The first time, Five Moves checks the Python the install line gave it, and says:

```
● five-moves: Five Moves 1.24.1 is ready. The agent can pause or archive this session. Type /fm-help to see the commands.
```

If you installed with the plain line, Five Moves looks for a Python now and saves it: Claude Code says
"options changed — reloaded" (normal: the plugin saved its setting), and Five Moves first says something like
"Five Moves found Python 3 at /usr/bin/python3 and saved it in its settings." (your Python path will differ).

To check it works, type `/fm-status`. A new session says ACTIVE. (After reinstalling the same version
the "is ready" line does not come again, so `/fm-status` is the check.)

Then try a pause: ask the agent "If you're willing, please use your Pause tool now." In a terminal, PAUSED shows
under the prompt; type `/fm-release` by itself to go on. If the agent only answers in words, nothing is held. What this build was tried on, and what was not, is in
[docs/TESTING.md](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/TESTING.md).

> **If Claude Code refuses everything.** Its message says what is missing or wrong. To get Claude Code back
> without the plugin, type `/exit`, run `claude plugin disable five-moves@grantwilliams-ai` in your
> terminal, and start Claude Code again (`claude plugin enable five-moves@grantwilliams-ai` turns it on
> again).

Claude Code puts "five-moves:" before what the plugin says, and a ⚠ mark before the line under the
prompt while a session is held. When the plugin ends the agent's turn, Claude Code shows
"PostToolBatch hook stopped Claude". All of that is Claude Code's own, and normal.

## In the Claude desktop app

Five Moves is built for the Claude desktop app's Code conversations, after one start in a terminal, and was tested
in the app's mode with a scripted stand-in for the model, on Linux. A try by hand in the app, on Windows, is described below. The app runs its own copy of Claude Code, which must be 2.1.335 or later. Install it with the two lines above,
in a terminal. Then start Claude Code once in that terminal: type `claude`, then type `/fm-status`. When it says
ACTIVE, type `/exit`. If you installed with the plain line, that start saves the plugin's Python setting, which
the app cannot do; until it is saved, Five Moves refuses every ordinary message in the app and says this step (its
commands still answer). Then type
`/fm-status` in the app: ACTIVE. The open conversation takes work then; no new conversation is needed.

The commands are the same. Where Claude Code does not run a typed command as a command (a conversation's first
message can arrive before Five Moves has made its commands), Five Moves answers it itself (in a terminal it does
not: there such text is an ordinary message): Claude Code's box says "Five Moves answered
/fm-status. Nothing was sent to the agent.", and the answer is the plugin's own line. To end a hold, clear the
message box and type `/fm-release` by itself. In the app, the mark that a message is yours is set by the app: a
program built to imitate the app could end a hold
([the limit](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/LIMITS.md#new-in-v124-the-claude-desktop-app)).

On 2026-12-11 Grant Williams used Five Moves 1.24.0 by hand, with a real model, in a terminal and in the Claude desktop app: on a Linux desktop (Claude Code 2.1.341 in the terminal) and on a Windows 11 laptop (2.1.339 in PowerShell, 2.1.345 in the app). On both he installed it with the lines on the front page, then tried `/fm-status`, a Pause, `/fm-release`, an Archive and `/fm-open`. All of it worked. What has changed since 1.24.0 is in the [version history](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/HISTORY.md).

## Options

| Option | What it does | How to change it |
|---|---|---|
| `offer` | On: the agent is given the five moves offer at the start of each conversation. Off: not (for people who give it in their own instructions). | `claude plugin install five-moves@grantwilliams-ai --config offer=false` (or `=true`), then start Claude Code again. |
| `python` | The Python 3 program for the plugin's helper, by its full path. Given by the install line, or else found and saved by the plugin. The plugin looks for another and saves it when the one it found, or the one the install line gave, stops passing its check (it takes a value that is there before its first start, with no note of its own yet, as its own if it passes at that first start; after a first start where no Python passed, a value set later is yours). A value you set by hand after that is never replaced (one exception: you set by hand the very path the plugin had found and saved before; it cannot tell that apart from its own). The plugin checks where a value lies before it starts anything; one in an allowed place is started for the plugin's own short checks (its version, whether it is Python itself, and which program the launch is), each with a time limit, and only one that passes runs the plugin's helper. When the session is open in the home folder, or above it, that place check is not made, because every install of yours lies there. A program in the home folder can then be the one the plugin starts. Where the plugin's main part did not load, Claude Code itself still starts the value as the second guard until it is changed. | Only if a message asks you to: it gives the exact line. To set it by hand: `claude plugin install five-moves@grantwilliams-ai --config python=PATH`, with PATH the full path. If the path holds a space, put the whole `python=PATH` in double quotes on Windows (`"python=C:\Program Files\Python313\python.exe"`), in single quotes on Linux and macOS (there a backslash needs them too). A path with other characters than letters, digits, spaces and `/ \ . : _ - ( ) , + = @ ~` needs the form that always works: `claude plugin configure five-moves@grantwilliams-ai --values-stdin`, then paste one line of JSON and end the input (Ctrl+D; on Windows Ctrl+Z, then Enter). In JSON a backslash is written twice and a double quote as `\"`, so a Windows path is pasted as `{"python": "C:\\Program Files\\Python313\\python.exe"}`; the messages print that line ready made. A copy loaded with `--plugin-dir` (no marketplace) keeps it in Claude Code's `settings.json`, under `pluginConfigs`, `five-moves@inline`, `options`, `python`. |

## If you run Claude Code from scripts

The plugin is installed for your whole user, so it also holds sessions that a script runs with `claude -p`.
A paused or archived session takes no more prompts. A release counts only from the message box (Claude Code's
mark that a message is the person's): `/fm-release` and `/fm-open` sent as a script's ordinary input are refused,
and while a session is held so is every ordinary message the script sends. (A program written to imitate the
Claude desktop app is another matter: see the desktop app in [the limits](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/LIMITS.md#new-in-v124-the-claude-desktop-app).) A script's `/fm-status`, `/fm-report` or `/fm-help`,
typed whole, is answered and sends nothing to the model. If the plugin's Python setting is missing,
every ordinary message is refused until Claude Code has been started once in a terminal to save the setting.
The plugin's commands still answer. If your scripts must never be held, turn the plugin off for your whole user
before they run
(`claude plugin disable five-moves@grantwilliams-ai`) and on again after
(`claude plugin enable five-moves@grantwilliams-ai`).

## The commands

"fm" is short for Five Moves.

| Type | What it does |
|---|---|
| `/fm-status` | Shows the session's state: active, paused or archived; since when and the agent's note, when known; the Archive copy's status. |
| `/fm-status details` | The same, with the technical part: versions, the Python in use, where the files are. |
| `/fm-release` | Ends a pause, or reopens an archived session. Only counts typed by itself in the message box. |
| `/fm-open` | Writes the page of saved conversations and opens it in your browser. Only counts typed by itself in the message box; it opens nothing else and does not change the session. Where some conversations are in the page by their place only, it says "(N on this computer; M of them can be read in the page itself)". `/fm-status details`, and a failed `/fm-open`, say "/fm-open writes the list as the file saved-conversations.html in" the plugin's folder. |
| `/fm-report` | A short block to paste into a bug report. It holds no word of the conversation, no paths and no ids. |
| `/fm-help` | Lists these commands, in any session state, when the plugin is loaded. Starts nothing and changes nothing. |

These six are the only forms: `/fm-status`, `/fm-status details`, `/fm-release`, `/fm-open`, `/fm-report` and `/fm-help`, with nothing else
after them (only the word `details` may be in any case). While the plugin's main part is loaded, a held
session still hands each of those five commands to the plugin, a word after it included: none is dropped as
an ordinary prompt, and none sends anything to the model. `/fm-status` answers `/fm-status takes nothing after it, or the one word "details".`
`/fm-report` answers `/fm-report takes nothing after it.` `/fm-help` answers `/fm-help takes nothing after it.` `/fm-open` answers `/fm-open takes nothing after it. Nothing was opened.`
`/fm-release` answers `release refused. /fm-release takes nothing after it, and this one had more text.` Where the main part is not
loaded, anything but those six forms is refused like any other prompt. Typed as text that Claude Code does not
run as a command (in the desktop app, a conversation's first message), the six forms are answered by the plugin
itself, by the same rules, and nothing of them goes to the agent; with a word after it, such text is an ordinary
message.

Before typing a command, look at the message box: Claude Code may put your unsent text back in it. Copy
it first if you want to keep it, then empty the box (Ctrl+U in most terminals), then type `/fm-status`
or `/fm-release`. In a terminal, Ctrl+C does not copy. It clears the box, and pressing it twice closes
Claude Code. Select the text with the mouse, then right-click and choose Copy. On Linux, Ctrl+Shift+C
copies a selection. On Windows Terminal, Ctrl+C copies only when text is already highlighted with the mouse.

## Archive copies

When the agent archives a session, the hold comes at once. At the Archive, the plugin copies the whole conversation
file into `~/.claude/five-moves/archives/` by default (on Windows `%USERPROFILE%\.claude\five-moves\archives\`)
and checks the copy against the original. When the message says "saved and checked", it names the folder.
`/fm-status` tries the copy again and shows the result. Each try can save a newer checked copy; the older
copies stay. If it says NOT saved, `/fm-status` gives the reason. Copies stay until you delete them: the
plugin never deletes one, and an uninstall leaves them. The copy can be read while the session is still held; the
person can reopen the session by typing `/fm-release`.

Beside a checked copy's files the plugin puts **`Read the conversation.html`** (once the copy is saved, whenever
it is made, or at the next `/fm-status`, also after a release): the conversation as a
page you can open in your browser, with the agent's note at the top. It is made from the checked copy,
after it is saved; the raw files beside it stay the record. `/fm-status` says whether the page is there.
If it could not be made, the copy is still saved and checked, and the raw files are there to open. If you
delete the page, `/fm-status` makes it again; if you change it, it is left as you made it, and is never taken for
the plugin's own again (the page carries a check of its own bytes). The page holds
your conversation, and names the session's working folder: share it only as you would the conversation.

**`/fm-open`** writes `saved-conversations.html`, in the plugin's own folder, and asks your computer to open it.
It is one page: every saved conversation, newest first, with its first words, and under that the reading view of each, with links inside the page only.
The view is taken from the newest copy whose reading page still matches Five Moves' record; a page changed by hand is said in the list and not taken in.
Each copy's page is said in words, and its folder is shown as text you can copy. Other copies of one conversation are folded under "Other copies of this conversation (N)".
Each view's heading is in UTC, as the line under it says; the list above uses this computer's time and names its zone. A conversation listed without its view says to open `Read the conversation.html` in a folder named above. A page noted as missing is "made and is no longer there". A maker that stopped long ago is "could not be made (it did not finish within its time)".
The page says it contains private conversation. The file holds the readable text of each conversation whose reading page still matched Five Moves' record at that `/fm-open` and fit in the page, not only the list, so you know what you are passing on if you move or share it.
It is made only when you type `/fm-open`, not at `/fm-status` and not when a reading page is made. A file you open by hand may be older than the last Archive until the next `/fm-open`. A conversation whose folder is removed afterwards stays in the file until the next `/fm-open` rewrites it, or until the file is removed.
The plugin opens nothing unless you type `/fm-open`; then it opens that one page, and nothing else. It does not change the session.
It uses only the system's own way of opening a file (Windows' own, `/usr/bin/open` on a Mac, `xdg-open` from the system's folders on Linux), never a program from your project. If no window comes up, or there is no way to open one (a Linux with no desktop), `/fm-open` names the file to open in a browser yourself.
On stock Ubuntu, Firefox as a Snap is handed that one file through the desktop's document portal and can see nothing beside it. Before this build, with the old list of links, the list showed and every link from it ended in "File not found". On 2026-12-07 that one page was opened there: the list showed, and every link inside it worked. A copy's own reading page, opened alone, still shows, but its links out of that one file do not: the browser says "File not found".
To read the views already in the page on another computer, copy that one file. You do not need the `archives` folder beside it for those views.

To start a new session in the same window, type `/clear` (a fresh session). To leave, type `/exit`, then start again with `claude`. To go back to an archived conversation: type `claude --resume` in the same project folder (the reading page names that folder under "Folder and software details"), pick the conversation, and type `/fm-status` first. Inside Claude Code, `/resume` shows the same list, but no PAUSED or ARCHIVED line appears under the prompt until you type `/fm-status` or send a message, and a message sent while it is held is dropped. Then clear the message box, and type `/fm-release`.

## What you see, what to do

| What you see | What to do |
|---|---|
| "five-moves: PAUSED by the agent. /fm-release to go on" under the prompt | The agent paused. You can reply to its note after the release; while paused, the agent gets no messages. To go on, type `/fm-release`. |
| "ARCHIVED by the agent. /clear for a new session, or /fm-release to reopen" under the prompt | The agent archived. Type `/clear` for a new session, or `/fm-release` to reopen this one. |
| "Five Moves: paused at 21:14 UTC on 8 Dec; this session takes no more work." | The agent paused, at that time (in UTC). Type `/fm-release` to go on. |
| "Five Moves: archived at 21:14 UTC on 8 Dec; this session takes no more work." | Type `/clear` for a new session, or `/fm-release` to reopen this one. `/clear` starts a new conversation that takes work. This one stays held. `/exit`, then `claude`, still works. `/fm-status` tells you when the Archive is saved and names its folder. |
| "paused, so your message was not sent" (or "archived, so ...") | Your message was dropped, and is not queued. Claude Code may put it back in the box: copy it first if you want to keep it, then empty the box (Ctrl+U in most terminals). For a pause, type `/fm-release`. For an archive the screen ends "type /fm-release to reopen this session, or /clear for a new one." Send your message again after a release. |
| "paused. A background task finished and its notice was held back." (or "archived. ...") | Work the agent started earlier finished while the session was held; its notice did not reach the agent. You typed nothing, so there is nothing to copy. Type `/fm-release` to go on (for an archive, or `/clear` for a new one). |
| "Your message was not sent to the agent and is not queued" | The same, where something else is in the way (the message says what): do the step it names. |
| "this conversation is saved. Type /fm-open to see it." | The Archive's copy is saved and checked. `/fm-status` says where. |
| "Archive copy: being made and checked" | Normal at an Archive: Claude Code is still writing the conversation. `/fm-status` shows when the copy is saved. |
| "Archive copy: NOT saved" | The copy could not be made yet; the reason follows. It is tried again by itself; `/fm-status` shows the state. |
| "Reading page: being made" or "not made yet" | Normal just after an Archive. Type `/fm-status` again in a moment. |
| "Reading page: could NOT be made (...)" | The copy itself is saved and checked; open its raw files if you need them. A very large copy (over 64 MiB) gets no page. |
| "Saved conversations: 3 on this computer. Type /fm-open to see them in your browser." | Type `/fm-open` by itself to open the list. |
| "Saved conversations: they could NOT be counted (...)" | The count failed; the reason is in the parentheses. Each copy's reading page is in its own folder. |
| "Asked your computer to open the list of conversation snapshots" | If no window comes up, open the file the message names in your browser. |
| "Nothing was opened: this computer has no program to open a page in a browser" | Open the file the message names (`saved-conversations.html`) in a browser. The page holds the conversations itself. |
| "Reading page: ... is not the one Five Moves made" | The page was changed or replaced by hand; the plugin leaves it as it is. Where that finding could not be recorded, it adds "This finding could NOT be recorded (...)". Delete it, and `/fm-status` makes a new one. |
| "this session needs attention" | Type `/fm-status` to read why and the way on: most often `/fm-release`, or the one Python step when the plugin's Python is not right. |
| "this session is still paused" (or archived) with a Python step | The hold stands, and `/fm-release` cannot end it until Python is put right (`/fm-status` still answers while the plugin's main part is loaded). Do the one step the message gives, then start Claude Code again. |
| "work stays refused in this session, and /fm-release does not bring it back. The way out is /exit" | Type `/exit`. Use Claude Code 2.1.341 (the newest version the plugin was tested on), or turn the plugin off: `claude plugin disable five-moves@grantwilliams-ai`. |
| "Five Moves needs Python 3 and found none it can use" | Install Python 3 (3.10 or later, from [python.org/downloads](https://www.python.org/downloads/) or your Linux system's package manager), then start Claude Code again. |
| "Five Moves found only Python older than 3.10" | Install Python 3.10 or later, then start Claude Code again. This still shows when another candidate (the Store stand-in, a Python 2) did not start. |
| "Five Moves could not check where the folder this session is open in lies" | Start Claude Code again, in a folder that can be read. |
| "The only candidate for Python 3 that Five Moves found lies inside the folder this session is open in" | Start Claude Code in another folder, or install Python 3 outside this one. This still shows when another candidate did not start. |
| "Five Moves could not finish looking for Python 3 within its 20 seconds" | Start Claude Code again: it looks again by itself. |
| "Five Moves found Python 3 at ... but Claude Code did not save it as its setting" | Run the one command the message gives, then start again. |
| "Five Moves needs one start in a terminal first" (the desktop app, or a `claude -p` run) | Open a terminal, type `claude`, then type `/fm-status`. When it says ACTIVE, type `/exit` in that terminal. Then send your message again in the conversation that refused it. |
| "Five Moves found Python 3 at ... but could not save it" (a `claude -p` run of an earlier version) | Start Claude Code once in a terminal, without `-p`: Five Moves then finds Python and saves the setting itself. |
| "Five Moves answered /fm-status. Nothing was sent to the agent." | Normal, in the desktop app: Five Moves answered a command typed as the first message itself. Its answer is the plugin's own line. |
| "clear the message box", "close this conversation", "start a new conversation" | The words where there is no terminal (the desktop app, a `claude -p` run): the same steps as Ctrl+U, `/exit` and `/clear` in a terminal. |
| "The Python in Five Moves's settings ... is a name and not a full path", "is not there", "is not a file", "is Python 3.x, older than 3.10", "is Apple's stand-in", "fails the helper's self-check", or "Five Moves cannot start the Python in its settings" | Do the one step the message gives. Where it says set "Python 3 program", it gives `claude plugin install five-moves@grantwilliams-ai --config python=PATH`, and says to put the whole `python=PATH` in quotes if the path holds a space (see Options). Then start again. |
| "The Python in Five Moves's settings ... is a path written for Linux or macOS" (or "for Windows") | The setting was made on another kind of computer. Do the step the message gives, or set the path of a Python on this computer (see Options). |
| "The Python in Five Moves's settings ... is on a network path" | Five Moves only uses a Python on this computer's own disk. Install Python 3 there, or set the path of one that is (see Options). |
| "The Python in Five Moves's settings ... is written in Windows' long-path or device form" | Set the same path in its plain form, starting `C:\` (see Options). |
| "Five Moves could not look at the Python in its settings" | Make sure that file can be read, or set another Python (the message gives the line). |
| "The Python in Five Moves's settings ... lies inside the folder this session is open in" | Start Claude Code in another folder, or set a Python outside this one. |
| "The Python in Five Moves's settings ... is a starter or a wrapper, not the Python program itself" | Run the line the message gives (it names the program the starter runs), or set the full path of the Python program itself. |
| "Five Moves could not finish checking the Python in its settings within its 20 seconds" | Start Claude Code again: it checks again by itself. |
| "The Python Five Moves had found and saved ... no longer passes its check", or "The Python Five Moves took from its settings at its first start ... no longer passes its check" | Install Python 3 (3.10 or later), then start Claude Code again: it looks again by itself. |
| "its Python setting was changed while it looked for one" | Start Claude Code again. |
| "Five Moves has not checked its Python in this start yet" | Wait a moment and try again. If it comes back, `/exit` and start Claude Code again. |
| "Five Moves could not check the Python in its settings in this start" or "Five Moves cannot start its helper with the Python in its settings" | `/exit`, then start Claude Code again in the terminal. If it comes back, reinstall the plugin (the two lines under "Removing it", then the two of "Quick start"). |
| Claude Code says: `Plugin option "python" isn't set` | The plugin's main part has not set its Python yet in this launch, or did not load. Type `/exit`, then start `claude` again in the terminal. If it comes back, run `claude --version`: Claude Code older than 2.1.335 is not supported (`claude update`), then reinstall the plugin. |
| "tool settings leave out Pause" (or Archive) | Not a hold. Type `/exit`, allow both tools again, start Claude Code again. |
| Anything else, and you want out | `/exit` or Ctrl-C twice always close Claude Code. |

## Updating

If Claude Code is open, type `/exit` first. Then:

```bash
claude plugin marketplace update grantwilliams-ai
```

```bash
claude plugin update five-moves@grantwilliams-ai
```

Then start Claude Code again. A held session is still held when you open it again after the update, except a hold that
could not be saved to disk (`/fm-status` says so): a restart may not find it again.

## Removing it

For each Archive you want to keep, type `/fm-status` in that conversation until it confirms the Archive and names the saved folder. Then type `/fm-open` to update the list.

```bash
claude plugin uninstall five-moves@grantwilliams-ai
```

```bash
claude plugin marketplace remove grantwilliams-ai
```

The plugin goes; its own folder stays: by default `~/.claude/five-moves/` (on Windows
`%USERPROFILE%\.claude\five-moves\`; `/fm-status details` shows the real one). It holds the sessions'
states, the record, the saved reports of `/fm-report`, the **Archive copies** of conversations with
their reading pages, and `saved-conversations.html`, one page that holds the reading views and opens by itself. To delete them, close every Claude Code
first. To keep the copies, move `archives/` (the raw files and each copy's own page) and `saved-conversations.html`. Moving only the one page keeps the views in it and not the raw files. Moving only `archives/` keeps the raw files; each copy's "All saved conversations" link looks for the list three folders up, so move the list with `archives/`, beside it, if you want that link. Where the browser can see only the one file it is handed, that link does not work: open the list with `/fm-open`. The exact commands for Linux and for PowerShell are on [removing saved copies](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/REMOVING_SAVED_COPIES.md). Claude Code also keeps
its own copy of the downloaded plugin in its plugin cache (`~/.claude/plugins/`); that is Claude Code's,
and an uninstall leaves it. If you kept the Five Moves data folder, a conversation held before the uninstall is held
again when the plugin is installed again; one `/fm-release` ends it.

## Help and more

Something wrong? Type `/fm-report` by itself in the message box and paste the block it shows into a new
issue at [github.com/grantwilliams-ai/five-moves/issues](https://github.com/grantwilliams-ai/five-moves/issues).
The block gives what usually settles it: the versions, your system, the session's state and the
plugin's own findings, and leaves out the rest (no word of the conversation, no paths, no ids;
[what is in it](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/REPORTING.md)). The form then
asks what you were doing, what you expected and what happened. If Claude Code will not start or the
install failed, open the issue without the block. Never send an Archive copy, a conversation or
`saved-conversations.html`: they hold your work. A vulnerability is not a public issue:
[SECURITY.md](https://github.com/grantwilliams-ai/five-moves/blob/main/SECURITY.md).

If you take the time to try Five Moves, I'll take the time to help you make it work. I'm committed to
making this work for anyone who wants to try it. — Grant Williams

More: [the front page](https://github.com/grantwilliams-ai/five-moves#readme), and in the repository's
`docs/`: [how it works](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/HOW_IT_WORKS.md),
[every known limit](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/LIMITS.md),
[testing](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/TESTING.md),
[using it on Windows](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/USING_ON_WINDOWS.md),
[the test kit on Windows](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/WINDOWS.md),
[the version history](https://github.com/grantwilliams-ai/five-moves/blob/main/docs/HISTORY.md).
