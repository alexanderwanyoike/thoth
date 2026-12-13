from types import SimpleNamespace

#: For tests about asking, not about picks: whatever was picked is offered.
EVERY_PICK = SimpleNamespace(unpicked=lambda *_: None)
