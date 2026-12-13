class AttachmentRefused(ValueError):
    """The Engine will not take an attachment; the message says why, for the
    person. A ValueError, so the Way in passes the reason to the Screen."""
