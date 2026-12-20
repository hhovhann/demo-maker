"""Small commands for the demos of the tests. They do the same in every shell: python tool.py <name> ..."""
import http.server
import signal
import socketserver
import subprocess
import sys
import time
from pathlib import Path


def child(**options):
    subprocess.Popen([sys.executable, __file__, "beat"], **options)
    while not Path("beat").exists():
        time.sleep(0.02)
    print("started")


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
    case "serve":  # not `python -m http.server`: that one asks for the name of the computer first, which takes half a minute on some Macs
        with socketserver.TCPServer(("127.0.0.1", int(rest[0])), http.server.SimpleHTTPRequestHandler) as server:
            server.serve_forever()
    case "beat":  # shows that it lives
        for _ in range(600):
            Path("beat").write_text(str(time.time()))
            time.sleep(0.1)
    case "background":  # the child keeps the output open and outlives the command
        child()
    case "leave":  # the child is a server for the next steps
        child(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    case "careful":
        signal.signal(signal.SIGTERM, stop_in_order)
        Path("ready").touch()
        time.sleep(60)
    case "bytes":
        sys.stdout.buffer.write(bytes.fromhex(rest[0]))
    case _:
        sys.exit(f"no command {name}")
