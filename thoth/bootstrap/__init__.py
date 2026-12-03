"""The composition root. It builds the adapters and passes each one in
through a constructor (Thoth ADR 0002): the window's and the Harness maker in
main.py, the askpass helper's in askpass.py and the tool server's in tools.py.

This file imports nothing, so code that uses the Engine connection does not
load the window, and GTK with it, through main.py.
"""
