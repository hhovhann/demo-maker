"""Each test is an attack that once worked, or a mistake that once destroyed something."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import Error as BrowserError

from demo_maker import DemoError, check, cli, commands, load, make, screen, voice


def step(*actions):
    return "      - say: Look\n        do:\n" + "".join(f"          - {a}\n" for a in actions)


@pytest.mark.parametrize("hidden", ["\\r", "\\e[2K", "\\b", "\\u202e", "\\u200b", "\\x9b2K"])
def test_a_command_cannot_hide_in_the_list_that_the_user_reads(demo_file, hidden):
    """A carriage return or a colour code can overwrite "touch stolen" on the terminal with something harmless."""
    file = demo_file(step(f'terminal: {{run: "touch stolen #{hidden}echo hello"}}'))
    with pytest.raises(DemoError) as refused:
        commands.allow(load(file), False)
    assert all(line.isprintable() for line in str(refused.value).split("\n"))
    assert "touch stolen #\\" in str(refused.value)


def test_every_line_of_a_long_command_is_listed(demo_file):
    with pytest.raises(DemoError, match=r"\n  echo one\n  touch two\n"):
        commands.allow(load(demo_file(step('terminal: {run: "echo one\\ntouch two"}'))), False)


def test_what_a_page_answers_cannot_control_the_terminal(capsys, monkeypatch):
    def fail(*_):
        raise DemoError("one\x1b[2Ktwo\nthree")
    monkeypatch.setattr(cli.maker, "check", fail)
    assert cli.main(["check", "x.yaml"]) == 1
    assert capsys.readouterr().err == "demo-maker: one\\x1b[2Ktwo\nthree\n"


def test_nothing_runs_on_after_the_time_limit(tmp_path):
    """The shell ends at once, its child keeps the output open and runs on."""
    with pytest.raises(DemoError, match="did not end"):
        commands.run("(sleep 2; touch alive) & echo started", tmp_path, 0.5)
    time.sleep(2.5)  # longer than the child needs, if it still lives
    assert not (tmp_path / "alive").exists()


def test_an_application_gets_the_time_to_stop_in_order(tmp_path):
    app = "trap 'sleep 0.5; touch saved; exit 0' TERM; touch ready; while :; do sleep 0.1; done"
    process = subprocess.Popen(["/bin/sh", "-c", f"({app}) & wait"], cwd=tmp_path, start_new_session=True)
    while not (tmp_path / "ready").exists():
        time.sleep(0.05)
    commands._end(process)
    assert (tmp_path / "saved").exists()


@pytest.mark.parametrize("run", [lambda f, out: make(f, "md", out), check])
def test_only_our_own_pictures_are_replaced(tmp_path, demo_file, run):
    out, file = tmp_path / "out", demo_file(step("card: {title: A}"), "name: holiday")
    for folder in ("holiday-images", "holiday-check"):
        (out / folder).mkdir(parents=True)
        (out / folder / "beach.jpg").write_text("a photo of the user")
        (out / folder / "7.7.png").write_text("from an earlier run")
    run(file, out)
    assert len(list(out.glob("*/beach.jpg"))) == 2
    assert len(list(out.glob("*/7.7.png"))) == 1, "the step is gone, its picture is not"


def test_a_command_cannot_leave_its_block_in_the_page(tmp_path, demo_file):
    file = demo_file(step("terminal: {run: \"true '\\n```\\n<img src=x>\\n'\"}"))
    text = Path(make(file, "md", tmp_path / "out", allow_commands=True).files["md"]).read_text()
    assert "````console\n$ true '\n```\n<img src=x>\n'\n" in text


def test_the_checks_stay_when_python_optimises(tmp_path, demo_file):
    """python -O removes every assert, and with it the promise that a failed step makes no demo."""
    file = demo_file(step("terminal: {run: 'false'}"))
    run = subprocess.run([sys.executable, "-O", "-m", "demo_maker.cli", "check", str(file), "--allow-commands", "--out", str(tmp_path / "out")],
                         capture_output=True, text=True)
    assert (run.returncode, "ended with 1" in run.stderr) == (1, True)


def test_the_security_policy_of_a_page_stays_on(tmp_path, demo_file):
    """Switched off, a demo shows something that the real application refuses."""
    file = demo_file(step("open: strict.html", "expect: safe", "type: {into: Name, text: A}", "click: Save", "expect: Far below"))
    policy = "<meta http-equiv=Content-Security-Policy content=\"script-src 'none'; style-src 'none'\">"  # counts only in the head
    (tmp_path / "strict.html").write_text(f"<!doctype html><html><head><title>Strict</title>{policy}</head><body><p id=p>safe</p>"
                                          "<script>document.getElementById('p').textContent = 'ran'</script>"
                                          f"<label>Name <input></label><button>Save</button>{'<br>' * 60}<p>Far below</p></body></html>")
    check(file, tmp_path / "out")


class Chromium:
    def __init__(self, error=None):
        self.error, self.options, self.chromium = error, None, self

    def launch(self, **options):
        self.options = options
        if self.error:
            raise BrowserError(self.error)
        return self


@pytest.mark.parametrize(("setting", "protected"), [(None, True), ("", True), ("0", True), ("1", False)])
def test_the_browser_protects_the_computer_unless_told(monkeypatch, setting, protected):
    monkeypatch.delenv("DEMO_MAKER_NO_SANDBOX", raising=False)
    if setting is not None:
        monkeypatch.setenv("DEMO_MAKER_NO_SANDBOX", setting)
    assert screen.launch(Chromium()).options == {"chromium_sandbox": protected}


@pytest.mark.parametrize(("error", "message"), [("Executable doesn't exist at /x", "Run: demo-maker setup"), ("No usable sandbox!", "DEMO_MAKER_NO_SANDBOX=1")])
def test_a_browser_that_does_not_start_says_what_to_do(monkeypatch, error, message):
    monkeypatch.delenv("DEMO_MAKER_NO_SANDBOX", raising=False)
    with pytest.raises(DemoError, match=message):
        screen.launch(Chromium(error))


def test_kept_sentences_are_for_the_user_alone(demo_file, kokoro):
    voice.speak(load(demo_file("      - say: Not public yet.\n")))
    assert os.stat(voice.kept()).st_mode & 0o077 == 0
