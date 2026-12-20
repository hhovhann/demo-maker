"""The input. A demo file (YAML) or plain text (Markdown) becomes a Demo, or is refused with the place of the mistake."""
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class DemoError(Exception):
    """Something the author of the demo can repair. The message says what and where."""


def need(condition: object, message: str) -> None:
    """A check that stays when Python runs with -O. An assert would be gone."""
    if not condition:
        raise DemoError(message)


def visible(text: str) -> str:
    """Text for a terminal. Characters that could move, hide or reverse other text are written out, like \\x1b."""
    return "".join(c if c.isprintable() or c == "\n" else c.encode("unicode_escape").decode() for c in text)


def without_login(text: str) -> str:
    """http://anna:secret@host is shown as http://host."""
    return re.sub(r"(?<=://)[^/?#@\s]*@", "", text)


@dataclass(frozen=True)
class Action:
    kind: str
    value: Any


@dataclass(frozen=True)
class Step:
    id: str  # scene.step, both counted from 1
    say: str
    actions: tuple[Action, ...] = ()
    audio: Path | None = None  # a recording of a person, in place of the made voice


@dataclass(frozen=True)
class Scene:
    title: str
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Voice:
    name: str = "af_heart"
    language: str = "en-us"
    speed: float = 1.0


@dataclass(frozen=True)
class App:
    """The application of the demo. It is started before the recording and stopped after it."""
    start: str
    ready: str
    stop: str | None = None
    seconds: float = 240


@dataclass(frozen=True)
class Link:
    """What a viewer can do next: a button below the video on its page."""
    text: str
    url: str


@dataclass(frozen=True)
class Demo:
    title: str
    name: str
    folder: Path
    scenes: tuple[Scene, ...]
    voice: Voice = Voice()
    app: App | None = None
    places: dict[str, str] = field(default_factory=dict)  # host -> the name that viewers see
    spoken: dict[str, str] = field(default_factory=dict)  # word -> how the voice reads it
    poster: str = "1.1"
    link: Link | None = None

    @property
    def steps(self) -> list[Step]:
        return [step for scene in self.scenes for step in scene.steps]

    @property
    def runs_commands(self) -> list[str]:
        commands = [c for c in (self.app.start, self.app.stop) if c] if self.app else []
        return commands + [a.value["run"] for s in self.steps for a in s.actions if a.kind == "terminal"]


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected a text")
    return value.strip()


def _number(value: Any) -> float:
    try:
        return float(_text(value))
    except ValueError:
        raise ValueError("expected a number") from None


def _whole(value: Any) -> int:
    if not _text(value).isdecimal() or int(value) < 1:
        raise ValueError("expected a whole number from 1")
    return int(value)


def _yes_no(value: Any) -> bool:
    if value not in ("true", "false"):
        raise ValueError("expected true or false")
    return value == "true"


def _text_or_number(value: Any) -> str | float:
    return float(value) if re.fullmatch(r"\d+(\.\d+)?", _text(value)) else _text(value)


def _address(value: Any) -> str:
    if not _text(value).startswith(("http://", "https://")):
        raise ValueError("expected an address with http:// or https://")
    return _text(value)


def _language(value: Any) -> str:
    if value not in LANGUAGES:
        raise ValueError(f"language is one of {', '.join(LANGUAGES)}")
    return value


def _list_of(one: Callable[[Any], Any]) -> Callable[[Any], list]:
    def read(value: Any) -> list:
        if not isinstance(value, list) or not value:
            raise ValueError("expected a list with at least one entry")
        return [one(v) for v in value]
    return read


LANGUAGES = ("en-us", "en-gb", "es", "fr-fr", "hi", "it", "pt-br", "ja", "cmn")  # what Kokoro has voices for

