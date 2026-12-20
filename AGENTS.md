# Working on demo-maker

This file is for an agent that changes this program. An agent that wants to *use* it runs `demo-maker guide`.

- `uv sync`, then `uv run ruff check .` and `uv run pytest`. Both are green before a commit.
- One module, one job: `demo.py` reads the input, `voice.py` speaks, `screen.py` plays, `film.py` and `knowledge.py` write, `maker.py` joins them, `cli.py` is the command line.
- A new action needs four things: its fields in `demo.py`, its method in `screen.py`, its row in `assets/guide.md`, a test.
- `skills/demo-maker/SKILL.md` and `src/demo_maker/assets/SKILL.md` are the same text. A test compares them.
- The program stays independent of any one AI agent. It never sends a text, a picture or a sound anywhere.
- Nothing private in examples or tests: made-up names and data only.
