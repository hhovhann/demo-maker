"""What a viewer can read, and what not. The promise of the program stands on this."""
import pytest

from demo_maker import DemoError, check, load, screen, voice


@pytest.fixture
def reads(tmp_path, demo_file, monkeypatch):
    """Runs `expect` on a page. Answers '' when it passes, or else why it does not."""
    monkeypatch.setattr("demo_maker.screen.PATIENCE", 1)

    def run(page, text, action="expect"):
        file = demo_file(f"      - say: Look\n        do:\n          - open: page.html\n          - {action}: '{text}'\n", page=page)
        try:
            check(file, tmp_path / "out")
        except DemoError as e:
            return str(e).splitlines()[0]
        return ""
    return run


@pytest.mark.parametrize(("page", "text"), [
    ("<p>Thank you\n      for your&nbsp;order</p>", "Thank you for your order"),
    ("<p>Click <b>Add</b>.</p>", "Click Add."),
    ("<table><tr><td>Total</td><td>5</td></tr></table>", "5"),
    ("<b>3</b><span style='margin-left:9px'>open</span>", "3"),
    ("<p>ご注文を受け付けました</p>", "注文"),
    ("<p>Price: 1,235.50 EUR</p>", "1,235.50"),
    ("<input value='Anna Bell'>", "Anna Bell"),
    ("<input placeholder='Your name'>", "Your name"),
    ("<textarea>Dear all</textarea>", "Dear all"),
    ("<select><option>Italy<option selected>Spain</select>", "Spain"),
    ("<input type=submit value='Send it'>", "Send it"),
    ("<iframe srcdoc='<p>In a frame</p>'></iframe>", "In a frame"),
    ("<x-a>In the <i>slot</i></x-a><script>document.querySelector('x-a').attachShadow({mode:'open'}).innerHTML='<p>Hello there <slot></slot></p>'</script>",
     "Hello there In the slot"),
    ("<div style='height:0;overflow:hidden'><div style='position:fixed;top:50px;left:50px'>In a dialog</div></div>", "In a dialog"),
    ("<div style='visibility:hidden'><p style='visibility:visible'>Still here</p></div>", "Still here"),
    ("<p>Under thin glass</p><div style='position:fixed;inset:0;background:rgba(0,0,0,.2)'></div>", "Under thin glass"),
    ("<button style='pointer-events:none;background:#eee'>Not now</button>", "Not now"),
])
def test_a_viewer_can_read_it(reads, page, text):
    assert reads(page, text) == ""


@pytest.mark.parametrize(("page", "text", "why"), [
    ("<p>10 failed</p>", "0 failed", "part of a longer word or number"),
    ("<p><b>10</b> failed</p>", "0 failed", "part of a longer word or number"),
    ("<p>1,235 EUR</p>", "235 EUR", "part of a longer word or number"),
    ("<p>5.7 points</p>", "5", "part of a longer word or number"),
    ("<p>Unsaved</p>", "saved", "part of a longer word or number"),
    ("<p>Order saved</p><div style='position:fixed;inset:0;background:#fff'>Cookies?</div>", "Order saved", "covered"),
    ("<p>Order saved</p><div style='position:fixed;inset:0;background:rgb(0 0 0 / 80%)'></div>", "Order saved", "covered"),
    ("<p>Order saved</p><iframe style='position:fixed;inset:0;width:100%;height:100%' srcdoc='Cookies?'></iframe>", "Order saved", "covered"),
    ("<iframe style='position:fixed;left:-900px' srcdoc='<p>In a frame</p>'></iframe>", "In a frame", "outside of the window"),
    ("<input type=password value='open-sesame'>", "open-sesame", "is not on the page"),
    ("<input style='width:60px' value='A very long name indeed'>", "A very long name indeed", "does not fit"),
    ("<div style='position:relative;height:9px;overflow:hidden'><p style='position:absolute;top:90px'>Cut</p></div>"
     "<script>setInterval(() => document.querySelector('div').scrollTop = 0, 1)</script>", "Cut", "cut out of its box"),
])
def test_a_viewer_cannot_read_it(reads, page, text, why):
    assert why in reads(page, text)


def test_waiting_for_a_text_does_not_end_with_a_hidden_one(reads, monkeypatch):
    monkeypatch.setattr("demo_maker.screen.LONGEST_WAIT", 1)
    assert "is not on the page" in reads("<p style='display:none'>Ready</p>", "Ready", "wait")


def test_a_page_that_never_stands_still_does_not_stop_the_program(reads):
    page = "<div id=d style='height:50px;overflow:auto'><p style='height:99999px'></p></div><p style='height:2000px'></p><p>Low</p>"
    assert reads(page + "<script>setInterval(() => d.scrollTop += 1, 5)</script>", "Low") == ""


def test_the_command_is_no_proof_for_its_output(tmp_path, demo_file, monkeypatch):
    monkeypatch.setattr("demo_maker.screen.PATIENCE", 1)
    command = "python tool.py quiet all passed"
    for proof in (f"- terminal: {{run: {command}, expect: all passed}}", f"- terminal: {{run: {command}}}\n          - expect: all passed"):
        with pytest.raises(DemoError, match="'all passed' is not on the page"):
            check(demo_file(f"      - say: Look\n        do:\n          {proof}\n"), tmp_path / "out", allow_commands=True)


@pytest.mark.parametrize("after", ["open: page.html", "flow: {boxes: [A, B]}", "terminal: {run: echo hi}", "card: {title: B}", "expect: second", "wait: 1"])
def test_a_card_with_lines_can_be_followed_by_anything(tmp_path, demo_file, after):
    steps = f"      - say: Look\n        do:\n          - card: {{title: A, lines: [first, second]}}\n          - {after}\n"
    check(demo_file(steps, page="<p>Hi</p>"), tmp_path / "out", allow_commands=True)


def test_a_login_in_an_address_is_never_shown(tmp_path, demo_file, monkeypatch):
    monkeypatch.setattr("demo_maker.screen.PATIENCE", 1)
    demo = load(demo_file("      - say: Look\n        do: [{open: 'data:text/html,hi'}]\n", "places: {'127.0.0.1:1': The shop}"))

    class Page:
        url = "http://anna:geheim@127.0.0.1:1/x"
        on = evaluate = staticmethod(lambda *_: "")
    player = screen.Player(Page(), demo, voice.estimate(demo), tmp_path, fast=True)
    player.mark(1)
    assert player.result.marks[0][2:] == ("The shop", "live")
    with pytest.raises(DemoError) as failed:
        check(demo_file("      - say: Look\n        do: [{open: 'http://anna:geheim@127.0.0.1:1/x'}]\n"), tmp_path / "out")
    assert "127.0.0.1:1/x" in str(failed.value) and "geheim" not in str(failed.value)
