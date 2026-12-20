import json
from pathlib import Path

import numpy as np
import pytest

from demo_maker import DemoError, film, load, make, media

STEPS = """      - say: A card comes first.
        do: [{card: {title: Hello, lines: [one, two]}}]
      - say: Then a password.
        do:
          - open: page.html
          - type: {into: Password, text: "${DEMO_PASSWORD}"}
          - click: Enter
          - expect: Welcome
      - say: Then the machine works for a while.
        do: [{terminal: {run: python tool.py fence 3, expect: "```"}}]
"""
PAGE = "<label>Password <input type=password></label><button onclick='out.textContent=\"Welcome\"'>Enter</button><p id=out></p>"


@pytest.fixture
def source(demo_file, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "open-sesame")
    return demo_file(STEPS, page=PAGE)


def test_the_video_has_voice_captions_and_no_waiting(source, tmp_path, kokoro):
    result = make(source, "video", tmp_path / "out", allow_commands=True)
    files = {kind: Path(path) for kind, path in result.files.items()}
    assert set(files) == {"video", "poster", "srt", "vtt", "watch", "json"} and all(f.stat().st_size for f in files.values())
    assert media.has_sound(files["video"]) and media.seconds(files["video"]) == pytest.approx(result.seconds, abs=0.3)
    steps = json.loads(files["json"].read_text())["scenes"][0]["steps"]
    assert [s["id"] for s in steps] == ["1.1", "1.2", "1.3"]
    assert result.seconds - steps[2]["start"] < 4.5, "the three seconds of waiting are still in the video"
    assert "Then a password." in files["srt"].read_text()
    assert 'src="test.mp4"' in files["watch"].read_text() and "<!--" not in files["watch"].read_text()


def grey(file, second=0.0):
    """One picture of a film, or a picture, as numbers from 0 (black) to 255 (white)."""
    raw = media.ffmpeg("-ss", second, "-i", file, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-")
    return np.frombuffer(raw, "uint8").reshape(720, 1280)


def test_the_picture_of_the_video_has_its_caption(tmp_path, demo_file, kokoro):
    result = make(demo_file("      - say: A short sentence.\n        do: [{card: {title: Hello}}]\n"), "video", tmp_path / "out")
    assert grey(result.files["poster"])[680:712].max() > 200, "the band below the picture is empty"


def test_the_film_itself_has_no_waiting(tmp_path, demo_file, kokoro):
    """The page is black for five seconds, then white. With the waiting still in it, the film would end before the white."""
    page = """<style>body{background:#000}</style>
      <script>setTimeout(() => { document.body.style.background = '#fff'; document.body.append('Ready') }, 5000)</script>"""
    steps = "      - say: Hello.\n      - say: It works for a while.\n        do: [{open: page.html}, {press: Shift}, {wait: Ready}]\n"
    result = make(demo_file(steps, page=page), "video", tmp_path / "out")
    last = grey(result.files["video"], result.seconds - 0.2)
    assert result.seconds < 6 and last[60:660].mean() > 240


@pytest.mark.parametrize(("top", "shown"), [
    ("link: {text: 'Try <it>', url: 'https://a.example/?a=1&b=\"'}", '<a class="next" href="https://a.example/?a=1&amp;b=&quot;">Try &lt;it&gt;</a></div>'),
    ("", "</video></div>")])
def test_the_page_of_the_video_says_what_to_do_next(tmp_path, demo_file, top, shown):
    film.watch_page(load(demo_file("      - say: Hi\n", top)), {"1.1": 0.0}, tmp_path / "a.mp4", tmp_path / "a.html")
    assert shown in (tmp_path / "a.html").read_text()


def test_the_page_to_read_needs_no_voice_and_keeps_the_secret(source, tmp_path):
    result = make(source, ["md"], tmp_path / "out", allow_commands=True)
    text = Path(result.files["md"]).read_text()
    assert "open-sesame" not in text and "Type `${DEMO_PASSWORD}` into **Password**" in text
    assert "- one\n- two" in text and "````console\n$ python tool.py fence 3" in text
    assert all((tmp_path / "out" / "test-images" / f"{n}.png").is_file() and f"test-images/{n}.png" in text for n in ("1.1", "1.2", "1.3"))


def test_the_audio_needs_no_browser_and_runs_no_command(source, tmp_path, kokoro, monkeypatch):
    monkeypatch.setattr("demo_maker.screen.play", None)
    result = make(source, "audio", tmp_path / "out")
    assert media.seconds(Path(result.files["audio"])) == pytest.approx(result.seconds, abs=0.3)


def test_a_film_that_does_not_fit_the_clock_is_refused(source, tmp_path, kokoro, monkeypatch):
    """A computer that slept gives a film longer than its recording, and every later sentence would meet the wrong picture."""
    real = media.seconds
    monkeypatch.setattr(media, "seconds", lambda path: real(path) + (60 if path.suffix == ".webm" else 0))
    with pytest.raises(DemoError, match="slept or was too busy"):
        make(source, "video", tmp_path / "out", allow_commands=True)


@pytest.mark.parametrize("to", ["gif", [], ["video", "pdf"]])
def test_an_unknown_output_is_refused(source, to):
    with pytest.raises(DemoError, match="the outputs are video, audio, md"):
        make(source, to)
