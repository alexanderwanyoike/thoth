from types import SimpleNamespace

from thoth.conversations import AnswerRecords, Conversation

def test_the_commands_a_question_ran_are_recorded_without_a_screen() -> None:
    log = SimpleNamespace(ran_by_question=lambda _session: [["osiris_list_programs"]])
    conversation = Conversation()
    conversation.asked("list programs")
    records = AnswerRecords(log)

    records.ran("ses_1", conversation)

    assert conversation.turns[-1].served == 1
