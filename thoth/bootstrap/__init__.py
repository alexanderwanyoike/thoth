"""The composition root. It builds the adapters and passes each one in
through a constructor (Thoth ADR 0002). Today it builds the Engine
connection and starts the window from main.py; the window still builds its
other adapters.

This file imports nothing, so code that uses the Engine connection does not
load the window, and GTK with it, through main.py.
"""
