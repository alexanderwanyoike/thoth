from thoth.media.domain.error import MediaError


class NotSpent(MediaError):
    """A Media provider refused a picture before it spent anything, so the
    picture does not count against the daily limit."""
