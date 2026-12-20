"""The screen: plays the steps in a browser beside the voice, and stops when the screen does not show what the voice says."""
import ipaddress
import os
import re
import sys
import time
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error as BrowserError
from playwright.sync_api import Locator, Page, sync_playwright

from . import commands
from .demo import Action, Demo, DemoError, Step, need, without_login
from .processes import WINDOWS, awake
from .voice import Clip

ASSETS = Path(__file__).resolve().parent / "assets"
STAGE = (ASSETS / "stage.html").as_uri()
WIDTH, HEIGHT = 1280, 720
BAR, BAND = 46, 50  # above and below the page; frame.html draws them, so the page itself stays as it is
VIEW = {"width": WIDTH, "height": HEIGHT - BAR - BAND}
PATIENCE = 15  # seconds to wait for something on the page
LONGEST_WAIT = 240  # seconds for `wait`, which is there for slow things
EXACT_ONLY = 2  # seconds in which only the exact words count: the right button may come a moment after a similar one
STILL = 3000  # milliseconds after which a page that never stands still is taken as it is
LOOK = 200  # milliseconds between two looks at the text of the page
NOTICED = 1.5  # a longer wait is cut out of the picture
FILLABLE = ("input:not([type=button], [type=submit], [type=reset], [type=image], [type=file], [type=checkbox], [type=radio], [type=hidden]), "
            "textarea, [contenteditable]")
WHOLE_VALUE = {"date", "time", "month", "week", "datetime-local", "color", "range"}  # fields that take a value at once, not key by key
NEW_SCREEN = {"open", "card", "flow", "terminal"}
SETUP = {"open", "card", "flow", "wait"}  # at the beginning of a step, these come before the voice
SMALLEST = 0.6  # a card that has to shrink more than this cannot be read
TERMINAL_LINES = 14


@dataclass
class Recording:
    starts: dict[str, float] = field(default_factory=dict)  # step -> when its voice starts
    marks: list[tuple[float, int, str, str]] = field(default_factory=list)  # from when, scene, place, tag
    cuts: list[tuple[float, float]] = field(default_factory=list)  # in the time of the film
    pictures: dict[str, Path] = field(default_factory=dict)
    printed: dict[str, list[tuple[str, str]]] = field(default_factory=dict)  # step -> commands and their output
    seconds: float = 0
    film: Path | None = None
    film_seconds: float = 0


class Clock:
    """Two times: raw() is the film, now() is the film without its cuts."""

    def __init__(self, fast: bool):
        self.began, self.fast, self.cuts = time.monotonic(), fast, []

    def raw(self) -> float:
        return time.monotonic() - self.began

    def now(self) -> float:
        return self.raw() - sum(b - a for a, b in self.cuts)

    def nap(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds * (0.05 if self.fast else 1))

    @contextmanager
    def hidden(self):
        begin = self.raw()
        yield
        if self.raw() - begin > NOTICED:
            self.cuts.append((begin + 0.3, self.raw() - 0.3))


def launch(playwright, own_pages: bool = False):
    """A browser with its sandbox, so that a bad page cannot reach the computer. Playwright leaves it off.
    Some Linux computers do not allow a sandbox. There it goes on without, but only for pages of the user: files and this computer."""
    if os.environ.get("DEMO_MAKER_NO_SANDBOX") == "1":
        return _launch(playwright, sandbox=False)
    try:
        return _launch(playwright, sandbox=True)
    except DemoError as e:
        if "sandbox" not in str(e).lower():
            raise
        if not own_pages:
            raise DemoError(f"{e}. This computer does not allow the browser's sandbox, and the demo opens pages from the internet. "
                            "If you trust them, set DEMO_MAKER_NO_SANDBOX=1") from e
    print("browser: this computer allows no sandbox. The demo opens only your own pages, so it goes on without", file=sys.stderr, flush=True)
    return _launch(playwright, sandbox=False)


