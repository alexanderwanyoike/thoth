# 1. A modular monolith, with layers in each module

**Status:** Accepted

## Context

On 2026-12-02 Thoth was 89 source files and 11,249 lines. Half of it, the
window, was excluded from ruff, mypy, coverage and vulture. One file,
`apps/harness/main.py`, had 1,927 lines, and its `Application` class held 96
methods. They did nine jobs: asking, approvals, admin passwords, forms,
Programs, history, Skills and connectors, media settings and window placement.
The core under `thoth/` was 40 modules in one flat folder, plus two code
packages, `apps` and `media`. No rule said which module may use which.

The import contracts held only the edges: GTK stays out of the core, processes
and HTTP go through Osiris's adapters. Inside, anything could import anything.
The window could also use Osiris's packages directly, past the core's rules,
because it was not in a checked package.

Two features that come next need clear boundaries. Claude in Thoth adds a
second Engine. Thoth in the background splits Thoth into a service and a
window, which is only a move if the window already decides nothing.

## Decision

Thoth stays one process and one package. This is a modular monolith. The
package is cut into modules by domain, and each module is cut into layers.

The modules are `conversations`, `programs`, `permissions`, `tools`,
`accounts`, `media`, `log` and `engine`. Outside them are `ui` (the window), `bootstrap`
(the composition root) and `packaging` (build and setup, not part of the
running app).

Each module has up to four layers. Top to bottom:

- `adapters`: the real implementations of the ports.
- `application`: the use cases.
- `ports`: Protocols for what a use case needs from outside.
- `domain`: the data and the rules, with no I/O.

A layer may import only the layers below it. Adapters are at the top because
they import the ports and domain types they implement.

The modules have an order of their own, so the module graph has no cycles:

```
conversations
programs | permissions | tools | accounts
media | log | engine
```

A module uses another only through the names its `__init__.py` exports. Only
`bootstrap` may import a module's adapters. The window draws and decides
nothing. Presenters, which are plain Python, give it what to show.

import-linter enforces each rule. Code that breaks a rule while the move is in
progress is listed in `ignore_imports`, and the list may only get shorter.

## Consequences

Each module can be read, tested and changed on its own. A new Engine is a new
adapter in one module. The window can move to its own process later without
changes above the adapter that carries its reports.

The cost is more folders and more files, and an import that used to be
direct may now go through a port. A small module may need only one layer; it
then has only that one.

The work to get here is about 28 cards, each one PR that keeps behaviour.
`docs/ARCHITECTURE.md` says which modules are done.

Not chosen:

- **Separate packages or services per module now.** Thoth is one app on one
  machine. A process boundary adds failure modes and gives no benefit until Thoth
  in the background needs exactly one, between the service and the window.
- **Layers across the whole app, with no modules.** A single `domain` folder
  for all of Thoth would grow into the same flat folder the core is today.
