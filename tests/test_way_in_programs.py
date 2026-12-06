from pathlib import Path
from types import SimpleNamespace

from thoth.programs import PreparedProgram
from thoth.way_in.in_process_programs import InProcessPrograms


def test_client_try_program() -> None:
    calls = []
    expected = PreparedProgram(("./timer",), Path("/tmp/timer"))

    def call(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(prepare_try=call)
    changes = SimpleNamespace()
    client = InProcessPrograms(jobs, changes, SimpleNamespace())
    assert client.try_program("timer") == expected
    assert calls == [("timer",)]
