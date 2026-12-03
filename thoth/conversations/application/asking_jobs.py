from dataclasses import dataclass

from thoth.conversations.application.ask import Ask
from thoth.conversations.application.queue import Queue
from thoth.conversations.application.send_now import SendNow
from thoth.conversations.application.stop import Stop
from thoth.conversations.application.take_back import TakeBack


@dataclass(frozen=True)
class AskingJobs:
    """The five asking use cases, built together in the composition root."""

    ask: Ask
    queue: Queue
    send_now: SendNow
    take_back: TakeBack
    stop: Stop
