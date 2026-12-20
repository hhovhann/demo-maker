"""Mistakes that the code review found: in the files, the fields, the texts and the command line."""
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from demo_maker import DemoError, check, cli, load, make, maker, media, processes, voice
from demo_maker.demo import from_yaml
from demo_maker.processes import WINDOWS, words

CARD = "      - say: Hello.\n        do: [{card: {title: Hello}}]\n"


def step(*actions):
    return "      - say: Look\n        do:\n" + "".join(f"          - {a}\n" for a in actions)


# ---------------------------------------------------------------- files of the user
@pytest.mark.parametrize("text", ["# Notes\n\nMy work.\n", "My work.\n"])
def test_the_input_is_never_replaced(tmp_path, text):
    notes = tmp_path / "notes.md"
    notes.write_text(text)
    with pytest.raises(DemoError, match="is the input"):
        make(notes, "md", tmp_path)
    assert notes.read_text() == text


def test_a_file_that_we_did_not_make_is_never_replaced(tmp_path, demo_file):
    (tmp_path / "package.json").write_text('{"name": "mine"}')
    with pytest.raises(DemoError, match=r"package\.json is there already"):
        make(demo_file(CARD, "name: package"), "md", tmp_path)
    assert (tmp_path / "package.json").read_text() == '{"name": "mine"}'


def test_our_own_files_are_replaced(tmp_path, demo_file):
    make(demo_file(CARD), "md", tmp_path / "out")
    make(demo_file(CARD.replace("Hello.", "Goodbye.")), "md", tmp_path / "out")
    assert "Goodbye." in (tmp_path / "out/test.md").read_text()


def test_a_failed_run_keeps_the_good_video(tmp_path, demo_file, kokoro, monkeypatch):
    out = tmp_path / "out"
    make(demo_file(CARD), "video", out)
    good = {f.name: f.read_bytes() for f in out.iterdir()}
    monkeypatch.setattr(media, "has_sound", lambda path: False)
    with pytest.raises(DemoError, match="has no sound"):
        make(demo_file(CARD.replace("Hello.", "Goodbye, all of you.")), "video", out)
    assert {f.name: f.read_bytes() for f in out.iterdir()} == good


def test_the_audio_leaves_the_video_complete(tmp_path, demo_file, kokoro):
    out = tmp_path / "out"
    make(demo_file(CARD), "video", out)
    srt, index = (out / "test.srt").read_text(), json.loads((out / "test.json").read_text())
    make(demo_file(CARD), "audio", out)
    after = json.loads((out / "test.json").read_text())
    assert (out / "test.srt").read_text() == srt and (out / "test.audio.srt").read_text() != srt
    assert after["scenes"] == index["scenes"]
    assert after["files"] == index["files"] | {"audio": "test.mp3", "audio_srt": "test.audio.srt"}


def test_files_of_an_older_text_are_not_listed(tmp_path, demo_file, kokoro):
    make(demo_file(CARD), "audio", tmp_path / "out")
    make(demo_file(CARD.replace("Hello.", "Goodbye.")), "md", tmp_path / "out")
    assert "audio" not in json.loads((tmp_path / "out/test.json").read_text())["files"]


# ---------------------------------------------------------------- fields and buttons
@pytest.mark.parametrize(("kind", "text"), [
    ("date", "2026-01-31"), ("time", "12:30"), ("month", "2026-01"), ("datetime-local", "2026-01-31T12:30"), ("number", "1.10"), ("text", "Anna")])
def test_a_field_gets_the_value(tmp_path, demo_file, kind, text):
    page = f"<label>Day <input type={kind} oninput='out.textContent=`[${{this.value}}]`'></label><p id=out></p>"
    check(demo_file(step("open: page.html", f"type: {{into: Day, text: {text}}}", f"expect: '[{text}]'"), page=page), tmp_path / "out")


@pytest.mark.parametrize(("field", "text"), [
    ("<input type=number id=a>", "many"), ("<input type=date id=a>", "tomorrow"), ("<input id=a oninput='this.value=``'>", "Anna")])
def test_a_field_that_stays_empty_stops_the_demo(tmp_path, demo_file, field, text):
    with pytest.raises(DemoError, match="still empty|Malformed"):
        check(demo_file(step("open: page.html", f"type: {{into: '#a', text: {text}}}"), page=field), tmp_path / "out")


def test_a_code_field_that_sends_itself_is_fine(tmp_path, demo_file):
    page = "<div id=d><input id=a oninput='if (value.length === 4) d.textContent=`Welcome`'></div>"
    check(demo_file(step("open: page.html", "type: {into: '#a', text: 1234}", "expect: Welcome"), page=page), tmp_path / "out")


