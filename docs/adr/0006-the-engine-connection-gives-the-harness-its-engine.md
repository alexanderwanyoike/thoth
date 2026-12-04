# 6. The Engine connection gives the Harness its Engine

**Status:** Accepted; supersedes the rule in
[0004](0004-the-harness-is-told-of-a-reconnect.md) that the window calls
`Harness.reconnect`

## Context

The Harness wrote the Thoth log inside its own methods. A second Engine
would then be logged only through the Harness, and the Harness mixed
deciding with keeping the record. The design wraps any Engine in a logged
Engine instead (a Decorator, in docs/ARCHITECTURE.md under Patterns).

The wrapper has to be made from each connect's Engine, and the Engine's
events have to pass through the same wrapper, so that it logs the events of
the sessions Thoth sent on. The window called `Harness.reconnect` with the
bare Engine, and the Engine connection read the events from the bare Engine.

## Decision

- On each connect, the Engine connection in `bootstrap` wraps the Engine in
  a `LoggedEngine`, calls `Harness.reconnect` with it, and then reads the
  Engine's events through it. The window no longer calls
  `Harness.reconnect`, and does not know whether the service restarted.
- The sessions Thoth works in are kept by the Engine connection, across
  connects, because a service that ran on still answers them. A session is
  Thoth's once Thoth sends in it or opens it again, until it is deleted or
  Thoth closes. The Harness logged only the Conversation on screen and those
  still answering, so a Conversation Thoth left and another program then
  continues is now logged too.
- The window still gets the bare Engine for its other ports: skills,
  connectors, the context window, saved rules and the requests that wait.

Not chosen, checked on 2026-12-04:

- **The window wraps the Engine:** the window builds no adapter and decides
  nothing, and the events would still come from the bare Engine.
- **The Harness wraps the Engine on reconnect:** the Harness would still
  know about logging, and the connection would read the events from the
  bare Engine, so they would not be logged unless it wrapped them too.

## Consequences

- A new Engine is logged with no code of its own.
- The window has one job less on each connect.
- What only the Harness knows is still logged by it for now: Go back, and
  the person's answers to approval cards and admin passwords.
