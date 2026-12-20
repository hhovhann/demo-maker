"""The commands of a demo: its application, and what its terminal runs. They run only when the user allowed them."""
import http.client
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from .demo import App, Demo, DemoError, visible, without_login

STOP_SECONDS = 10


def allow(demo: Demo, allowed: bool) -> None:
    if demo.runs_commands and not allowed:
        listed = "\n".join(f"  {line}" for c in demo.runs_commands for line in visible(c).split("\n"))  # the user decides by this list
        raise DemoError(f"this demo runs commands on your computer:\n{listed}\nRead them, then add --allow-commands")


def run(command: str, folder: Path, seconds: float) -> tuple[int, str]:
    """The exit code and everything that the command printed."""
    process = subprocess.Popen(command, shell=True, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, errors="replace", start_new_session=True)
    try:
        output, _ = process.communicate(timeout=seconds)
    except BaseException as e:  # also when the user stops it: the shell may be gone already, and its children run on
        _end(process)
        if isinstance(e, subprocess.TimeoutExpired):
            raise DemoError(f"`{command}` did not end in {seconds:g} s") from None
        raise
    return process.returncode, output


@contextmanager
def running(app: App | None, folder: Path):
    if app is None:
        yield
        return
    if _answers(app.ready):
        raise DemoError(f"app: {without_login(app.ready)} answers already. Stop what runs there, or remove `app` to record that one")
    print(f"app: {visible(app.start)}", file=sys.stderr, flush=True)
    with tempfile.TemporaryFile("w+", errors="replace") as log:
        process = subprocess.Popen(app.start, shell=True, cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        try:
            _wait(app, process, log)
            yield
        finally:
            if app.stop:
                subprocess.run(app.stop, shell=True, cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=log, check=False)
            _end(process)


def _wait(app: App, process: subprocess.Popen, log) -> None:
    end = time.monotonic() + app.seconds
    while not _answers(app.ready):
        failed = process.poll()  # 0 is fine: `docker compose up -d` ends, and its containers run on
        if failed or time.monotonic() > end:
            log.seek(0)
            why = f"ended with {failed}" if failed else f"{without_login(app.ready)} did not answer in {app.seconds:.0f} s"
            raise DemoError(f"app: `{app.start}` {why}. Its last lines:\n{''.join(log.readlines()[-15:])}")
        time.sleep(0.3)


def _answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as answer:
            return answer.status < 400
    except (OSError, http.client.HTTPException):  # not there yet, or it speaks something else
        return False


def _end(process: subprocess.Popen) -> None:
    """Ends what we started, with its children: a shell that is killed alone leaves the server running. Each one gets the time to stop in order."""
    for how in (signal.SIGTERM, signal.SIGKILL):
        end = time.monotonic() + STOP_SECONDS
        try:
            os.killpg(process.pid, how)
            while time.monotonic() < end:
                process.poll()
                os.killpg(process.pid, 0)  # raises when nobody of the group is left
                time.sleep(0.05)
        except (ProcessLookupError, PermissionError):  # macOS answers PermissionError for a group that is gone
            process.poll()
            return
