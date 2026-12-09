# 7. The Way in is JSON-RPC on local sockets

**Status:** Accepted

## Context

Thoth must continue its Conversations when the window closes. More than one
Screen can show a Conversation, including a Screen on a linked device. The
Engine connection, permissions and Thoth log must belong to one service, not
one copy per Screen.

## Decision

- The Thoth service has no GTK. Its GLib main loop owns the Conversations and
  handles the Way in. The window is a Screen and keeps its existing D-Bus
  name and Entry points.
- The Way in uses [JSON-RPC 2.0](https://www.jsonrpc.org/specification) with
  one JSON message per line. Requests get responses, and notifications carry
  changes to Screens. Hello is the first call and checks the protocol version.
- There are two Unix sockets in `$XDG_RUNTIME_DIR/osiris/harness/`, both with
  mode `0600`: `box.sock` for Screens on the box and `remote.sock` for the
  Osiris router. The box socket checks the peer's user with `SO_PEERCRED`.
  Everything on the remote socket counts as not on the box, regardless of
  what the caller says in Hello. Admin passwords can be answered on the box
  socket only.
- The service command is `/usr/bin/thoth-service`. The systemd user unit is
  `thoth.service` and restarts the service whenever it exits, unless
  systemd stopped it.
- The window keeps the D-Bus name `dev.osiris.Harness`, so Super+A, the
  applet, Appearance and the Cinnamon extension open it whether or not the
  service runs, and the window can say when Thoth cannot be reached. The
  service owns `dev.osiris.Harness.Service`. The askpass helper asks the
  admin password object there, so a sudo works with no window open. A notice
  click reaches the service, which passes it on to the window's
  `open-conversation` action.
- The Way in is a package outside the domain modules. Before the process
  split, the window uses an in-process adapter of the same client port.

## Not chosen

- D-Bus for the Way in: JSON-RPC keeps the protocol the same for the local
  window and the Osiris router. The existing D-Bus Entry points stay as they
  are.
- A single socket with a flag from the caller: a remote Screen could claim
  to be on the box. The socket used decides which policy applies.
- The service owning `dev.osiris.Harness` and passing the desktop actions on
  to a window under another name: Super+A then opened nothing while the
  service was down or restarting.

## Consequences

Closing a Screen does not stop a Conversation. The service owns each card,
which one Screen can answer once. Screens get the current Conversation with
its sequence number, then changes in order. A streamed word carries only
itself; a Screen adds it to its copy and reads the whole Conversation again
after a gap. A Screen that reconnects gets a fresh copy. Only the service holds the Engine's credentials.
