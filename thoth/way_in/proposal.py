from typing import Literal, TypedDict

from thoth.proposals import Proposal


class ProposalForm(TypedDict):
    type: Literal["proposal"]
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
