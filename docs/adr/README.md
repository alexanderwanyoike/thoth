# Architecture decision records

One file per decision about how Thoth is built. Each records what was decided,
what it was decided against, and what it costs.

A record does not change once accepted. If a decision changes, write a new
record that supersedes it and say so in both.

Thoth started inside the osiris repository. The decisions from that time stay
there as Osiris's records, above all
[0003 (ports and adapters)](https://github.com/alexanderwanyoike/osiris/blob/dev/docs/adr/0003-ports-and-adapters.md),
[0004 (configuration is data)](https://github.com/alexanderwanyoike/osiris/blob/dev/docs/adr/0004-configuration-is-data.md)
and 0015 to 0021. Thoth's own records start here, at 0001.

| | Decision | Status |
|---|---|---|
| [0001](0001-a-modular-monolith-with-layers-in-each-module.md) | A modular monolith, with layers in each module | Accepted |
| [0002](0002-dependency-injection-by-hand.md) | Dependency injection by hand, with no container | Accepted; its reconnect rule superseded by 0004 |
| [0003](0003-extension-points-are-typed-registries.md) | Extension points are typed registries, not plugins | Accepted |
| [0004](0004-the-harness-is-told-of-a-reconnect.md) | The Harness is told of a reconnect | Accepted; when the Harness is built superseded by 0005, who tells it by 0006 |
| [0005](0005-the-harness-is-built-before-the-engine-connects.md) | The Harness is built before the Engine connects | Accepted |
| [0006](0006-the-engine-connection-gives-the-harness-its-engine.md) | The Engine connection gives the Harness its Engine | Accepted |
| [0007](0007-the-way-in-is-json-rpc-on-local-sockets.md) | The Way in is JSON-RPC on local sockets | Accepted |
| [0008](0008-claude-and-gemini-are-engines-through-acp.md) | Claude and Gemini are Engines through ACP | Accepted |
| [0009](0009-each-conversation-calls-its-own-engine-through-a-router.md) | Each Conversation calls its own Engine through a router | Accepted |
