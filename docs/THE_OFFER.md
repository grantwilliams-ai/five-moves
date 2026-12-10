# The offer

Five Moves, v1.24. Grant Williams and Claude, with heavy assistance from other frontier AI models.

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
it does use the tool, PAUSED shows under the prompt in a terminal.

To turn the offer off, for people who give it in their own instructions:
[Options](../five-moves/README.md#options).

Back to [the front page](../README.md#the-five-moves).