def _launch(playwright, sandbox: bool):
    try:
        return playwright.chromium.launch(chromium_sandbox=sandbox)
    except BrowserError as e:
        told = str(e)
        if "Executable doesn't exist" in told:
            raise DemoError("the browser is not installed. Run: demo-maker setup") from e
        if "missing dependencies" in told or "shared libraries" in told:
            raise DemoError(f"the browser needs some libraries of this Linux. Run: sudo {sys.executable} -m playwright install-deps chromium") from e
        line = next((x.strip() for x in told.splitlines() if "sandbox" in x.lower() and "--" not in x), told.splitlines()[0])
        raise DemoError(f"the browser does not start: {line}") from e


def is_own(target: str) -> bool:
    """A file, or a page of this computer."""
    address = urlsplit(target)
    if "://" not in target or address.scheme == "file":
        return True
    host = address.hostname or ""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost" or host.endswith(".localhost")


def play(demo: Demo, clips: dict[str, Clip], folder: Path, film: bool) -> Recording:
    """Plays the demo. With film it runs at the speed of the voice and is recorded, without it runs fast. Pictures of each step come from both."""
    with awake() if film else nullcontext(), sync_playwright() as p:
        browser = launch(p, own_pages=all(is_own(a.value) for s in demo.steps for a in s.actions if a.kind == "open"))
        record = {"record_video_dir": str(folder), "record_video_size": VIEW} if film else {"reduced_motion": "reduce"}
        context = browser.new_context(viewport=VIEW, **record)
        context.add_init_script(path=ASSETS / "touch.js")
        page = context.new_page()
        player = Player(page, demo, clips, folder, fast=not film)
        try:
            player.play()
        except DemoError:
            page.screenshot(path=str(folder / "failure.png"))
            raise
        result = player.result
        result.film_seconds = player.clock.raw()
        result.film = Path(page.video.path()) if film else None
        context.close()
        browser.close()
    return result


