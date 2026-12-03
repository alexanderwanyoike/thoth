# 5. The Harness is built before the Engine connects

**Status:** Accepted; supersedes the rule in
[0004](0004-the-harness-is-told-of-a-reconnect.md) on when the Harness is
built

## Context

ADR 0004 had the window build the Harness on the first connect, with a
maker from the composition root. Until then the window had no Harness and no
Engine parts. It checked for `None` before each use, in about 40 places,
and a question asked then was dropped. Each check was a place to forget one.

The Null Object in docs/ARCHITECTURE.md is the planned answer: a
not-connected Engine stands in until the real one connects.

## Decision

- The composition root builds a stand-in connection, `NotConnected`. Its
  Engine and Accounts list nothing and change nothing, and they refuse what
  needs a running service.
- The composition root builds the Harness once, at start, on the stand-in
  Engine, and gives it to the window with the stand-in connection. The
  window uses the stand-in's parts until the Engine connects.
- Each connect, the first too, calls `Harness.reconnect`, as ADR 0004 says
  for the later ones.
- A Harness built before the Engine connects holds a question until the
  first reconnect, then sends it. The window asks off its main loop, so the
  wait does not stop the window.

## Consequences

- The window has no checks for a missing Harness or Engine part.
- A question asked before the Engine connects is sent once it connects.
  Before, it was dropped.
- An Entry point given before the Engine connects starts at once.
- Before the Engine connects, the model menu opens with no models, and the
  Providers page opens with no Providers. Before, they did not open.
- If the Engine never connects, a question asked before stays shown as
  waiting. Stop does not take it back, as the stand-in has nothing to stop.

Not chosen, checked on 2026-12-03:

- **Keep the window's checks for `None`**: about 40 of them, and each new
  use of the Engine needs one more.
- **Queue the question in the window and send it on connect**: the window
  would decide, and the Harness already holds what a question needs.
