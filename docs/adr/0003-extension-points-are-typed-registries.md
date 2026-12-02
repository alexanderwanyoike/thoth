# 3. Extension points are typed registries, not plugins

**Status:** Accepted

## Context

Thoth is known to vary in four places:

| Extension point | Port | Today | Known next |
|---|---|---|---|
| Engine | Engine, Accounts | opencode | Claude Code (Claude in Thoth), Antigravity (Gemini in Thoth) |
| Media provider | ImageMaker, ModelCatalog | FAL | none planned; the ports exist |
| Skin | a CSS file | Bubbles, Transcript, Studio | more Skins |
| Tool server | an MCP command | the Osiris tools, Thoth's own tools | the person's connectors |

Adding one should be a new adapter or a new file, with no change to code that
works. The question was how Thoth finds them.

## Decision

- **Engines and Media providers** register in the composition root under a
  name, in a typed registry such as `dict[str, Callable[..., Engine]]`. The
  Engine router picks an Engine by the Conversation's model.
- **Skins and tool servers** stay data, read from files, as
  [Osiris ADR 0004](https://github.com/alexanderwanyoike/osiris/blob/dev/docs/adr/0004-configuration-is-data.md)
  says.
- **What a person adds** (tools, Skills) arrives as MCP servers and Skill
  files. These are open formats Thoth already reads, so Thoth has no plugin
  API of its own.

An extension point needs a second real use, today or planned in a feature, or
a port that already exists. Media providers have no second use planned, but
their ports came with FAL.

## Consequences

A new Engine is one adapter and one line in the composition root. mypy checks
that it implements the port. Every Engine Thoth can use is listed in one
place.

The cost is that an Engine must ship inside Thoth. A package outside Thoth
cannot add one.

Revisit when packages outside Thoth must add Engines. Python entry points
would then be the way.

Not chosen, checked on 2026-12-02:

- **Python entry points** (`importlib.metadata`): made for other packages that
  install their own plugins. They need installed package metadata, and what
  they load is untyped.
- **pluggy** (MIT, pytest's plugin system): made for many plugins that all
  answer the same call. Thoth picks one adapter of a few.
