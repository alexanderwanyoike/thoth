from types import SimpleNamespace

#: For tests that send no attachments: each one is its own kept copy.
SAME_COPIES = SimpleNamespace(
    kept_copy=lambda sent, session: sent,
    sent=lambda session, message, attached: attached,
)

#: Stills for asking tests that send no video.
NO_STILLS = SimpleNamespace(stills=lambda video, into: (0.0, ()))
