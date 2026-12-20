"""The commands of a demo: its application, and what its terminal runs. They run only when the user allowed them."""
import http.client
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from .demo import App, Demo, DemoError, visible, without_login
from .processes import Command, words

STOP_COMMAND_SECONDS = 60
_left_behind: list[Command] = []  # a server that one step started for the next ones. It ends with the demo


def allow(demo: Demo, allowed: bool) -> None:
    if demo.runs_commands and not allowed:
        listed = "\n".join(f"  {line}" for c in demo.runs_commands for line in visible(c).split("\n"))  # the user decides by this list
        raise DemoError(f"this demo runs commands on your computer:\n{listed}\nRead them, then add --allow-commands")


def run(command: str, folder: Path, seconds: float) -> tuple[int, str]:
    """The exit code and everything that the command printed."""
    started = Command(command, folder, subprocess.PIPE)
    try:
        raw, _ = started.process.communicate(timeout=seconds)
    except BaseException as e:  # also when the user stops it: the shell may be gone already, and its children run on
        started.end()
        if isinstance(e, subprocess.TimeoutExpired):
            raise DemoError(f"`{command}` did not end in {seconds:g} s") from None
        raise
    if started.alive():
        _left_behind.append(started)
    return started.process.returncode, words(raw)


@contextmanager
def running(app: App | None, folder: Path):
    """The application runs meanwhile. Afterwards nothing is left of it, nor of the commands of the steps."""
    try:
        if app is None:
            yield
        else:
            with _application(app, folder):
                yield
    finally:
        while _left_behind:
            _left_behind.pop().end()


@contextmanager
def _application(app: App, folder: Path):
    if _answers(app.ready):
        raise DemoError(f"app: {without_login(app.ready)} answers already. Stop what runs there, or remove `app` to record that one")
    print(f"app: {visible(app.start)}", file=sys.stderr, flush=True)
    with tempfile.TemporaryFile() as log:
        started = Command(app.start, folder, log)
        try:
            _wait(app, started, log)
            yield
        finally:
            try:
                if app.stop:
                    run(app.stop, folder, STOP_COMMAND_SECONDS)
            except DemoError as e:
                print(f"app: {visible(str(e))}", file=sys.stderr, flush=True)
            finally:
                started.end()


def _wait(app: App, started: Command, log) -> None:
    end = time.monotonic() + app.seconds
    while not _answers(app.ready):
        failed = started.process.poll()  # 0 is fine: `docker compose up -d` ends, and its containers run on
        if failed or time.monotonic() > end:
            log.seek(0)
            why = f"ended with {failed}" if failed else f"{without_login(app.ready)} did not answer in {app.seconds:.0f} s"
            raise DemoError(f"app: `{app.start}` {why}. Its last lines:\n" + "\n".join(words(log.read()).splitlines()[-15:]))
        time.sleep(0.3)


def _answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as answer:
            return answer.status < 400
    except (OSError, http.client.HTTPException):  # not there yet, or it speaks something else
        return False
