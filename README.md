# Thoth

Thoth is the agentic development environment built into
[Osiris](https://osiris.alphaneuron.net/), a Linux desktop you can ask for
things. Press Super+A and it opens beside your desktop. Type what you want: an
app, a new look, a change to how your computer is set up. It does the work in
front of you and asks before anything it should not do alone.

![Thoth beside the desktop, having just built Focus Timer: the timer runs next to it, and its card offers Try and Install](docs/screenshots/home.png)

## What it does

- **Builds apps.** Ask for an app, say a focus timer, and Thoth writes it,
  tests it, has a reviewer check the change, and shows it on a card. Try it,
  then install it into the applications menu. It writes Python, C or C++,
  Rust, Go or JavaScript, and its apps follow the desktop's theme.
- **Changes the look.** Ask for a calm theme for working late, a pair of light
  and dark themes for a film you like, or a wallpaper painted by an image
  model, and the whole desktop changes with it.
- **Works beside you.** Expanded, it fills the screen. Next to the
  Conversation, the Canvas shows the code of what it writes, what each
  question changed, a terminal and a browser. Type `@` to add a file to a
  message and `/` to use a skill.
- **Asks first.** A command, or a change outside an app's own folder, waits on
  a card until you allow it. A command that needs the administrator password
  asks for it in the Conversation, and the password goes to sudo only. Turn on
  Allow everything when you trust the task.
- **Keeps a record.** Everything sent to a model and every action taken is
  kept in a log, as plain text you can read.

![Thoth expanded: the Conversation that made Focus Timer, beside cards for its folder, MCP servers, context and changes, and the app's code on the Canvas](docs/screenshots/agent.png)

## Yours

- **Your code.** Each app Thoth writes is a folder in `~/Code`, kept in git, so
  you can see every change and carry on in any editor.
- **Your model.** Thoth runs on [opencode](https://opencode.ai/), its Engine.
  Connect the AI provider you want, with your own account or key. Connect MCP
  servers to give it more tools.
- **Your settings.** Its instructions, permissions and models are plain text
  you can read and edit, and it asks before changing any of them.

## How it fits together

Thoth owns what it may do, how it shows its work and what it keeps. It rents
model access and the agent loop from the Engine, opencode, behind a port in
`thoth/engine/`. It gives the model two tool servers: the Osiris tools,
which Osiris ships and which change Themes, Skins, wallpapers and Programs,
and its own, which propose skills, paint pictures and say what Allow
everything lets run. `docs/HARNESS.md` describes it in full.

Thoth is built for Osiris only. It uses Osiris's code, installed from git at
the commit `pyproject.toml` names, and Osiris never uses Thoth's. The
decisions behind it are Osiris's
[ADRs](https://github.com/alexanderwanyoike/osiris/tree/dev/docs/adr) (0015 to
0021 above all); Thoth's own start at ADR 0001, in
[docs/adr](docs/adr/README.md). How
the code is built, and where it is going, is in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The words are defined in
[CONTEXT.md](CONTEXT.md). Older code and paths still call Thoth the Harness
(`HarnessLog`, `apps/harness/`); renaming them is planned.

```
thoth/              Thoth's core: Conversations, the Engine port and its
                    opencode adapter, the log, permissions, media
thoth/apps/         Thoth's own tool servers
thoth/resources/    the reviewer agent and skill given to the Engine
thoth/ui/           the GTK window
apps/harness/       the window's launchers and tool server, its Cinnamon
                    applet and extension, Skins and logos
provision/harness.py  installs the window, the launcher and the thoth package
packaging/          builds and releases the thoth pacman package
tests/              tests; tests/gtk drive the window headless under Xvfb
```

## Terminal test Screen

The Thoth service runs independently of the window. With the service started
and the package installed, use a terminal to reach the same Way in:

```
python -m thoth.bootstrap.terminal list
python -m thoth.bootstrap.terminal read SESSION
python -m thoth.bootstrap.terminal --remote watch SESSION
python -m thoth.bootstrap.terminal ask "Describe this Project" --session SESSION
python -m thoth.bootstrap.terminal stop SESSION
python -m thoth.bootstrap.terminal approve SESSION REQUEST once
python -m thoth.bootstrap.terminal form SESSION FORM '{"name":"Timer"}'
```

The client prints JSON. Watch prints the snapshot and subsequent changes;
press Ctrl+C to leave. If the service disconnects, run Watch again to get
a fresh snapshot. Use `--socket PATH` to select a different local socket.
Only the box Screen can answer an admin password card. The remote socket
reports "Approve on the box" and the minutes left.

The tests in `tests/gtk/test_terminal_end_to_end.py` and
`tests/gtk/test_terminal_window_survival.py` exercise the actual terminal,
service and GTK Screen with a fake Engine. CI runs both under Xvfb.

## Checks

```
pip install -e ".[dev]"
pip install --no-deps -r requirements-types.txt
ruff check . && ruff format --check . && lint-imports && vulture && pytest
mypy | mypy-baseline filter
complexipy && pyscn check --select deadcode,deps --max-cycles 0 thoth apps provision packaging
noqaexplain check thoth apps provision packaging tests
```

The GTK tests need a display, the GTK stack, and Osiris's theme engine. The
engine is not in the osiris package yet. On a machine, the window's `look.py`
finds it in `/usr/share/osiris/themes`; for the tests, put an Osiris checkout's
`shell/themes` on the path. CI also starts a session bus and sets GTK's
environment for a machine with no desktop; see the `gtk` job in
`.github/workflows/ci.yml`.

```
PYTHONPATH=../osiris/shell/themes xvfb-run -a -s "-screen 0 1920x1080x24 -crtcs 1@1920x1080" pytest tests/gtk
```

## Package

Thoth reaches a machine as the `thoth` pacman package, described in
`thoth/packaging.py`. To build it on Arch, as a normal user:

```
python3 packaging/build.py
```

## Licence

GPL-3.0-or-later, as Osiris.
