"""An admin password card on screen and the timer that updates its remaining time."""

from dataclasses import dataclass

from thoth.permissions import AdminRequest
from thoth.ui.admin_card import AdminCard


@dataclass
class AdminShown:
    """An admin password card on screen: what it asks, the card and the timer
    that updates its remaining time."""

    request: AdminRequest
    card: AdminCard
    lapse: int
    submitting: bool = False