# What an action takes: one value, or named fields. True marks a field that has to be there.
ONE_VALUE = {"open": _text, "click": _text, "press": _text, "scroll": _text, "expect": _text, "wait": _text_or_number}
FIELDS = {
    "type": {"into": (_text, True), "text": (_text, True)},
    "choose": {"from": (_text, True), "option": (_text, True)},
    "card": {"title": (_text, True), "kicker": (_text, False), "text": (_text, False), "lines": (_list_of(_text), False)},
    "flow": {"boxes": (_list_of(_text), True), "title": (_text, False), "highlight": (_list_of(_whole), False)},
    "terminal": {"run": (_text, True), "expect": (_text, False), "lines": (_whole, False), "seconds": (_number, False), "fails": (_yes_no, False)},
}
VOICE = {"name": (_text, False), "language": (_language, False), "speed": (_number, False)}
APP = {"start": (_text, True), "ready": (_address, True), "stop": (_text, False), "seconds": (_number, False)}
LINK = {"text": (_text, True), "url": (_address, True)}
STEP = {"say": (_text, True), "do": (_list_of(lambda action: action), False), "audio": (_text, False)}
SCENE = {"title": (_text, True), "steps": (_list_of(lambda step: step), True)}
SLOWEST, FASTEST = 0.5, 2.0  # what Kokoro accepts
MOST_BOXES = 5  # more do not fit beside each other in a picture 1280 pixels wide


def load(path: str | Path) -> Demo:
    """Reads a file, or a demo file from stdin when the path is "-"."""
    if str(path) == "-":
        return from_yaml(sys.stdin.read(), Path.cwd() / "stdin.yaml")
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise DemoError(f"{path} is not a file")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise DemoError(f"{path.name} is not a UTF-8 text") from None
    if path.suffix.lower() in (".yaml", ".yml"):
        return from_yaml(text, path)
    if path.suffix.lower() in (".md", ".txt"):
        return from_text(text, path)
    raise DemoError(f"{path.name}: the input is a demo file (.yaml) or a text (.md, .txt)")


# ---------------------------------------------------------------- a demo file
def from_yaml(text: str, path: Path) -> Demo:
    try:
        data = yaml.load(text, Loader=yaml.BaseLoader)  # every value stays the text that was written: not 750 for 12:30, not true for "on"
    except yaml.YAMLError as e:
        raise DemoError(f"{path.name} is not valid YAML: {e}") from e
    top = _read(data, "the demo file", {
        "title": (_text, True), "name": (_text, False), "poster": (_text, False), "scenes": (_list_of(lambda scene: scene), True),
        "voice": (lambda v: _voice(v), False), "app": (lambda v: App(**_read(v, "app", APP)), False), "link": (lambda v: Link(**_read(v, "link", LINK)), False),
        "places": (_words, False), "spoken": (_words, False)})
    scenes = tuple(_scene(scene, number, path.parent) for number, scene in enumerate(top["scenes"], 1))
    demo = Demo(**top | {"scenes": scenes, "name": _slug(top.get("name", top["title"])), "folder": path.parent})
    if demo.poster not in {s.id for s in demo.steps}:
        raise DemoError(f"poster: there is no step {demo.poster}")
    return demo


def _scene(data: Any, number: int, folder: Path) -> Scene:
    found = _read(data, f"scene {number}", SCENE)
    return Scene(found["title"], tuple(_step(step, f"{number}.{n}", folder) for n, step in enumerate(found["steps"], 1)))


def _step(data: Any, step_id: str, folder: Path) -> Step:
    where = f"step {step_id}"
    found = _read(data, where, STEP)
    audio = folder / found["audio"] if "audio" in found else None
    if audio and not audio.is_file():
        raise DemoError(f"{where}: there is no recording {audio}")
    return Step(step_id, " ".join(found["say"].split()), tuple(_action(a, where) for a in found.get("do", [])), audio)


def _action(data: Any, where: str) -> Action:
    if not isinstance(data, dict) or len(data) != 1:
        raise DemoError(f"{where}: an action is one name with its value, like `click: Save`, not {data!r}")
    kind, value = next(iter(data.items()))
    if kind in ONE_VALUE:
        return Action(kind, _read({kind: value}, where, {kind: (ONE_VALUE[kind], True)})[kind])
    if kind not in FIELDS:
        raise DemoError(f"{where}: unknown action {kind!r}. There are: {', '.join([*ONE_VALUE, *FIELDS])}")
    found = _read(value, f"{where}, {kind}", FIELDS[kind])
    if kind == "flow":
        count = len(found["boxes"])
        if not 2 <= count <= MOST_BOXES:
            raise DemoError(f"{where}, flow: 2 to {MOST_BOXES} boxes, not {count}")
        if max(found.get("highlight", [1])) > count:
            raise DemoError(f"{where}, flow: highlight names boxes by number, 1 to {count}")
    return Action(kind, found)


