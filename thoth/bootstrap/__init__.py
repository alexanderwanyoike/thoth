"""The composition root. It is the only place that builds adapters, and it
passes each one in through a constructor (Thoth ADR 0002). It is empty
until the window's Application stops building its own.
"""
