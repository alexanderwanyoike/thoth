"""A small terminal Screen for testing the Way in."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from threading import Event
from uuid import uuid4

from thoth.bootstrap.socket_location import runtime_socket
from thoth.engine import FormAnswer
from thoth.permissions import Answer
from thoth.way_in.rpc_client import RemoteError, RpcClient
from thoth.way_in.rpc_message import Message
from thoth.way_in.wire_value import arguments


def command_line() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--socket", type=Path)
    target.add_argument("--remote", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    for name in ("read", "watch", "stop"):
        commands.add_parser(name).add_argument("session")
    ask = commands.add_parser("ask")
    ask.add_argument("text")
    ask.add_argument("--session")
    ask.add_argument("--folder", type=Path)
    approval = commands.add_parser("approve")
    approval.add_argument("session")
    approval.add_argument("request")
    approval.add_argument("answer", choices=[answer.value for answer in Answer])
    approval.add_argument("--reply", default="")
    form = commands.add_parser("form")
    form.add_argument("session")
    form.add_argument("request")
    form.add_argument("answers")
    return parser


def form_answers(source: str) -> dict[str, FormAnswer]:
    value: object = json.loads(source)
    error = "Answers must be a JSON object of text or arrays of text"
    if not isinstance(value, dict):
        raise ValueError(error)
    found: dict[str, FormAnswer] = {}
    for name, answer in value.items():
        if isinstance(answer, str):
            found[name] = answer
        elif isinstance(answer, list) and all(isinstance(item, str) for item in answer):
            found[name] = tuple(answer)
        else:
            raise ValueError(error)
    return found


def request_for(args: argparse.Namespace) -> tuple[str, Message]:
    match args.command:
        case "list":
            return "history.load_history", arguments()
        case "read" | "watch" | "stop":
            method = {
                "read": "history.conversation",
                "watch": "screen.show",
                "stop": "conversation.stop",
            }[args.command]
            extra = (True,) if args.command == "watch" else ()
            return method, arguments(args.session, *extra)
        case "ask":
            return "conversation.ask", arguments(
                args.session, args.folder, None, args.text, (), uuid4().hex
            )
        case "approve":
            return "cards.answer_approval", arguments(
                args.session, args.request, Answer(args.answer), args.reply
            )
        case "form":
            return "cards.answer_form", arguments(
                args.session, args.request, form_answers(args.answers)
            )
        case _:
            raise ValueError("Unknown command")


def write(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False), flush=True)


def report(method: str, params: Message, failed: Event) -> None:
    if method in ("Snapshot", "Changed", "Asking", "Removed"):
        write({"method": method, "params": params})
    if method == "Asking" and params.get("event") == "not_sent":
        failed.set()
        error = params.get("error")
        print(
            error if isinstance(error, str) else "Question was not sent",
            file=sys.stderr,
        )


def main(argv: Sequence[str] | None = None) -> int:
    args = command_line().parse_args(argv)
    try:
        path = args.socket or runtime_socket()
        if args.remote:
            path = path.with_name("remote.sock")
        method, params = request_for(args)
    except KeyError:
        print("Set XDG_RUNTIME_DIR or give --socket", file=sys.stderr)
        return 2
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 2

    failed = Event()
    client = RpcClient(
        path,
        (lambda method, params: report(method, params, failed))
        if args.command in ("watch", "ask")
        else lambda *_: None,
    )
    try:
        client.start()
        result = client.call(method, params)
        if args.command == "watch":
            client.wait_lost()
            print("Thoth is not reachable", file=sys.stderr)
            return 1
        write(result)
        return int(failed.is_set())
    except (RemoteError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