def _voice(data: Any) -> Voice:
    voice = Voice(**_read(data, "voice", VOICE))
    if not SLOWEST <= voice.speed <= FASTEST:
        raise DemoError(f"voice: speed is {SLOWEST} to {FASTEST}, not {voice.speed}")
    return voice


def _words(data: Any) -> dict[str, str]:
    if not isinstance(data, dict):
        raise ValueError("expected `name: text` pairs")
    return {str(name): _text(value) for name, value in data.items()}


def _read(data: Any, where: str, fields: dict[str, tuple[Callable, bool]]) -> dict[str, Any]:
    """The known fields, each read by its own reader. An unknown name is a mistake, never ignored."""
    if not isinstance(data, dict):
        raise DemoError(f"{where}: expected the fields {', '.join(fields)}, not {data!r}")
    if unknown := set(data) - set(fields):
        raise DemoError(f"{where}: unknown {', '.join(sorted(map(str, unknown)))}. There are: {', '.join(fields)}")
    if missing := [name for name, (_, needed) in fields.items() if needed and name not in data]:
        raise DemoError(f"{where}: {', '.join(missing)} is missing")
    found = {}
    for name, value in data.items():
        try:
            found[name] = fields[name][0](value)
        except ValueError as e:
            raise DemoError(f"{where}: {name}: {e}, not {value!r}") from e
    return found


def _slug(text: str) -> str:
    """A file name. Nothing in it can lead out of the output folder."""
    name = re.sub(r"[^\w]+", "-", text.lower()).strip("-_")[:60] or "demo"
    return f"{name}-demo" if re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", name) else name  # Windows keeps these names for itself


# ---------------------------------------------------------------- plain text: headings are scenes, paragraphs and lists are steps
def from_text(text: str, path: Path) -> Demo:
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)  # front matter
    text = re.sub(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1[ \t]*$", "", text, flags=re.S | re.M)  # code is nothing to read aloud, also inside a list
    text = re.sub(r"^ {0,3}\[[^\]]+\]:\s.*$", "", text, flags=re.M)  # nor is the address of a [link][1]
    title, parts = None, [[None, []]]
    for block in re.split(r"\n\s*\n|\n(?=#{1,6} )", text):
        head, _, rest = block.strip().partition("\n") if block.lstrip().startswith("#") else ("", "", block.strip())
        if head:
            name = _plain(head.lstrip("#"))
            if title is None and head.startswith("# "):
                title = name
            else:
                parts.append([name, []])
        if re.search(r"\w", _plain(rest)) and not re.match(r"\s*(\||<(?!https?:))", rest):  # no rules, tables or HTML
            parts[-1][1].append(rest.strip())
    title = title or _plain(path.stem)
    filled = [(name or title, blocks) for name, blocks in parts if blocks]
    if not filled:
        raise DemoError(f"{path.name}: there is no text to read")
    scenes = tuple(Scene(name, tuple(_spoken_card(b, name, title, f"{n}.{m}") for m, b in enumerate(blocks, 1)))
                   for n, (name, blocks) in enumerate(filled, 1))
    return Demo(title=title, name=_slug(title), folder=path.parent, scenes=scenes)


def _spoken_card(block: str, name: str, title: str, step_id: str) -> Step:
    items = [_plain(i) for i in re.split(r"^\s*(?:[-*+]|\d+[.)])\s+", block, flags=re.M)]
    lead, points = items[0], items[1:]
    card = {"title": name, "kicker": title if name != title else "", "text": lead, "lines": points}
    sentences = [s if re.search(r"[.!?:]$", s) else s + "." for s in [lead, *points] if s]
    return Step(step_id, " ".join(sentences), (Action("card", {k: v for k, v in card.items() if v}),))


def _plain(text: str) -> str:
    text = re.sub(r"!\[[^\]]*\](\([^)]*\)|\[[^\]]*\])", "", text)  # a picture first: it can be inside of a link
    text = re.sub(r"\[([^\]]*)\](\([^)]*\)|\[[^\]]*\])", r"\1", text)
    text = re.sub(r"<(https?://[^>\s]+)>", r"\1", text)
    text = re.sub(r"(\*\*|__|`|~~)(.+?)\1", r"\2", text, flags=re.S)
    text = re.sub(r"(?<!\w)[*_](\S.*?)[*_](?!\w)", r"\1", text)
    return " ".join(re.sub(r"^>\s?", "", text, flags=re.M).split())
