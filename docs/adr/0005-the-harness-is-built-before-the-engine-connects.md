# 5. The Harness is built before the Engine connects

**Status:** Accepted; supersedes two rules in
[0004](0004-the-harness-is-told-of-a-reconnect.md), on when the Harness is
built and that only later connects reconnect

## Context

ADR 0004 had the window build the Harness on the first connect, with a
maker from the composition root. Until then the window had no Harness and no
Engine parts. It checked for `None` before each use, in about 40 places,
and a question asked then was dropped. Each check was a place to forget one.

The Null Object in docs/ARCHITECTURE.md is the planned answer. A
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
  wait does not stop the window. Questions take turns in the order they
  reach the Harness, so the first one opens and names the Conversation and
  reaches the Engine first.

## Consequences

- The window has no checks for a missing Harness or Engine part.
- A question asked before the Engine connects is sent once it connects.
  Before, it was dropped.
- An Entry point given before the Engine connects starts at once.
- Questions are sent one at a time, also after the Engine connects. A
  question, or a cut-in, waits until the Engine has taken the one before
  it, which is one short request.
- Before the Engine connects, the settings page opens, with no Providers.
  Before, it did not open. A page opened then keeps the stand-in Accounts
  after the Engine connects, so a sign-in there fails with no message until
  the page is opened again. The model menu opens with an empty list, as
  before.
- Before the Engine connects, the @ picker, the Conversation panel and the
  Canvas fill from the stand-in, where before they waited. A notification
  clicked then marks its Conversation read and opens nothing, and the footer
  says "The Engine has not connected yet." in place of "Starting the
  Engine...".
- Stop does not take back a question asked before the Engine connects. It
  is sent once the Engine connects, and if the Engine never connects, it
  stays shown as waiting.

Not chosen, checked on 2026-12-03:

- **Keep the window's checks for `None`**: about 40 of them, and each new
  use of the Engine needs one more.
- **Queue the question in the window and send it on connect**: the window
  would decide, and the Harness already holds what a question needs.
