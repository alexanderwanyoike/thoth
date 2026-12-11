# 9. Each Conversation calls its own Engine through a router

**Status:** Accepted; adds to [0006](0006-the-engine-connection-gives-the-harness-its-engine.md); the Engines it routes to are in [0008](0008-claude-and-gemini-are-engines-through-acp.md)

## Context

Claude and Gemini come to Thoth as Engines of their own, beside opencode.
The Harness held one Engine and sent every call to it. A Conversation opened
on a Claude model must stay on Claude, and the history and the running
Conversations must come from every Engine. A restart of one Engine took the
answers, cards and cut-ins of all Conversations with it.

## Decision

- The Engine router (`thoth/engine/application/engine_router.py`) has the
  calls the Harness makes (`EngineCalls`). A new Conversation opens on the
  Engine of its model, or opencode with no model. Every later call goes to
  the Engine that holds the Conversation. The history and the running
  Conversations are those of every Engine, and each one listed is
  remembered with its Engine. A Conversation the router has not seen is on
  opencode, as every Conversation from before was.
- Each model names its Engine (`ModelRef.engine`), so the router needs no
  table of models.
- The Harness is built once on the router. Each Engine keeps its own
  connection; each connect puts that Engine in the router, and the Harness
  then forgets only the Conversations that were on it.
- Each live Conversation takes its Engine's name and abilities from the
  router.
- Sudo trust takes the processes of every connected Engine.

Not chosen, checked on 2026-12-11:

- **One Harness per Engine:** the window, Auto mode, the cards and the
  history would then need to know how many Harnesses there are.
- **A table from model to Engine in the router:** the model list already
  comes from each Engine, which knows its own models.

## Consequences

- The calls of a new Engine need no change above the router. Its
  connection, its process for sudo trust and its tool servers are still
  wired in bootstrap and the Harness; the Claude card does that for Claude.
- Only bootstrap knows the router; the Harness sees one set of Engine calls.
- The window's other ports (skills, connectors, saved rules) are still
  opencode's alone. The cards that bring Claude and Gemini decide each one.
