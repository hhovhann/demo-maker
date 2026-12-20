"""Starts and ends the commands of a demo, on Mac, Linux and Windows. A command is ended together with everything that it started."""
import ctypes
import locale
import os
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

WINDOWS = sys.platform == "win32"
STOP_SECONDS = 10


class Command:
    """Runs in the shell of the computer: sh on Mac and Linux, cmd on Windows."""

    def __init__(self, command: str, folder: Path, output):
        own_group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
        self.process = subprocess.Popen(command, shell=True, cwd=folder, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, **own_group)
        self.job = _Job(self.process) if WINDOWS else None

    def alive(self) -> bool:
        """The command itself, or something that it started and left behind."""
        self.process.poll()
        if self.job:
            return self.job.count() > 0
        try:
            os.killpg(self.process.pid, 0)
        except (ProcessLookupError, PermissionError):  # macOS answers PermissionError for a group that is gone
            return False
        return True

    def end(self) -> None:
        """Asks first, and gives everybody the time to stop in order."""
        if self._ask():
            limit = time.monotonic() + STOP_SECONDS
            while self.alive() and time.monotonic() < limit:
                time.sleep(0.05)
        if self.alive():
            self._kill()
        self.process.wait(STOP_SECONDS)

    def _ask(self) -> bool:
        try:
            if WINDOWS:
                if self.process.poll() is not None:
                    return False
                os.kill(self.process.pid, signal.CTRL_BREAK_EVENT)
            else:
                os.killpg(self.process.pid, signal.SIGTERM)
        except OSError:  # gone already, or a Windows without a console, where nobody can be asked
            return False
        return True

    def _kill(self) -> None:
        if self.job:
            self.job.end()
            return
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


class _Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", ctypes.c_uint32), ("least_memory", ctypes.c_size_t),
                ("most_memory", ctypes.c_size_t), ("most_processes", ctypes.c_uint32), ("affinity", ctypes.c_size_t), ("priority", ctypes.c_uint32),
                ("scheduling", ctypes.c_uint32), ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]


class _Account(ctypes.Structure):  # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
    _fields_ = [("times", ctypes.c_int64 * 4), ("faults", ctypes.c_uint32), ("total", ctypes.c_uint32), ("active", ctypes.c_uint32), ("ended", ctypes.c_uint32)]


class _Job:
    """What a process group is elsewhere, and more: when demo-maker is gone, for any reason, Windows ends everything in the job."""
    LIMITS, ACCOUNT, END_WITH_US = 9, 1, 0x2000

    def __init__(self, process: subprocess.Popen):
        self.windows = ctypes.WinDLL("kernel32", use_last_error=True)
        self.windows.CreateJobObjectW.restype = ctypes.c_void_p
        self.handle = ctypes.c_void_p(self._done(self.windows.CreateJobObjectW(None, None)))
        limits = _Limits(flags=self.END_WITH_US)
        self._done(self.windows.SetInformationJobObject(self.handle, self.LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)))
        if not self.windows.AssignProcessToJobObject(self.handle, ctypes.c_void_p(int(process._handle))) and process.poll() is None:
            raise ctypes.WinError(ctypes.get_last_error())  # a command that has ended already needs no job

    def count(self) -> int:
        account = _Account()
        self._done(self.windows.QueryInformationJobObject(self.handle, self.ACCOUNT, ctypes.byref(account), ctypes.sizeof(account), None))
        return account.active

    def end(self) -> None:
        self._done(self.windows.TerminateJobObject(self.handle, 1))

    @staticmethod
    def _done(answer):
        if not answer:
            raise ctypes.WinError(ctypes.get_last_error())
        return answer


def words(raw: bytes) -> str:
    """UTF-8, or else what this computer writes: some programs on Windows still use an older alphabet."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode(locale.getencoding(), errors="replace")
    return text.replace("\r\n", "\n")


@contextmanager
def awake():
    """A computer that falls asleep in the middle spoils the recording."""
    if sys.platform == "darwin":
        try:
            helper = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])
        except OSError:  # only a convenience: a film that does not fit its clock is refused in any case
            helper = None
        try:
            yield
        finally:
            if helper:
                helper.terminate()
                helper.wait()
    elif WINDOWS:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # ES_CONTINUOUS and ES_SYSTEM_REQUIRED
        try:
            yield
        finally:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    else:
        yield
