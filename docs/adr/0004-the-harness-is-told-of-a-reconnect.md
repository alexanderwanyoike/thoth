# 4. The Harness is told of a reconnect

**Status:** Accepted; supersedes the reconnect rule in
[0002](0002-dependency-injection-by-hand.md).
[0005](0005-the-harness-is-built-before-the-engine-connects.md) replaces its
rule on when the Harness is built and its rule that only later connects
reconnect. [0006](0006-the-engine-connection-gives-the-harness-its-engine.md)
replaces its rule that the window calls `Harness.reconnect`.

## Context

ADR 0002 said a reconnect swaps the Engine adapter inside the Engine
connection, where the use cases cannot see it, so they keep their references
and do not change.

The Harness holds state that belongs to one opencode service: the answers it
is running, the actions held for the person, the cut-ins and the tool
servers attached to it. When the service restarts, all of that is gone with
the old process. A swap the Harness cannot see would keep it, so the
Harness would wait on answers that never end and hold cards nothing can
answer.

The Engine connection also connects again when its event stream ends or a
handler fails while the service runs on. Then that state is still live,
except for what happened in the seconds before the next connect, as the
stream does not replay missed events.

## Decision

- The Harness is built once, by a maker the composition root gives the
  window, on the first connect.
- On each later connect the window calls `Harness.reconnect(engine,
  restarted=...)`. The connection says whether the service is a new one: the
  opencode connector compares the service it finds (address, password and
  process id) with the last one. On the VM on 2026-12-03, a restart kept the
  address and password and changed the process id.
- On a restart the Harness forgets what died with the old service and keeps
  the session, its folder, the model and the log, as opencode keeps its
  sessions on disk. On a cut stream it only takes the new adapter.

## Consequences

- After the service restarts, the next question goes on in the same
  Conversation. Before, it opened a new session.
- The window keeps its own state across a restart. It does not yet end a
  turn that was under way when the service died, or take back a card the
  Harness forgot; that is a follow-up.
- After a cut stream, an answer that ended in the seconds before the next
  connect stays marked as running until the next answer in its Conversation
  ends.
  Asking the Engine which sessions are busy would close that gap; it waits
  for the Engine's ports.
- If opencode does not record its process id, a restart looks like a cut
  stream. The Harness then keeps the answers it was running, the actions it
  held for the person and the cut-ins, which died with the old service.
- The Harness has one method that knows about connections. The other use
  cases still keep their references and do not change.

Not chosen, checked on 2026-12-03:

- **Swap the adapter where the Harness cannot see it** (ADR 0002's rule): it
  keeps the state that died with a restarted service.
- **Rebuild the Harness on each connect** (with the old session): it also
  loses the live state of a service that ran on.
- **Count a connect with no process id as a restart**: then each cut
  stream counts as a restart, and the live answers of a service that ran on
  are lost.
- **Tell a restart by a new address or password**: a restart keeps both.
