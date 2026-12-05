from dataclasses import dataclass

from thoth.permissions.application.answer_approval import AnswerApproval
from thoth.permissions.application.answer_form import AnswerForm
from thoth.permissions.application.saved_rule_jobs import SavedRuleJobs


@dataclass(frozen=True)
class PermissionJobs:
    """Answering cards and the saved rules, built together in the composition
    root."""

    approval: AnswerApproval
    form: AnswerForm
    saved_rules: SavedRuleJobs
