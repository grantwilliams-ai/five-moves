# Using Five Moves on Windows

Five Moves, v1.24. Grant Williams, with heavy help from AI models made by several companies.

This page is for using the plugin on Windows. People who test the plugin use another page,
[WINDOWS.md](WINDOWS.md). That page is not part of installing.

Install it with the two lines on the [front page](../README.md#install). Open PowerShell first if you are
not already in it: press the Windows key, type `PowerShell`, and press Enter. Command Prompt is not that
window. Windows Terminal is fine if its shell is PowerShell. Use Claude Code in the terminal, or in the Claude desktop app
after one start in the terminal (the front page's install steps include it). VS Code has not been tried with
Five Moves. If the second install line fails because Claude Code is older than 2.1.335, the
front page says what to do.

The person can reopen an archived session by typing `/fm-release`. In a terminal, Ctrl+C does not copy. It
clears the box, and pressing it twice closes Claude Code. Select the text with the mouse, then right-click
and choose Copy. On Windows Terminal, Ctrl+C copies only when text is already highlighted with the mouse.

## What it needs on Windows

- **Claude Code 2.1.335 or later**, found by its name. If the terminal says "claude is not recognized",
  see [below](#if-the-terminal-says-claude-is-not-recognized). If you have just
  installed Python and the plugin does not find it, close every terminal window and open a new one, then
  start Claude Code again.
- **Git for Windows** ([git-scm.com/downloads/win](https://git-scm.com/downloads/win)). Claude Code uses it to
  fetch the plugin. If the first install line ends with an error that the marketplace could not be added,
  Git could not read the repository: check that `git --version` works in a new terminal window.
- **Python 3.10 or later**, from [python.org/downloads](https://www.python.org/downloads/). The installer's
  default options work; Python does not need to be on your PATH. The front page's install line for Windows starts
  the `py` launcher's newest Python 3 (python.org's installer and the install manager put `py` in), which checks
  that it is 3.10 or later and then installs Five Moves with itself as the Python setting.
  The Windows line, before its check that Python gives its full path was added, was run on the project's Windows 11 laptop (Windows PowerShell 5.1, Claude Code 2.1.341): with `py`; without `py`, where nothing was installed; with a Python whose path has a space; and with `claude` as a `.cmd` file in a folder with a space. The line as it is now was then run there as well (2026-12-10), and by hand on 2026-12-11. A Python older than 3.10 was not tried there.
  If PowerShell says `py` is not recognized, or the line says the Python is too old, nothing is installed:
  install Python 3.10 or later and run the line again in a new terminal window, or install with the plain line,
  `claude plugin install five-moves@grantwilliams-ai`. After the plain line the first start in the terminal looks for Python:
  the `py` launcher, then `python` and `python3` on the PATH, then python.org's own folders
  (such as `%LOCALAPPDATA%\Programs\Python\Python313`). It does not look in the install manager's folders
  (`%LOCALAPPDATA%\Python\`). Set "Python 3 program" by hand there: `claude plugin install five-moves@grantwilliams-ai --config python=PATH`, with PATH replaced by that full path, and the whole `"python=PATH"` in double quotes if the path holds a space.
  It saves the one it found. A Python from the Microsoft Store may be found too, if it passes the plugin's checks, but that way has not been tried on Windows yet.
  A Store stand-in, or a Python 2, that does not start does not hide "older than 3.10" or "inside the folder".

### If the terminal says "claude is not recognized"

Claude Code's own installer puts `claude.exe` in `%USERPROFILE%\.local\bin` and does not add that folder
to your PATH (it says so once, under "Setup notes"). In PowerShell, not Command Prompt, run:

```powershell
Test-Path "$env:USERPROFILE\.local\bin\claude.exe"
```

- **It prints `True`:** Claude Code is installed, and only its folder is missing from the PATH. This line
  makes the window you are in find it at once:

  ```powershell
  $env:Path += ";$env:USERPROFILE\.local\bin"
  ```

  For every later window, run these two lines once (from Anthropic's page
  [Verify your PATH](https://code.claude.com/docs/en/troubleshoot-install#verify-your-path)), then close
  every terminal window, all of Windows Terminal and not just a tab, and open a new one:

  ```powershell
  $currentPath = [Environment]::GetEnvironmentVariable('PATH', 'User')
  [Environment]::SetEnvironmentVariable('PATH', "$currentPath;$env:USERPROFILE\.local\bin", 'User')
  ```

- **It prints `False`:** Claude Code is not installed in that folder. Install it with Anthropic's own
  steps (their [troubleshooting page](https://code.claude.com/docs/en/troubleshoot-install) has them), then
  run the Test-Path line again.

## Where its files are

Everything the plugin keeps is in `%USERPROFILE%\.claude\five-moves\`: the sessions' states, the record,
the Archive copies (`archives\`) with their reading pages, and `saved-conversations.html`.
`/fm-status details` names the real place. If your `.claude` folder is inside OneDrive, Archive copies may
say NOT saved (see [LIMITS.md](LIMITS.md)); Pause and Archive hold either way.

`/fm-open` writes `saved-conversations.html` and asks Windows to open it the way a double-click would, in
the program Windows opens web pages with. It is one page: the list, and under it the reading view of each
conversation, with links inside the page only. It is made only then. A file you open by hand may be older
than the last Archive until the next `/fm-open`. The page says it contains private conversation.

## Common messages

| What you see | What to do |
|---|---|
| "claude is not recognized" | Claude Code's folder is not on your PATH: [the lines to run](#if-the-terminal-says-claude-is-not-recognized). |
| The first install line ends with an error, the marketplace could not be added | Git could not read the repository. Install Git for Windows, open a new terminal window, and run the line again. |
| "SSH clone failed, retrying with HTTPS" | Normal without a GitHub SSH key. If the retry finishes, go on. |
| "py is not recognized", or "Five Moves needs Python 3.10 or later; this one is …", at the second install line | Nothing was installed. Install Python 3.10 or later from python.org, open a new terminal window, and run the second line again. Or install with the plain line, `claude plugin install five-moves@grantwilliams-ai`, then open a terminal, type `claude`, then type `/fm-status`; when it says ACTIVE, type `/exit`. Do this before you use the desktop app. |
| "Five Moves needs Python 3 and found none it can use" | Install Python 3.10 or later from python.org, then start Claude Code again. |
| "Five Moves found only Python older than 3.10" | Install Python 3.10 or later, then start Claude Code again. This still shows when another candidate, such as the Store stand-in, did not start. |
| "set Python 3 program" (the step in a message) | The message gives the command: `claude plugin install five-moves@grantwilliams-ai --config python=PATH`, with PATH the full path, and the whole `"python=PATH"` in double quotes if the path holds a space. |
| "Five Moves needs one start in a terminal first" on a `claude -p` run | Open a terminal, type `claude`, then type `/fm-status`. When it says ACTIVE, type `/exit`. That is needed on a new computer, and after you remove the plugin and install it again. |
| "... is a starter or a wrapper, not the Python program itself" | Run the line the message gives. It names the program the starter (`py.exe`, say) runs. |
| "... is on a network path" or "is written in Windows' long-path or device form" | Set a Python on this computer's own disk, written plainly (starting `C:\`). |
| Anything else | The full list is on [the plugin's page](../five-moves/README.md#what-you-see-what-to-do). `/exit` or Ctrl-C twice always close Claude Code. |

Something wrong? Type `/fm-report` by itself and paste the block into a new issue (the front page's
[Help](../README.md#help)).
