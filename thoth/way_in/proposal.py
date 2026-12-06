from typing import Literal

from thoth.proposals import Proposal
from thoth.way_in.typed_form import TypedForm


class ProposalForm(TypedForm[Literal["proposal"]]):
    name: str
    description: str
    body: str


def encode_proposal(proposal: Proposal) -> ProposalForm:
    return {
        "type": "proposal",
        "name": proposal.name,
        "description": proposal.description,
        "body": proposal.body,
    }


def decode_proposal(form: ProposalForm) -> Proposal:
    return Proposal(form["name"], form["description"], form["body"])
