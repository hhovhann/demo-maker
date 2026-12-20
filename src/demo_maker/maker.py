"""From the input to the files. Each output asks only for what it needs: no voice for Markdown, no browser for audio."""
import json
import shutil
import tempfile
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import captions, commands, film, knowledge, screen, voice
from .demo import Demo, DemoError, load

OUTPUTS = ("video", "audio", "md")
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
    if wanted & {"video", "audio"}:
        need_ffmpeg()
    out = Path(out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    clips = voice.speak(demo) if wanted & {"video", "audio"} else voice.estimate(demo)
    with tempfile.TemporaryDirectory(prefix="demo-maker-") as work:
        return _Run(demo, clips, out, Path(work)).make(wanted)


def check(source: str | Path, out: str | Path = "demo-out", allow_commands: bool = False) -> Result:
    """A dry run: every step really happens, without voice and video. Leaves one picture for each step."""
    demo = load(source)
    commands.allow(demo, allow_commands)
    out, clips = Path(out).expanduser().resolve(), voice.estimate(demo)
    pictures = out / f"{demo.name}-check"
    shutil.rmtree(pictures, ignore_errors=True)
    pictures.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="demo-maker-") as work:
        recording = _play(demo, clips, Path(work), out, film=False)
        for picture in recording.pictures.values():
            shutil.copy(picture, pictures)
    return Result(demo.title, round(sum(c.seconds + PAUSE for c in clips.values())), {"pictures": str(pictures)})


class _Run:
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
            if "video" not in wanted:
                self.path("srt", "srt").write_text(captions.srt(captions.captions(self.demo, self.clips, starts)), encoding="utf-8")
        if "md" in wanted:
            knowledge.write(self.demo, recording, self.path("md", "md"))
            self.files["images"] = str(self.out / f"{self.demo.name}-images")
        if "video" in wanted:
            starts, seconds = recording.starts, recording.seconds
        self.index(starts if wanted != {"md"} else None)
        return Result(self.demo.title, round(seconds, 1), self.files)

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
        """The demo for another program: its scenes and sentences, and when each one is spoken."""
        def step(s):
            return {"id": s.id, "say": s.say} | ({"start": round(starts[s.id], 2), "seconds": round(self.clips[s.id].seconds, 2)} if starts else {})
        scenes = [{"title": s.title, "steps": [step(x) for x in s.steps]} for s in self.demo.scenes]
        text = json.dumps({"title": self.demo.title, "scenes": scenes, "files": {k: Path(v).name for k, v in self.files.items()}}, indent=2, ensure_ascii=False)
        self.path("json", "json").write_text(text, encoding="utf-8")

    def path(self, kind: str, ending: str) -> Path:
        path = self.out / f"{self.demo.name}.{ending}"
        self.files[kind] = str(path)
        return path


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


def need_ffmpeg() -> None:
    if missing := [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]:
        raise DemoError(f"{' and '.join(missing)} not found. Install ffmpeg: https://ffmpeg.org/download.html")
