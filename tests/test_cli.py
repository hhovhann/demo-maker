import io
import json
from pathlib import Path

import pytest

from demo_maker import cli
from demo_maker.demo import FIELDS, ONE_VALUE

ROOT = Path(__file__).resolve().parent.parent


def test_the_guide_knows_every_action(capsys):
    """An agent reads only the guide. An action that is missing there does not exist for it."""
    assert cli.main(["guide"]) == 0
    guide = capsys.readouterr().out
    assert [a for a in [*ONE_VALUE, *FIELDS] if f"| `{a}:" not in guide] == []


def test_the_skill_is_the_same_everywhere(tmp_path, capsys):
    assert cli.main(["skill", str(tmp_path)]) == 0
    written = (tmp_path / "demo-maker" / "SKILL.md").read_text()
    assert written == (ROOT / "skills/demo-maker/SKILL.md").read_text()


@pytest.mark.parametrize(("has_claude", "folders"), [(True, [".agents", ".claude"]), (False, [".agents"])])
def test_one_command_teaches_every_agent_that_is_there(tmp_path, monkeypatch, capsys, has_claude, folders):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    if has_claude:
        (tmp_path / ".claude").mkdir()
    assert cli.main(["skill"]) == 0
    assert sorted(p.parts[-4] for p in tmp_path.rglob("SKILL.md")) == folders


def test_the_starter_runs_as_it_is_and_overwrites_nothing(tmp_path, capsys):
    """The first thing that a new user tries. It once opened a page of somebody else, which then changed."""
    file = tmp_path / "demo.yaml"
    assert cli.main(["init", str(file)]) == 0
    assert cli.main(["check", str(file), "--out", str(tmp_path / "out")]) == 0
    assert "://" not in "".join(line for line in file.read_text().splitlines() if not line.lstrip().startswith("#"))
    file.write_text("mine")
    assert cli.main(["init", str(file)]) == 1
    assert file.read_text() == "mine"


def test_another_program_can_pipe_a_demo_in_and_read_the_result(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("title: Small\nscenes: [{title: A, steps: [{say: Hi, do: [{card: {title: Hi}}]}]}]"))
    assert cli.main(["make", "-", "--to", "md", "--out", str(tmp_path), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert Path(result["files"]["md"]).read_text().startswith("# Small")


def test_a_mistake_is_one_clear_message(tmp_path, capsys):
    assert cli.main(["make", str(tmp_path / "nothing.yaml")]) == 1
    assert "is not a file" in capsys.readouterr().err


def test_without_a_command_it_explains_itself(capsys):
    assert cli.main([]) == 0
    assert "setup" in capsys.readouterr().out


@pytest.mark.parametrize("wrong", [["make"], ["make", "a.yaml", "--to", "gif"]])
def test_a_wrong_command_ends_with_2(wrong, capsys):
    with pytest.raises(SystemExit) as end:
        cli.main(wrong)
    assert end.value.code == 2
