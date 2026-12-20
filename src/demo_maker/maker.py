"""From the input to the files. Each output asks only for what it needs: no voice for Markdown, no browser for audio."""
import json
import os
import shutil
import tempfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import captions, commands, film, knowledge, screen, voice
from .demo import Demo, DemoError, load, need

OUTPUTS = ("video", "audio", "md")
ENDINGS = {"video": ("mp4", "png", "srt", "vtt", "html"), "audio": ("mp3", "audio.srt"), "md": ("md",)}
PAUSE, SCENE_PAUSE = 0.35, 0.9  # between two sentences and two scenes, when there is no picture to wait for


@dataclass
class Result:
    title: str
    seconds: float
    files: dict[str, str] = field(default_factory=dict)  # kind -> path

    def as_json(self) -> str:
        return json.dumps(asdict(self), indent=2, ensure_ascii=False)


def make(source: str | Path, to: Iterable[str] = ("video",), out: str | Path = "demo-out", allow_commands: bool = False) -> Result:
    """Makes the wanted outputs: "video", "audio" or "md", one or more. Commands in the demo run only with allow_commands."""
    wanted = set([to] if isinstance(to, str) else to)
    if not wanted or wanted - set(OUTPUTS):
        raise DemoError(f"the outputs are {', '.join(OUTPUTS)}, not {', '.join(sorted(wanted)) or 'nothing'}")
    demo = load(source)
    if wanted & {"video", "md"}:
        commands.allow(demo, allow_commands)
    out = Path(out).expanduser().resolve()
    _spare(demo, source, out, wanted)
    out.mkdir(parents=True, exist_ok=True)
    clips = voice.speak(demo) if wanted & {"video", "audio"} else voice.estimate(demo)
    with tempfile.TemporaryDirectory(prefix="demo-maker-", ignore_cleanup_errors=True) as work:
        return _Run(demo, clips, out, Path(work)).make(wanted)


def check(source: str | Path, out: str | Path = "demo-out", allow_commands: bool = False) -> Result:
    """A dry run: every step really happens, without voice and video. Leaves one picture for each step."""
    demo = load(source)
    commands.allow(demo, allow_commands)
    out, clips = Path(out).expanduser().resolve(), voice.estimate(demo)
    pictures = knowledge.picture_folder(out / f"{demo.name}-check")
    with tempfile.TemporaryDirectory(prefix="demo-maker-", ignore_cleanup_errors=True) as work:
        recording = _play(demo, clips, Path(work), out, film=False)
        for picture in recording.pictures.values():
            shutil.copy(picture, pictures)
    return Result(demo.title, round(sum(c.seconds + PAUSE for c in clips.values())), {"pictures": str(pictures)})


class _Run:
    """Makes everything in the work folder. Only a run that went well replaces the files of the one before."""

    def __init__(self, demo: Demo, clips: dict[str, voice.Clip], out: Path, work: Path):
        self.demo, self.clips, self.out, self.work = demo, clips, out, work
        self.files: dict[str, str] = {}

    def make(self, wanted: set[str]) -> Result:
        recording, (starts, seconds) = None, spoken_alone(self.demo, self.clips)
        if wanted & {"video", "md"}:
            recording = _play(self.demo, self.clips, self.work, self.out, film="video" in wanted)
        if "video" in wanted:
            self.video(recording)
        if "audio" in wanted:
            film.audio(film.sound_track(seconds, self.clips, starts, self.work / "audio.wav"), self.path("audio", "mp3"))
            self.path("audio_srt", "audio.srt").write_text(captions.srt(captions.captions(self.demo, self.clips, starts)), encoding="utf-8")
        if "md" in wanted:
            knowledge.write(self.demo, recording, self.path("md", "md"))
            self.files["images"] = f"{self.demo.name}-images"
        if "video" in wanted:
            starts, seconds = recording.starts, recording.seconds
        self.index(starts if wanted != {"md"} else None)
        self.publish()
        return Result(self.demo.title, round(seconds, 1), {kind: str(self.out / name) for kind, name in self.files.items()})

    def video(self, recording: screen.Recording) -> None:
        lines = captions.captions(self.demo, self.clips, recording.starts)
        target = self.path("video", "mp4")
        film.video(self.demo, recording, lines, film.sound_track(recording.seconds, self.clips, recording.starts, self.work / "video.wav"), target)
        start, seconds = recording.starts[self.demo.poster], self.clips[self.demo.poster].seconds
        film.poster(target, start + seconds - min(0.3, seconds / 2), self.path("poster", "png"))  # the step is done, its last caption still stands
        self.path("srt", "srt").write_text(captions.srt(lines), encoding="utf-8")
        self.path("vtt", "vtt").write_text(captions.vtt(lines), encoding="utf-8")
        film.watch_page(self.demo, recording.starts, target, self.path("watch", "html"))

    def index(self, starts: dict[str, float] | None) -> None:
        """The demo for another program: its scenes and sentences, when each one is spoken (in the video, if there is one), and the files."""
        def step(s):
            return {"id": s.id, "say": s.say} | ({"start": round(starts[s.id], 2), "seconds": round(self.clips[s.id].seconds, 2)} if starts else {})
        scenes = [{"title": s.title, "steps": [step(x) for x in s.steps]} for s in self.demo.scenes]
        name = f"{self.demo.name}.json"
        before, files = _index(self.out / name), dict(self.files)
        if before and _sentences(before["scenes"]) == _sentences(scenes):  # the same text: what an earlier run made still belongs to it
            files = {k: v for k, v in before["files"].items() if (self.out / v).exists()} | files
            if starts is None or ("video" in files and "video" not in self.files):
                scenes = before["scenes"]
        files["json"] = self.files["json"] = name
        text = json.dumps({"title": self.demo.title, "scenes": scenes, "files": files}, indent=2, ensure_ascii=False)
        (self.work / name).write_text(text, encoding="utf-8")

    def path(self, kind: str, ending: str) -> Path:
        self.files[kind] = f"{self.demo.name}.{ending}"
        return self.work / self.files[kind]

    def publish(self) -> None:
        for name in sorted(self.files.values(), key=lambda n: not n.endswith(".json")):  # the index first: it says that the others are ours
            if (self.work / name).is_dir():
                folder = knowledge.picture_folder(self.out / name)
                for picture in (self.work / name).iterdir():
                    shutil.move(picture, folder / picture.name)
            else:
                shutil.move(self.work / name, self.out / name)


