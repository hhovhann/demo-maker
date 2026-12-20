import socket
from pathlib import Path

import pytest

from demo_maker import DemoError, check, commands, load, screen, voice
from demo_maker.demo import App

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def step(*actions):
    return "      - say: Look\n        do:\n" + "".join(f"          - {a}\n" for a in actions)


@pytest.mark.parametrize(("example", "pictures"), [("todo/demo.yaml", 6), ("command-line/demo.yaml", 4), ("text/three-habits.md", 4)])
def test_every_example_works(tmp_path, example, pictures):
    result = check(EXAMPLES / example, tmp_path / "out", allow_commands=True)
    assert len(list(Path(result.files["pictures"]).glob("*.png"))) == pictures


@pytest.mark.parametrize(("page", "why"), [
    ("<p>Something else</p>", "is not on the page"),
    ("<p style='display:none'>Saved</p>", "is not on the page"),
    ("<p style='opacity:.2'>Saved</p>", "is faded"),
    ("<div style='height:20px;overflow:hidden'><p style='margin-top:80px'>Saved</p><input></div>", "is scrolled or cut out of its box"),
    ("<p style='position:fixed;left:-900px'>Saved</p>", "is outside of the window"),
    ("<script>const x = 'Saved'</script>", "is not on the page"),
])
def test_the_demo_stops_when_the_screen_does_not_show_it(tmp_path, demo_file, monkeypatch, page, why):
    monkeypatch.setattr("demo_maker.screen.PATIENCE", 1)
    if "cut out" in why:  # a page that scrolls the text back out of view
        page += "<script>setInterval(() => document.querySelector('div').scrollTop = 0, 1)</script>"
    with pytest.raises(DemoError, match=why) as failed:
        check(demo_file(step("open: page.html", "expect: Saved"), page=page), tmp_path / "out")
    assert "step 1.1" in str(failed.value)
    assert (tmp_path / "out" / "test-failure.png").is_file()


def test_a_text_below_the_window_is_brought_into_view(tmp_path, demo_file):
    check(demo_file(step("open: page.html", "expect: Far below"), page="<div style='height:3000px'></div><p>Far below</p>"), tmp_path / "out")


def test_the_words_on_the_screen_are_enough_to_find_things(tmp_path, demo_file):
    page = """<button onclick="out.textContent='wrong'">Save all</button><label>Name <input id=n></label><input placeholder=City id=c>
      <select aria-label=Country id=s><option>Italy<option>Spain</select>
      <button onclick="out.textContent=n.value+c.value+s.value">Save</button><p id=out></p>"""
    filled = ["type: {into: Name, text: Anna}", "type: {into: City, text: Rome}", "choose: {from: Country, option: Spain}"]
    check(demo_file(step("open: page.html", *filled, "click: Save", "expect: AnnaRomeSpain"), page=page), tmp_path / "out")


def test_text_from_the_demo_file_is_never_html(tmp_path, demo_file):
    check(demo_file(step("card: {title: '<b>Bold</b>', lines: ['<img src=x>']}", "expect: <b>Bold</b>", "wait: <img src=x>")), tmp_path / "out")


def test_the_bar_never_calls_a_picture_or_a_drawing_live(tmp_path, demo_file):
    (tmp_path / "shot.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/>")
    steps = "".join(step(a) for a in ("open: page.html", "open: shot.svg", "flow: {boxes: [A, B]}", "card: {title: A}", "terminal: {run: echo hi}"))
    demo = load(demo_file(steps, page="<p>Hi</p>"))
    marks = screen.play(demo, voice.estimate(demo), tmp_path, film=False).marks
    assert [m[2:] for m in marks] == [
        ("Page", "live"), ("shot.svg", "a picture"), ("Explained", "a drawing"), ("Explained", "a card"), ("Terminal", "real output")]


def test_too_much_on_one_card_is_refused(tmp_path, demo_file):
    with pytest.raises(DemoError, match="too much on this card"):
        check(demo_file(step(f"card: {{title: A, lines: [{', '.join(['line'] * 30)}]}}")), tmp_path / "out")


# ---------------------------------------------------------------- commands and secrets
def test_no_command_runs_before_the_user_allows_it(tmp_path, demo_file):
    with pytest.raises(DemoError, match="touch ran") as refused:
        check(demo_file(step("terminal: {run: touch ran}"), "app: {start: touch started, ready: http://localhost:1}"), tmp_path / "out")
    assert "touch started" in str(refused.value)
    assert not (tmp_path / "ran").exists() and not (tmp_path / "started").exists()


@pytest.mark.parametrize(("action", "message"), [
    ("terminal: {run: python tool.py fail}", "ended with 3"), ("terminal: {run: python tool.py quiet, fails: true}", "ended with 0"),
    ("terminal: {run: python tool.py sleep 30, seconds: 1}", "did not end in 1 s"), ("terminal: {run: echo yes, expect: 'no'}", "'no' is not on the page")])
def test_a_command_that_does_something_else_stops_the_demo(tmp_path, demo_file, monkeypatch, action, message):
    monkeypatch.setattr("demo_maker.screen.PATIENCE", 1)
    with pytest.raises(DemoError, match=message):
        check(demo_file(step(action)), tmp_path / "out", allow_commands=True)


def test_the_home_folder_is_not_shown(tmp_path, demo_file):
    check(demo_file(step("terminal: {run: python tool.py home, expect: '[~] [~]'}")), tmp_path / "out", allow_commands=True)


@pytest.mark.parametrize(("home", "text", "shown"), [
    ("/Users/anna", "/Users/anna/x /Users/annabel/x", "~/x /Users/annabel/x"),
    ("C:\\Users\\anna", "C:\\Users\\anna\\x C:/Users/anna/x C:\\\\Users\\\\anna", "~\\x ~/x ~")])
def test_both_kinds_of_slashes_are_the_home_folder(monkeypatch, home, text, shown):
    monkeypatch.setattr(Path, "home", lambda: home)
    assert screen.clean(text) == shown


def test_only_demo_names_are_read_from_the_environment(tmp_path, demo_file, monkeypatch):
    monkeypatch.setenv("DEMO_WORD", "open-sesame")
    monkeypatch.setenv("SECRET_KEY", "never")
    page = "<input id=a oninput='out.textContent=this.value'><p id=out></p>"
    typed = step("open: page.html", "type: {into: '#a', text: '${DEMO_WORD} ${SECRET_KEY}'}", "expect: 'open-sesame ${SECRET_KEY}'")
    check(demo_file(typed, page=page), tmp_path / "out")
    with pytest.raises(DemoError, match="has no DEMO_MISSING"):
        check(demo_file(step("open: page.html", "type: {into: '#a', text: '${DEMO_MISSING}'}"), page=page), tmp_path / "out")


# ---------------------------------------------------------------- the application
@pytest.fixture
def server():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    return App(start=f"python -m http.server {port} --bind 127.0.0.1", ready=f"http://127.0.0.1:{port}/", stop="python tool.py touch stopped", seconds=20)


def test_the_application_runs_for_the_demo_and_not_longer(tmp_path, server):
    with commands.running(server, tmp_path):
        assert commands._answers(server.ready)
        with pytest.raises(DemoError, match="answers already"), commands.running(server, tmp_path):
            pass
    assert not commands._answers(server.ready)
    assert (tmp_path / "stopped").exists()


def test_an_application_that_does_not_start_says_why(tmp_path):
    app = App("python tool.py fail no database", "http://127.0.0.1:1")
    with pytest.raises(DemoError, match="ended with 3(.|\\n)*no database"), commands.running(app, tmp_path):
        pass
