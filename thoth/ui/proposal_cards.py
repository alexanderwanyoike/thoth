"""The card a Skill the model proposed shows under its answer, and keeping
or declining it."""

from collections.abc import Callable

from gi.repository import Gtk

from thoth.proposals import Proposal
from thoth.ui.proposal_card import ProposalCard
from thoth.ui.tool_work import SkillWork


class ProposalCards:
    def __init__(self, jobs: SkillWork, *, redraw: Callable[[], object]) -> None:
        self._jobs = jobs
        self._redraw = redraw

    def card(self, proposal: Proposal) -> Gtk.Widget:
        decided = self._jobs.decided(proposal.name)
        return ProposalCard(
            proposal, decided, on_keep=self.keep, on_decline=self.decline
        )

    def keep(self, proposal: Proposal) -> None:
        self._jobs.keep(proposal)
        self._redraw()

    def decline(self, proposal: Proposal) -> None:
        self._jobs.decline(proposal)
        self._redraw()