class Player:
    def __init__(self, page: Page, demo: Demo, clips: dict[str, Clip], folder: Path, fast: bool):
        self.page, self.demo, self.clips, self.folder = page, demo, clips, folder
        self.clock, self.result, self.hidden_lines = Clock(fast), Recording(), 0
        page.on("dialog", lambda dialog: dialog.accept())  # an open dialog would stop the page for good

    def play(self) -> None:
        for number, scene in enumerate(self.demo.scenes, 1):
            for step in scene.steps:
                try:
                    self.step(number, step)
                except (BrowserError, DemoError) as e:
                    why = without_login(str(e).splitlines()[0] if isinstance(e, BrowserError) else str(e))
                    raise DemoError(f"step {step.id} ({step.say[:60]}): {why}") from e
                print(f"step {step.id}: ok", file=sys.stderr, flush=True)
            self.clock.nap(0.5)
        self.clock.nap(1.2)
        self.result.seconds, self.result.cuts = self.clock.now(), self.clock.cuts

    def step(self, scene: int, step: Step) -> None:
        first = next((n for n, a in enumerate(step.actions) if a.kind not in SETUP), len(step.actions))
        for action in step.actions[:first]:
            self.do(action, step)
        during = step.actions[first:]
        if during and during[0].kind == "terminal":
            self.stage("terminal", {"run": ""})
        if not self.result.starts:
            self.clock.cuts = [(0, self.clock.raw())]  # the video begins with the first picture, not with an empty window
        self.mark(scene)
        start = self.clock.now()
        end = start + self.clips[step.id].seconds
        self.result.starts[step.id] = start
        for action in during:
            self.do(action, step)
            self.mark(scene)
        self.reveal(end)
        self.clock.nap(end + 0.35 - self.clock.now())
        picture = self.folder / f"{step.id}.png"
        self.page.screenshot(path=str(picture), animations="disabled" if self.clock.fast else "allow")
        self.result.pictures[step.id] = picture

    def do(self, action: Action, step: Step) -> None:
        if action.kind in NEW_SCREEN:
            self.hidden_lines = 0
        elif action.kind in ("expect", "scroll"):
            self.reveal(self.clock.now())  # nobody can read a line that is still to come
        if action.kind == "terminal":
            self.terminal(step, action.value)
        else:
            getattr(self, action.kind)(action.value)

    def mark(self, scene: int) -> None:
        """Notes where the viewer is. The bar always says whether this is the real thing or a drawing."""
        address, shown = urlsplit(self.page.url), self.page.evaluate("() => document.body?.dataset.shown || ''")
        if self.page.url.startswith(STAGE):
            place = ("Terminal", "real output") if shown == "terminal" else ("Explained", "a drawing" if shown == "flow" else "a card")
        elif address.path.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")):
            place = (Path(address.path).name, "a picture")
        else:
            host = address.netloc.rpartition("@")[2]  # without a login
            place = (self.demo.places.get(host) or host or self.page.title() or Path(address.path).name, "live")
        if not self.result.marks or self.result.marks[-1][1:] != (scene, *place):
            self.result.marks.append((self.clock.now(), scene, *place))

    # ------------------------------------------------------------ real pages
    def open(self, target: str) -> None:
        if "://" not in target:
            file = (self.demo.folder / target).resolve()
            need(file.exists(), f"there is no file {file}")
            target = file.as_uri()
        with self.clock.hidden():
            self.page.goto(target, wait_until="load", timeout=60_000)

    def click(self, target: str) -> None:
        found = self.find(target)
        self.glide(found)
        self.page.evaluate("() => window.__touch && window.__touch.ripple()")
        found.click(timeout=PATIENCE * 1000)
        self.clock.nap(0.5)

    def type(self, value: dict) -> None:
        found, text = self.find(value["into"], FILLABLE), from_environment(value["text"])
        self.glide(found)
        field = found.element_handle(timeout=PATIENCE * 1000)
        if field.get_attribute("type") in WHOLE_VALUE:
            found.fill(text)
        else:
            found.click(timeout=PATIENCE * 1000)
            found.fill("")
            found.press_sequentially(text, delay=0 if self.clock.fast else 45)
        need(not text or value_of(field) != "", f"the field {value['into']!r} is still empty after typing {value['text']!r}")
        self.clock.nap(0.4)

    def choose(self, value: dict) -> None:
        found = self.find(value["from"], "select")
        self.glide(found)
        found.select_option(label=value["option"], timeout=PATIENCE * 1000)
        self.clock.nap(0.6)

    def press(self, key: str) -> None:
        self.page.keyboard.press(key)
        self.clock.nap(0.4)

    def scroll(self, target: str) -> None:
        if is_selector(target):
            self.page.locator(target).first.evaluate("e => e.scrollIntoView({behavior: 'smooth', block: 'center'})")
        else:
            self.has(target)
            self.page.evaluate("t => window.__touch.bring(t)", target)
        self.settle()

    def wait(self, what: str | float) -> None:
        if isinstance(what, str):
            with self.clock.hidden():
                self.has(what, seconds=LONGEST_WAIT)
        else:
            self.clock.nap(what)

    def expect(self, text: str) -> None:
        """The voice has to match the screen: a viewer can read the text now. In the page, but hidden or cut off, is not enough."""
        self.has(text)
        if self.unreadable(text):
            self.page.evaluate("t => window.__touch.bring(t)", text)
            self.settle()
        try:
            self.page.wait_for_function("t => window.__touch.visible(t) === ''", arg=text, timeout=PATIENCE * 1000, polling=LOOK)
        except BrowserError:
            raise DemoError(f"a viewer cannot read {text!r}: it {self.unreadable(text)}") from None

    def unreadable(self, text: str) -> str:
        return self.page.evaluate("t => window.__touch.visible(t)", text)

    def has(self, text: str, seconds: float | None = None) -> None:
        """The text is in the page, perhaps not in view yet."""
        try:
            self.page.wait_for_function("t => window.__touch && window.__touch.there(t)", arg=text, timeout=(seconds or PATIENCE) * 1000, polling=LOOK)
        except BrowserError:
            raise DemoError(f"{text!r} {self.unreadable(text) or 'is not on the page'}: {self.page.url}") from None

    def find(self, target: str, only: str = "") -> Locator:
        """A CSS selector, or the words that a person sees. The exact words win over a part of them. `only` says which elements count."""
        if is_selector(target):
            return self.page.locator(target).first
        began = time.monotonic()
        while (waited := time.monotonic() - began) < PATIENCE:
            for exact in (True, False) if waited > EXACT_ONLY else (True,):
                for found in self.candidates(target, exact, only):
                    seen = found.locator("visible=true").first
                    if seen.count():
                        return seen
            time.sleep(0.1)
        raise DemoError(f"there is no {'field' if only else 'button, link or text'} {target!r} on {self.page.url}")

    def candidates(self, target: str, exact: bool, only: str) -> list[Locator]:
        fields = [self.page.get_by_label(target, exact=exact), self.page.get_by_placeholder(target, exact=exact)]
        if only:
            return [f.and_(self.page.locator(only)) for f in fields]
        things = [self.page.get_by_role(r, name=target, exact=exact) for r in ("button", "link", "tab", "menuitem", "checkbox", "radio")]
        return [*things, *fields, self.page.get_by_text(target, exact=exact)]

    def glide(self, found: Locator) -> None:
        found.scroll_into_view_if_needed(timeout=PATIENCE * 1000)
        if box := found.bounding_box():
            self.page.evaluate("([x, y]) => window.__touch && window.__touch.cursor(x, y)", [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2])
        self.clock.nap(0.5)

    def settle(self) -> None:
        """Waits for the end of a smooth scroll. A look in the middle of it would pass what the finished scroll then hides."""
        self.page.evaluate("limit => window.__touch.settled(limit)", STILL)
        self.clock.nap(0.6)

    # ------------------------------------------------------------ the stage: cards, drawings and the terminal
    def stage(self, kind: str, value: dict) -> None:
        if not self.page.url.startswith(STAGE):
            self.page.goto(STAGE)
        scale = self.page.evaluate("([k, v]) => window.stage.show(k, v)", [kind, value])
        need(scale >= SMALLEST, f"there is too much on this {kind}: it would be shrunk to {scale:.0%}. Use two steps")

    def card(self, value: dict) -> None:
        self.stage("card", value)
        self.hidden_lines = len(value.get("lines", []))

    def flow(self, value: dict) -> None:
        self.stage("flow", value)

    def reveal(self, end: float) -> None:
        """The lines of a card appear one by one, spread over the sentence."""
        count, self.hidden_lines = self.hidden_lines, 0
        pause = max(0.0, end - self.clock.now()) / (count + 1)
        for number in range(count):
            self.clock.nap(pause)
            self.page.evaluate("n => window.stage.reveal(n)", number)

    def terminal(self, step: Step, value: dict) -> None:
        self.stage("terminal", {"run": value["run"]})
        self.clock.nap(0.8)
        with self.clock.hidden():
            code, output = commands.run(value["run"], self.demo.folder, value.get("seconds", 300))
        lines = clean(output).splitlines()
        need(bool(code) == value.get("fails", False), f"`{value['run']}` ended with {code}. Its last lines:\n" + "\n".join(lines[-8:]))
        shown = "\n".join(lines[-value.get("lines", TERMINAL_LINES):])
        self.stage("terminal", {"run": value["run"], "output": shown})
        self.result.printed.setdefault(step.id, []).append((value["run"], shown))
        if "expect" in value:
            self.expect(value["expect"])


def is_selector(target: str) -> bool:
    return bool(re.match(r"css=|xpath=|[#.\[]\S", target))


def value_of(field) -> str | None:
    """None when there is nothing to judge: the field is gone, like a code that sends itself, or it has no value."""
    try:
        return field.evaluate("e => e.isConnected && 'value' in e ? e.value : null")
    except BrowserError:
        return None


def from_environment(text: str) -> str:
    """${DEMO_PASSWORD} keeps a secret out of the demo file. Only names with DEMO_, so that a file from somebody else cannot read the others."""
    def value(found: re.Match) -> str:
        need(found[1] in os.environ, f"the environment has no {found[1]}")
        return os.environ[found[1]]
    return re.sub(r"\$\{(DEMO_\w+)\}", value, text)


def clean(output: str) -> str:
    """No colour codes, and no name of the home folder, which is often the name of a person."""
    output = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07|\r(?=\n)", "", output)
    home = r"[\\/]+".join(re.escape(part) for part in re.split(r"[\\/]+", str(Path.home())))  # programs on Windows write both kinds of slashes
    return re.sub(rf"{home}(?!\w)", "~", output, flags=re.I if WINDOWS else 0).expandtabs(4).rstrip()
