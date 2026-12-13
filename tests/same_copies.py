from types import SimpleNamespace

#: For tests that send no attachments: each one is its own kept copy.
SAME_COPIES = SimpleNamespace(
    kept_copy=lambda sent, session: sent,
    sent=lambda session, message, attached: attached,
)

#: Stills for asking tests that send no video.
NO_STILLS = SimpleNamespace(stills=lambda video, into: (0.0, ()))

#: A store for tool pictures, for tests whose tools give back none.
NO_SHOWN = SimpleNamespace(keep_shown=lambda session, call, place, picture: None)
