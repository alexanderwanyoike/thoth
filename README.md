# Thoth

Thoth is the AI built into [Osiris](https://osiris.alphaneuron.net/), a Linux
desktop you can ask for things. Asking is how things get done: Thoth builds the
Programs a person needs and changes the desktop for them, on the person's own
choice of model. In the code it is called the Harness; the person sees it
called Osiris.

Thoth is built for Osiris only. It uses Osiris's code, installed from git at
the commit `pyproject.toml` names, and Osiris never uses Thoth's.

## Layout

```
thoth/              the Harness: Conversations, the Engine port and its
                    opencode adapter, the Harness log, permissions, media
thoth/apps/         Thoth's own tool servers: proposing a skill, the picture
                    tools and what auto mode lets run
thoth/resources/    the reviewer agent and skill given to the Engine
apps/harness/       the GTK window, its Cinnamon applet and extension, Skins
provision/harness.py  installs the window, the launcher and the thoth package
tests/              tests; tests/gtk drive the window headless under Xvfb
```

`docs/HARNESS.md` describes how it works. The decisions behind it are
Osiris's ADRs, in the
[osiris repository](https://github.com/alexanderwanyoike/osiris/tree/dev/docs/adr)
(0015 to 0021 above all); new decisions start at ADR 0001 here. The words are
defined in [CONTEXT.md](CONTEXT.md).

## Checks

```
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && lint-imports && vulture && pytest
```

The GTK tests need a display, the GTK stack, and Osiris's theme engine. The
engine is not in the osiris package yet. On a machine, the window's `look.py`
finds it in `/usr/share/osiris/themes`; for the tests, put an Osiris checkout's
`shell/themes` on the path.

```
PYTHONPATH=../osiris/shell/themes xvfb-run -a -s "-screen 0 1920x1080x24" pytest tests/gtk
```

## Package

Thoth reaches a machine as the `thoth` pacman package, described in
`thoth/packaging.py`. To build it on Arch, as a normal user:

```
python3 packaging/build.py 0.1.0
```

## Licence

GPL-3.0-or-later, as Osiris.
