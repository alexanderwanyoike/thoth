import os
import sys

from osiris.platform import CommandRunner


def start_user_service(runner: CommandRunner) -> bool:
    try:
        return runner.run(
            "systemctl", "--user", "start", "thoth.service", check=False, quiet=True
        ).ok
    except OSError:
        return False


def login_arguments(arguments: list[str], runner: CommandRunner) -> list[str]:
    if "--login" not in arguments:
        return arguments
    if not start_user_service(runner):
        print("Could not start the Thoth user service.", file=sys.stderr)
    return [argument for argument in arguments if argument != "--login"]


def restart_screen(entry: str) -> None:
    # Replacing the exited application's interpreter loads the upgraded code
    # instead of retaining the old Python modules.
    os.execv(sys.executable, [sys.executable, entry, "--gapplication-service"])
