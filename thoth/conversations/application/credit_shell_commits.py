from thoth.conversations.ports import CreditLog, ProgramHistory


def credit_shell_commits(
    log: CreditLog,
    history: ProgramHistory,
    session: str,
    project: str | None = None,
) -> None:
    """Log as the latest question's changes the commits made since it was
    asked, to the Programs it worked on or the ``project`` it runs in, that
    the Osiris tools did not log: those made with git in a shell (#219)."""
    asked = log.asked_at(session)
    questions = log.changes_by_question(session)
    if asked is None or not questions:
        return
    names = [change.program for change in questions[-1] if change.program]
    credited = {(change.undo or {}).get("commit") for change in questions[-1]}
    for name in dict.fromkeys(names + ([project] if project else [])):
        for commit, subject in history.commits_since(name, asked):
            if commit in credited:
                continue
            log.write(
                "changed",
                session=session,
                summary=f"{history.label(name)}: {subject}",
                undo={"action": "revert_commit", "name": name, "commit": commit},
                program=name,
            )
