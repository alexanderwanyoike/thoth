# 2. Dependency injection by hand, with no container

**Status:** Accepted

## Context

Osiris's [ADR 0003](https://github.com/alexanderwanyoike/osiris/blob/dev/docs/adr/0003-ports-and-adapters.md)
already says that dependencies are passed to constructors, with no service
locator, no framework and no global state, and that composition happens only
at entry points.

Thoth did not follow it in the window. `Application` built its own adapters,
and its listening thread rebuilt the Harness each time the Engine reconnected.
It held the opencode adapter six times under six names (`skills`, `servers`,
`contexts`, `skill_list`, `saved`, `requests`), so a second Engine would have
meant changing the window. 37 lines of `main.py` checked `is None`, most of
them for parts that did not exist until the Engine connected.

The question was whether Thoth needs an IoC container to fix this.

## Decision

Dependency injection by hand. A class gets what it needs as constructor
arguments, typed as ports. It never builds an adapter, reads a global or looks
one up. One composition root, `thoth.bootstrap`, builds every adapter once and
passes each one in. Tests build the same objects with fakes, through the same
constructors.

Lifetimes are handled in plain code:

- One object for the whole app, such as the Engine connection, is built once
  in the composition root.
- An object per Conversation is made by a factory function that the
  composition root passes in.
- A reconnect swaps the Engine adapter inside the Engine connection object.
  The use cases keep their references and do not change.
- Until the Engine connects, a not-connected Engine stands in, so no code
  checks for `None`.

## Consequences

mypy strict checks every connection, because the composition root is ordinary
typed code. A missing or wrong dependency fails before the app starts. Every
connection can be read in one file.

The cost is that adding a dependency means editing the composition root by
hand. At Thoth's size, about 40 objects, that file stays around 150 to 200
lines.

Look at a container again when the composition root grows past about 300
lines, or when packages outside Thoth must add their own services. punq is
then the one to try: small, typed, MIT, and it needs no decorators in the
classes.

Not chosen, checked on 2026-12-02:

- **dependency-injector** (BSD-3) and **injector** (BSD-3): they add container
  classes and `@inject` decorators or `Provide[...]` markers to the classes
  themselves, which ties the domain to the container.
- **punq** (MIT): a good small container, but it resolves by type at run time,
  so a wiring mistake shows only when the app starts.
- **lagom** (MIT): no Python 3.14 support yet.
- **svcs** (MIT): its own docs call it a service locator, which Osiris's ADR
  0003 rules out.