def _index(path: Path) -> dict | None:
    """The index that an earlier run wrote, or None when there is none, or when the file is something else."""
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) and {"title", "scenes", "files"} <= set(found) else None


def _sentences(scenes: list[dict]) -> list[tuple[str, str]]:
    return [(step["id"], step["say"]) for scene in scenes for step in scene["steps"]]


def _spare(demo: Demo, source: str | Path, out: Path, wanted: set[str]) -> None:
    """Before any work: no result may replace the input, or a file that demo-maker did not make."""
    inputs = [p for p in (Path(source).expanduser(), *(s.audio for s in demo.steps if s.audio)) if p.is_file()]
    ours = _index(out / f"{demo.name}.json")
    for target in [out / f"{demo.name}.{e}" for kind in wanted for e in ENDINGS[kind]] + [out / f"{demo.name}.json"]:
        if not target.exists():
            continue
        other = "Choose another --out, or another `name` in the demo file"
        need(not any(target.samefile(i) for i in inputs), f"{target} is the input, and the result would replace it. {other}")
        need(ours, f"{target} is there already, and demo-maker did not make it. {other}")


def spoken_alone(demo: Demo, clips: dict[str, voice.Clip]) -> tuple[dict[str, float], float]:
    starts, at = {}, 0.3
    for scene in demo.scenes:
        for step in scene.steps:
            starts[step.id] = at
            at += clips[step.id].seconds + PAUSE
        at += SCENE_PAUSE - PAUSE
    return starts, at


def _play(demo: Demo, clips: dict[str, voice.Clip], work: Path, out: Path, film: bool) -> screen.Recording:
    try:
        with commands.running(demo.app, demo.folder):
            return screen.play(demo, clips, work, film)
    except DemoError as e:
        if (shot := work / "failure.png").is_file():
            kept = shutil.copy(shot, out / f"{demo.name}-failure.png")
            raise DemoError(f"{e}\nWhat the screen showed: {kept}") from e
        raise


def first_use() -> None:
    """Makes a tiny demo with everything in it. When this works, everything works."""
    with tempfile.TemporaryDirectory(prefix="demo-maker-", ignore_cleanup_errors=True) as folder:
        file = Path(folder) / "ready.yaml"
        file.write_text("title: Ready\nscenes: [{title: Ready, steps: [{say: Ready., do: [{card: {title: Ready}}]}]}]\n", encoding="utf-8")
        before = os.environ.get("DEMO_MAKER_CLIPS_DIR")
        os.environ["DEMO_MAKER_CLIPS_DIR"] = str(Path(folder) / "clips")  # no sentence from before: the voice has to speak
        try:
            make(file, OUTPUTS, Path(folder) / "out")
        finally:
            del os.environ["DEMO_MAKER_CLIPS_DIR"]
            if before is not None:
                os.environ["DEMO_MAKER_CLIPS_DIR"] = before
