"""Small commands for the demos of the tests. They do the same in every shell: python tool.py <name> ..."""
import signal
import subprocess
import sys
import time
from pathlib import Path


def child(*arguments, **options):
    subprocess.Popen([sys.executable, __file__, *arguments], **options)


def stop_in_order(*_):
    time.sleep(0.5)
    Path("saved").touch()
    sys.exit()


name, *rest = sys.argv[1:]
match name:
    case "touch":
        Path(rest[0]).touch()
    case "sleep":
        time.sleep(float(rest[0]))
    case "quiet":
        pass
    case "fail":
        print("broken:", *rest)
        sys.exit(3)
    case "home":
        print(f"[{Path.home()}]", f"[{Path.home().as_posix()}]")
    case "fence":
        time.sleep(float(rest[0]))
        print("```")
    case "later":
        time.sleep(2)
        Path("alive").touch()
    case "background":  # the child keeps the output open and outlives the command
        child("later")
        print("started")
    case "leave":  # the child is a server for the next steps
        child("later", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("started")
    case "careful":
        signal.signal(signal.SIGTERM, stop_in_order)
        Path("ready").touch()
        time.sleep(60)
    case "bytes":
        sys.stdout.buffer.write(bytes.fromhex(rest[0]))
    case _:
        sys.exit(f"no command {name}")
