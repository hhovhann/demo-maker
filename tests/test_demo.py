import pytest

from demo_maker import DemoError, load


@pytest.mark.parametrize("written", ["12:30", "1.10", "007", "on", "No", "2026-01-31", "null", "0x10"])
def test_a_text_stays_as_it_was_written(demo_file, written):
    """YAML alone makes 750 of 12:30 and true of "on", and the video would then type something else."""
    demo = load(demo_file(f"      - say: Hello\n        do: [{{type: {{into: Name, text: {written}}}}}]\n"))
    assert demo.steps[0].actions[0].value["text"] == written


def test_steps_are_counted_by_scene_and_the_poster_can_name_one(tmp_path):
    file = tmp_path / "demo.yaml"
    file.write_text("title: My App!\nposter: 2.1\nscenes:\n  - {title: A, steps: [{say: one}, {say: two}]}\n  - {title: B, steps: [{say: three}]}\n")
    demo = load(file)
    assert [s.id for s in demo.steps] == ["1.1", "1.2", "2.1"]
    assert (demo.name, demo.poster) == ("my-app", "2.1")


@pytest.mark.parametrize(("steps", "message"), [
    ("      - {do: []}\n", "step 1.1: say is missing"),
    ("      - {say: ''}\n", "step 1.1: say: expected a text"),
    ("      - {say: Hi, speak: Hi}\n", "step 1.1: unknown speak"),
    ("      - {say: Hi, do: [{klick: Save}]}\n", "unknown action 'klick'. There are: open, click"),
    ("      - {say: Hi, do: [{type: {into: Name}}]}\n", "step 1.1, type: text is missing"),
    ("      - {say: Hi, do: [{click: A, press: B}]}\n", "an action is one name with its value"),
    ("      - {say: Hi, do: [{flow: {boxes: [A]}}]}\n", "2 to 5 boxes, not 1"),
    ("      - {say: Hi, do: [{flow: {boxes: [A, B], highlight: [3]}}]}\n", "highlight names boxes by number, 1 to 2"),
    ("      - {say: Hi, do: [{terminal: {run: ls, fails: maybe}}]}\n", "fails: expected true or false"),
    ("      - {say: Hi, audio: nobody.wav}\n", "there is no recording"),
])
def test_a_mistake_is_refused_with_its_place(demo_file, steps, message):
    with pytest.raises(DemoError, match=message.replace(".", r"\.").replace("'", ".")):
        load(demo_file(steps))


@pytest.mark.parametrize(("top", "message"), [
    ("poster: 9.9", "there is no step 9.9"),
    ("voice: {speed: 9}", "speed is 0.5 to 2.0"),
    ("app: {start: run}", "app: ready is missing"),
    ("titel: x", "unknown titel"),
    ("places: [a]", "places: expected"),
])
def test_a_mistake_at_the_top_is_refused(demo_file, top, message):
    with pytest.raises(DemoError, match=message):
        load(demo_file("      - say: Hi\n", top))


@pytest.mark.parametrize(("name", "text", "message"), [
    ("a.yaml", "title: [", "not valid YAML"), ("a.yaml", "", "expected the fields"),
    ("a.md", "```\ncode\n```\n", "no text to read"), ("a.docx", "x", "the input is")])
def test_a_file_that_is_no_demo_is_refused(tmp_path, name, text, message):
    (tmp_path / name).write_text(text)
    with pytest.raises(DemoError, match=message):
        load(tmp_path / name)


def test_a_name_cannot_lead_out_of_the_output_folder(demo_file):
    assert load(demo_file("      - say: Hi\n", "name: ../../etc/passwd")).name == "etc-passwd"


def test_a_text_becomes_scenes_and_cards(tmp_path):
    file = tmp_path / "notes.md"
    file.write_text(
        "---\nauthor: x\n---\n# Notes\n\nThe *first* part.\n\n## List\n- one `thing`\n- [two](http://a.b)\n\n```\nnot read\n```\n\n| a | b |\n|---|---|\n")
    demo = load(file)
    assert [(s.title, [x.say for x in s.steps]) for s in demo.scenes] == [("Notes", ["The first part."]), ("List", ["one thing. two."])]
    assert demo.scenes[1].steps[0].actions[0].value == {"title": "List", "kicker": "Notes", "lines": ["one thing", "two"]}
