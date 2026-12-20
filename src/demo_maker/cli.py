"""The command line. Progress goes to stderr, the result to stdout, so another program can read it."""
import argparse
import importlib.metadata
import signal
import subprocess
import sys
from pathlib import Path

from . import maker, voice
from .demo import DemoError, visible

ASSETS = Path(__file__).resolve().parent / "assets"
STARTER, GUIDE, SKILL = ASSETS / "starter.yaml", ASSETS / "guide.md", ASSETS / "SKILL.md"


def main(arguments: list[str] | None = None) -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")  # Windows would use an older alphabet as soon as another program reads along
    parser = _parser()
    given = parser.parse_args(arguments)
    if "run" not in given:
        parser.print_help()
        return 0
    endings = [getattr(signal, name) for name in ("SIGTERM", "SIGHUP", "SIGBREAK") if hasattr(signal, name)]  # not every system has all
    before = {number: signal.signal(number, _ended) for number in endings}
    try:
        return given.run(given)
    except (DemoError, OSError) as e:
        print(f"demo-maker: {visible(str(e))}", file=sys.stderr)
        return 1
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


def _ended(number: int, _) -> None:
    """An agent ends what takes too long. Python would stop at once then, and leave the application of the demo running."""
    sys.exit(128 + number)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="demo-maker", description="One demo file in, a narrated video, an audio track and a Markdown page out.")
    parser.add_argument("--version", action="version", version=importlib.metadata.version("demo-maker"))
    parts = parser.add_subparsers(metavar="command")

    setup = parts.add_parser("setup", help="once: download the voice (about 350 MB) and the browser, and try everything. Run it again when something fails")
    setup.set_defaults(run=_setup)

    init = parts.add_parser("init", help="write a demo file to start from")
    init.add_argument("file", nargs="?", default="demo.yaml", type=Path)
    init.set_defaults(run=_init)

    guide = parts.add_parser("guide", help="print the instructions for an AI agent: how to make a good demo with this program")
    guide.set_defaults(run=_guide)

    skill = parts.add_parser("skill", help="teach the AI agents on this computer to make demos: puts the skill into their folders")
    skill.add_argument("folder", nargs="?", type=Path, help="one skills folder only, for example .agents/skills in a project")
    skill.set_defaults(run=_skill)

    for name, run, text in (("check", _check, "dry run: every step happens, one picture for each, no voice and no video"),
                            ("make", _make, "make the video, the audio or the Markdown page")):
        part = parts.add_parser(name, help=text)
        part.add_argument("input", type=Path, help="a demo file (.yaml), a text (.md, .txt), or - for a demo file from stdin")
        part.add_argument("--out", type=Path, default=Path("demo-out"), help="the folder for the results (default: demo-out)")
        part.add_argument("--allow-commands", action="store_true", help="let the demo run its commands on this computer")
        part.add_argument("--json", action="store_true", help="print the result as JSON")
        if name == "make":
            part.add_argument("--to", nargs="+", choices=[*maker.OUTPUTS, "all"], default=["video"], help="what to make (default: video)")
        part.set_defaults(run=run)
    return parser


def _setup(_) -> int:
    voice.download()
    if subprocess.run([sys.executable, "-m", "playwright", "install", "chromium", "--only-shell"], stdout=sys.stderr).returncode:
        raise DemoError("the browser could not be installed, see above")
    print("trying everything once", file=sys.stderr, flush=True)
    maker.first_use()
    print("ready. Next: demo-maker skill, or demo-maker init")
    return 0


def _init(given) -> int:
    if given.file.exists():
        raise DemoError(f"{given.file} is there already")
    given.file.parent.mkdir(parents=True, exist_ok=True)
    given.file.write_text(STARTER.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"{given.file} written. Next: demo-maker check {given.file}")
    return 0


def _guide(_) -> int:
    print(GUIDE.read_text(encoding="utf-8"))
    return 0


def _skill(given) -> int:
    for folder in [given.folder.expanduser()] if given.folder else _agent_folders():
        target = folder / "demo-maker" / "SKILL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(SKILL.read_text(encoding="utf-8"), encoding="utf-8")
        print(target)
    return 0


def _agent_folders() -> list[Path]:
    """The folder that many agents share, and the own folder of Claude Code when that is installed."""
    home = Path.home()
    return [home / ".agents/skills"] + ([home / ".claude/skills"] if (home / ".claude").is_dir() else [])


def _check(given) -> int:
    return _show(maker.check(given.input, given.out, given.allow_commands), given.json, "about ")


def _make(given) -> int:
    to = maker.OUTPUTS if "all" in given.to else given.to
    return _show(maker.make(given.input, to, given.out, given.allow_commands), given.json)


def _show(result: maker.Result, as_json: bool, about: str = "") -> int:
    if as_json:
        print(result.as_json())
    else:
        print(f"{result.title}: {about}{int(result.seconds // 60)}:{int(result.seconds % 60):02d}")
        for kind, path in result.files.items():
            print(f"  {kind:9} {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
