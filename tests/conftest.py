import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

from demo_maker import voice


class FakeKokoro:
    """A tone in place of the voice: the same rate, and a length that follows the text."""

    def __init__(self):
        self.spoken = []

    def create(self, text, voice, speed, lang):
        self.spoken.append(text)
        t = np.arange(int(24000 * len(text) / 30)) / 24000
        return (0.3 * np.sin(2 * np.pi * 440 * t)).astype("float32"), 24000


@pytest.fixture(autouse=True)
def own_folders(monkeypatch, tmp_path):
    """No test reads or writes the voice files and the kept sentences of the person who runs it."""
    monkeypatch.setenv("DEMO_MAKER_VOICE_DIR", str(tmp_path / "voice"))
    monkeypatch.setenv("DEMO_MAKER_CLIPS_DIR", str(tmp_path / "clips"))
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])  # `python` in a command is this one
    shutil.copy(Path(__file__).parent / "tool.py", tmp_path)


@pytest.fixture
def kokoro(monkeypatch):
    fake = FakeKokoro()
    monkeypatch.setattr(voice, "_kokoro", lambda demo: fake)
    return fake


@pytest.fixture
def demo_file(tmp_path):
    def write(steps, top="", page=None):
        if page is not None:
            (tmp_path / "page.html").write_text(f"<!doctype html><title>Page</title><body>{page}</body>", encoding="utf-8")
        file = tmp_path / "demo.yaml"
        file.write_text(f"title: Test\n{top}\nscenes:\n  - title: One\n    steps:\n{steps}", encoding="utf-8")
        return file
    return write
