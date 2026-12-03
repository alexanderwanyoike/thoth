# Thoth - Project Context

Thoth is the Harness: the AI built into Osiris. It moved here from the osiris
repository and is built for Osiris only. See [README.md](README.md) for the
layout and [CONTEXT.md](CONTEXT.md) for the words; use them as defined there.
The decisions behind it are Osiris ADRs 0015 to 0021 and Thoth's own ADRs in
[docs/adr](docs/adr/README.md).

## Hard rules

- **One way only.** Thoth may use Osiris's code; Osiris never uses Thoth's. The
  contracts in `.importlinter` hold Thoth to Osiris's lower layers.
- **No bash that we author.** Every process is spawned as an argv array through
  Osiris's process adapter, never `bash -c` or `shell=True`.
- **No emojis** in code, configs, docs, commit messages or PR descriptions.
- **Research before implementation.** Do not guess an API, a flag or a format.

## Architecture

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) before writing code. Its
"Where we are" table says which parts are done; new code follows the design
even where old code does not yet.

- **Where code goes.** New code goes in the module that owns its data, in the
  layer it belongs to: `adapters`, `application`, `ports` or `domain`. A layer
  imports only the layers below it. A module uses another only through its
  `__init__.py`.
- **Dependencies come in through constructors**, typed as ports. Only
  `thoth.bootstrap` builds adapters. No container, no globals, no lookups
  ([Thoth ADR 0002](docs/adr/0002-dependency-injection-by-hand.md)).
- **The window draws and decides nothing.** Logic goes in a use case or a
  presenter, both plain Python.
- **A new Engine or Media provider** is a new adapter registered by name in
  `thoth.bootstrap`
  ([Thoth ADR 0003](docs/adr/0003-extension-points-are-typed-registries.md)).
- **A pattern only for a problem the code has.** The patterns in use, and
  why, are in the doc.
- **Docs move with the code.** A PR that changes the design updates
  `docs/ARCHITECTURE.md` and its "Where we are" table.

## Engineering discipline

- Strict red, green, refactor: one behaviour per cycle, a failing test first,
  committed on its own, then the least code that passes it. The GTK layer too:
  drive widgets headless under Xvfb.
- Atomic commits: a failing test, the code that passes it, a refactor, a
  rename and a formatting change are separate commits. Commit messages say why.
- ruff (complexity 10), mypy --strict through mypy-baseline, lint-imports,
  vulture, pytest, complexipy, pyscn check and noqaexplain all pass before a
  PR, run as CI does.
- Runtime paths stay where they were in Osiris (`~/.config/osiris/harness`,
  `~/.local/share/osiris/harness`, `/usr/share/osiris/harness`, the D-Bus
  name `dev.osiris.Harness`), so a machine moving to this repository's
  package keeps the person's data.
