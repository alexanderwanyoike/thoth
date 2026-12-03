"""The composition root. It is the only place that builds adapters, and it
passes each one in through a constructor (Thoth ADR 0002). Today it builds
the Engine connection and starts the window from main.py; the window still
builds its other adapters.

This file imports nothing: the window imports the Engine connection from
this package, and main.py imports the window.
"""