def test_the_right_button_is_worth_a_moment(tmp_path, demo_file):
    page = """<button onclick="out.textContent='wrong'">Delete all</button><p id=out></p><script>setTimeout(() => {
      const b = document.createElement('button'); b.textContent = 'Delete'; b.onclick = () => out.textContent = 'right';
      document.body.append(b) }, 700)</script>"""
    check(demo_file(step("open: page.html", "click: Delete", "expect: right"), page=page), tmp_path / "out")


def test_a_part_of_the_words_is_enough_when_nothing_fits_better(tmp_path, demo_file):
    page = "<button onclick='out.textContent=`done`'>Save (3 changes)</button><p id=out></p>"
    check(demo_file(step("open: page.html", "click: Save", "expect: done"), page=page), tmp_path / "out")


def test_a_button_with_the_same_name_is_no_field(tmp_path, demo_file):
    page = """<button aria-label=Search>?</button><input placeholder=Search oninput='out.textContent=value'>
      <button aria-label=Country>?</button><label>Country <select onchange='out.textContent=value'><option>Italy<option>Spain</select></label><p id=out></p>"""
    actions = ("type: {into: Search, text: abc}", "expect: abc", "choose: {from: Country, option: Spain}", "expect: Spain")
    check(demo_file(step("open: page.html", *actions), page=page), tmp_path / "out")


# ---------------------------------------------------------------- a text as the input
@pytest.mark.parametrize(("text", "spoken"), [
    ("[![Watch](a.png)](https://x.y/z.html)\n\nHello.", ["Hello."]),
    ("![](shot.png)\n\nHello.", ["Hello."]),
    ("See [the page][1] and <https://x.y>.\n\n[1]: https://x.y\n", ["See the page and https://x.y."]),
    ("1. Run it:\n\n   ```bash\n   rm x | sort\n   ```\n\n2. Look at it.", ["Run it:", "Look at it."]),
    ("````md\n```\ninside\n```\n````\n\nHello.", ["Hello."]),
])
def test_only_the_words_are_read_aloud(tmp_path, text, spoken):
    (tmp_path / "a.md").write_text(text)
    assert [s.say for s in load(tmp_path / "a.md").steps] == spoken


# ---------------------------------------------------------------- the command line
def test_the_starter_goes_into_a_new_folder(tmp_path, capsys):
    assert cli.main(["init", str(tmp_path / "demo" / "demo.yaml")]) == 0
    assert (tmp_path / "demo" / "demo.yaml").is_file()


def test_the_starter_works_without_its_comment_signs():
    """It says: remove the "#" in front. What is left has to be a demo."""
    lines = cli.STARTER.read_text().splitlines()
    begin = next(n for n, line in enumerate(lines) if line.startswith("  # - title:"))
    end = next(n for n in range(begin, len(lines)) if not lines[n].strip())
    scene = from_yaml("title: A\nscenes:\n" + "\n".join(line.replace("# ", "", 1) for line in lines[begin:end]), Path("x.yaml")).scenes[0]
    assert [(a.kind, a.value) for a in scene.steps[0].actions][-2:] == [("click", "Save"), ("expect", "Saved")]
    more = [re.sub(r"^  #\s+", "", line) for line in lines[end:] if re.match(r"^  #\s+- ", line)]
    steps = "".join(f"          {m}\n" for m in more)
    actions = from_yaml(f"title: A\nscenes:\n  - title: A\n    steps:\n      - say: Hi\n        do:\n{steps}", Path("x.yaml"))
    values = {a.kind: a.value for a in actions.steps[0].actions}
    assert (values["click"], values["press"], values["scroll"], values["wait"]) == ("#save", "Enter", "Prices", "Order received")


@pytest.mark.parametrize(("top", "message"), [("voice: {language: english}", "language is one of en-us"), ("app: {start: run, ready: 'localhost:8080'}", "http://"),
                                              ("link: {text: A, url: 'javascript:alert(1)'}", "http://")])
def test_a_wrong_setting_is_found_before_anything_runs(demo_file, top, message):
    with pytest.raises(DemoError, match=message):
        load(demo_file(CARD, top))


def test_a_file_in_another_encoding_is_one_clear_message(tmp_path, capsys):
    (tmp_path / "a.md").write_bytes("Grüße".encode("latin-1"))
    assert cli.main(["check", str(tmp_path / "a.md")]) == 1
    assert "UTF-8" in capsys.readouterr().err


def test_a_failed_download_is_one_clear_message(monkeypatch, capsys):
    def fail(*_):
        raise voice.urllib.error.URLError("no network")
    monkeypatch.setattr(voice.urllib.request, "urlretrieve", fail)
    assert cli.main(["setup"]) == 1
    assert "no network" in capsys.readouterr().err


