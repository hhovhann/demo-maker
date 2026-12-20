"""The Markdown page: the same demo to read, for people, a wiki, or another program. Each step with its text, what to do, and its picture."""
import hashlib
import re
import shutil
from pathlib import Path

from .demo import Action, Demo, Step, without_login
from .screen import Recording, is_selector


def write(demo: Demo, recording: Recording, target: Path) -> list[Path]:
    images = picture_folder(target.with_name(f"{target.stem}-images"))
    parts, seen, kept = [f"# {escape(demo.title)}"], None, []
    for scene in demo.scenes:
        parts.append(f"## {escape(scene.title)}")
        for step in scene.steps:
            parts += [escape(step.say), *_to_do(step, recording)]
            picture = recording.pictures[step.id]
            look = hashlib.sha256(picture.read_bytes()).digest()
            if look != seen:  # the same picture twice says nothing new
                kept.append(Path(shutil.copy(picture, images / picture.name)))
                parts.append(f"![{escape(scene.title)}, step {step.id}]({images.name}/{picture.name})")
            seen = look
    target.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    return kept


def picture_folder(folder: Path) -> Path:
    """A folder for the pictures of the steps. Those of an earlier run go, everything else in it belongs to the user."""
    folder.mkdir(parents=True, exist_ok=True)
    for file in folder.iterdir():
        if re.fullmatch(r"\d+\.\d+\.png", file.name):
            file.unlink()
    return folder


def _to_do(step: Step, recording: Recording) -> list[str]:
    said = [words for a in step.actions if (words := in_words(a))]
    parts = ["\n".join(f"{n}. {words}" for n, words in enumerate(said, 1))] if said else []
    for action in step.actions:
        if action.kind == "card" and action.value.get("lines"):
            parts.append("\n".join(f"- {escape(line)}" for line in action.value["lines"]))
        if action.kind == "flow":
            parts.append(" → ".join(escape(b) for b in action.value["boxes"]))
    for command, output in recording.printed.get(step.id, []):
        shown = f"$ {command}\n{output}"
        fence = "`" * max(3, 1 + max((len(t) for t in re.findall(r"`+", shown)), default=0))
        parts.append(f"{fence}console\n{shown}\n{fence}")
    return parts


def in_words(action: Action) -> str:
    """The text of `type` stays as written in the demo file, so ${DEMO_PASSWORD} never becomes the password."""
    v = action.value
    match action.kind:
        case "open":
            return f"Open {_code(without_login(v))}"
        case "click":
            return f"Click {_thing(v)}"
        case "type":
            return f"Type {_code(v['text'])} into {_thing(v['into'])}"
        case "choose":
            return f"Choose {_thing(v['option'])} in {_thing(v['from'])}"
        case "press":
            return f"Press {_code(v)}"
        case "expect":
            return f"You see {_thing(v)}"
    return ""


def _thing(name: str) -> str:
    return _code(name) if is_selector(name) else f"**{escape(name)}**"


def _code(text: str) -> str:
    return f"`` {text} ``" if "`" in text else f"`{text}`"


def escape(text: str) -> str:
    return re.sub(r"([\\*_\[\]<>`])", r"\\\1", text)
