from thoth.conversations.domain.question_record import QuestionRecord
from thoth.conversations.ports import CreditLog, ProgramHistory
from thoth.log import Change


def credit_shell_commits(
    log: CreditLog,
    history: ProgramHistory,
    session: str,
    project: str | None = None,
    *,
    record: QuestionRecord | None = None,
) -> list[Change]:
    """Log as the latest question's changes the commits made since it was
    asked, to the Programs it worked on or the ``project`` it runs in, that
    the Osiris tools did not log: those made with git in a shell (#219)."""
    if record is None:
        questions = log.changes_by_question(session)
        record = QuestionRecord(
            len(questions) - 1 if questions else None,
            log.asked_at(session),
            questions[-1] if questions else [],
            [],
        )
    changes = list(record.changes)
    if record.asked_at is None or record.index is None:
        return changes
    names = [change.program for change in changes if change.program]
    credited = {(change.undo or {}).get("commit") for change in changes}
    for name in dict.fromkeys(names + ([project] if project else [])):
        for commit, subject in history.commits_since(name, record.asked_at):
            if commit in credited:
                continue
            change = Change(
                f"{history.label(name)}: {subject}",
                {"action": "revert_commit", "name": name, "commit": commit},
                name,
            )
            log.write(
                "changed",
                session=session,
                question=record.index,
                summary=change.summary,
                undo=change.undo,
                program=name,
            )
            changes.append(change)
            credited.add(commit)
    return changes
