"""The voice: Kokoro, on this machine. No text leaves it. A step can bring the recording of a person in its place."""
import hashlib
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from . import media
from .demo import Demo, DemoError, Step, need

RATE = 24000  # what Kokoro makes; recordings are brought to the same rate
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL, VOICES = "kokoro-v1.0.onnx", "voices-v1.0.bin"
SHA256 = {MODEL: "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
          VOICES: "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}
KEPT_DAYS = 30  # a spoken sentence that nobody asked for since then is deleted
LETTERS_A_SECOND = 15  # how fast the voice reads, about; only for the estimate of a dry run


@dataclass(frozen=True)
class Clip:
    seconds: float
    audio: np.ndarray | None = None  # None in a dry run


def folder() -> Path:
    return Path(os.environ.get("DEMO_MAKER_VOICE_DIR", "~/.cache/demo-maker/voice")).expanduser()


def kept() -> Path:
    """Sentences that were spoken before. A demo that is made again makes a new voice only for what changed."""
    return Path(os.environ.get("DEMO_MAKER_CLIPS_DIR", "~/.cache/demo-maker/clips")).expanduser()


def download() -> None:
    """Gets the two files of the voice once, about 350 MB, and refuses a file that is not the expected one."""
    folder().mkdir(parents=True, exist_ok=True)
    for name, expected in SHA256.items():
        target = folder() / name
        if target.is_file() and _sha256(target) == expected:
            print(f"{name}: already there", file=sys.stderr)
            continue
        print(f"{name}: downloading", file=sys.stderr, flush=True)
        part = target.with_suffix(".part")
        try:
            urllib.request.urlretrieve(RELEASE + name, part, _progress())
        except urllib.error.URLError as e:
            part.unlink(missing_ok=True)
            raise DemoError(f"{name}: the download failed: {e.reason}") from e
        if _sha256(part) != expected:
            part.unlink()
            raise DemoError(f"{name}: the download is not the expected file, and was deleted")
        part.replace(target)


def _progress():
    """Says each tenth of a long download, so that nobody thinks it hangs."""
    said = 0

    def tell(blocks: int, size: int, total: int) -> None:
        nonlocal said
        done = min(100, blocks * size * 100 // total) if total > 0 else 0
        if done >= said + 10:
            said = done - done % 10
            print(f"  {said} %", file=sys.stderr, flush=True)
    return tell


def estimate(demo: Demo) -> dict[str, Clip]:
    return {s.id: Clip(max(1.5, len(s.say) / LETTERS_A_SECOND / demo.voice.speed)) for s in demo.steps}


def speak(demo: Demo) -> dict[str, Clip]:
    new = [s for s in demo.steps if not s.audio and not _kept_file(demo, s).is_file()]
    kokoro = _kokoro(demo) if new else None
    clips = {}
    for step in demo.steps:
        audio = _recording(step) if step.audio else _made(kokoro, demo, step)
        loud = np.where(np.abs(audio) > 0.01)[0]
        if not len(loud):
            raise DemoError(f"step {step.id}: the voice is silent")
        audio = audio[max(loud[0] - 800, 0): loud[-1] + 2400]
        clips[step.id] = Clip(len(audio) / RATE, audio)
    _forget()
    print(f"voice: sentences spoken: {len(new)}, taken from before: {len(clips) - len(new)}", file=sys.stderr, flush=True)
    return clips


def _kokoro(demo: Demo):
    if missing := [n for n in SHA256 if not (folder() / n).is_file()]:
        raise DemoError(f"the voice is not installed ({', '.join(missing)} not in {folder()}). Run: demo-maker setup")
    try:
        from kokoro_onnx import Kokoro  # slow to load, and a dry run does not need it
    except ImportError as e:
        hint = ". Windows needs this once: winget install Microsoft.VCRedist.2015+.x64" if sys.platform == "win32" else ""
        raise DemoError(f"the voice does not start: {e}{hint}") from e
    kokoro = Kokoro(str(folder() / MODEL), str(folder() / VOICES))
    if demo.voice.name not in (known := kokoro.get_voices()):
        raise DemoError(f"voice: there is no {demo.voice.name!r}. There are: {', '.join(known)}")
    return kokoro


def _kept_file(demo: Demo, step: Step) -> Path:
    v = demo.voice
    key = "\n".join([SHA256[MODEL], v.name, v.language, str(v.speed), as_spoken(step.say, demo.spoken)])
    return kept() / f"{hashlib.sha256(key.encode()).hexdigest()}.wav"


def _forget() -> None:
    for file in kept().glob("*.wav"):
        if time.time() - file.stat().st_mtime > KEPT_DAYS * 86400:
            file.unlink(missing_ok=True)


def _made(kokoro, demo: Demo, step: Step) -> np.ndarray:
    file = _kept_file(demo, step)
    if file.is_file():
        file.touch()
        return sf.read(str(file), dtype="float32")[0]
    try:
        audio, rate = kokoro.create(as_spoken(step.say, demo.spoken), voice=demo.voice.name, speed=demo.voice.speed, lang=demo.voice.language)
    except Exception as e:  # a library of somebody else: whatever it raises, the author has to know which sentence it was
        raise DemoError(f"step {step.id}: the voice cannot say this: {e}") from e
    need(rate == RATE, f"Kokoro made {rate} Hz, not {RATE}")
    audio = np.asarray(audio, dtype="float32").reshape(-1)
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)  # the sentences may not be public yet
    part = file.with_name(f"{file.stem}.{os.getpid()}.part")  # two runs at once never read half a file
    sf.write(str(part), audio, RATE, format="WAV", subtype="FLOAT")
    part.replace(file)
    return audio


def as_spoken(text: str, spoken: dict[str, str]) -> str:
    """The captions keep the written form. Longer words first, so that "AWS CLI" wins over "AWS"."""
    for word in sorted(spoken, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", lambda _, said=spoken[word]: said, text)
    return text


def _recording(step: Step) -> np.ndarray:
    try:
        raw = media.ffmpeg("-i", step.audio, "-ac", "1", "-ar", RATE, "-f", "f32le", "-")
    except DemoError as e:
        raise DemoError(f"step {step.id}: {step.audio} cannot be played. {e}") from e
    return np.frombuffer(raw, dtype="float32")


def mix(clips: dict[str, Clip], starts: dict[str, float], seconds: float) -> np.ndarray:
    track = np.zeros(int(seconds * RATE) + 1, dtype="float32")
    for step_id, start in starts.items():
        audio, at = clips[step_id].audio, int(start * RATE)
        audio = audio[: len(track) - at]
        track[at:at + len(audio)] += audio
    return track


def save(track: np.ndarray, path: Path) -> None:
    sf.write(str(path), track, RATE)


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
