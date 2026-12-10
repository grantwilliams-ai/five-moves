# Contributing

Five Moves, v1.24. Grant Williams and Claude, with heavy assistance from other frontier AI models.

Be decent. A short note is enough. The plugin's icon is drawn by `five-moves/.claude-plugin/make_icon.py`. You do not need to run it.

The offer's words are not for a pull request to edit. They are Grant Williams's, and the pages keep them as they are.

## Do not test against your own Claude Code

The kit gives each case an empty config folder and home of its own. Do not install a trial build into the Claude Code you use for your own work. [docs/TESTING.md](docs/TESTING.md) has the commands. On Windows, the short guide is [docs/WINDOWS.md](docs/WINDOWS.md).

## A green check is not the whole kit

A push or a pull request runs the offline half only (`kit/offline.py` on Linux): the offline tests, the reading page's tests, and the two validations. It has not run the kit. The check is named for that. The workflow file is still called "Test Five Moves", which is easy to misread.

The full kit is about forty minutes. A change to the hold needs a "Linux full check" before it is merged. Say so in the pull request. How the GitHub runs are chosen is in [docs/TESTING.md](docs/TESTING.md).

The dry run needs the project's own Claude Code 2.1.336 file, checked by SHA-256. Skip it if you do not have that file. The kit does not need it.

On Windows, group I (install, update, removal) runs with the network on. The short guide says how to leave it out.

## Issues

Do not open an issue with an Archive copy, a conversation, or `saved-conversations.html`. They hold your work. Type `/fm-report` and paste that block, as [docs/REPORTING.md](docs/REPORTING.md) says.

A vulnerability is not a public issue. See [SECURITY.md](SECURITY.md).