def test_a_voice_that_fails_names_the_step(demo_file, kokoro, monkeypatch):
    def fail(*_, **__):
        raise RuntimeError("no phonemes")
    monkeypatch.setattr(kokoro, "create", fail)
    with pytest.raises(DemoError, match=r"step 1\.1: the voice cannot say this: no phonemes"):
        voice.speak(load(demo_file(CARD)))


def serves(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


@pytest.mark.parametrize("ended_by", [signal.SIGTERM] if WINDOWS else [signal.SIGTERM, signal.SIGHUP, signal.SIGINT])
@pytest.mark.parametrize("busy", ["expect: never", "terminal: {run: python tool.py sleep 60}", "wait: 900"])
def test_the_application_stops_when_the_program_is_ended(tmp_path, demo_file, ended_by, busy):
    """An agent ends a command that takes too long. The server of the demo must not stay behind, with its port."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    top = f"app: {{start: python tool.py serve {port}, ready: 'http://127.0.0.1:{port}/', stop: python tool.py touch stopped}}"
    file = demo_file(step(f"open: 'http://127.0.0.1:{port}/'", "terminal: {run: python tool.py touch begun}", busy), top)
    run = subprocess.Popen([sys.executable, "-m", "demo_maker.cli", "check", str(file), "--allow-commands", "--out", str(tmp_path / "out")],
                           stderr=subprocess.DEVNULL, start_new_session=True, env=os.environ)
    end = time.monotonic() + 20
    while not (tmp_path / "begun").exists():
        assert time.monotonic() < end and run.poll() is None, "the demo did not get so far"
        time.sleep(0.05)
    time.sleep(0.5)  # into the busy action, which comes right after
    run.send_signal(ended_by)
    assert run.wait(8) != 0  # sooner than any step gives up by itself
    assert WINDOWS or (tmp_path / "stopped").exists()  # Windows ends a program without asking it, and then its job ends the application
    end = time.monotonic() + 5  # Windows needs a moment to end one after the other
    while serves(port):
        assert time.monotonic() < end, "the server still runs"
        time.sleep(0.05)


@pytest.mark.parametrize(("raw", "text"), [("Grüße\r\n".encode(), "Grüße\n"), (b"plain", "plain"), (b"\xff\xfe broken", None)])
def test_every_output_becomes_text(raw, text):
    assert words(raw) == text if text else "broken" in words(raw)


def test_the_recording_goes_on_without_the_helper_that_keeps_the_computer_awake(monkeypatch):
    def missing(*_, **__):
        raise FileNotFoundError("caffeinate")
    monkeypatch.setattr(processes.sys, "platform", "darwin")
    monkeypatch.setattr(processes.subprocess, "Popen", missing)
    with processes.awake():
        went_on = True
    assert went_on


def test_a_name_that_windows_keeps_for_itself_gets_another_one(demo_file):
    assert [load(demo_file(CARD, f"name: {n}")).name for n in ("con", "COM1", "console")] == ["con-demo", "com1-demo", "console"]


def test_setup_tries_the_voice_each_time(kokoro, monkeypatch):
    """Who runs it again has a problem. A sentence that was kept from the first time would say "ready" without any voice."""
    monkeypatch.setattr(maker, "OUTPUTS", ("audio",))
    maker.first_use()
    maker.first_use()
    assert kokoro.spoken == ["Ready.", "Ready."]
    assert not voice.kept().exists(), "the folder of the user is not for tests"


def test_setup_tries_everything_and_shows_the_progress(tmp_path, kokoro, monkeypatch, capsys):
    """A download that says nothing looks like a program that hangs, and "ready" has to be true."""
    tried = []
    monkeypatch.setattr(cli.subprocess, "run", lambda *_, **__: subprocess.CompletedProcess([], 0))
    monkeypatch.setattr(cli.maker, "first_use", lambda: tried.append("all"))
    monkeypatch.setattr(voice, "_sha256", lambda path: voice.SHA256[path.with_suffix(".onnx").name if "kokoro" in path.name else voice.VOICES])
    monkeypatch.setattr(voice.urllib.request, "urlretrieve", lambda url, part, tell: [part.write_bytes(b"x"), *(tell(n, 1, 100) for n in range(101))])
    assert cli.main(["setup"]) == 0
    said = capsys.readouterr()
    assert tried == ["all"] and said.out.startswith("ready")
    assert [line.strip() for line in said.err.splitlines() if "%" in line] == [f"{n} %" for n in range(10, 101, 10)] * 2
