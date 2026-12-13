from types import SimpleNamespace

#: For tests that send no attachments: each one is its own kept copy.
SAME_COPIES = SimpleNamespace(
    kept_copy=lambda sent: sent, sent=lambda session, message, attached: attached
)
