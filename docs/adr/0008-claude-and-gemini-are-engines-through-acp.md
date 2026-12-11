# 8. Claude and Gemini are Engines through ACP

**Status:** Accepted; replaces the choice of the Claude Agent SDK in
[Osiris ADR 0021](https://github.com/alexanderwanyoike/osiris/blob/dev/docs/adr/0021-each-vendors-models-run-on-its-own-agent.md)

## Context

A person with a Claude or Gemini plan wants to use it in Thoth. Both
companies allow this only through their own unmodified program, signed in
by the person, while a person is typing. Thoth must not hold their sign-in
or send their plan's requests itself.

Osiris ADR 0021 chose the Claude Agent SDK, a library for Claude alone. Since
then, both programs speak the Agent Client Protocol (ACP): Antigravity's
`agy acp` has it built in, and Claude Code has an adapter, maintained by
Anthropic, Zed and JetBrains (`@agentclientprotocol/claude-agent-acp`). A
spike on 2026-12-10 ran both through the Python ACP client: sessions,
streamed answers, tool calls, approval requests, the model list, the plan's
limits and the person's own Skills all came through.

## Decision

- Claude and Gemini are Engines through one ACP adapter, built by data: the
  command that starts the Agent CLI, its name, and what it can do. A third
  ACP Engine is data, not code.
- Thoth starts the Agent CLI, unmodified, as a child process and talks ACP on
  its standard input and output, with the `agent-client-protocol` Python
  library (Apache-2.0). The Agent CLI keeps its own sign-in and settings.
- Thoth never starts a question on a plan unless a person asked it.
- Opencode stays an Engine through its own HTTP adapter.

Not chosen, checked on 2026-12-10:

- **The Claude Agent SDK** (Osiris ADR 0021): it serves Claude only, so
  Gemini would need a second adapter of its own.
- **Opencode for Claude and Gemini:** it would need the plan's sign-in in
  opencode, which neither company allows.

## Consequences

- Claude and Gemini share one adapter, one set of tests and one set of
  fixes.
- Thoth depends on the ACP library and on each Agent CLI's ACP support. A
  change there is a change in an adapter, behind the Engine port.
- The person installs, signs in to and updates each Agent CLI from
  Providers.
