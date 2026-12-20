"""Each test is an attack that once worked, or a mistake that once destroyed something."""
import os
import subprocess
import sys
import time

import pytest
from playwright.sync_api import Error as BrowserError

from demo_maker import DemoError, check, cli, commands, knowledge, load, make, screen, voice
from demo_maker.processes import WINDOWS, Command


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


def lives(folder):
    before = (folder / "beat").read_text()
    time.sleep(0.6)
    return (folder / "beat").read_text() != before


def test_nothing_runs_on_after_the_time_limit(tmp_path):
    """The shell ends at once, its child keeps the output open and runs on."""
    with pytest.raises(DemoError, match="did not end"):
        commands.run("python tool.py background", tmp_path, 3)
    assert not lives(tmp_path)


def test_what_a_step_leaves_behind_ends_with_the_demo(tmp_path, demo_file):
    """A step can start a server for the next ones. After the demo nobody needs it, and it would hold its port."""
    check(demo_file(step("terminal: {run: python tool.py leave, expect: started}")), tmp_path / "out", allow_commands=True)
    assert not lives(tmp_path)


@pytest.mark.skipif(WINDOWS, reason="Windows can ask only a program with a console")
def test_an_application_gets_the_time_to_stop_in_order(tmp_path):
    started = Command("python tool.py careful & wait", tmp_path, subprocess.DEVNULL)  # the shell ends at once, its child needs a moment
    while not (tmp_path / "ready").exists():
        time.sleep(0.05)
    started.end()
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


def test_a_command_cannot_leave_its_block_in_the_page(demo_file):
    recording = screen.Recording(printed={"1.1": [("true '\n```\n<img src=x>\n'", "")]})
    shown = knowledge._to_do(load(demo_file("      - say: Hi\n")).steps[0], recording)
    assert shown == ["````console\n$ true '\n```\n<img src=x>\n'\n\n````"]


def test_the_checks_stay_when_python_optimises(tmp_path, demo_file):
    """python -O removes every assert, and with it the promise that a failed step makes no demo."""
    file = demo_file(step("terminal: {run: python tool.py fail}"))
    run = subprocess.run([sys.executable, "-O", "-m", "demo_maker.cli", "check", str(file), "--allow-commands", "--out", str(tmp_path / "out")],
                         capture_output=True, text=True)
    assert (run.returncode, "ended with 3" in run.stderr) == (1, True)


def test_the_security_policy_of_a_page_stays_on(tmp_path, demo_file):
    """Switched off, a demo shows something that the real application refuses."""
    file = demo_file(step("open: strict.html", "expect: safe", "type: {into: Name, text: A}", "click: Save", "expect: Far below"))
    policy = "<meta http-equiv=Content-Security-Policy content=\"script-src 'none'; style-src 'none'\">"  # counts only in the head
    (tmp_path / "strict.html").write_text(f"<!doctype html><html><head><title>Strict</title>{policy}</head><body><p id=p>safe</p>"
                                          "<script>document.getElementById('p').textContent = 'ran'</script>"
                                          f"<label>Name <input></label><button>Save</button>{'<br>' * 60}<p>Far below</p></body></html>")
    check(file, tmp_path / "out")


class Chromium:
    """A browser that fails as told: with its sandbox, without it, or always."""

    def __init__(self, with_sandbox=None, without=None):
        self.errors, self.tried, self.chromium = {True: with_sandbox, False: without}, [], self

    def launch(self, chromium_sandbox):
        self.tried.append(chromium_sandbox)
        if self.errors[chromium_sandbox]:
            raise BrowserError(self.errors[chromium_sandbox])
        return self


NO_SANDBOX = "Target closed\nBrowser logs:\n[1:1] FATAL: No usable sandbox! Update your kernel"


@pytest.fixture(autouse=True)
def no_setting(monkeypatch):
    monkeypatch.delenv("DEMO_MAKER_NO_SANDBOX", raising=False)


@pytest.mark.parametrize(("setting", "protected"), [("", True), ("0", True), ("1", False)])
def test_the_browser_protects_the_computer_unless_told(monkeypatch, setting, protected):
    monkeypatch.setenv("DEMO_MAKER_NO_SANDBOX", setting)
    assert screen.launch(Chromium()).tried == [protected]


def test_without_a_sandbox_only_own_pages_are_opened(capsys):
    assert screen.launch(Chromium(NO_SANDBOX), own_pages=True).tried == [True, False]
    assert "goes on without" in capsys.readouterr().err
    with pytest.raises(DemoError, match="pages from the internet(.|\n)*DEMO_MAKER_NO_SANDBOX=1"):
        screen.launch(Chromium(NO_SANDBOX))


@pytest.mark.parametrize(("error", "message"), [
    ("Executable doesn't exist at /x", "Run: demo-maker setup"), ("Host system is missing dependencies to run browsers.", "install-deps chromium")])
def test_a_browser_that_does_not_start_says_what_to_do(error, message):
    browser = Chromium(error)
    with pytest.raises(DemoError, match=message):
        screen.launch(browser, own_pages=True)
    assert browser.tried == [True], "this has nothing to do with the sandbox, so it must stay on"


@pytest.mark.parametrize(("target", "own"), [
    ("app/index.html", True), ("file:///x.html", True), ("http://localhost:8080/a", True), ("http://shop.localhost", True), ("http://127.0.0.1", True),
    ("http://[::1]:3000", True), ("https://example.com", False), ("http://localhost.evil.example", False), ("http://localhost@evil.example", False),
    ("http://127.0.0.1.evil.example", False), ("http://192.168.0.9", False)])
def test_which_pages_are_own_pages(target, own):
    assert screen.is_own(target) == own


@pytest.mark.skipif(WINDOWS, reason="there the folder of a user is closed to the others anyway")
def test_kept_sentences_are_for_the_user_alone(demo_file, kokoro):
    voice.speak(load(demo_file("      - say: Not public yet.\n")))
    assert os.stat(voice.kept()).st_mode & 0o077 == 0
