"""The video: the recorded page in the middle, the bar above it, the captions below, the voice beside it. Then the file is read back and checked."""
import html
import json
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

from . import voice
from .captions import Caption
from .demo import Demo, DemoError
from .screen import ASSETS, BAR, HEIGHT, WIDTH, Recording

PICTURES_A_SECOND = 30
DRIFT = 2.0  # seconds that the film may differ from the clock: more, and the voice does not fit the picture


def video(demo: Demo, recording: Recording, lines: list[Caption], sound: Path, target: Path) -> None:
    filmed = _probe(recording.film)[0]
    if abs(filmed - recording.film_seconds) > DRIFT:
        raise DemoError(f"the film is {filmed:.1f} s long, the recording took {recording.film_seconds:.1f} s: the computer slept or was too busy. "
                        "Record again (on a Mac with `caffeinate -i`)")
    frames = _frames(demo, recording, lines, recording.film.parent)
    gone = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in recording.cuts) or "0"
    rate = PICTURES_A_SECOND
    graph = (f"[0:v]fps={rate},format=yuv420p[frame];[1:v]fps={rate},select='not({gone})',setpts=N/{rate}/TB[page];"
             f"[frame][page]overlay=0:{BAR}:eof_action=repeat[out]")
    _ffmpeg("-f", "concat", "-safe", "0", "-i", frames, "-i", recording.film, "-i", sound, "-filter_complex", graph, "-map", "[out]", "-map", "2:a",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21", "-preset", "medium", "-r", rate, "-c:a", "aac", "-b:a", "128k",
            "-t", f"{recording.seconds:.2f}", "-movflags", "+faststart", target)
    seconds, has_sound = _probe(target)
    if not has_sound or abs(seconds - recording.seconds) > 1:
        raise DemoError(f"{target.name} is {seconds:.1f} s long and {'has' if has_sound else 'has no'} sound, expected {recording.seconds:.1f} s with sound")


def audio(sound: Path, target: Path) -> None:
    _ffmpeg("-i", sound, "-c:a", "libmp3lame", "-q:a", "3", target)


def poster(film: Path, second: float, target: Path) -> None:
    _ffmpeg("-ss", f"{second:.2f}", "-i", film, "-frames:v", "1", "-update", "1", target)


def watch_page(demo: Demo, starts: dict[str, float], film: Path, target: Path) -> None:
    rows = "".join(f'<button data-t="{starts[s.steps[0].id]:.1f}"><b>{int(starts[s.steps[0].id] // 60)}:{int(starts[s.steps[0].id] % 60):02d}</b>'
                   f"{html.escape(s.title)}</button>" for s in demo.scenes)
    page = (ASSETS / "watch.html").read_text(encoding="utf-8")
    for name, value in {"TITLE": html.escape(demo.title), "VIDEO": html.escape(film.name), "SCENES": rows}.items():
        page = page.replace(f"<!-- {name} -->", value)
    target.write_text(page, encoding="utf-8")


def _frames(demo: Demo, recording: Recording, lines: list[Caption], folder: Path) -> Path:
    """One picture for each state of the bar and the caption, and the list that tells ffmpeg how long each one stays."""
    times = sorted({0.0, recording.seconds, *(m[0] for m in recording.marks), *(t for c in lines for t in (c.start, c.end))})
    made, listed = {}, []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto((ASSETS / "frame.html").as_uri())
        for start, end in zip(times, times[1:], strict=False):
            _, scene, place, tag = next((m for m in reversed(recording.marks) if m[0] <= start), recording.marks[0])
            caption = next((c.text for c in lines if c.start <= start < c.end), "")
            state = (scene, place, tag, caption)
            if state not in made:
                made[state] = folder / f"frame-{len(made)}.png"
                page.evaluate("s => window.frame(s)", {"title": demo.title, "place": place, "tag": tag, "number": scene, "total": len(demo.scenes),
                                                       "scene": demo.scenes[scene - 1].title, "caption": caption})
                page.screenshot(path=str(made[state]))
            listed.append(f"file '{made[state].name}'\nduration {end - start:.4f}")
        browser.close()
    listed.append(f"file '{made[state].name}'")  # the concat reader ignores the last duration without this
    target = folder / "frames.txt"
    target.write_text("\n".join(listed), encoding="utf-8")
    return target


def _ffmpeg(*arguments) -> None:
    run = subprocess.run(["ffmpeg", "-y", "-v", "error", "-nostdin", *map(str, arguments)], capture_output=True, text=True, errors="replace")
    if run.returncode:
        raise DemoError(f"ffmpeg failed: {run.stderr.strip()[-600:]}")


def _probe(path: Path) -> tuple[float, bool]:
    run = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True)
    found = json.loads(run.stdout)
    return float(found["format"]["duration"]), any(s["codec_type"] == "audio" for s in found["streams"])


def sound_track(seconds: float, clips: dict[str, voice.Clip], starts: dict[str, float], target: Path) -> Path:
    """The sound track: silence with each clip at its place."""
    voice.save(voice.mix(clips, starts, seconds), target)
    return target
